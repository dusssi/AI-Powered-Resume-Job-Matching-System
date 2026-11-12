"""Mocked, privacy-minimizing Greenhouse synchronization tests."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
import uuid
from sqlalchemy import select

from backend.app.api import greenhouse as greenhouse_api
from backend.app.api.greenhouse import router
from backend.app.database.connection import SessionLocal
from backend.app.models.greenhouse import GreenhouseApplicationMapping, GreenhouseRecordMapping, GreenhouseSyncRun
from backend.app.models.recruiter import JobPosting
from backend.app.models.user import User, ROLE_CANDIDATE, ROLE_RECRUITER
from backend.app.services.security import create_access_token


def _make_user(role):
    with SessionLocal() as db:
        user = User(
            name=f"Greenhouse {role}",
            email=f"greenhouse-{role}-{uuid.uuid4().hex}@example.test",
            password_hash="test",
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id


def _app_client(user_id, role):
    app = FastAPI()
    app.include_router(router)
    with SessionLocal() as db:
        user = db.get(User, user_id)
        assert user is not None
        token = create_access_token(user.id, user.email, user.role)
    client = TestClient(app)
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def test_greenhouse_status_does_not_expose_credentials(monkeypatch):
    monkeypatch.delenv("GREENHOUSE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GREENHOUSE_CLIENT_SECRET", raising=False)
    recruiter_id = _make_user(ROLE_RECRUITER)
    response = _app_client(recruiter_id, ROLE_RECRUITER).get("/integrations/greenhouse/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["configured"] is False
    assert payload["connection_state"] == "not_configured"
    assert "client_secret" not in str(payload).lower()
    assert "access_token" not in str(payload).lower()


def test_candidate_cannot_access_greenhouse_integration():
    candidate_id = _make_user(ROLE_CANDIDATE)
    response = _app_client(candidate_id, ROLE_CANDIDATE).get("/integrations/greenhouse/status")
    assert response.status_code == 403


def test_job_sync_is_idempotent_and_strips_html(monkeypatch):
    monkeypatch.setenv("GREENHOUSE_CLIENT_ID", "client")
    monkeypatch.setenv("GREENHOUSE_CLIENT_SECRET", "secret")
    recruiter_id = _make_user(ROLE_RECRUITER)

    class FakeClient:
        def list_all(self, path, *, params):
            assert path == "/v3/job_posts"
            return [{
                "id": 9001,
                "job_id": 901,
                "title": "AI Engineer",
                "content": "<h1>Role</h1><p>Python and machine learning</p><script>steal()</script>",
                "public_url": "https://boards.greenhouse.io/example/jobs/9001",
                "live": True,
                "updated_at": "2026-11-10T10:00:00Z",
            }]

    monkeypatch.setattr(greenhouse_api, "_client", lambda: FakeClient())
    monkeypatch.setattr("backend.app.services.greenhouse_sync.extract_skills", lambda text: ["python", "machine learning"])
    client = _app_client(recruiter_id, ROLE_RECRUITER)

    first = client.post("/integrations/greenhouse/sync/jobs")
    second = client.post("/integrations/greenhouse/sync/jobs")
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["items_created"] == 1
    assert second.json()["items_updated"] == 1

    with SessionLocal() as db:
        posting = db.scalar(select(JobPosting).where(JobPosting.recruiter_id == recruiter_id))
        assert posting is not None
        assert "steal" not in posting.description
        assert posting.required_skills == ["machine learning", "python"]
        mapping = db.scalar(select(GreenhouseRecordMapping).where(GreenhouseRecordMapping.object_type == "job"))
        assert mapping.source_url == "https://boards.greenhouse.io/example/jobs/9001"
        runs = db.scalars(select(GreenhouseSyncRun).order_by(GreenhouseSyncRun.id)).all()
        assert [run.status for run in runs] == ["succeeded", "succeeded"]


def test_candidate_and_application_sync_store_only_external_ids(monkeypatch):
    monkeypatch.setenv("GREENHOUSE_CLIENT_ID", "client")
    monkeypatch.setenv("GREENHOUSE_CLIENT_SECRET", "secret")
    recruiter_id = _make_user(ROLE_RECRUITER)

    class FakeClient:
        def list_all(self, path, *, params):
            if path == "/v3/candidates":
                return [{"id": 1001, "first_name": "Private", "email_addresses": [{"value": "private@example.test"}]}]
            if path == "/v3/applications":
                return [{"id": 2001, "candidate_id": 1001, "job_id": 901, "status": "active"}]
            raise AssertionError(path)

    monkeypatch.setattr(greenhouse_api, "_client", lambda: FakeClient())
    client = _app_client(recruiter_id, ROLE_RECRUITER)
    assert client.post("/integrations/greenhouse/sync/candidates").status_code == 200
    assert client.post("/integrations/greenhouse/sync/applications").status_code == 200

    with SessionLocal() as db:
        candidate = db.scalar(select(GreenhouseRecordMapping).where(GreenhouseRecordMapping.object_type == "candidate"))
        application = db.scalar(select(GreenhouseApplicationMapping))
        assert candidate.greenhouse_id == "1001"
        assert candidate.local_user_id is None
        assert application.greenhouse_application_id == "2001"
        assert application.greenhouse_candidate_id == "1001"
        assert application.greenhouse_job_id == "901"
        assert application.local_candidate_user_id is None


def test_missing_greenhouse_credentials_return_service_unavailable(monkeypatch):
    monkeypatch.delenv("GREENHOUSE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GREENHOUSE_CLIENT_SECRET", raising=False)
    recruiter_id = _make_user(ROLE_RECRUITER)
    response = _app_client(recruiter_id, ROLE_RECRUITER).post("/integrations/greenhouse/sync/jobs")
    assert response.status_code == 503


def test_greenhouse_status_and_run_history_are_scoped_to_each_recruiter(monkeypatch):
    from datetime import datetime
    from backend.app.api import greenhouse as greenhouse_api
    from backend.app.models.greenhouse import (
        GreenhouseApplicationMapping,
        GreenhouseRecordMapping,
        GreenhouseSyncRun,
    )

    monkeypatch.delenv("GREENHOUSE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GREENHOUSE_CLIENT_SECRET", raising=False)
    recruiter_a = _make_user(ROLE_RECRUITER)
    recruiter_b = _make_user(ROLE_RECRUITER)
    suffix = uuid.uuid4().hex

    with SessionLocal() as db:
        job_a = JobPosting(
            recruiter_id=recruiter_a, title="Recruiter A job", description="A",
            required_skills=[], preferred_skills=[], is_blind=False, is_active=True,
        )
        job_b = JobPosting(
            recruiter_id=recruiter_b, title="Recruiter B job", description="B",
            required_skills=[], preferred_skills=[], is_blind=False, is_active=True,
        )
        db.add_all([job_a, job_b])
        db.flush()
        db.add_all([
            GreenhouseRecordMapping(
                object_type="job", greenhouse_id=f"job-a-{suffix}",
                local_job_posting_id=job_a.id, sync_status="synced",
            ),
            GreenhouseRecordMapping(
                object_type="job", greenhouse_id=f"job-b-{suffix}",
                local_job_posting_id=job_b.id, sync_status="synced",
            ),
            GreenhouseRecordMapping(
                object_type="candidate", greenhouse_id=f"candidate-a-{suffix}",
                sync_status="synced",
            ),
            GreenhouseRecordMapping(
                object_type="candidate", greenhouse_id=f"candidate-b-{suffix}",
                sync_status="synced",
            ),
            GreenhouseApplicationMapping(
                greenhouse_application_id=f"application-a-{suffix}",
                greenhouse_candidate_id=f"candidate-a-{suffix}",
                greenhouse_job_id=f"job-a-{suffix}",
                local_job_posting_id=job_a.id,
                sync_status="synced",
            ),
            GreenhouseApplicationMapping(
                greenhouse_application_id=f"application-b-{suffix}",
                greenhouse_candidate_id=f"candidate-b-{suffix}",
                greenhouse_job_id=f"job-b-{suffix}",
                local_job_posting_id=job_b.id,
                sync_status="synced",
            ),
            GreenhouseSyncRun(
                actor_user_id=recruiter_a, entity_type="jobs", direction="import",
                status="succeeded", started_at=datetime.utcnow(),
            ),
            GreenhouseSyncRun(
                actor_user_id=recruiter_b, entity_type="applications", direction="import",
                status="succeeded", started_at=datetime.utcnow(),
            ),
        ])
        db.commit()

    client_a = _app_client(recruiter_a, ROLE_RECRUITER)
    client_b = _app_client(recruiter_b, ROLE_RECRUITER)
    status_a = client_a.get("/integrations/greenhouse/status")
    status_b = client_b.get("/integrations/greenhouse/status")
    assert status_a.status_code == status_b.status_code == 200
    assert status_a.json()["mapping_counts"] == {"jobs": 1, "candidates": 1, "applications": 1}
    assert status_b.json()["mapping_counts"] == {"jobs": 1, "candidates": 1, "applications": 1}
    assert set(status_a.json()["last_syncs"]) == {"jobs"}
    assert set(status_b.json()["last_syncs"]) == {"applications"}

    runs_a = client_a.get("/integrations/greenhouse/runs").json()
    runs_b = client_b.get("/integrations/greenhouse/runs").json()
    assert all(run["entity_type"] == "jobs" for run in runs_a)
    assert all(run["entity_type"] == "applications" for run in runs_b)
