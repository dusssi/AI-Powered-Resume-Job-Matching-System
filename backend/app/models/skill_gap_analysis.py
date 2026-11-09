"""Latest owner-scoped skill-gap snapshot for one resume/job pair."""

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class SkillGapAnalysis(Base):
    """Current analysis snapshot; stores skill labels, not resume/JD text."""

    __tablename__ = "skill_gap_analyses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["resume_id", "user_id"],
            ["resumes.id", "resumes.user_id"],
            ondelete="CASCADE",
            name="fk_skill_gap_analyses_owner_resume",
        ),
        UniqueConstraint(
            "user_id",
            "resume_id",
            "requested_external_id",
            name="uq_skill_gap_analyses_owner_resume_job",
        ),
        CheckConstraint(
            "status IN ('ok', 'no_requirements')",
            name="ck_skill_gap_analyses_status",
        ),
        CheckConstraint(
            "candidate_skill_count >= 0 AND job_skill_count >= 0",
            name="ck_skill_gap_analyses_counts",
        ),
        Index(
            "ix_skill_gap_analyses_owner_resume_updated",
            "user_id",
            "resume_id",
            "updated_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    resume_id: Mapped[int] = mapped_column(nullable=False)
    requested_external_id: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    job: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    requirement_source: Mapped[str | None] = mapped_column(String(40))
    methodology: Mapped[str | None] = mapped_column(Text)
    priority_methodology: Mapped[str | None] = mapped_column(Text)
    matched_skills: Mapped[list] = mapped_column(JSON, nullable=False)
    missing_skills: Mapped[list] = mapped_column(JSON, nullable=False)
    underrepresented_skills: Mapped[list] = mapped_column(JSON, nullable=False)
    candidate_skills: Mapped[list] = mapped_column(JSON, nullable=False)
    skill_assessments: Mapped[list] = mapped_column(JSON, nullable=False)
    candidate_skill_count: Mapped[int] = mapped_column(nullable=False)
    job_skill_count: Mapped[int] = mapped_column(nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )
