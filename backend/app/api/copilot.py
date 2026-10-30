"""Candidate-only API boundary for bounded Career Copilot tools and chat."""
from __future__ import annotations

from typing import Any

import requests

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import User
from ..services.auth import get_current_user, require_candidate
from ..services.copilot_product_tools import build_candidate_read_registry
from ..services.copilot_orchestrator import CopilotOrchestrator, CopilotOrchestrationError
from ..services.copilot_provider import OpenAICompatibleAdapter, ProviderNotConfigured
from ..services.copilot_runtime import (
    ActorContext,
    ToolCallBudget,
    ToolRuntimeError,
)

router = APIRouter(
    prefix="/copilot",
    tags=["Career Copilot"],
    dependencies=[Depends(require_candidate)],
)


class ToolExecuteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool_name: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]{1,63}$")
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolExecuteOut(BaseModel):
    tool_name: str
    result: dict[str, Any]


@router.post("/tools/execute", response_model=ToolExecuteOut)
def execute_copilot_tool(
    body: ToolExecuteIn,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute one allowlisted, read-only tool for the authenticated candidate."""
    response.headers["Cache-Control"] = "no-store"
    actor = ActorContext(user_id=user.id, role=user.role)
    registry = build_candidate_read_registry(db)

    try:
        result = registry.execute(
            body.tool_name,
            body.arguments,
            actor,
            ToolCallBudget(max_calls=1),
        )
    except ToolRuntimeError as exc:
        status_code = {
            "tool_not_allowed": 404,
            "invalid_arguments": 422,
            "budget_exhausted": 429,
            "approval_required": 403,
            "tool_failed": 500,
        }.get(exc.code, 400)
        raise HTTPException(status_code=status_code, detail=exc.message) from exc

    if not isinstance(result, dict):
        # Tool outputs are constrained to JSON object payloads at this API boundary.
        raise HTTPException(status_code=500, detail="The requested tool returned an invalid result.")

    return ToolExecuteOut(tool_name=body.tool_name, result=result)


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=8000)


class ChatOut(BaseModel):
    message: str
    tool_calls_used: int


@router.post("/chat", response_model=ChatOut)
def chat(body: ChatIn, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    try:
        model = OpenAICompatibleAdapter()
    except ProviderNotConfigured as exc:
        raise HTTPException(status_code=503, detail="Career Copilot is not configured yet. Ask the administrator to configure its model provider.") from exc

    try:
        reply = CopilotOrchestrator().run(
            user_message=body.message,
            actor=ActorContext(user_id=user.id, role=user.role),
            registry=build_candidate_read_registry(db),
            model=model,
        )
    except CopilotOrchestrationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Career Copilot could not reach its model provider. Please try again.") from exc

    return ChatOut(message=reply.message, tool_calls_used=reply.tool_calls_used)
