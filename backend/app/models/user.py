from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from ..database.connection import Base

ROLE_CANDIDATE = "candidate"
ROLE_RECRUITER = "recruiter"
ROLES = (ROLE_CANDIDATE, ROLE_RECRUITER)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # Nullable to preserve existing local accounts during phased migration.
    supabase_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), unique=True, nullable=True, index=True)
    # Application role is authoritative in this database, never client metadata.
    role: Mapped[str] = mapped_column(String(20), default=ROLE_CANDIDATE, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
