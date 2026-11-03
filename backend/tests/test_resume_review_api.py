import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.resume import router as resume_router
from backend.app.database.connection import SessionLocal
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.security import create_access_token


def _user():
    session = SessionLocal()
    try:
        user = User(
            name="Resume Review Test",
            email=f"resume-review-{uuid.uuid4().hex}@example.test",
            password_hash="not-a-real-hash",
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


def _client():
    app = FastAPI()
    app.include_router(resume_router)
    return TestClient(app)


def test_resume_review_returns_source_and_no_store():
    user = _user()
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="source.pdf",
            file_path="/not-used/source.pdf",
            extracted_text="Candidate supplied source text.",
            skills=["Python", "SQL"],
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        resume_id = resume.id
    finally:
        session.close()

    response = _client().get(
        f"/resumes/{resume_id}/review",
        headers=_headers(user),
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["resume_id"] == resume_id
    assert body["filename"] == "source.pdf"
    assert body["uploaded_at"]
    assert body["skills"] == ["Python", "SQL"]
    assert body["extracted_text"] == "Candidate supplied source text."
    assert body["source"] == "uploaded_resume"
    assert body["is_generated"] is False


def test_resume_review_does_not_disclose_another_users_resume():
    owner = _user()
    other_user = _user()
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=owner.id,
            filename="private.pdf",
            file_path="/not-used/private.pdf",
            extracted_text="Private resume contents.",
            skills=["Python"],
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        resume_id = resume.id
    finally:
        session.close()

    response = _client().get(
        f"/resumes/{resume_id}/review",
        headers=_headers(other_user),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found for this user."


def test_resume_review_requires_authentication():
    response = _client().get("/resumes/1/review")
    assert response.status_code == 401
