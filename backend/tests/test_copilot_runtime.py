"""Unit tests for the bounded, fail-closed Copilot tool runtime."""
import pytest
from pydantic import BaseModel, Field

from backend.app.services.copilot_runtime import (
    ActorContext,
    ToolCallBudget,
    ToolDefinition,
    ToolRegistry,
    ToolRuntimeError,
)


class ReadArgs(BaseModel):
    resume_id: int = Field(gt=0)


class WriteArgs(BaseModel):
    status: str = Field(min_length=1, max_length=30)


def test_registered_tool_validates_arguments_and_receives_server_actor():
    registry = ToolRegistry()
    registry.register(ToolDefinition(
        name="get_resume_summary",
        description="Read the authenticated user's resume summary.",
        args_model=ReadArgs,
        handler=lambda actor, args: {"user_id": actor.user_id, "resume_id": args.resume_id},
    ))

    result = registry.execute(
        "get_resume_summary", {"resume_id": 4}, ActorContext(user_id=12, role="candidate"),
        ToolCallBudget(max_calls=2),
    )

    assert result == {"user_id": 12, "resume_id": 4}


def test_unknown_tool_fails_closed():
    with pytest.raises(ToolRuntimeError) as error:
        ToolRegistry().execute(
            "run_shell", {}, ActorContext(user_id=1, role="candidate"), ToolCallBudget()
        )
    assert error.value.code == "tool_not_allowed"


def test_invalid_arguments_do_not_echo_submitted_values():
    registry = ToolRegistry()
    registry.register(ToolDefinition("get_resume_summary", "Read summary.", ReadArgs, lambda a, p: {}))

    with pytest.raises(ToolRuntimeError) as error:
        registry.execute(
            "get_resume_summary", {"resume_id": -1, "secret": "do-not-echo"},
            ActorContext(user_id=1, role="candidate"), ToolCallBudget(),
        )

    assert error.value.code == "invalid_arguments"
    assert "do-not-echo" not in str(error.value)


def test_write_tool_requires_approval_at_registration_and_execution():
    registry = ToolRegistry()
    with pytest.raises(ValueError):
        registry.register(ToolDefinition("update_status", "Update status.", WriteArgs, lambda a, p: {}, access="write"))

    registry.register(ToolDefinition(
        "update_status", "Update status.", WriteArgs, lambda a, p: {"ok": True},
        access="write", requires_approval=True,
    ))
    with pytest.raises(ToolRuntimeError) as error:
        registry.execute(
            "update_status", {"status": "applied"}, ActorContext(user_id=1, role="candidate"),
            ToolCallBudget(),
        )
    assert error.value.code == "approval_required"


def test_tool_call_budget_is_enforced():
    registry = ToolRegistry()
    registry.register(ToolDefinition("get_resume_summary", "Read summary.", ReadArgs, lambda a, p: {"ok": True}))
    budget = ToolCallBudget(max_calls=1)
    actor = ActorContext(user_id=1, role="candidate")

    registry.execute("get_resume_summary", {"resume_id": 1}, actor, budget)
    with pytest.raises(ToolRuntimeError) as error:
        registry.execute("get_resume_summary", {"resume_id": 1}, actor, budget)
    assert error.value.code == "budget_exhausted"


def test_actor_identity_must_be_positive():
    with pytest.raises(ValueError):
        ActorContext(user_id=0, role="candidate")
