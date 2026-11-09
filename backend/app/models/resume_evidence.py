"""Candidate-owned extracted resume facts and reviewable conflicts."""

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ResumeFact(Base):
    __tablename__ = "resume_facts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_resume_id", "user_id"],
            ["resumes.id", "resumes.user_id"],
            ondelete="CASCADE",
            name="fk_resume_facts_owner_resume",
        ),
        UniqueConstraint("source_resume_id", "fact_key", name="uq_resume_facts_source_key"),
        CheckConstraint(
            "review_status IN ('unreviewed','confirmed','corrected','rejected','uncertain')",
            name="ck_resume_facts_review_status",
        ),
        CheckConstraint(
            "extraction_status IN ('detected','evidence_missing','uncertain')",
            name="ck_resume_facts_extraction_status",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_resume_facts_confidence",
        ),
        CheckConstraint("page_number IS NULL OR page_number > 0", name="ck_resume_facts_page_number"),
        CheckConstraint("revision > 0", name="ck_resume_facts_revision"),
        Index("ix_resume_facts_owner_resume", "user_id", "source_resume_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    source_resume_id: Mapped[int] = mapped_column(Integer, nullable=False)
    fact_key: Mapped[str] = mapped_column(String(64), nullable=False)
    group_key: Mapped[str | None] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    field_name: Mapped[str] = mapped_column(String(60), nullable=False)
    extracted_value: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer)
    evidence_excerpt: Mapped[str | None] = mapped_column(Text)
    extraction_status: Mapped[str] = mapped_column(String(24), default="detected", nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(60), nullable=False)
    # Heuristic extraction has no calibrated probability; NULL means unknown.
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    review_status: Mapped[str] = mapped_column(String(20), default="unreviewed", nullable=False)
    corrected_value: Mapped[str | None] = mapped_column(Text)
    review_note: Mapped[str | None] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class ResumeConflict(Base):
    __tablename__ = "resume_conflicts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_resume_id", "user_id"],
            ["resumes.id", "resumes.user_id"],
            ondelete="CASCADE",
            name="fk_resume_conflicts_owner_resume",
        ),
        UniqueConstraint("source_resume_id", "conflict_key", name="uq_resume_conflicts_source_key"),
        CheckConstraint(
            "resolution_status IN ('unresolved','resolved')",
            name="ck_resume_conflicts_resolution_status",
        ),
        CheckConstraint("revision > 0", name="ck_resume_conflicts_revision"),
        Index("ix_resume_conflicts_owner_resume", "user_id", "source_resume_id", "resolution_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    source_resume_id: Mapped[int] = mapped_column(Integer, nullable=False)
    conflict_key: Mapped[str] = mapped_column(String(64), nullable=False)
    conflict_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    competing_values: Mapped[list] = mapped_column(JSON, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(20), default="unresolved", nullable=False)
    resolution: Mapped[dict | None] = mapped_column(JSON)
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)
