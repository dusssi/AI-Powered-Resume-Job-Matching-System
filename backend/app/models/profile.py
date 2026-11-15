from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from ..database.connection import Base
from ..database.types import json_type
from ..utils.text import normalize_skill_name


def _utcnow() -> datetime:
    # Naive UTC, matching the existing models' DateTime columns.
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Enum-valued columns (experience_level, employment_type, work_mode,
# skill category/proficiency/source) are plain strings on purpose.
# The allowed values are enforced by schemas/profile.py, because
# Base.metadata.create_all() cannot evolve DB-level constraints.

_CHILD_RELATIONSHIP = dict(
    back_populates="profile",
    cascade="all, delete-orphan",
    passive_deletes=True,
)


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    # One profile per user, enforced by the unique constraint.
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )

    # Basics
    headline: Mapped[str | None] = mapped_column(String(150))
    professional_summary: Mapped[str | None] = mapped_column(Text)
    current_city: Mapped[str | None] = mapped_column(String(100))
    current_state: Mapped[str | None] = mapped_column(String(100))
    current_country: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(30))
    linkedin_url: Mapped[str | None] = mapped_column(String(500))
    portfolio_url: Mapped[str | None] = mapped_column(String(500))
    github_url: Mapped[str | None] = mapped_column(String(500))

    experience_level: Mapped[str | None] = mapped_column(String(20))
    total_experience_years: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 1)
    )

    # Career preferences
    career_goals: Mapped[str | None] = mapped_column(Text)
    preferred_domains: Mapped[list] = mapped_column(
        json_type(), default=list, nullable=False
    )
    preferred_roles: Mapped[list] = mapped_column(
        json_type(), default=list, nullable=False
    )
    preferred_locations: Mapped[list] = mapped_column(
        json_type(), default=list, nullable=False
    )
    preferred_work_modes: Mapped[list] = mapped_column(
        json_type(), default=list, nullable=False
    )
    open_to_relocation: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    education: Mapped[list["ProfileEducation"]] = relationship(
        order_by="ProfileEducation.sort_order, ProfileEducation.id",
        **_CHILD_RELATIONSHIP,
    )
    experience: Mapped[list["ProfileExperience"]] = relationship(
        order_by="ProfileExperience.sort_order, ProfileExperience.id",
        **_CHILD_RELATIONSHIP,
    )
    skills: Mapped[list["ProfileSkill"]] = relationship(
        order_by="ProfileSkill.id",
        **_CHILD_RELATIONSHIP,
    )
    projects: Mapped[list["ProfileProject"]] = relationship(
        order_by="ProfileProject.sort_order, ProfileProject.id",
        **_CHILD_RELATIONSHIP,
    )
    certifications: Mapped[list["ProfileCertification"]] = relationship(
        order_by="ProfileCertification.id",
        **_CHILD_RELATIONSHIP,
    )
    leadership: Mapped[list["ProfileLeadership"]] = relationship(
        order_by="ProfileLeadership.sort_order, ProfileLeadership.id",
        **_CHILD_RELATIONSHIP,
    )
    languages: Mapped[list["ProfileLanguage"]] = relationship(
        order_by="ProfileLanguage.id",
        **_CHILD_RELATIONSHIP,
    )


def _profile_fk() -> Mapped[int]:
    return mapped_column(
        ForeignKey("candidate_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class ProfileEducation(Base):
    __tablename__ = "profile_education"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = _profile_fk()

    institution: Mapped[str] = mapped_column(String(200), nullable=False)
    degree: Mapped[str | None] = mapped_column(String(150))
    field_of_study: Mapped[str | None] = mapped_column(String(150))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_ongoing: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    grade: Mapped[str | None] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    profile: Mapped[CandidateProfile] = relationship(
        back_populates="education"
    )


class ProfileExperience(Base):
    __tablename__ = "profile_experience"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = _profile_fk()

    employment_type: Mapped[str] = mapped_column(String(20), nullable=False)
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200))
    work_mode: Mapped[str | None] = mapped_column(String(20))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    profile: Mapped[CandidateProfile] = relationship(
        back_populates="experience"
    )


class ProfileSkill(Base):
    __tablename__ = "profile_skills"
    __table_args__ = (
        UniqueConstraint(
            "profile_id",
            "normalized_name",
            name="uq_profile_skills_profile_normalized_name",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = _profile_fk()

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # Always derived from ``name`` (see the validator and mapper events
    # below); never set independently.
    normalized_name: Mapped[str] = mapped_column(String(80), nullable=False)

    category: Mapped[str] = mapped_column(String(20), nullable=False)
    proficiency: Mapped[str | None] = mapped_column(String(20))

    # "candidate" (typed by the user) or "resume_confirmed" (suggested
    # from a resume and explicitly accepted by the user).
    source: Mapped[str] = mapped_column(
        String(20), default="candidate", nullable=False
    )
    source_resume_id: Mapped[int | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    profile: Mapped[CandidateProfile] = relationship(
        back_populates="skills"
    )

    @validates("name")
    def _sync_normalized_name(self, _key, value):
        if isinstance(value, str):
            # Keep the display name tidy (trimmed, single spaces); the
            # comparison form is derived by the shared normalizer.
            value = " ".join(value.split())
            self.normalized_name = normalize_skill_name(value)

        return value


@event.listens_for(ProfileSkill, "before_insert")
@event.listens_for(ProfileSkill, "before_update")
def _enforce_normalized_name(_mapper, _connection, target):
    # Recompute at flush time so an explicitly passed (and possibly
    # inconsistent) normalized_name can never reach the database.
    if target.name is not None:
        target.normalized_name = normalize_skill_name(target.name)


class ProfileProject(Base):
    __tablename__ = "profile_projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = _profile_fk()

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str | None] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(500))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    skills: Mapped[list] = mapped_column(json_type(), default=list, nullable=False)
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    profile: Mapped[CandidateProfile] = relationship(
        back_populates="projects"
    )


class ProfileCertification(Base):
    __tablename__ = "profile_certifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = _profile_fk()

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    issuing_organization: Mapped[str | None] = mapped_column(String(200))
    issue_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    credential_id: Mapped[str | None] = mapped_column(String(100))
    credential_url: Mapped[str | None] = mapped_column(String(500))

    profile: Mapped[CandidateProfile] = relationship(
        back_populates="certifications"
    )


class ProfileLeadership(Base):
    __tablename__ = "profile_leadership"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = _profile_fk()

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    organization: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    profile: Mapped[CandidateProfile] = relationship(
        back_populates="leadership"
    )


class ProfileLanguage(Base):
    __tablename__ = "profile_languages"
    __table_args__ = (
        UniqueConstraint(
            "profile_id",
            "normalized_name",
            name="uq_profile_languages_profile_normalized_name",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = _profile_fk()

    language: Mapped[str] = mapped_column(String(80), nullable=False)
    # Always derived from ``language`` (validator + mapper event below),
    # never set independently.
    normalized_name: Mapped[str] = mapped_column(String(80), nullable=False)
    proficiency: Mapped[str] = mapped_column(String(20), nullable=False)

    profile: Mapped[CandidateProfile] = relationship(
        back_populates="languages"
    )

    @validates("language")
    def _sync_normalized_name(self, _key, value):
        if isinstance(value, str):
            value = " ".join(value.split())
            self.normalized_name = value.casefold()
        return value


@event.listens_for(ProfileLanguage, "before_insert")
@event.listens_for(ProfileLanguage, "before_update")
def _enforce_language_normalized_name(_mapper, _connection, target):
    if target.language is not None:
        target.normalized_name = " ".join(str(target.language).split()).casefold()
