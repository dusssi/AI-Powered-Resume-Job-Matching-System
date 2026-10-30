"""Tests for provider-neutral, bounded Career Copilot orchestration."""
import pytest
from pydantic import BaseModel, Field

from backend.app.services.copilot_orchestrator import (
    CopilotOrchestrationError, CopilotOrchestrator, ModelToolCall, ModelTurn,
)
from backend.app.services.copilot_runtime import ActorContext, ToolDefinition, ToolRegistry


class Args(BaseModel):
    resume_id: int = Field(gt=0)


class FakeModel:
    def __init__(self, turns):
        self.turns = iter(turns)
        self.calls = []

    def complete(self, *, messages, tools):
        self.calls.append((messages, tools))
        return next(self.turns)


def make_registry():
    registry = ToolRegistry()
    registry.register(ToolDefinition(
        name="get_resume_summary",
        description="Read the authenticated user's resume summary.",
        args_model=Args,
        handler=lambda actor, args: {"resume_id": args.resume_id, "actor_id": actor.user_id},
    ))
    return registry


def test_runs_tool_then_returns_model_answer():
    model = FakeModel([
        ModelTurn(tool_calls=(ModelToolCall("get_resume_summary", {"resume_id": 3}),)),
        ModelTurn(text="Your resume summary is ready."),
    ])
    reply = CopilotOrchestrator().run(
        user_message="Summarize my resume",
        actor=ActorContext(user_id=12, role="candidate"),
        registry=make_registry(), model=model,
    )
    assert reply.message == "Your resume summary is ready."
    assert reply.tool_calls_used == 1
    assert reply.rounds_used == 2
    assert reply.tool_results[0]["result"]["actor_id"] == 12
    assert model.calls[0][1][0]["name"] == "get_resume_summary"


def test_unknown_model_requested_tool_fails_closed_and_model_can_recover():
    model = FakeModel([
        ModelTurn(tool_calls=(ModelToolCall("run_shell", {"command": "whoami"}),)),
        ModelTurn(text="I cannot run shell commands, but I can help safely."),
    ])
    reply = CopilotOrchestrator().run(
        user_message="Run a command",
        actor=ActorContext(user_id=4, role="candidate"),
        registry=make_registry(), model=model,
    )
    assert reply.tool_results[0]["code"] == "tool_not_allowed"
    assert reply.tool_calls_used == 0


def test_tool_call_budget_stops_additional_valid_calls():
    model = FakeModel([
        ModelTurn(tool_calls=(
            ModelToolCall("get_resume_summary", {"resume_id": 1}),
            ModelToolCall("get_resume_summary", {"resume_id": 2}),
        )),
        ModelTurn(text="Done."),
    ])
    reply = CopilotOrchestrator(max_tool_calls=1).run(
        user_message="Summarize",
        actor=ActorContext(user_id=4, role="candidate"),
        registry=make_registry(), model=model,
    )
    assert reply.tool_calls_used == 1
    assert [r["status"] for r in reply.tool_results] == ["ok", "error"]
    assert reply.tool_results[1]["code"] == "budget_exhausted"


def test_reasoning_round_limit_is_enforced():
    model = FakeModel([ModelTurn(tool_calls=(ModelToolCall("run_shell", {}),))] * 4)
    with pytest.raises(CopilotOrchestrationError, match="reasoning limit"):
        CopilotOrchestrator(max_model_rounds=2).run(
            user_message="Keep going",
            actor=ActorContext(user_id=4, role="candidate"),
            registry=make_registry(), model=model,
        )
    assert len(model.calls) == 2


@pytest.mark.parametrize("message", ["", "   ", "x" * 8001])
def test_invalid_or_oversized_user_message_is_rejected_before_model_call(message):
    model = FakeModel([])
    with pytest.raises(CopilotOrchestrationError):
        CopilotOrchestrator().run(
            user_message=message,
            actor=ActorContext(user_id=4, role="candidate"),
            registry=make_registry(), model=model,
        )
    assert model.calls == []


def test_provider_failure_returns_safe_error_without_leaking_exception():
    class BrokenModel:
        def complete(self, *, messages, tools):
            raise RuntimeError("secret token and provider URL")
    with pytest.raises(CopilotOrchestrationError) as exc:
        CopilotOrchestrator().run(
            user_message="hello",
            actor=ActorContext(user_id=4, role="candidate"),
            registry=make_registry(), model=BrokenModel(),
        )
    assert "secret token" not in str(exc.value)


def test_conversation_history_is_passed_to_model_in_order():
    model = FakeModel([ModelTurn(text="Continuing the conversation.")])
    reply = CopilotOrchestrator().run(
        user_message="What about the second point?",
        conversation_history=[
            {"role": "user", "content": "Summarize my resume."},
            {"role": "assistant", "content": "You have Python and SQL."},
        ],
        actor=ActorContext(user_id=4, role="candidate"),
        registry=make_registry(),
        model=model,
    )
    assert reply.message == "Continuing the conversation."
    assert model.calls[0][0][:2] == [
        {"role": "user", "content": "Summarize my resume."},
        {"role": "assistant", "content": "You have Python and SQL."},
    ]
    assert model.calls[0][0][-1] == {"role": "user", "content": "What about the second point?"}
