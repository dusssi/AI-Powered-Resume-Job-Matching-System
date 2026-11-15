"""Persisted job-match snapshots (FR-19).

Live job listings disappear. To keep match explanations and
skill-gap analysis meaningful after the fact, the matching
pipeline stores a snapshot of each ranked job (including the full
description needed for skill extraction). Snapshots are keyed by
``(resume_id, external_id)`` and refreshed on every match run, so
a resume never accumulates stale duplicates for the same listing.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base
from ..database.types import json_type


def _utcnow() -> datetime:
    return datetime.now().replace(tzinfo=None)


class MatchedJob(Base):
    """A ranked live-job snapshot for one candidate resume."""

    __tablename__ = "matched_jobs"
    __table_args__ = (
        UniqueConstraint(
            "resume_id",
            "external_id",
            name="uq_matched_jobs_resume_external",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resume_id: Mapped[int] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    external_id: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    category: Mapped[str | None] = mapped_column(String(255))
    contract_time: Mapped[str | None] = mapped_column(String(60))

    # Full description is stored so skill-gap analysis can run
    # offline against the same text the candidate originally saw.
    description: Mapped[str] = mapped_column(Text, nullable=False)

    semantic_score: Mapped[float] = mapped_column(nullable=False)
    skill_match: Mapped[float] = mapped_column(nullable=False)
    hybrid_score: Mapped[float] = mapped_column(nullable=False)
    matched_skills: Mapped[list] = mapped_column(
        json_type(), default=list, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )
