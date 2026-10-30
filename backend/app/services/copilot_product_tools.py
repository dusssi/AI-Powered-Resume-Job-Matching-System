"""Authenticated, read-only product tools for CareerMatch AI Copilot.

Handlers receive a SQLAlchemy session from the API layer and derive all
ownership filters from the server-created ActorContext. Tool arguments never
accept a user ID, role, filesystem path, SQL fragment, or provider URL.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.matched_job import MatchedJob
from ..models.profile import CandidateProfile
from ..models.resume import Resume
from .copilot_runtime import ActorContext, ToolDefinition, ToolRegistry
from .match_snapshot import snapshot_as_job
from .skill_gap import build_skill_gap
from ..jobs.job_text import create_job_text


class _StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResumeArgs(_StrictArgs):
    resume_id: int = Field(gt=0)


class MatchArgs(ResumeArgs):
    job_external_id: str = Field(min_length=1, max_length=100)


def build_candidate_read_registry(db: Session) -> ToolRegistry:
    """Build a per-request registry bound to the request-scoped DB session."""

    registry = ToolRegistry()

    def resume_summary(actor: ActorContext, args: ResumeArgs) -> dict:
        resume = db.scalar(
            select(Resume).where(
                Resume.id == args.resume_id,
                Resume.user_id == actor.user_id,
            )
        )
        if resume is None:
            return {"status": "not_found"}
        skills = [
            item.strip() for item in (resume.skills or [])
            if isinstance(item, str) and item.strip()
        ]
        return {
            "status": "ok",
            "resume_id": resume.id,
            "filename": resume.filename,
            "uploaded_at": resume.uploaded_at.isoformat() if resume.uploaded_at else None,
            "extracted_characters": len(resume.extracted_text or ""),
            "skills": skills,
            "skill_count": len(skills),
        }

    def match_explanation(actor: ActorContext, args: MatchArgs) -> dict:
        resume = db.scalar(
            select(Resume).where(
                Resume.id == args.resume_id,
                Resume.user_id == actor.user_id,
            )
        )
        if resume is None:
            return {"status": "not_found"}
        match = db.scalar(
            select(MatchedJob).where(
                MatchedJob.user_id == actor.user_id,
                MatchedJob.resume_id == args.resume_id,
                MatchedJob.external_id == args.job_external_id,
            )
        )
        if match is None:
            return {"status": "job_not_found"}
        return {
            "status": "ok",
            "resume_id": resume.id,
            "job": {
                "external_id": match.external_id,
                "title": match.title,
                "company": match.company,
                "location": match.location,
            },
            "scores": {
                "semantic": match.semantic_score,
                "skill": match.skill_match,
                "hybrid": match.hybrid_score,
                "formula": "0.70 × semantic + 0.30 × skill",
            },
            "matched_skills": list(match.matched_skills or []),
            "explanation_limit": (
                "These are the stored component scores and matched skills; "
                "they are compatibility signals, not hiring or interview probabilities."
            ),
        }

    def skill_gap(actor: ActorContext, args: MatchArgs) -> dict:
        resume = db.scalar(
            select(Resume).where(
                Resume.id == args.resume_id,
                Resume.user_id == actor.user_id,
            )
        )
        if resume is None:
            return {"status": "not_found"}
        match = db.scalar(
            select(MatchedJob).where(
                MatchedJob.user_id == actor.user_id,
                MatchedJob.resume_id == args.resume_id,
                MatchedJob.external_id == args.job_external_id,
            )
        )
        if match is None:
            return {"status": "job_not_found"}
        profile = db.scalar(
            select(CandidateProfile).where(
                CandidateProfile.user_id == actor.user_id
            )
        )
        if profile and profile.skills:
            candidate_skills = [
                (skill.name, skill.normalized_name) for skill in profile.skills
            ]
        else:
            from ..utils.text import normalize_skill_name
            candidate_skills = [
                (skill, normalize_skill_name(skill))
                for skill in (resume.skills or [])
                if isinstance(skill, str) and skill.strip()
            ]
        job = snapshot_as_job(match)
        # Import lazily so importing the API/router does not load the spaCy model.\n        from ..ai.skill_extractor import extract_skills\n        detected_job_skills = extract_skills(create_job_text(job))
        result = build_skill_gap(
            resume_id=resume.id,
            user_id=actor.user_id,
            requested_external_id=args.job_external_id,
            job=job,
            job_skills=detected_job_skills,
            candidate_skills=candidate_skills,
        )
        # The response schema's user_id is not useful to the model and is
        # removed; actor identity remains server-controlled.
        result.pop("user_id", None)
        return result

    registry.register(ToolDefinition(
        name="get_resume_summary",
        description="Read the authenticated candidate's resume metadata and extracted skills.",
        args_model=ResumeArgs,
        handler=resume_summary,
    ))
    registry.register(ToolDefinition(
        name="explain_job_match",
        description="Read stored match scores and matched skills for one of the candidate's own matched jobs.",
        args_model=MatchArgs,
        handler=match_explanation,
    ))
    registry.register(ToolDefinition(
        name="analyze_skill_gap",
        description="Compare the candidate's own skills with skills detected in a stored matched-job description.",
        args_model=MatchArgs,
        handler=skill_gap,
    ))
    return registry
