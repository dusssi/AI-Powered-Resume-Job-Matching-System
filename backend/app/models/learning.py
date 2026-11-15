"""Candidate learning-progress persistence (FR-11).

A candidate can save a curated learning resource against a skill
gap and track an honest lifecycle status. Only the statuses the
candidate explicitly set are ever stored or returned; completion
is never fabricated.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base
from ..database.types import json_type


def _utcnow() -> datetime:
    return datetime.now().replace(tzinfo=None)


# Honest lifecycle states, set explicitly by the candidate.
LEARNING_SAVED = "saved"
LEARNING_PLANNED = "planned"
LEARNING_STARTED = "started"
LEARNING_COMPLETED = "completed"

LEARNING_STATUSES = (
    LEARNING_SAVED,
    LEARNING_PLANNED,
    LEARNING_STARTED,
    LEARNING_COMPLETED,
)


class LearningItem(Base):
    """One curated resource saved by a candidate for one skill."""

    __tablename__ = "learning_items"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "normalized_skill",
            "resource_key",
            name="uq_learning_items_user_skill_resource",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # The skill gap this resource addresses (display + normalized).
    skill: Mapped[str] = mapped_column(String(80), nullable=False)
    normalized_skill: Mapped[str] = mapped_column(
        String(80), nullable=False
    )

    # Stable identity of the curated resource (the
    # CURATED_RESOURCES key), plus a denormalized copy of the
    # catalogue's factual fields for display.
    resource_key: Mapped[str] = mapped_column(
        String(80), nullable=False
    )
    resource_title: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    resource_provider: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    resource_url: Mapped[str] = mapped_column(
        String(500), nullable=False
    )
    # Nullable in PostgreSQL: migration 001 created the column without a
    # NOT NULL constraint, and existing rows may have no resource type.
    resource_type: Mapped[str | None] = mapped_column(String(30))

    status: Mapped[str] = mapped_column(
        String(20), default=LEARNING_SAVED, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )
