"""Provider-neutral, bounded orchestration for Career Copilot."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from .copilot_runtime import ActorContext, ToolCallBudget, ToolRegistry, ToolRuntimeError

MAX_USER_MESSAGE_CHARS = 8_000
MAX_ASSISTANT_TEXT_CHARS = 8_000
MAX_HISTORY_CHARS = 20_000
MAX_TOOL_CALLS_PER_TURN = 4
MAX_MODEL_ROUNDS = 4


@dataclass(frozen=True)
class ModelToolCall:
    name: str
    arguments: dict[str, Any]
    call_id: str = ""


@dataclass(frozen=True)
class ModelTurn:
    text: str = ""
    tool_calls: tuple[ModelToolCall, ...] = ()


class ModelAdapter(Protocol):
    def complete(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, str]],
    ) -> ModelTurn: ...


@dataclass(frozen=True)
class CopilotReply:
    message: str
    tool_calls_used: int
    rounds_used: int
    tool_results: tuple[dict[str, Any], ...] = field(default_factory=tuple)


class CopilotOrchestrationError(Exception):
    """Safe, user-displayable orchestration failure."""


class CopilotProviderError(CopilotOrchestrationError):
    """A safe provider failure with the HTTP status the API should return."""

    def __init__(self, message: str, *, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


class CopilotOrchestrator:
    def __init__(
        self,
        *,
        max_model_rounds: int = MAX_MODEL_ROUNDS,
        max_tool_calls: int = MAX_TOOL_CALLS_PER_TURN,
    ) -> None:
        if not 1 <= max_model_rounds <= MAX_MODEL_ROUNDS:
            raise ValueError("max_model_rounds is outside the supported bound")
        if not 1 <= max_tool_calls <= 8:
            raise ValueError("max_tool_calls is outside the supported bound")
        self.max_model_rounds = max_model_rounds
        self.max_tool_calls = max_tool_calls

    def run(
        self,
        *,
        user_message: str,
        actor: ActorContext,
        registry: ToolRegistry,
        model: ModelAdapter,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> CopilotReply:
        if not isinstance(user_message, str) or not user_message.strip():
            raise CopilotOrchestrationError("Please enter a message.")
        if len(user_message) > MAX_USER_MESSAGE_CHARS:
            raise CopilotOrchestrationError("Your message is too long.")

        history = conversation_history or []
        if len(history) > 10:
            raise CopilotOrchestrationError("Conversation context is too long.")
        messages: list[dict[str, Any]] = []
        history_chars = 0
        for item in history:
            if not isinstance(item, dict) or item.get("role") not in {"user", "assistant"}:
                raise CopilotOrchestrationError("Conversation context is invalid.")
            content = item.get("content")
            if not isinstance(content, str) or len(content) > MAX_ASSISTANT_TEXT_CHARS:
                raise CopilotOrchestrationError("Conversation context is invalid.")
            history_chars += len(content)
            if history_chars > MAX_HISTORY_CHARS:
                raise CopilotOrchestrationError("Conversation context is too long.")
            messages.append({"role": item["role"], "content": content})
        messages.append({"role": "user", "content": user_message.strip()})

        budget = ToolCallBudget(max_calls=self.max_tool_calls)
        results: list[dict[str, Any]] = []
        for round_number in range(1, self.max_model_rounds + 1):
            try:
                turn = model.complete(messages=messages, tools=registry.describe())
            except Exception as exc:
                safe_message = getattr(exc, "safe_message", None)
                if isinstance(safe_message, str) and safe_message:
                    raise CopilotProviderError(
                        safe_message,
                        status_code=getattr(exc, "http_status", 503),
                    ) from exc
                raise CopilotOrchestrationError(
                    "Career Copilot is temporarily unavailable. Please try again."
                ) from exc
            if not isinstance(turn, ModelTurn):
                raise CopilotOrchestrationError("The assistant returned an invalid response.")

            text = turn.text[:MAX_ASSISTANT_TEXT_CHARS] if isinstance(turn.text, str) else ""
            if not turn.tool_calls:
                if not text.strip():
                    raise CopilotOrchestrationError(
                        "The assistant could not produce a response. Please try again."
                    )
                return CopilotReply(
                    text.strip(),
                    budget.calls_used,
                    round_number,
                    tuple(results),
                )
            if len(turn.tool_calls) > MAX_TOOL_CALLS_PER_TURN:
                raise CopilotOrchestrationError("The assistant requested too many actions.")

            allowed_names = {item["name"] for item in registry.describe()}
            if any(call.name not in allowed_names for call in turn.tool_calls):
                raise CopilotOrchestrationError(
                    "The assistant requested an unsupported action."
                )
            call_ids = [
                call.call_id or f"round-{round_number}-tool-{index}"
                for index, call in enumerate(turn.tool_calls, start=1)
            ]
            messages.append({
                "role": "assistant",
                "content": text,
                "tool_calls": [
                    {
                        "name": call.name,
                        "arguments": call.arguments,
                        "call_id": call_ids[index],
                    }
                    for index, call in enumerate(turn.tool_calls)
                ],
            })
            for index, call in enumerate(turn.tool_calls, start=1):
                try:
                    result = registry.execute(call.name, call.arguments, actor, budget)
                    tool_result = {
                        "tool_name": call.name,
                        "status": "ok",
                        "result": result,
                    }
                except ToolRuntimeError as exc:
                    tool_result = {
                        "tool_name": call.name,
                        "status": "error",
                        "code": exc.code,
                        "message": exc.message,
                    }
                results.append(tool_result)
                messages.append({
                    "role": "tool",
                    "name": call.name,
                    "call_id": call_ids[index - 1],
                    "content": tool_result,
                })

        raise CopilotOrchestrationError(
            "Career Copilot reached its reasoning limit. Please narrow your question and try again."
        )
