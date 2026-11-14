"""Candidate applications with an exact reference to the approved resume."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    JSON,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base


def _utcnow() -> datetime:
    return datetime.utcnow()


APPLICATION_SUBMITTED = "submitted"
APPLICATION_IN_REVIEW = "in_review"
APPLICATION_SAVED = "saved"
APPLICATION_APPLIED = "applied"
APPLICATION_ASSESSMENT = "assessment"
APPLICATION_INTERVIEW = "interview"
APPLICATION_REJECTED = "rejected"
APPLICATION_OFFER = "offer"
APPLICATION_WITHDRAWN = "withdrawn"
APPLICATION_STATUSES = (
    APPLICATION_SAVED,
    APPLICATION_APPLIED,
    APPLICATION_ASSESSMENT,
    APPLICATION_SUBMITTED,
    APPLICATION_IN_REVIEW,
    APPLICATION_INTERVIEW,
    APPLICATION_REJECTED,
    APPLICATION_OFFER,
    APPLICATION_WITHDRAWN,
)

# A recruiter can review an application submitted to that exact posting.
# Saved-only records and candidate-withdrawn applications are never eligible.
APPLICATION_RECRUITER_VISIBLE_STATUSES = (
    APPLICATION_APPLIED,
    APPLICATION_ASSESSMENT,
    APPLICATION_INTERVIEW,
    APPLICATION_IN_REVIEW,
    APPLICATION_OFFER,
    APPLICATION_REJECTED,
    APPLICATION_SUBMITTED,
)

APPLICATION_PROFILE_SHARING_STATUSES = (
    APPLICATION_APPLIED,
    APPLICATION_ASSESSMENT,
    APPLICATION_INTERVIEW,
    APPLICATION_IN_REVIEW,
    APPLICATION_SUBMITTED,
)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(
            "(job_posting_id IS NOT NULL) <> (external_job_id IS NOT NULL)",
            name="ck_applications_exactly_one_job_target",
        ),
        CheckConstraint(
            "(job_posting_id IS NOT NULL AND job_target_key = 'posting:' || CAST(job_posting_id AS VARCHAR)) OR "
            "(external_job_id IS NOT NULL AND job_target_key = 'external:' || external_job_id)",
            name="ck_applications_target_key_matches_target",
        ),
        CheckConstraint(
            "status IN ('saved', 'applied', 'assessment', 'submitted', 'in_review', 'interview', 'rejected', 'offer', 'withdrawn')",
            name="ck_applications_status",
        ),
        ForeignKeyConstraint(
            ["resume_version_id", "user_id", "job_target_key"],
            ["resume_versions.id", "resume_versions.user_id", "resume_versions.job_target_key"],
            ondelete="RESTRICT",
            name="fk_applications_approved_version_owner_target",
        ),
        CheckConstraint("status = 'saved' OR resume_version_id IS NOT NULL", name="ck_applications_non_saved_requires_resume_version"),
        Index(
            "uq_applications_candidate_job_posting",
            "user_id",
            "job_posting_id",
            unique=True,
            sqlite_where=text("job_posting_id IS NOT NULL"),
            postgresql_where=text("job_posting_id IS NOT NULL"),
        ),
        Index(
            "uq_applications_candidate_external_job",
            "user_id",
            "external_job_id",
            unique=True,
            sqlite_where=text("external_job_id IS NOT NULL"),
            postgresql_where=text("external_job_id IS NOT NULL"),
        ),
        Index("ix_applications_user_id", "user_id"),
        Index("ix_applications_user_status", "user_id", "status"),
        Index("ix_applications_user_follow_up", "user_id", "follow_up_at"),
        Index("ix_applications_job_posting_id", "job_posting_id"),
        Index("ix_applications_resume_version_id", "resume_version_id"),
        Index(
            "uq_applications_blind_reference",
            "blind_reference",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    blind_reference: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        default=lambda: str(uuid4()),
        server_default=text("gen_random_uuid()"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    resume_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    job_target_key: Mapped[str] = mapped_column(String(120), nullable=False)
    job_posting_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_postings.id", ondelete="RESTRICT"), nullable=True
    )
    external_job_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    job_title: Mapped[str] = mapped_column(String(255), nullable=False)
    job_company: Mapped[str | None] = mapped_column(String(255))
    job_url: Mapped[str | None] = mapped_column(String(1000))
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=APPLICATION_SUBMITTED, nullable=False
    )
    profile_sharing_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    profile_sharing_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    saved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )


class ApplicationProfileConsentEvent(Base):
    """Append-only record of candidate consent changes for one application."""

    __tablename__ = "application_profile_consent_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_posting_id: Mapped[int] = mapped_column(
        ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )


__all__ = [
    "Application",
    "ApplicationProfileConsentEvent",
    "APPLICATION_SUBMITTED",
    "APPLICATION_SAVED",
    "APPLICATION_APPLIED",
    "APPLICATION_ASSESSMENT",
    "APPLICATION_IN_REVIEW",
    "APPLICATION_INTERVIEW",
    "APPLICATION_REJECTED",
    "APPLICATION_OFFER",
    "APPLICATION_WITHDRAWN",
    "APPLICATION_STATUSES",
    "APPLICATION_RECRUITER_VISIBLE_STATUSES",
    "APPLICATION_PROFILE_SHARING_STATUSES",
]
