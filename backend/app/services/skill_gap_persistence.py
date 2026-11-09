"""Persistence helpers for private, compact skill-gap snapshots."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.skill_gap_analysis import SkillGapAnalysis


def save_skill_gap_analysis(db: Session, result: dict) -> SkillGapAnalysis:
    """Upsert the latest successful result for one owned resume/job pair."""
    row = db.scalar(
        select(SkillGapAnalysis).where(
            SkillGapAnalysis.user_id == result["user_id"],
            SkillGapAnalysis.resume_id == result["resume_id"],
            SkillGapAnalysis.requested_external_id == result["requested_external_id"],
        )
    )
    is_new = row is None
    if is_new:
        row = SkillGapAnalysis(
            user_id=result["user_id"],
            resume_id=result["resume_id"],
            requested_external_id=result["requested_external_id"],
            status=result["status"],
            matched_skills=[],
            missing_skills=[],
            underrepresented_skills=[],
            candidate_skills=[],
            skill_assessments=[],
            candidate_skill_count=0,
            job_skill_count=0,
            summary="",
        )
        db.add(row)

    changed = is_new
    for field in (
        "status", "job", "requirement_source", "methodology", "priority_methodology",
        "matched_skills", "missing_skills", "underrepresented_skills",
        "candidate_skills", "skill_assessments", "candidate_skill_count",
        "job_skill_count", "summary",
    ):
        value = result[field]
        if getattr(row, field) != value:
            setattr(row, field, value)
            changed = True
    if changed:
        row.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(row)
    return row


def skill_gap_analysis_as_dict(row: SkillGapAnalysis) -> dict:
    """Return the same API shape as live analysis with persisted metadata."""
    return {
        "status": row.status,
        "resume_id": row.resume_id,
        "user_id": row.user_id,
        "requested_external_id": row.requested_external_id,
        "job": row.job,
        "requirement_source": row.requirement_source,
        "methodology": row.methodology,
        "priority_methodology": row.priority_methodology,
        "matched_skills": row.matched_skills,
        "missing_skills": row.missing_skills,
        "underrepresented_skills": row.underrepresented_skills,
        "skill_assessments": row.skill_assessments,
        "candidate_skills": row.candidate_skills,
        "candidate_skill_count": row.candidate_skill_count,
        "job_skill_count": row.job_skill_count,
        "summary": row.summary,
        "analysis_id": row.id,
        "analyzed_at": row.updated_at,
    }
