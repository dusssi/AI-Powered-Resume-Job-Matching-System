"""API contract tests for the authenticated Career Copilot tool endpoint."""
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.copilot import router
from backend.app.database.connection import SessionLocal
from backend.app.models import Resume, User
from backend.app.services.security import create_access_token


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _seed_user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="Copilot Test",
            email=f"{uuid.uuid4().hex}@example.test",
            password_hash="not-a-real-hash",
            role=role,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
    finally:
        session.close()


def _seed_resume(user):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="resume.pdf",
            file_path="/tmp/not-a-real-file.pdf",
            extracted_text="Python and SQL experience",
            skills=["Python", "SQL"],
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        session.expunge(resume)
        return resume
    finally:
        session.close()


def _auth(user):
    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return {"Authorization": f"Bearer {token}"}


def test_candidate_can_execute_own_resume_summary(client):
    user = _seed_user()
    resume = _seed_resume(user)

    response = client.post(
        "/copilot/tools/execute",
        headers=_auth(user),
        json={"tool_name": "get_resume_summary", "arguments": {"resume_id": resume.id}},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tool_name"] == "get_resume_summary"
    assert body["result"]["status"] == "ok"
    assert body["result"]["skills"] == ["Python", "SQL"]
    assert "extracted_text" not in body["result"]
    assert response.headers["cache-control"] == "no-store"


def test_candidate_cannot_read_another_users_resume(client):
    owner = _seed_user()
    stranger = _seed_user()
    resume = _seed_resume(owner)

    response = client.post(
        "/copilot/tools/execute",
        headers=_auth(stranger),
        json={"tool_name": "get_resume_summary", "arguments": {"resume_id": resume.id}},
    )

    assert response.status_code == 200
    assert response.json()["result"] == {"status": "not_found"}


def test_endpoint_rejects_client_supplied_identity_fields(client):
    user = _seed_user()

    response = client.post(
        "/copilot/tools/execute",
        headers=_auth(user),
        json={
            "tool_name": "get_resume_summary",
            "arguments": {"resume_id": 1, "user_id": 999},
        },
    )

    assert response.status_code == 422


def test_unknown_tool_is_not_exposed(client):
    user = _seed_user()

    response = client.post(
        "/copilot/tools/execute",
        headers=_auth(user),
        json={"tool_name": "run_shell", "arguments": {"command": "whoami"}},
    )

    assert response.status_code == 404


def test_recruiter_cannot_use_candidate_copilot_endpoint(client):
    recruiter = _seed_user(role="recruiter")

    response = client.post(
        "/copilot/tools/execute",
        headers=_auth(recruiter),
        json={"tool_name": "get_resume_summary", "arguments": {"resume_id": 1}},
    )

    assert response.status_code == 403


def test_endpoint_requires_authentication(client):
    response = client.post(
        "/copilot/tools/execute",
        json={"tool_name": "get_resume_summary", "arguments": {"resume_id": 1}},
    )
    assert response.status_code == 401
