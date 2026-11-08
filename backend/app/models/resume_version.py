"""Immutable candidate-owned resume snapshots for a target role or job."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    Text,
    text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base


def _utcnow() -> datetime:
    return datetime.utcnow()


class ResumeVersion(Base):
    __tablename__ = "resume_versions"
    __table_args__ = (
        CheckConstraint(
            "(target_mode = 'job_posting' AND job_posting_id IS NOT NULL AND external_job_id IS NULL "
            "AND job_target_key = 'posting:' || CAST(job_posting_id AS VARCHAR)) OR "
            "(target_mode = 'external_job' AND job_posting_id IS NULL AND external_job_id IS NOT NULL "
            "AND job_target_key = 'external:' || external_job_id) OR "
            "(target_mode = 'role' AND job_posting_id IS NULL AND external_job_id IS NULL "
            "AND target_role IS NOT NULL AND length(trim(target_role)) > 0 AND job_description = '' "
            "AND job_target_key LIKE 'custom:%') OR "
            "(target_mode = 'description' AND job_posting_id IS NULL AND external_job_id IS NULL "
            "AND target_role IS NOT NULL AND length(trim(target_role)) > 0 "
            "AND length(job_description) BETWEEN 30 AND 20000 AND job_target_key LIKE 'custom:%')",
            name="ck_resume_versions_target_key_matches_target",
        ),
        CheckConstraint(
            "approval_status IN ('draft', 'approved')",
            name="ck_resume_versions_approval_status",
        ),
        Index(
            "uq_resume_versions_owner_source_external_number",
            "user_id",
            "source_resume_id",
            "external_job_id",
            "version_number",
            unique=True,
            sqlite_where=text("external_job_id IS NOT NULL"),
            postgresql_where=text("external_job_id IS NOT NULL"),
        ),
        UniqueConstraint("id", "user_id", "job_target_key", name="uq_resume_versions_id_owner_target"),
        UniqueConstraint(
            "user_id",
            "source_resume_id",
            "job_target_key",
            "version_number",
            name="uq_resume_versions_owner_source_target_number",
        ),
        Index(
            "uq_resume_versions_owner_source_posting_number",
            "user_id",
            "source_resume_id",
            "job_posting_id",
            "version_number",
            unique=True,
            sqlite_where=text("job_posting_id IS NOT NULL"),
            postgresql_where=text("job_posting_id IS NOT NULL"),
        ),
        Index("ix_resume_versions_user_id", "user_id"),
        Index("ix_resume_versions_source_resume_id", "source_resume_id"),
        Index("ix_resume_versions_job_posting_id", "job_posting_id"),
        Index("ix_resume_versions_external_job_id", "external_job_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    source_resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False
    )
    job_posting_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_postings.id", ondelete="RESTRICT"), nullable=True
    )
    # MatchedJob rows are replaced on each match refresh, so external job
    # identity and its reviewed description are stored as a stable snapshot.
    external_job_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_mode: Mapped[str] = mapped_column(
        String(24), default="job_posting", server_default="job_posting", nullable=False
    )
    target_role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    job_target_key: Mapped[str] = mapped_column(String(120), nullable=False)
    job_title: Mapped[str] = mapped_column(String(255), nullable=False)
    job_company: Mapped[str | None] = mapped_column(String(255))
    job_url: Mapped[str | None] = mapped_column(String(1000))
    job_description: Mapped[str] = mapped_column(Text, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    variant_name: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[dict] = mapped_column(JSON, nullable=False)
    analysis: Mapped[dict] = mapped_column(JSON, nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(20), default="draft", nullable=False
    )
    review_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )


__all__ = ["ResumeVersion"]
