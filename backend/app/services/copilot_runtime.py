"""Small, fail-closed tool runtime for CareerMatch AI's future Career Copilot.

Inspired by public educational agent-runtime patterns. This module deliberately
does not execute arbitrary code, shell commands, SQL, or network requests.
Product-specific tools must be registered explicitly by application services.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from pydantic import BaseModel, ValidationError


ToolAccess = Literal["read", "write"]
ToolHandler = Callable[["ActorContext", BaseModel], Any]


class ToolRuntimeError(Exception):
    """Safe, user-displayable tool execution failure."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ActorContext:
    """Server-derived identity and approvals; never populate from model output."""

    user_id: int
    role: str
    approved_tool_names: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if self.user_id < 1:
            raise ValueError("user_id must be a positive database ID")


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: ToolHandler
    access: ToolAccess = "read"
    requires_approval: bool = False


@dataclass
class ToolCallBudget:
    """Bounded tool-call budget shared by one Copilot task."""

    max_calls: int = 8
    calls_used: int = 0

    def consume(self) -> None:
        if self.max_calls < 1 or self.calls_used >= self.max_calls:
            raise ToolRuntimeError("budget_exhausted", "This Copilot task reached its tool-call limit.")
        self.calls_used += 1


class ToolRegistry:
    """Explicit allowlist of schema-validated, application-owned functions."""

    _VALID_NAME = re.compile(r"^[a-z][a-z0-9_]{1,63}$")

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, definition: ToolDefinition) -> None:
        if not self._VALID_NAME.fullmatch(definition.name):
            raise ValueError("Tool names must be lowercase snake_case and 2-64 characters")
        if definition.name in self._tools:
            raise ValueError(f"Tool already registered: {definition.name}")
        if definition.access == "write" and not definition.requires_approval:
            raise ValueError("Write tools must require explicit approval")
        self._tools[definition.name] = definition

    def describe(self) -> list[dict[str, str]]:
        """Return safe tool metadata only; never expose handlers or internal state."""
        return [
            {"name": item.name, "description": item.description, "access": item.access}
            for item in self._tools.values()
        ]

    def execute(
        self,
        name: str,
        arguments: dict[str, Any],
        actor: ActorContext,
        budget: ToolCallBudget,
    ) -> Any:
        definition = self._tools.get(name)
        if definition is None:
            raise ToolRuntimeError("tool_not_allowed", "That tool is not available.")
        if definition.access == "write" and (
            not definition.requires_approval or name not in actor.approved_tool_names
        ):
            raise ToolRuntimeError("approval_required", "Explicit approval is required before this action.")
        if not isinstance(arguments, dict):
            raise ToolRuntimeError("invalid_arguments", "Tool arguments must be an object.")

        try:
            parsed = definition.args_model.model_validate(arguments)
        except ValidationError as exc:
            # Do not return submitted values or sensitive validation context.
            raise ToolRuntimeError("invalid_arguments", "Tool arguments did not match the required schema.") from exc

        budget.consume()
        try:
            return definition.handler(actor, parsed)
        except ToolRuntimeError:
            raise
        except Exception as exc:
            # Avoid leaking SQL, provider URLs, tokens, or resume text to the model/UI.
            raise ToolRuntimeError("tool_failed", "The requested action could not be completed.") from exc
