import pytest

from backend.app.services.copilot_orchestrator import (
    CopilotOrchestrationError,
    CopilotOrchestrator,
    ModelToolCall,
    ModelTurn,
)
from backend.app.services.copilot_runtime import (
    ActorContext,
    ToolDefinition,
    ToolRegistry,
)
from pydantic import BaseModel


class EmptyArgs(BaseModel):
    pass


class SequenceModel:
    def __init__(self, turns):
        self.turns = iter(turns)
        self.calls = []

    def complete(self, *, messages, tools):
        self.calls.append((messages, tools))
        return next(self.turns)


def registry_with_read_tool():
    registry = ToolRegistry()
    registry.register(ToolDefinition(
        name="read_resume",
        description="Read a resume.",
        args_model=EmptyArgs,
        handler=lambda actor, args: {"resume_id": actor.user_id},
    ))
    return registry


def test_orchestrator_runs_only_registered_tools_and_returns_tool_context():
    model = SequenceModel([
        ModelTurn(tool_calls=(ModelToolCall("read_resume", {}),)),
        ModelTurn(text="Your saved resume is available."),
    ])

    reply = CopilotOrchestrator().run(
        user_message="Summarize my resume",
        actor=ActorContext(user_id=8, role="candidate"),
        registry=registry_with_read_tool(),
        model=model,
    )

    assert reply.message == "Your saved resume is available."
    assert reply.tool_calls_used == 1
    assert reply.tool_results[0]["result"]["resume_id"] == 8
    assert model.calls[1][0][-1]["content"]["status"] == "ok"


def test_orchestrator_rejects_unregistered_provider_tool_calls():
    model = SequenceModel([ModelTurn(tool_calls=(ModelToolCall("run_shell", {}),))])
    with pytest.raises(CopilotOrchestrationError, match="unsupported action"):
        CopilotOrchestrator().run(
            user_message="Do something",
            actor=ActorContext(user_id=8, role="candidate"),
            registry=registry_with_read_tool(),
            model=model,
        )


def test_orchestrator_bounds_history_and_messages():
    model = SequenceModel([])
    with pytest.raises(CopilotOrchestrationError, match="too long"):
        CopilotOrchestrator().run(
            user_message="hello",
            actor=ActorContext(user_id=8, role="candidate"),
            registry=registry_with_read_tool(),
            model=model,
            conversation_history=[
                {"role": "user", "content": "x" * 8_000},
                {"role": "assistant", "content": "y" * 8_000},
                {"role": "user", "content": "z" * 8_000},
            ],
        )


def test_orchestrator_sanitizes_provider_failures():
    class BrokenModel:
        def complete(self, *, messages, tools):
            raise RuntimeError("secret provider response")

    with pytest.raises(CopilotOrchestrationError) as error:
        CopilotOrchestrator().run(
            user_message="hello",
            actor=ActorContext(user_id=8, role="candidate"),
            registry=registry_with_read_tool(),
            model=BrokenModel(),
        )
    assert "secret provider response" not in str(error.value)
