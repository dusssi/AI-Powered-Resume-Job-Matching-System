"""Candidate-owned, read-only tools available to Career Copilot."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..jobs.job_text import create_job_text
from ..models.matched_job import MatchedJob
from ..models.profile import CandidateProfile
from ..models.resume import Resume
from ..models.learning import LearningItem
from ..schemas.course_catalog import CatalogQuery
from .course_catalog import recommend
from ..utils.text import normalize_skill_name
from .scoring import FORMULA, calculate_hybrid_score
from .copilot_runtime import ActorContext, ToolDefinition, ToolRegistry
from .match_snapshot import snapshot_as_job
from .skill_gap import build_skill_gap


class _StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResumeArgs(_StrictArgs):
    """Resume selector; omitted means the candidate's latest resume."""

    resume_id: int | None = Field(default=None, gt=0)


class MatchArgs(ResumeArgs):
    """Job selector; omitted means the candidate's best-scoring stored match."""

    job_external_id: str | None = Field(default=None, min_length=1, max_length=100)


class ContextArgs(_StrictArgs):
    """No arguments: discovery is always scoped to the authenticated candidate."""

    limit: int = Field(default=5, ge=1, le=10)


def _skill_extractor():
    """Return the spaCy-backed extractor, or ``None`` when it is unavailable.

    The Copilot must degrade to stored signals on a deployment without the NLP
    extras rather than failing the whole turn.
    """

    try:
        from ..ai.skill_extractor import extract_skills
    except Exception:  # noqa: BLE001 - missing optional NLP dependency
        return None
    return extract_skills


