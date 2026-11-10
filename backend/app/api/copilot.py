"""Candidate-only API for bounded Career Copilot tools and persisted chat."""
from __future__ import annotations

from datetime import datetime
from typing import Any

import requests
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.copilot import CopilotConversation, CopilotMessage
from ..models.user import User
from ..services.auth import get_current_user, require_candidate
from ..services.copilot_product_tools import build_candidate_read_registry
from ..services.copilot_orchestrator import CopilotOrchestrator, CopilotOrchestrationError
from ..services.copilot_provider import OpenAICompatibleAdapter, ProviderNotConfigured
from ..services.copilot_runtime import ActorContext, ToolCallBudget, ToolRuntimeError

router = APIRouter(prefix="/copilot", tags=["Career Copilot"], dependencies=[Depends(require_candidate)])


class ToolExecuteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool_name: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]{1,63}$")
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolExecuteOut(BaseModel):
    tool_name: str
    result: dict[str, Any]


@router.post("/tools/execute", response_model=ToolExecuteOut)
def execute_copilot_tool(body: ToolExecuteIn, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    actor = ActorContext(user_id=user.id, role=user.role)
    registry = build_candidate_read_registry(db)
    try:
        result = registry.execute(body.tool_name, body.arguments, actor, ToolCallBudget(max_calls=1))
    except ToolRuntimeError as exc:
        status_code = {"tool_not_allowed": 404, "invalid_arguments": 422, "budget_exhausted": 429, "approval_required": 403, "tool_failed": 500}.get(exc.code, 400)
        raise HTTPException(status_code=status_code, detail=exc.message) from exc
    if not isinstance(result, dict):
        raise HTTPException(status_code=500, detail="The requested tool returned an invalid result.")
    return ToolExecuteOut(tool_name=body.tool_name, result=result)


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: int | None = Field(default=None, ge=1)


class ChatOut(BaseModel):
    conversation_id: int
    message: str
    tool_calls_used: int
    context_sources: list[dict[str, Any]]


class ConversationSummary(BaseModel):
    id: int
    title: str
    created_at: str
    updated_at: str


class ConversationMessageOut(BaseModel):
    id: int
    role: str
    content: str
    tool_calls_used: int
    context_sources: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str


class ConversationDetail(BaseModel):
    id: int
    title: str
    messages: list[ConversationMessageOut]


def _context_sources(tool_results: tuple[dict[str, Any], ...]) -> list[dict[str, Any]]:
    """Return a small, safe explanation of the read-only data sources used."""
    labels = {
        "get_resume_summary": "Your resume",
        "explain_job_match": "Job match",
        "analyze_skill_gap": "Skill-gap analysis",
    }
    sources: list[dict[str, Any]] = []
    for item in tool_results:
        name = item.get("tool_name", "")
        label = labels.get(name, "Career data lookup")
        if item.get("status") != "ok":
            sources.append({"tool_name": name, "label": label, "status": "unavailable", "summary": "This lookup did not return usable data.", "details": []})
            continue

        result = item.get("result")
        if not isinstance(result, dict) or result.get("status") != "ok":
            sources.append({"tool_name": name, "label": label, "status": "not found", "summary": "No matching record was available for this lookup.", "details": []})
            continue

        details: list[str] = []
        if name == "get_resume_summary":
            filename = str(result.get("filename") or "Selected resume")[:160]
            summary = f"Read metadata and extracted skills from {filename}."
            details.append(f"Extracted skills referenced: {int(result.get('skill_count') or 0)}")
            details.append(f"Extracted text length: {int(result.get('extracted_characters') or 0)} characters")
        elif name == "explain_job_match":
            job = result.get("job") if isinstance(result.get("job"), dict) else {}
            scores = result.get("scores") if isinstance(result.get("scores"), dict) else {}
            title = str(job.get("title") or "Selected job")[:120]
            company = str(job.get("company") or "Company not listed")[:120]
            summary = f"Read saved match details for {title} at {company}."
            for key in ("semantic", "skill", "hybrid"):
                if scores.get(key) is not None:
                    details.append(f"{key.title()} score: {scores[key]}")
            if scores.get("formula"):
                details.append(f"Formula: {str(scores['formula'])[:120]}")
        elif name == "analyze_skill_gap":
            job = result.get("job") if isinstance(result.get("job"), dict) else {}
            title = str(job.get("title") or "Selected job")[:120]
            summary = f"Compared your candidate skills with requirements detected for {title}."
            for key, label_text in (("matched_skills", "Matched"), ("missing_skills", "Not detected"), ("underrepresented_skills", "Beginner proficiency")):
                values = result.get(key) or []
                safe_values = [str(value)[:80] for value in values[:12] if isinstance(value, (str, int, float))]
                details.append(f"{label_text} skills ({len(values)}): {', '.join(safe_values) if safe_values else 'None listed'}")
        else:
            summary = "A read-only career data source was queried."
        sources.append({"tool_name": name, "label": label, "status": "available", "summary": summary, "details": details})
    return sources


def _owned_conversation(db: Session, conversation_id: int, user_id: int) -> CopilotConversation:
    conversation = db.scalar(select(CopilotConversation).where(
        CopilotConversation.id == conversation_id,
        CopilotConversation.user_id == user_id,
    ))
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    rows = db.scalars(select(CopilotConversation).where(
        CopilotConversation.user_id == user.id
    ).order_by(CopilotConversation.updated_at.desc()).limit(50)).all()
    return [ConversationSummary(id=row.id, title=row.title, created_at=row.created_at.isoformat(), updated_at=row.updated_at.isoformat()) for row in rows]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: int, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    conversation = _owned_conversation(db, conversation_id, user.id)
    rows = list(reversed(db.scalars(select(CopilotMessage).where(
        CopilotMessage.conversation_id == conversation.id
    ).order_by(CopilotMessage.created_at.desc(), CopilotMessage.id.desc()).limit(100)).all()))
    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        messages=[ConversationMessageOut(id=row.id, role=row.role, content=row.content, tool_calls_used=row.tool_calls_used, context_sources=row.context_sources or [], created_at=row.created_at.isoformat()) for row in rows],
    )


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    conversation = _owned_conversation(db, conversation_id, user.id)
    db.delete(conversation)
    db.commit()
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post("/chat", response_model=ChatOut)
def chat(body: ChatIn, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    conversation = _owned_conversation(db, body.conversation_id, user.id) if body.conversation_id else None
    history: list[dict[str, str]] = []
    if conversation:
        prior = db.scalars(select(CopilotMessage).where(
            CopilotMessage.conversation_id == conversation.id
        ).order_by(CopilotMessage.created_at.desc(), CopilotMessage.id.desc()).limit(10)).all()
        history = [{"role": row.role, "content": row.content} for row in reversed(prior)]

    try:
        model = OpenAICompatibleAdapter()
    except ProviderNotConfigured as exc:
        raise HTTPException(status_code=503, detail="Career Copilot is not configured yet. Ask the administrator to configure its model provider.") from exc

    try:
        reply = CopilotOrchestrator().run(
            user_message=body.message,
            conversation_history=history,
            actor=ActorContext(user_id=user.id, role=user.role),
            registry=build_candidate_read_registry(db),
            model=model,
        )
    except CopilotOrchestrationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Career Copilot could not reach its model provider. Please try again.") from exc

    # Persist only after a complete successful assistant response. Ownership is
    # always derived from the verified user, never from request/model arguments.
    if conversation is None:
        conversation = CopilotConversation(user_id=user.id, title=body.message.strip()[:110])
        db.add(conversation)
        db.flush()
    conversation.updated_at = datetime.utcnow()
    context_sources = _context_sources(reply.tool_results)
    db.add_all([
        CopilotMessage(conversation_id=conversation.id, role="user", content=body.message.strip()),
        CopilotMessage(conversation_id=conversation.id, role="assistant", content=reply.message, tool_calls_used=reply.tool_calls_used, context_sources=context_sources),
    ])
    db.commit()
    db.refresh(conversation)
    return ChatOut(conversation_id=conversation.id, message=reply.message, tool_calls_used=reply.tool_calls_used, context_sources=context_sources)
