"""Pydantic schemas for the recruiter surface.

Request models reject unknown fields (``extra="forbid"``) so
clients cannot inject server-owned values such as
``recruiter_id`` or ``id``. Response models are declared
explicitly for a stable OpenAPI contract.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from ..models.recruiter import SHORTLIST_STATUSES
from .profile import ExperienceLevel


def _tidy(value: str) -> str:
    return " ".join(value.split())


class JobPostingDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_logo_url: HttpUrl | None = None
    experience_level: ExperienceLevel | None = None
    experience_years_min: float | None = Field(default=None, ge=0, le=60)
    salary_min: Decimal | None = Field(default=None, ge=0, le=1000000000)
    salary_max: Decimal | None = Field(default=None, ge=0, le=1000000000)
    salary_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    application_deadline: date | None = None
    preferred_skills: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("preferred_skills")
    @classmethod
    def _tidy_preferred_skills(cls, value):
        return [
            _tidy(skill)[:80]
            for skill in value
            if isinstance(skill, str) and skill.strip()
        ]

    @model_validator(mode="after")
    def _validate_salary_range(self):
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError("Minimum salary cannot exceed maximum salary.")
        return self


class JobPostingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)
    required_skills: list[str] = Field(
        default_factory=list, max_length=50
    )
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    work_mode: str | None = Field(default=None, max_length=30)
    employment_type: str | None = Field(default=None, max_length=30)
    details: JobPostingDetails = Field(default_factory=JobPostingDetails)
    is_blind: bool = False
    is_active: bool = True

    @field_validator("title", "description", "company", "location")
    @classmethod
    def _tidy_text(cls, value):
        return _tidy(value) if isinstance(value, str) else value

    @field_validator("required_skills")
    @classmethod
    def _tidy_skills(cls, value):
        return [
            _tidy(skill)
            for skill in value
            if isinstance(skill, str) and skill.strip()
        ]


class JobPostingOut(BaseModel):
    id: int
    recruiter_id: int
    title: str
    description: str
    required_skills: list[str]
    company: str | None
    location: str | None
    work_mode: str | None
    employment_type: str | None
    details: JobPostingDetails
    is_blind: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CandidateJobOut(BaseModel):
    id: int
    title: str
    description: str
    required_skills: list[str]
    company: str | None
    location: str | None
    work_mode: str | None
    employment_type: str | None
    details: JobPostingDetails
    is_active: bool
    created_at: datetime
    updated_at: datetime
    application_status: str | None = None
    is_expired: bool = False


class CandidateJobPageOut(BaseModel):
    items: list[CandidateJobOut]
    total: int
    page: int
    page_size: int


class JobPostingPatch(BaseModel):
    """Partial update; only supplied fields change."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1)
    required_skills: list[str] | None = Field(
        default=None, max_length=50
    )
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    work_mode: str | None = Field(default=None, max_length=30)
    employment_type: str | None = Field(default=None, max_length=30)
    details: JobPostingDetails | None = None
    is_blind: bool | None = None
    is_active: bool | None = None


class CandidateSummaryOut(BaseModel):
    user_id: int
    name: str
    headline: str | None
    current_city: str | None
    current_state: str | None
    current_country: str | None
    experience_level: str | None
    total_experience_years: float | None
    skills: list[str]
    resume_count: int
    latest_resume_id: int | None


class RankedCandidateOut(BaseModel):
    user_id: int
    name: str
    headline: str | None
    match_score: float
    semantic_score: float
    skill_match: float
    matched_skills: list[str]
    missing_skills: list[str]
    explanation: str
    skills: list[str]
    experience_level: str | None
    total_experience_years: float | None
    current_location: str | None
    resume_id: int | None
    shortlist_status: str | None


class ShortlistIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[tuple(SHORTLIST_STATUSES)]
    note: str | None = Field(default=None, max_length=2000)


class ShortlistOut(BaseModel):
    id: int
    job_posting_id: int
    candidate_user_id: int
    candidate_name: str
    status: str
    note: str | None
    created_at: datetime
    updated_at: datetime


class CandidateDetailOut(BaseModel):
    user_id: int
    name: str
    headline: str | None
    professional_summary: str | None
    current_city: str | None
    current_state: str | None
    current_country: str | None
    phone: str | None
    linkedin_url: str | None
    portfolio_url: str | None
    github_url: str | None
    experience_level: str | None
    total_experience_years: float | None
    skills: list[str]
    education: list[dict]
    experience: list[dict]
    projects: list[dict]
    certifications: list[dict]
    resumes: list[dict]