def build_candidate_read_registry(db: Session) -> ToolRegistry:
    def get_owned_resume(actor: ActorContext, resume_id: int) -> Resume | None:
        return db.scalar(select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == actor.user_id,
        ))

    def latest_resume(actor: ActorContext) -> Resume | None:
        return db.scalar(
            select(Resume)
            .where(Resume.user_id == actor.user_id)
            .order_by(Resume.uploaded_at.desc(), Resume.id.desc())
            .limit(1)
        )

    def resolve_resume(actor: ActorContext, resume_id: int | None) -> Resume | None:
        return latest_resume(actor) if resume_id is None else get_owned_resume(actor, resume_id)

    def best_match(actor: ActorContext, resume_id: int, external_id: str | None) -> MatchedJob | None:
        query = select(MatchedJob).where(
            MatchedJob.user_id == actor.user_id,
            MatchedJob.resume_id == resume_id,
        )
        if external_id:
            query = query.where(MatchedJob.external_id == external_id)
        return db.scalar(query.order_by(MatchedJob.hybrid_score.desc()).limit(1))

    def get_resume_summary(actor: ActorContext, args: ResumeArgs) -> dict:
        resume = resolve_resume(actor, args.resume_id)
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
            "resolved_from": "latest" if args.resume_id is None else "argument",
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
        resume = resolve_resume(actor, args.resume_id)
        if resume is None:
            return None, None
        return resume, best_match(actor, resume.id, args.job_external_id)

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
                "computed_hybrid": calculate_hybrid_score(
                    float(match.semantic_score or 0.0),
                    float(match.skill_match or 0.0),
                ),
                "formula": FORMULA,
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

        extract_skills = _skill_extractor()
        if extract_skills is None:
            return {
                "status": "unavailable",
                "resume_id": resume.id,
                "job": {"external_id": match.external_id, "title": match.title},
                "message": (
                    "Skill extraction is not available in this deployment, so the gap "
                    "analysis cannot run. Stored matched skills are still available "
                    "through explain_job_match."
                ),
            }
        job = snapshot_as_job(match)
        result = build_skill_gap(
            resume_id=resume.id,
            user_id=actor.user_id,
            requested_external_id=match.external_id,
            job=job,
            job_skills=extract_skills(create_job_text(job)),
            candidate_skills=candidate_skills,
        )
        result.pop("user_id", None)
        return result

    def get_candidate_context(actor: ActorContext, args: ContextArgs) -> dict:
        """Discover the candidate's own resume, profile, matches and gaps."""

        profile = db.scalar(select(CandidateProfile).where(
            CandidateProfile.user_id == actor.user_id
        ))
        resume = latest_resume(actor)
        if resume is None:
            return {
                "status": "no_resume",
                "message": "This candidate has not uploaded a resume yet.",
                "has_profile": profile is not None,
            }
        matches = list(db.scalars(
            select(MatchedJob)
            .where(
                MatchedJob.user_id == actor.user_id,
                MatchedJob.resume_id == resume.id,
            )
            .order_by(MatchedJob.hybrid_score.desc())
            .limit(args.limit)
        ))
        extract_skills = _skill_extractor()
        missing_skills: list[str] = []
        for match in matches:
            if extract_skills is None:
                break
            job = snapshot_as_job(match)
            job_skills = extract_skills(create_job_text(job))
            resume_skills = {
                normalize_skill_name(skill)
                for skill in (resume.skills or [])
                if isinstance(skill, str) and skill.strip()
            }
            if profile and profile.skills:
                resume_skills |= {skill.normalized_name for skill in profile.skills}
            for skill in job_skills:
                normalized = normalize_skill_name(skill)
                if normalized and normalized not in resume_skills and skill not in missing_skills:
                    missing_skills.append(skill)
        profile_skills = [skill.name for skill in (profile.skills if profile else [])]
        learning = recommend(CatalogQuery(skills=missing_skills[:10]),
                             list(resume.skills or []) + profile_skills,
                             profile.preferred_roles if profile else [])
        saved_learning = db.scalars(select(LearningItem).where(
            LearningItem.user_id == actor.user_id).order_by(LearningItem.updated_at.desc()).limit(20)).all()
        return {
            "status": "ok",
            "resume": {
                "resume_id": resume.id,
                "filename": resume.filename,
                "skills": list(resume.skills or [])[:40],
                "extracted_characters": len(resume.extracted_text or ""),
            },
            "profile": {
                "has_profile": profile is not None,
                "headline": getattr(profile, "headline", None) if profile else None,
                "preferred_roles": list(getattr(profile, "preferred_roles", []) or []) if profile else [],
                "preferred_domains": list(getattr(profile, "preferred_domains", []) or []) if profile else [],
                "skills": profile_skills[:40],
            },
            "matches": [
                {
                    "external_id": match.external_id,
                    "title": match.title,
                    "company": match.company,
                    "location": match.location,
                    "hybrid_score": match.hybrid_score,
                    "matched_skills": list(match.matched_skills or [])[:10],
                }
                for match in matches
            ],
            "top_missing_skills": missing_skills[:10],
            "learning_recommendations": learning["recommendations"][:5],
            "learning_roadmap": [{"title": item.resource_title, "url": item.resource_url,
                                  "skill": item.skill, "status": item.status} for item in saved_learning],
            "learning_limits": "Verified curated catalog; access and certificate costs are separate. Progress is candidate-reported. Open /learning to save resources or change progress.",
            "skill_gap_available": extract_skills is not None,
            "scoring_formula": FORMULA,
            "limits": "Read-only snapshot. Scores are compatibility signals, not hiring probabilities.",
        }

    registry = ToolRegistry()
    registry.register(ToolDefinition(
        name="get_candidate_context",
        description=(
            "Discover the authenticated candidate's latest resume, profile, best stored job "
            "matches and top missing skills. Call this first for any personalised question; "
            "it needs no IDs."
        ),
        args_model=ContextArgs,
        handler=get_candidate_context,
    ))
    registry.register(ToolDefinition(
        name="get_resume_summary",
        description=(
            "Read the authenticated candidate's resume metadata and extracted skills. "
            "Omit resume_id to use their latest resume."
        ),
        args_model=ResumeArgs,
        handler=get_resume_summary,
    ))
    registry.register(ToolDefinition(
        name="explain_job_match",
        description=(
            "Read stored match scores and matched skills for one of the candidate's own "
            "matched jobs. Omit resume_id/job_external_id to use their latest resume and "
            "best-scoring stored match."
        ),
        args_model=MatchArgs,
        handler=explain_job_match,
    ))
    registry.register(ToolDefinition(
        name="analyze_skill_gap",
        description=(
            "Compare the candidate's own skills with skills detected in a stored "
            "matched-job description. Omit IDs to use the latest resume and best match."
        ),
        args_model=MatchArgs,
        handler=analyze_skill_gap,
    ))
    return registry
