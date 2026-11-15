import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.database.connection import SessionLocal
from backend.app.api.career_copilot import router as career_copilot_router
from backend.app.models import CopilotMessage, Resume
from backend.app.models.user import User
from backend.app.services.security import create_access_token

copilot_app = FastAPI()
copilot_app.include_router(career_copilot_router)
client = TestClient(copilot_app)


def _create_user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="Copilot Test",
            email=f"copilot-{uuid.uuid4().hex}@example.test",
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


def test_copilot_routes_require_candidate_authorization():
    candidate = _create_user()
    recruiter = _create_user(role="recruiter")

    assert client.get("/copilot/conversations").status_code == 401
    assert client.get("/copilot/conversations", headers=_headers(recruiter)).status_code == 403
    assert client.post(
        "/copilot/conversations",
        headers=_headers(recruiter),
        json={"title": "not allowed"},
    ).status_code == 403
    assert client.get("/copilot/conversations", headers=_headers(candidate)).status_code == 200


def test_candidate_can_create_list_load_and_delete_owned_conversation():
    owner = _create_user()
    other_user = _create_user()
    headers = _headers(owner)
    created = client.post(
        "/copilot/conversations",
        headers=headers,
        json={"title": "Career plan"},
    )
    assert created.status_code == 201, created.text
    conversation_id = created.json()["id"]
    assert created.headers["cache-control"] == "no-store"

    listed = client.get("/copilot/conversations", headers=headers)
    assert [item["id"] for item in listed.json()] == [conversation_id]

    session = SessionLocal()
    try:
        session.add(CopilotMessage(
            conversation_id=conversation_id,
            role="assistant",
            content="Saved answer",
            context_sources=[],
        ))
        session.commit()
    finally:
        session.close()

    loaded = client.get(
        f"/copilot/conversations/{conversation_id}",
        headers=headers,
    )
    assert loaded.status_code == 200
    assert loaded.headers["cache-control"] == "no-store"
    assert loaded.json()["messages"][0]["content"] == "Saved answer"
    assert client.get(
        f"/copilot/conversations/{conversation_id}",
        headers=_headers(other_user),
    ).status_code == 404

    deleted = client.delete(
        f"/copilot/conversations/{conversation_id}",
        headers=headers,
    )
    assert deleted.status_code == 204
    assert client.get(
        f"/copilot/conversations/{conversation_id}",
        headers=headers,
    ).status_code == 404


def test_copilot_chat_persists_response_and_continues_history(monkeypatch):
    user = _create_user()
    headers = _headers(user)
    monkeypatch.setattr(
        "backend.app.api.career_copilot.OpenRouterProvider",
        lambda: object(),
    )

    class FakeOrchestrator:
        def __init__(self):
            self.calls = []

        def run(self, **kwargs):
            self.calls.append(kwargs)
            return type("Reply", (), {
                "message": f"Answer {len(self.calls)}",
                "tool_calls_used": 0,
                "tool_results": (),
            })()

    orchestrator = FakeOrchestrator()
    monkeypatch.setattr(
        "backend.app.api.career_copilot.CopilotOrchestrator",
        lambda: orchestrator,
    )

    first = client.post(
        "/copilot/chat",
        headers=headers,
        json={"message": "What is in my resume?"},
    )
    assert first.status_code == 200, first.text
    conversation_id = first.json()["conversation_id"]
    assert first.headers["cache-control"] == "no-store"

    second = client.post(
        "/copilot/chat",
        headers=headers,
        json={
            "conversation_id": conversation_id,
            "message": "Tell me more.",
        },
    )
    assert second.status_code == 200, second.text
    assert second.json()["message"]["content"] == "Answer 2"
    assert orchestrator.calls[1]["conversation_history"] == [
        {"role": "user", "content": "What is in my resume?"},
        {"role": "assistant", "content": "Answer 1"},
    ]

    loaded = client.get(
        f"/copilot/conversations/{conversation_id}",
        headers=headers,
    )
    assert [item["role"] for item in loaded.json()["messages"]] == [
        "user", "assistant", "user", "assistant",
    ]


def test_copilot_chat_reports_missing_provider_configuration(monkeypatch):
    user = _create_user()

    def missing_provider():
        from backend.app.services.copilot_provider import ProviderNotConfigured

        raise ProviderNotConfigured("Career Copilot model provider is not configured.")

    monkeypatch.setattr(
        "backend.app.api.career_copilot.OpenRouterProvider",
        missing_provider,
    )
    response = client.post(
        "/copilot/chat",
        headers=_headers(user),
        json={"message": "Hello"},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Career Copilot model provider is not configured."


def test_resume_summary_tool_is_scoped_to_authenticated_candidate():
    owner = _create_user()
    other = _create_user()
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=owner.id,
            filename="candidate.pdf",
            file_path="/tmp/private.pdf",
            extracted_text="private resume text",
            skills=["Python", "SQL"],
        )
        session.add(resume)
        session.commit()
        resume_id = resume.id
    finally:
        session.close()

    response = client.post(
        "/copilot/tools/execute",
        headers=_headers(owner),
        json={"tool_name": "get_resume_summary", "arguments": {"resume_id": resume_id}},
    )
    assert response.status_code == 200, response.text
    assert response.json()["result"]["filename"] == "candidate.pdf"
    forbidden = client.post(
        "/copilot/tools/execute",
        headers=_headers(other),
        json={"tool_name": "get_resume_summary", "arguments": {"resume_id": resume_id}},
    )
    assert forbidden.status_code == 200
    assert forbidden.json()["result"]["status"] == "not_found"


def test_unknown_tool_endpoint_fails_closed():
    user = _create_user()
    response = client.post(
        "/copilot/tools/execute",
        headers=_headers(user),
        json={"tool_name": "run_shell", "arguments": {}},
    )
    assert response.status_code == 403
