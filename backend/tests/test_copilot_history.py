"""Phase 3 tests: newest-first history retrieval, cursor paging and budgets."""
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.career_copilot import _bounded_history, router as copilot_router
from backend.app.database.connection import SessionLocal
from backend.app.models.copilot import CopilotConversation, CopilotMessage
from backend.app.models.user import User
from backend.app.services.copilot_orchestrator import (
    MAX_ASSISTANT_TEXT_CHARS,
    MAX_HISTORY_CHARS,
    MAX_MODEL_ROUNDS,
    MAX_TOOL_CALLS_PER_TURN,
    CopilotOrchestrationError,
    CopilotOrchestrator,
    CopilotProviderError,
)
from backend.app.services.copilot_provider import (
    ProviderAuthError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)
from backend.app.services.copilot_runtime import ActorContext, ToolRegistry
from backend.app.services.security import create_access_token

app = FastAPI()
app.include_router(copilot_router)
client = TestClient(app)


def _user():
    session = SessionLocal()
    try:
        user = User(
            name="History User",
            email=f"history-{uuid.uuid4().hex}@example.test",
            password_hash="test-hash",
            role="candidate",
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
    finally:
        session.close()


def _headers(user):
    return {"Authorization": "Bearer " + create_access_token(user_id=user.id, email=user.email)}


def _conversation(user, message_count=130):
    session = SessionLocal()
    try:
        conversation = CopilotConversation(
            user_id=user.id, title="Long conversation", created_at=_now(), updated_at=_now(),
        )
        session.add(conversation)
        session.flush()
        for index in range(message_count):
            session.add(CopilotMessage(
                conversation_id=conversation.id,
                role="user" if index % 2 == 0 else "assistant",
                content=f"turn {index}",
                tool_calls_used=0,
                context_sources=[],
                created_at=_now(),
            ))
        session.commit()
        return conversation.id
    finally:
        session.close()


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).replace(tzinfo=None)


def test_long_conversations_return_the_newest_messages_in_chronological_order():
    user = _user()
    conversation_id = _conversation(user, 130)

    response = client.get(
        f"/copilot/conversations/{conversation_id}", headers=_headers(user),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    contents = [message["content"] for message in body["messages"]]
    assert len(contents) == 50
    assert contents[-1] == "turn 129"
    assert contents[0] == "turn 80"
    assert contents == sorted(contents, key=lambda value: int(value.split()[1]))
    assert body["has_more"] is True
    assert body["next_cursor"] == body["messages"][0]["id"]


def test_cursor_pagination_walks_backwards_through_older_messages():
    user = _user()
    conversation_id = _conversation(user, 130)
    headers = _headers(user)

    first = client.get(
        f"/copilot/conversations/{conversation_id}?limit=40", headers=headers,
    ).json()
    assert len(first["messages"]) == 40
    assert first["messages"][-1]["content"] == "turn 129"

    second = client.get(
        f"/copilot/conversations/{conversation_id}?limit=40&before_id={first['next_cursor']}",
        headers=headers,
    ).json()
    assert second["messages"][-1]["content"] < first["messages"][0]["content"]
    assert second["has_more"] is True

    third = client.get(
        f"/copilot/conversations/{conversation_id}?limit=100&before_id={second['next_cursor']}",
        headers=headers,
    ).json()
    assert third["messages"][0]["content"] == "turn 0"
    assert third["has_more"] is False
    assert third["next_cursor"] is None

    seen = [message["content"] for message in first["messages"]]
    seen += [message["content"] for message in second["messages"]]
    seen += [message["content"] for message in third["messages"]]
    assert len(seen) == len(set(seen)) == 130


def test_pagination_parameters_are_validated_and_owners_only():
    user = _user()
    other = _user()
    conversation_id = _conversation(user, 3)
    assert client.get(
        f"/copilot/conversations/{conversation_id}?limit=0", headers=_headers(user),
    ).status_code == 422
    assert client.get(
        f"/copilot/conversations/{conversation_id}?limit=101", headers=_headers(user),
    ).status_code == 422
    assert client.get(
        f"/copilot/conversations/{conversation_id}", headers=_headers(other),
    ).status_code == 404


def test_bounded_history_keeps_newest_turns_within_the_budget_without_mutating_rows():
    user = _user()
    conversation_id = _conversation(user, 60)
    session = SessionLocal()
    try:
        long_message = CopilotMessage(
            conversation_id=conversation_id,
            role="assistant",
            content="x" * (MAX_ASSISTANT_TEXT_CHARS + 5_000),
            tool_calls_used=0,
            context_sources=[],
            created_at=_now(),
        )
        session.add(long_message)
        session.commit()
        history = _bounded_history(session, conversation_id)
        stored = session.get(CopilotMessage, long_message.id)
        assert len(stored.content) == MAX_ASSISTANT_TEXT_CHARS + 5_000
    finally:
        session.close()

    assert history[-1]["role"] == "assistant"
    assert len(history[-1]["content"]) == MAX_ASSISTANT_TEXT_CHARS
    assert sum(len(item["content"]) for item in history) <= MAX_HISTORY_CHARS
    assert history[-1]["content"].startswith("x")
    # Chronological order: the newest turn is last.
    assert history[-2]["content"].startswith("turn 5")


class _FailingModel:
    def __init__(self, error: Exception):
        self.error = error

    def complete(self, *, messages, tools):
        raise self.error


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (ProviderTimeout("slow"), 504),
        (ProviderRateLimited(ProviderRateLimited.safe_message), 503),
        (ProviderUnavailable(ProviderUnavailable.safe_message), 503),
        (ProviderAuthError(ProviderAuthError.safe_message), 503),
    ],
)
def test_provider_failures_surface_as_safe_status_codes(error, status_code):
    orchestrator = CopilotOrchestrator()
    with pytest.raises(CopilotProviderError) as excinfo:
        orchestrator.run(
            user_message="Why is my match low?",
            actor=ActorContext(user_id=1, role="candidate"),
            registry=ToolRegistry(),
            model=_FailingModel(error),
        )
    assert excinfo.value.status_code == status_code
    assert excinfo.value.args[0] == error.safe_message
    assert "sk-" not in excinfo.value.args[0]


def test_unknown_model_failures_stay_generic():
    orchestrator = CopilotOrchestrator()
    with pytest.raises(CopilotOrchestrationError) as excinfo:
        orchestrator.run(
            user_message="Anything",
            actor=ActorContext(user_id=1, role="candidate"),
            registry=ToolRegistry(),
            model=_FailingModel(RuntimeError("secret database string")),
        )
    assert not isinstance(excinfo.value, CopilotProviderError)
    assert "secret" not in str(excinfo.value)


def test_context_budgets_are_the_approved_values():
    assert MAX_ASSISTANT_TEXT_CHARS == 8_000
    assert MAX_HISTORY_CHARS == 20_000
    assert MAX_TOOL_CALLS_PER_TURN == 4
    assert MAX_MODEL_ROUNDS == 4
