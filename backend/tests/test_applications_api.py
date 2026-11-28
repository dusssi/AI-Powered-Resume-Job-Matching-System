import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.applications import recruiter_router, router
from backend.app.database.connection import SessionLocal
from backend.app.models.matched_job import MatchedJob
from backend.app.models.recruiter import JobPosting
from backend.app.models.resume import Resume
from backend.app.models.resume_version import ResumeVersion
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


def _posting(recruiter, **values):
    session = SessionLocal()
    try:
        posting_values = {
            "title": "Backend Engineer",
            "description": "Build backend services.",
            "required_skills": ["Python"],
            "company": "Example Co",
            "is_active": True,
        }
        posting_values.update(values)
        posting = JobPosting(recruiter_id=recruiter.id, **posting_values)
        session.add(posting)
        session.commit()
        session.refresh(posting)
        return posting.id
    finally:
        session.close()


def _resume(candidate, *, filename="candidate.pdf", file_path="/tmp/candidate.pdf"):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=candidate.id,
            filename=filename,
            file_path=file_path,
            extracted_text="Python backend engineer",
            skills=["Python"],
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        return resume.id
    finally:
        session.close()


def test_candidate_can_save_apply_and_withdraw_owned_job():
    candidate = _user()
    recruiter = _user("recruiter")
    job_id = _posting(recruiter)
    resume_id = _resume(candidate)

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
        json={"job_posting_id": job_id, "resume_id": resume_id, "action": "apply"},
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
    resume_id = _resume(candidate)
    application = client.post(
        "/applications",
        headers=_headers(candidate),
        json={"job_posting_id": job_id, "resume_id": resume_id, "action": "apply"},
    )
    assert application.status_code == 201, application.text
    application_id = application.json()["id"]

    recruiter_list = client.get(
        "/recruiter/applications",
        headers=_headers(recruiter),
    )
    assert recruiter_list.status_code == 200
    assert recruiter_list.json()[0]["candidate_email"] == candidate.email
    assert recruiter_list.json()[0]["resume_available"] is True
    assert recruiter_list.json()[0]["resume_name"] == "candidate.pdf"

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


def test_candidate_job_search_details_and_closed_posting_access():
    candidate = _user()
    recruiter = _user("recruiter")
    open_id = _posting(
        recruiter,
        description="Build Python and FastAPI services.\nOwn production reliability.",
        location="Remote",
        work_mode="remote",
        employment_type="full_time",
        required_skills=["Python", "FastAPI"],
        details={
            "experience_level": "senior",
            "salary_min": 120000,
            "salary_max": 160000,
            "salary_currency": "USD",
            "application_deadline": "2099-12-31",
            "preferred_skills": ["PostgreSQL"],
        },
    )
    closed_id = _posting(recruiter, is_active=False)
    headers = _headers(candidate)

    page = client.get("/applications/available-jobs?page=1&page_size=1", headers=headers)
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 1
    assert page.json()["items"][0]["id"] == open_id
    assert "recruiter_id" not in page.json()["items"][0]
    assert page.json()["items"][0]["details"]["salary_currency"] == "USD"
    assert client.get(
        "/applications/available-jobs?skill=postgresql&experience_level=senior",
        headers=headers,
    ).json()["total"] == 1

    details = client.get(f"/applications/available-jobs/{open_id}", headers=headers)
    assert details.status_code == 200
    assert details.json()["description"] == (
        "Build Python and FastAPI services.\nOwn production reliability."
    )
    assert details.json()["required_skills"] == ["Python", "FastAPI"]
    assert details.json()["details"]["preferred_skills"] == ["PostgreSQL"]
    assert client.get(
        f"/applications/available-jobs/{closed_id}", headers=headers
    ).status_code == 404

    saved = client.post(
        "/applications",
        headers=headers,
        json={"job_posting_id": open_id, "action": "save"},
    )
    assert saved.status_code == 201
    session = SessionLocal()
    try:
        posting = session.get(JobPosting, open_id)
        posting.is_active = False
        session.commit()
    finally:
        session.close()
    historical_details = client.get(
        f"/applications/available-jobs/{open_id}", headers=headers
    )
    assert historical_details.status_code == 200
    assert historical_details.json()["application_status"] == "saved"
    assert historical_details.json()["is_active"] is False


def test_application_accepts_only_candidate_owned_approved_resume_versions():
    candidate = _user()
    recruiter = _user("recruiter")
    resume_id = _resume(candidate)
    job_id = _posting(recruiter)
    session = SessionLocal()
    try:
        version = ResumeVersion(
            user_id=candidate.id,
            source_resume_id=resume_id,
            version_number=1,
            variant_name="Approved Backend Resume",
            job_title="Backend Engineer",
            job_description="Build backend services and APIs.",
            content={"sections": [{"heading": "Experience", "items": []}]},
            approval_status="draft",
            review_confirmed=False,
        )
        session.add(version)
        session.commit()
        session.refresh(version)
        version_id = version.id
    finally:
        session.close()

    payload = {
        "job_posting_id": job_id,
        "resume_version_id": version_id,
        "action": "apply",
    }
    assert client.post("/applications", headers=_headers(candidate), json=payload).status_code == 409

    session = SessionLocal()
    try:
        version = session.get(ResumeVersion, version_id)
        version.approval_status = "approved"
        version.review_confirmed = True
        session.commit()
    finally:
        session.close()

    submitted = client.post("/applications", headers=_headers(candidate), json=payload)
    assert submitted.status_code == 201, submitted.text
    assert submitted.json()["resume_id"] == resume_id
    assert submitted.json()["resume_version_id"] == version_id


def test_blind_hiring_hides_submitted_resume_and_rejects_recruiter_resume_access():
    candidate = _user()
    recruiter = _user("recruiter")
    other_recruiter = _user("recruiter")
    resume_id = _resume(candidate)
    job_id = _posting(recruiter, is_blind=True)
    submitted = client.post(
        "/applications",
        headers=_headers(candidate),
        json={"job_posting_id": job_id, "resume_id": resume_id, "action": "apply"},
    )
    assert submitted.status_code == 201
    application_id = submitted.json()["id"]

    recruiter_headers = _headers(recruiter)
    recruiter_list = client.get("/recruiter/applications", headers=recruiter_headers)
    entry = recruiter_list.json()[0]
    assert entry["candidate_name"] == "Hidden candidate"
    assert entry["candidate_email"] == "Hidden"
    assert entry["resume_available"] is False
    assert entry["cover_letter"] == ""
    assert client.get(
        f"/recruiter/applications/{application_id}/resume",
        headers=recruiter_headers,
    ).status_code == 403
    assert client.get(
        f"/recruiter/applications/{application_id}/resume",
        headers=_headers(other_recruiter),
    ).status_code == 404
