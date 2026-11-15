import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.applications import recruiter_router, router
from backend.app.database.connection import SessionLocal
from backend.app.models.matched_job import MatchedJob
from backend.app.models.recruiter import JobPosting
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.security import create_access_token

app = FastAPI()
app.include_router(router)
app.include_router(recruiter_router)
client = TestClient(app)


def _user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name=f"{role.title()} {uuid.uuid4().hex[:6]}",
            email=f"{uuid.uuid4().hex}@example.test",
            password_hash="test-hash",
            role=role,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
    finally:
        session.close()


def _headers(user):
    token = create_access_token(user_id=user.id, email=user.email)
    return {"Authorization": f"Bearer {token}"}


def _posting(recruiter):
    session = SessionLocal()
    try:
        posting = JobPosting(
            recruiter_id=recruiter.id,
            title="Backend Engineer",
            description="Build backend services.",
            required_skills=["Python"],
            company="Example Co",
            is_active=True,
        )
        session.add(posting)
        session.commit()
        session.refresh(posting)
        return posting.id
    finally:
        session.close()


def test_candidate_can_save_apply_and_withdraw_owned_job():
    candidate = _user()
    recruiter = _user("recruiter")
    job_id = _posting(recruiter)

    saved = client.post(
        "/applications",
        headers=_headers(candidate),
        json={"job_posting_id": job_id, "action": "save"},
    )
    assert saved.status_code == 201, saved.text
    assert saved.json()["status"] == "saved"
    assert saved.json()["submitted_at"] is None

    applied = client.post(
        "/applications",
        headers=_headers(candidate),
        json={"job_posting_id": job_id, "action": "apply"},
    )
    assert applied.status_code == 201, applied.text
    assert applied.json()["id"] == saved.json()["id"]
    assert applied.json()["status"] == "submitted"
    assert len(applied.json()["status_history"]) == 2
    assert client.post(
        "/applications",
        headers=_headers(candidate),
        json={"job_posting_id": job_id, "action": "apply"},
    ).status_code == 409

    listed = client.get("/applications", headers=_headers(candidate))
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.headers["cache-control"] == "no-store"
    withdrawn = client.patch(
        f"/applications/{saved.json()['id']}",
        headers=_headers(candidate),
        json={"status": "withdrawn"},
    )
    assert withdrawn.status_code == 200
    assert withdrawn.json()["status"] == "withdrawn"


def test_recruiter_can_manage_only_applications_for_owned_postings():
    candidate = _user()
    recruiter = _user("recruiter")
    other_recruiter = _user("recruiter")
    job_id = _posting(recruiter)
    application = client.post(
        "/applications",
        headers=_headers(candidate),
        json={"job_posting_id": job_id, "action": "apply"},
    )
    assert application.status_code == 201, application.text
    application_id = application.json()["id"]

    recruiter_list = client.get(
        "/recruiter/applications",
        headers=_headers(recruiter),
    )
    assert recruiter_list.status_code == 200
    assert recruiter_list.json()[0]["candidate_email"] == candidate.email

    update = client.patch(
        f"/recruiter/applications/{application_id}",
        headers=_headers(recruiter),
        json={"status": "interview"},
    )
    assert update.status_code == 200
    assert update.json()["status"] == "interview"

    denied = client.patch(
        f"/recruiter/applications/{application_id}",
        headers=_headers(other_recruiter),
        json={"status": "rejected"},
    )
    assert denied.status_code == 404
    assert client.get(
        "/recruiter/applications",
        headers=_headers(other_recruiter),
    ).json() == []
    assert client.get(
        "/applications",
        headers=_headers(recruiter),
    ).status_code == 403


def test_candidate_listing_and_application_creation_require_candidate_role():
    recruiter = _user("recruiter")
    assert client.get("/applications", headers=_headers(recruiter)).status_code == 403
    assert client.get(
        "/applications/available-jobs",
        headers=_headers(recruiter),
    ).status_code == 403
    assert client.post(
        "/applications",
        headers=_headers(recruiter),
        json={"job_posting_id": 1, "action": "apply"},
    ).status_code == 403


def test_application_request_requires_exactly_one_job_target():
    candidate = _user()
    assert client.post(
        "/applications",
        headers=_headers(candidate),
        json={"action": "apply"},
    ).status_code == 422


def test_matched_jobs_and_optional_application_resumes_are_owner_scoped():
    candidate = _user()
    other_candidate = _user()
    recruiter = _user("recruiter")
    session = SessionLocal()
    try:
        candidate_resume = Resume(
            user_id=candidate.id,
            filename="candidate.pdf",
            file_path="/tmp/candidate.pdf",
            extracted_text="Python engineer",
            skills=["Python"],
        )
        other_resume = Resume(
            user_id=other_candidate.id,
            filename="other.pdf",
            file_path="/tmp/other.pdf",
            extracted_text="SQL engineer",
            skills=["SQL"],
        )
        session.add_all([candidate_resume, other_resume])
        session.commit()
        matched_job = MatchedJob(
            user_id=candidate.id,
            resume_id=candidate_resume.id,
            external_id="job-123",
            title="Python Engineer",
            company="Example Co",
            location="Remote",
            url="https://jobs.example.test/123",
            description="Build Python services.",
            semantic_score=0.8,
            skill_match=0.7,
            hybrid_score=0.77,
            matched_skills=["Python"],
        )
        session.add(matched_job)
        session.commit()
        candidate_resume_id = candidate_resume.id
        other_resume_id = other_resume.id
    finally:
        session.close()

    saved_match = client.post(
        "/applications",
        headers=_headers(candidate),
        json={
            "external_job_id": "job-123",
            "resume_id": candidate_resume_id,
            "action": "save",
        },
    )
    assert saved_match.status_code == 201, saved_match.text
    assert client.post(
        "/applications",
        headers=_headers(other_candidate),
        json={
            "external_job_id": "job-123",
            "resume_id": other_resume_id,
            "action": "apply",
        },
    ).status_code == 404

    job_id = _posting(recruiter)
    assert client.post(
        "/applications",
        headers=_headers(other_candidate),
        json={
            "job_posting_id": job_id,
            "resume_id": candidate_resume_id,
            "action": "apply",
        },
    ).status_code == 404
    assert client.post(
        "/applications",
        headers=_headers(candidate),
        json={
            "job_posting_id": 1,
            "external_job_id": "external-1",
            "resume_id": 1,
            "action": "apply",
        },
    ).status_code == 422
