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


def test_chat_persists_conversation_and_reuses_its_history(client, monkeypatch):
    from backend.app.api import copilot as copilot_api
    from backend.app.services.copilot_orchestrator import ModelTurn
    from backend.app.models.copilot import CopilotConversation, CopilotMessage
    from sqlalchemy import select

    user = _seed_user()
    observed = {}

    class FakeModel:
        def complete(self, *, messages, tools):
            observed["messages"] = messages
            return ModelTurn(text="Hello from the test copilot.")

    monkeypatch.setattr(copilot_api, "OpenAICompatibleAdapter", lambda: FakeModel())

    first = client.post("/copilot/chat", headers=_auth(user), json={"message": "Hello"})
    assert first.status_code == 200, first.text
    conversation_id = first.json()["conversation_id"]

    second = client.post("/copilot/chat", headers=_auth(user), json={
        "message": "Can you remember my last question?",
        "conversation_id": conversation_id,
    })
    assert second.status_code == 200, second.text
    assert observed["messages"][0] == {"role": "user", "content": "Hello"}
    assert observed["messages"][1] == {"role": "assistant", "content": "Hello from the test copilot."}

    session = SessionLocal()
    try:
        conversation = session.get(CopilotConversation, conversation_id)
        rows = session.scalars(select(CopilotMessage).where(
            CopilotMessage.conversation_id == conversation_id
        ).order_by(CopilotMessage.id)).all()
        assert conversation.user_id == user.id
        assert [row.role for row in rows] == ["user", "assistant", "user", "assistant"]
    finally:
        session.close()


def test_conversation_history_and_delete_are_user_scoped(client):
    owner = _seed_user()
    other = _seed_user()
    from backend.app.models.copilot import CopilotConversation, CopilotMessage
    session = SessionLocal()
    try:
        conversation = CopilotConversation(user_id=owner.id, title="Private career notes")
        session.add(conversation)
        session.flush()
        session.add(CopilotMessage(conversation_id=conversation.id, role="user", content="My private question"))
        session.commit()
        conversation_id = conversation.id
    finally:
        session.close()

    denied_read = client.get(f"/copilot/conversations/{conversation_id}", headers=_auth(other))
    denied_delete = client.delete(f"/copilot/conversations/{conversation_id}", headers=_auth(other))
    assert denied_read.status_code == 404
    assert denied_delete.status_code == 404

    allowed_delete = client.delete(f"/copilot/conversations/{conversation_id}", headers=_auth(owner))
    assert allowed_delete.status_code == 204
    missing = client.get(f"/copilot/conversations/{conversation_id}", headers=_auth(owner))
    assert missing.status_code == 404


def test_chat_returns_and_persists_safe_context_source_summaries(client, monkeypatch):
    from backend.app.api import copilot as copilot_api
    from backend.app.services.copilot_orchestrator import ModelToolCall, ModelTurn

    user = _seed_user()
    resume = _seed_resume(user)

    class FakeModel:
        def __init__(self):
            self.calls = 0

        def complete(self, *, messages, tools):
            self.calls += 1
            if self.calls == 1:
                return ModelTurn(tool_calls=(
                    ModelToolCall("get_resume_summary", {"resume_id": resume.id}),
                ))
            return ModelTurn(text="I reviewed your saved resume metadata.")

    monkeypatch.setattr(copilot_api, "OpenAICompatibleAdapter", FakeModel)
    response = client.post(
        "/copilot/chat",
        headers=_auth(user),
        json={"message": "Summarize my resume"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["tool_calls_used"] == 1
    assert body["context_sources"][0]["label"] == "Your resume"
    assert body["context_sources"][0]["status"] == "available"
    assert "Extracted skills referenced: 2" in body["context_sources"][0]["details"]
    assert "Python" not in str(body["context_sources"])
    assert "extracted_text" not in str(body["context_sources"])

    history = client.get(
        f"/copilot/conversations/{body['conversation_id']}",
        headers=_auth(user),
    )
    assert history.status_code == 200, history.text
    assistant_message = history.json()["messages"][-1]
    assert assistant_message["context_sources"] == body["context_sources"]
