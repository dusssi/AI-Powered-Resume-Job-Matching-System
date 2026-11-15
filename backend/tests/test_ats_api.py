import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.ats import router
from backend.app.database.connection import SessionLocal
from backend.app.models import Resume
from backend.app.models.user import User
from backend.app.services.security import create_access_token

app = FastAPI()
app.include_router(router)
client = TestClient(app)


def _user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="ATS Candidate",
            email=f"ats-{uuid.uuid4().hex}@example.test",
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
    return {
        "Authorization": "Bearer "
        + create_access_token(user_id=user.id, email=user.email)
    }


def test_saved_resume_analysis_is_owner_scoped_and_not_cacheable():
    owner = _user()
    other = _user()
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=owner.id,
            filename="candidate.pdf",
            file_path="/tmp/private.pdf",
            extracted_text="SUMMARY\nPython engineer.\nEXPERIENCE\nBuilt APIs.",
            skills=["Python"],
        )
        session.add(resume)
        session.commit()
        resume_id = resume.id
    finally:
        session.close()

    payload = {
        "resume_id": resume_id,
        "job_description": (
            "Required skills: Python, SQL, FastAPI. Build backend services."
        ),
    }
    response = client.post("/ats/analyze", headers=_headers(owner), json=payload)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["resume_source"] == "saved_resume"
    assert response.json()["overall_score"] is not None
    assert client.post(
        "/ats/analyze",
        headers=_headers(other),
        json=payload,
    ).status_code == 404


def test_ats_analysis_accepts_pasted_resume_and_denies_recruiters():
    candidate = _user()
    recruiter = _user(role="recruiter")
    response = client.post(
        "/ats/analyze",
        headers=_headers(candidate),
        json={
            "resume_text": "Skills\nPython and SQL",
            "job_description": "Required: Python and SQL. Build reliable systems.",
        },
    )
    assert response.status_code == 200
    assert response.json()["resume_source"] == "pasted_text"
    assert client.post(
        "/ats/analyze",
        headers=_headers(recruiter),
        json={
            "resume_text": "Skills\nPython and SQL",
            "job_description": "Required: Python and SQL. Build reliable systems.",
        },
    ).status_code == 403
    assert client.post(
        "/ats/analyze",
        headers=_headers(candidate),
        json={
            "resume_text": "Only one source",
            "resume_id": 1,
            "job_description": "Required: Python and SQL. Build reliable systems.",
        },
    ).status_code == 422
