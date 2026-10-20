from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base

# Application roles. The value is stored server-side and is the
# single source of truth for authorization; the JWT carries a copy
# only so the frontend can render role-appropriate navigation. The
# backend never trusts a client-supplied role.
ROLE_CANDIDATE = "candidate"
ROLE_RECRUITER = "recruiter"

ROLES = (ROLE_CANDIDATE, ROLE_RECRUITER)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # ``candidate`` (job seeker) or ``recruiter``. Set at
    # registration and never modified by client input afterwards.
    role: Mapped[str] = mapped_column(
        String(20),
        default=ROLE_CANDIDATE,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )