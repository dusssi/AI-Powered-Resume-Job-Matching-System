"""Candidate-owned saved jobs and application lifecycle records."""
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base
from ..database.types import json_type

APPLICATION_STATUSES = (
    "saved",
    "submitted",
    "in_review",
    "assessment",
    "interview",
    "rejected",
    "offer",
    "withdrawn",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "job_target_key", name="uq_application_user_target"),
        CheckConstraint(
            "(job_posting_id IS NOT NULL) <> (external_job_id IS NOT NULL)",
            name="ck_application_exactly_one_target",
        ),
        CheckConstraint(
            "status IN ('saved', 'submitted', 'in_review', 'assessment', 'interview', 'rejected', 'offer', 'withdrawn')",
            name="ck_application_status",
        ),
        Index("ix_applications_user_status", "user_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_posting_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_postings.id", ondelete="RESTRICT")
    )
    external_job_id: Mapped[str | None] = mapped_column(String(100))
    resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL")
    )
    resume_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="RESTRICT")
    )
    job_target_key: Mapped[str] = mapped_column(String(120), nullable=False)
    job_title: Mapped[str] = mapped_column(String(255), nullable=False)
    job_company: Mapped[str | None] = mapped_column(String(255))
    job_url: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20), default="submitted", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status_history: Mapped[list] = mapped_column(
        json_type(),
        default=list,
        nullable=False,
    )
    saved_at: Mapped[datetime | None] = mapped_column(DateTime)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )
