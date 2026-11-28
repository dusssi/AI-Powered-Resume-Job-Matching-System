"""Recruiter-side domain models.

A recruiter can publish job postings inside the platform, rank
candidate resumes against them, and shortlist candidates. Job
postings are owned by the recruiter that created them; shortlist
entries link one of the recruiter's postings to a candidate user.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base
from ..database.types import json_type
from ..utils.text import normalize_skill_name


def _utcnow() -> datetime:
    return datetime.now().replace(tzinfo=None)


# Shortlist workflow states. Human review drives every
# transition; the platform never auto-advances a candidate.
SHORTLIST_NEW = "new"
SHORTLIST_REVIEWED = "reviewed"
SHORTLIST_SHORTLISTED = "shortlisted"
SHORTLIST_REJECTED = "rejected"

SHORTLIST_STATUSES = (
    SHORTLIST_NEW,
    SHORTLIST_REVIEWED,
    SHORTLIST_SHORTLISTED,
    SHORTLIST_REJECTED,
)


class JobPosting(Base):
    """A job posting created and owned by a recruiter."""

    __tablename__ = "job_postings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    recruiter_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list] = mapped_column(
        json_type(), default=list, nullable=False
    )

    company: Mapped[str | None] = mapped_column(String(200))
    location: Mapped[str | None] = mapped_column(String(200))
    work_mode: Mapped[str | None] = mapped_column(String(30))
    employment_type: Mapped[str | None] = mapped_column(String(30))
    details: Mapped[dict] = mapped_column(
        json_type(), default=dict, nullable=False
    )

    # Blind hiring: when true, candidate-direct identifiers are
    # masked in every API response for ranking/shortlist review
    # until the recruiter explicitly reveals them (see the
    # blind-hiring endpoints). The flag is enforced server-side.
    is_blind: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )


class Shortlist(Base):
    """A recruiter's review state for one candidate on one job."""

    __tablename__ = "shortlists"
    __table_args__ = (
        UniqueConstraint(
            "job_posting_id",
            "candidate_user_id",
            name="uq_shortlists_job_candidate",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    job_posting_id: Mapped[int] = mapped_column(
        ForeignKey("job_postings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    candidate_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Recruiter-owned free-text review note.
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default=SHORTLIST_NEW, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )
