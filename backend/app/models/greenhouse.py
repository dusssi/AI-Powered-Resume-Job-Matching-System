"""Greenhouse external-ID mappings and sync audit records."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base


def _utcnow() -> datetime:
    return datetime.utcnow()


class GreenhouseRecordMapping(Base):
    __tablename__ = "greenhouse_record_mappings"
    __table_args__ = (
        UniqueConstraint("object_type", "greenhouse_id", name="uq_greenhouse_record_type_external"),
        CheckConstraint("object_type IN ('candidate', 'job')", name="ck_greenhouse_record_object_type"),
        CheckConstraint("sync_status IN ('pending', 'synced', 'failed')", name="ck_greenhouse_record_sync_status"),
        CheckConstraint(
            "(object_type = 'candidate' AND local_job_posting_id IS NULL) OR "
            "(object_type = 'job' AND local_user_id IS NULL)",
            name="ck_greenhouse_record_local_target",
        ),
        Index("ix_greenhouse_record_sync_status", "sync_status"),
        Index(
            "uq_greenhouse_record_local_user",
            "local_user_id",
            unique=True,
            postgresql_where=__import__("sqlalchemy").text("object_type = 'candidate' AND local_user_id IS NOT NULL"),
            sqlite_where=__import__("sqlalchemy").text("object_type = 'candidate' AND local_user_id IS NOT NULL"),
        ),
        Index(
            "uq_greenhouse_record_local_job",
            "local_job_posting_id",
            unique=True,
            postgresql_where=__import__("sqlalchemy").text("object_type = 'job' AND local_job_posting_id IS NOT NULL"),
            sqlite_where=__import__("sqlalchemy").text("object_type = 'job' AND local_job_posting_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    object_type: Mapped[str] = mapped_column(String(20), nullable=False)
    greenhouse_id: Mapped[str] = mapped_column(String(100), nullable=False)
    local_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    local_job_posting_id: Mapped[int | None] = mapped_column(ForeignKey("job_postings.id", ondelete="SET NULL"))
    sync_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    external_updated_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class GreenhouseApplicationMapping(Base):
    __tablename__ = "greenhouse_application_mappings"
    __table_args__ = (
        CheckConstraint("sync_status IN ('pending', 'synced', 'failed')", name="ck_greenhouse_application_sync_status"),
        Index("ix_greenhouse_application_candidate_id", "greenhouse_candidate_id"),
        Index("ix_greenhouse_application_job_id", "greenhouse_job_id"),
        Index("ix_greenhouse_application_local_candidate", "local_candidate_user_id"),
        Index("ix_greenhouse_application_local_job", "local_job_posting_id"),
        Index("ix_greenhouse_application_sync_status", "sync_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    greenhouse_application_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    greenhouse_candidate_id: Mapped[str] = mapped_column(String(100), nullable=False)
    greenhouse_job_id: Mapped[str] = mapped_column(String(100), nullable=False)
    local_candidate_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    local_job_posting_id: Mapped[int | None] = mapped_column(ForeignKey("job_postings.id", ondelete="SET NULL"))
    greenhouse_status: Mapped[str | None] = mapped_column(String(100))
    sync_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow, nullable=False)


class GreenhouseSyncRun(Base):
    __tablename__ = "greenhouse_sync_runs"
    __table_args__ = (
        CheckConstraint("entity_type IN ('jobs', 'candidates', 'applications')", name="ck_greenhouse_sync_entity"),
        CheckConstraint("direction IN ('import')", name="ck_greenhouse_sync_direction"),
        CheckConstraint("status IN ('running', 'succeeded', 'partial', 'failed')", name="ck_greenhouse_sync_status"),
        Index("ix_greenhouse_sync_runs_started_at", "started_at"),
        Index("ix_greenhouse_sync_runs_entity_status", "entity_type", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), default="import", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="running", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    items_seen: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(100))
