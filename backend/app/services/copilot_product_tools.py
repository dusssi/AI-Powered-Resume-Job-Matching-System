"""Candidate-owned, read-only tools available to Career Copilot."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..jobs.job_text import create_job_text
from ..models.matched_job import MatchedJob
from ..models.profile import CandidateProfile
from ..models.resume import Resume
from ..utils.text import normalize_skill_name
from .copilot_runtime import ActorContext, ToolDefinition, ToolRegistry
from .match_snapshot import snapshot_as_job
from .skill_gap import build_skill_gap


class _StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResumeArgs(_StrictArgs):
    resume_id: int = Field(gt=0)


class MatchArgs(ResumeArgs):
    job_external_id: str = Field(min_length=1, max_length=100)


def build_candidate_read_registry(db: Session) -> ToolRegistry:
    def get_owned_resume(actor: ActorContext, resume_id: int) -> Resume | None:
        return db.scalar(select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == actor.user_id,
        ))

    def get_resume_summary(actor: ActorContext, args: ResumeArgs) -> dict:
        resume = get_owned_resume(actor, args.resume_id)
        if resume is None:
            return {"status": "not_found"}
        skills = [
            item.strip()
            for item in (resume.skills or [])
            if isinstance(item, str) and item.strip()
        ]
        return {
            "status": "ok",
            "resume_id": resume.id,
            "filename": resume.filename,
            "uploaded_at": resume.uploaded_at.isoformat()
            if resume.uploaded_at
            else None,
            "extracted_characters": len(resume.extracted_text or ""),
            "skills": skills,
            "skill_count": len(skills),
        }

    def get_owned_match(
        actor: ActorContext, args: MatchArgs
    ) -> tuple[Resume | None, MatchedJob | None]:
        resume = get_owned_resume(actor, args.resume_id)
        if resume is None:
            return None, None
        match = db.scalar(select(MatchedJob).where(
            MatchedJob.user_id == actor.user_id,
            MatchedJob.resume_id == args.resume_id,
            MatchedJob.external_id == args.job_external_id,
        ))
        return resume, match

    def explain_job_match(actor: ActorContext, args: MatchArgs) -> dict:
        resume, match = get_owned_match(actor, args)
        if resume is None:
            return {"status": "not_found"}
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
                "formula": "0.70 * semantic + 0.30 * skill",
            },
            "matched_skills": list(match.matched_skills or []),
            "explanation_limit": (
                "These are stored component scores and matched skills; "
                "they are compatibility signals, not hiring probabilities."
            ),
        }

    def analyze_skill_gap(actor: ActorContext, args: MatchArgs) -> dict:
        resume, match = get_owned_match(actor, args)
        if resume is None:
            return {"status": "not_found"}
        if match is None:
            return {"status": "job_not_found"}

        profile = db.scalar(select(CandidateProfile).where(
            CandidateProfile.user_id == actor.user_id
        ))
        if profile and profile.skills:
            candidate_skills = [
                (skill.name, skill.normalized_name) for skill in profile.skills
            ]
        else:
            candidate_skills = [
                (skill, normalize_skill_name(skill))
                for skill in (resume.skills or [])
                if isinstance(skill, str) and skill.strip()
            ]

        job = snapshot_as_job(match)
        from ..ai.skill_extractor import extract_skills

        result = build_skill_gap(
            resume_id=resume.id,
            user_id=actor.user_id,
            requested_external_id=args.job_external_id,
            job=job,
            job_skills=extract_skills(create_job_text(job)),
            candidate_skills=candidate_skills,
        )
        result.pop("user_id", None)
        return result

    registry = ToolRegistry()
    registry.register(ToolDefinition(
        name="get_resume_summary",
        description="Read the authenticated candidate's resume metadata and extracted skills.",
        args_model=ResumeArgs,
        handler=get_resume_summary,
    ))
    registry.register(ToolDefinition(
        name="explain_job_match",
        description="Read stored match scores and matched skills for one of the candidate's own matched jobs.",
        args_model=MatchArgs,
        handler=explain_job_match,
    ))
    registry.register(ToolDefinition(
        name="analyze_skill_gap",
        description="Compare the candidate's own skills with skills detected in a stored matched-job description.",
        args_model=MatchArgs,
        handler=analyze_skill_gap,
    ))
    return registry
