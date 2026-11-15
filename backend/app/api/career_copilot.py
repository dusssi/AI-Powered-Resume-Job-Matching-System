"""Candidate-only Career Copilot API."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.copilot import CopilotConversation, CopilotMessage
from ..models.user import User
from ..services.auth import require_candidate
from ..services.copilot_orchestrator import (
    MAX_ASSISTANT_TEXT_CHARS,
    MAX_HISTORY_CHARS,
    CopilotOrchestrationError,
    CopilotOrchestrator,
    CopilotProviderError,
)
from ..services.copilot_product_tools import build_candidate_read_registry
from ..services.copilot_provider import (
    OpenRouterProvider,
    ProviderNotConfigured,
)
from ..services.rate_limit import limit_copilot_chat, limit_copilot_tool
from ..services.copilot_runtime import ActorContext, ToolCallBudget, ToolRuntimeError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/copilot", tags=["Career Copilot"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=8_000)
    conversation_id: int | None = Field(default=None, gt=0)


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_name: str = Field(min_length=2, max_length=64)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    tool_calls_used: int
    context_sources: list[dict[str, Any]]
    created_at: datetime


class ConversationDetail(ConversationSummary):
    """Newest ``limit`` messages in chronological order.

    ``has_more``/``next_cursor`` let the client page backwards through older
    history; clients that ignore them keep the previous behaviour.
    """

    messages: list[MessageOut]
    has_more: bool = False
    next_cursor: int | None = None


class ChatResponse(BaseModel):
    conversation_id: int
    message: MessageOut


def _owned_conversation(
    db: Session, *, conversation_id: int, user_id: int
) -> CopilotConversation | None:
    return db.scalar(select(CopilotConversation).where(
        CopilotConversation.id == conversation_id,
        CopilotConversation.user_id == user_id,
    ))


def _context_sources(tool_results: tuple[dict[str, Any], ...]) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    for item in tool_results:
        tool_name = item.get("tool_name")
        result = item.get("result") if item.get("status") == "ok" else None
        if not isinstance(result, dict):
            continue
        if result.get("status") != "ok":
            continue
        source: dict[str, Any] = {"tool": tool_name}
        if tool_name == "get_candidate_context":
            resume = result.get("resume") or {}
            source.update({
                "resume_id": resume.get("resume_id"),
                "filename": resume.get("filename"),
                "match_count": len(result.get("matches") or []),
                "missing_skill_count": len(result.get("top_missing_skills") or []),
            })
        elif tool_name == "get_resume_summary":
            source.update({
                "resume_id": result.get("resume_id"),
                "filename": result.get("filename"),
                "skill_count": result.get("skill_count"),
            })
        elif tool_name == "explain_job_match":
            source.update({
                "resume_id": result.get("resume_id"),
                "job": result.get("job"),
                "scores": result.get("scores"),
            })
        elif tool_name == "analyze_skill_gap":
            source.update({
                "resume_id": result.get("resume_id"),
                "job": result.get("job"),
                "status": result.get("status"),
                "matched_count": len(result.get("matched_skills") or []),
                "missing_count": len(result.get("missing_skills") or []),
            })
        sources.append(source)
    return sources[:8]


def _bounded_history(db: Session, conversation_id: int) -> list[dict[str, str]]:
    """Newest-first retrieval, then chronological context within the budget.

    Stored messages are never modified: over-long messages are truncated only
    in the copy handed to the model, and the 20 000 character history budget is
    enforced by walking backwards from the newest turn.
    """

    rows = list(db.scalars(
        select(CopilotMessage)
        .where(
            CopilotMessage.conversation_id == conversation_id,
            CopilotMessage.role.in_(("user", "assistant")),
        )
        .order_by(CopilotMessage.id.desc())
        .limit(100)
    ))
    history: list[dict[str, str]] = []
    used = 0
    for row in rows:
        content = row.content or ""
        if len(content) > MAX_ASSISTANT_TEXT_CHARS:
            content = content[:MAX_ASSISTANT_TEXT_CHARS]
        if used + len(content) > MAX_HISTORY_CHARS:
            break
        used += len(content)
        history.append({"role": row.role, "content": content})
        if len(history) >= 20:
            break
    return list(reversed(history))


@router.post(
    "/conversations",
    response_model=ConversationSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    data: ConversationCreate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    now = _utcnow()
    conversation = CopilotConversation(
        user_id=user.id,
        title=(data.title or "New conversation").strip() or "New conversation",
        created_at=now,
        updated_at=now,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return list(db.scalars(
        select(CopilotConversation)
        .where(CopilotConversation.user_id == user.id)
        .order_by(CopilotConversation.updated_at.desc())
        .limit(50)
    ))


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetail,
)
def load_conversation(
    conversation_id: int,
    response: Response,
    limit: int = Query(default=50, ge=1, le=100),
    before_id: int | None = Query(default=None, gt=0),
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Return the newest messages, in chronological order.

    Retrieval is newest-first so a long conversation never hides recent turns;
    the page is then reversed for display. ``before_id`` is the ``next_cursor``
    of the previous page and walks backwards through older messages.
    """

    response.headers["Cache-Control"] = "no-store"
    conversation = _owned_conversation(
        db, conversation_id=conversation_id, user_id=user.id
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    query = select(CopilotMessage).where(
        CopilotMessage.conversation_id == conversation.id
    )
    if before_id is not None:
        query = query.where(CopilotMessage.id < before_id)
    rows = list(db.scalars(
        query.order_by(CopilotMessage.id.desc()).limit(limit + 1)
    ))
    has_more = len(rows) > limit
    page = rows[:limit]
    next_cursor = page[-1].id if has_more and page else None
    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=list(reversed(page)),
        has_more=has_more,
        next_cursor=next_cursor,
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: int,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    conversation = _owned_conversation(
        db, conversation_id=conversation_id, user_id=user.id
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conversation)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/tools/execute", dependencies=[Depends(limit_copilot_tool)])
def execute_candidate_tool(
    data: ToolRequest,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    registry = build_candidate_read_registry(db)
    try:
        result = registry.execute(
            data.tool_name,
            data.arguments,
            ActorContext(user_id=user.id, role=user.role),
            ToolCallBudget(max_calls=1),
        )
    except ToolRuntimeError as exc:
        raise HTTPException(
            status_code=400 if exc.code == "invalid_arguments" else 403,
            detail=exc.message,
        ) from exc
    return {"tool_name": data.tool_name, "result": result}


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(limit_copilot_chat)],
)
def chat(
    data: ChatRequest,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    if not data.message.strip():
        raise HTTPException(status_code=422, detail="Please enter a message.")
    try:
        provider = OpenRouterProvider()
    except ProviderNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    conversation = None
    if data.conversation_id is not None:
        conversation = _owned_conversation(
            db, conversation_id=data.conversation_id, user_id=user.id
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
    else:
        now = _utcnow()
        conversation = CopilotConversation(
            user_id=user.id,
            title=data.message.strip()[:120] or "New conversation",
            created_at=now,
            updated_at=now,
        )
        db.add(conversation)
        db.flush()

    history = _bounded_history(db, conversation.id)
    try:
        reply = CopilotOrchestrator().run(
            user_message=data.message,
            actor=ActorContext(user_id=user.id, role=user.role),
            registry=build_candidate_read_registry(db),
            model=provider,
            conversation_history=history,
        )
    except CopilotProviderError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except CopilotOrchestrationError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    now = _utcnow()
    user_message = CopilotMessage(
        conversation_id=conversation.id,
        role="user",
        content=data.message.strip(),
        tool_calls_used=0,
        context_sources=[],
        created_at=now,
    )
    assistant_message = CopilotMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=reply.message,
        tool_calls_used=reply.tool_calls_used,
        context_sources=_context_sources(reply.tool_results),
        created_at=now,
    )
    conversation.updated_at = now
    db.add_all([user_message, assistant_message])
    try:
        db.commit()
        db.refresh(assistant_message)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Career Copilot conversation persistence failed for user %s", user.id)
        raise HTTPException(
            status_code=500,
            detail="Your response could not be saved. Please try again.",
        ) from exc
    return ChatResponse(conversation_id=conversation.id, message=assistant_message)
