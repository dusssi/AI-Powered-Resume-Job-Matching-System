"""Pydantic schemas for skill-gap analysis and learning recommendations
(Phase 4).

Pure Pydantic: no models, database or ML imports. Request models reject
unknown fields (``extra="forbid"``) so clients cannot inject ``id``,
``user_id`` or other server-owned values. Response models are declared
explicitly so the API contract is stable and documented in OpenAPI.
"""

import re
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
)


# ---------------------------------------------------------------------
# Shared text helpers
# ---------------------------------------------------------------------

SKILL_NAME_MAX = 80
MAX_RECOMMENDED_SKILLS = 30


def _line(value):
    """Single-line text: collapse all whitespace, strip, reject empty."""

    if not isinstance(value, str):
        return value

    return re.sub(r"\s+", " ", value).strip()


def _resource_url(value):
    """Validate a curated resource URL (http/https with a hostname)."""

    if isinstance(value, str) and " " in value:
        raise ValueError("URL must not contain spaces.")

    try:
        parts = urlsplit(value)
        parts.port  # raises ValueError for an invalid port
    except ValueError:
        raise ValueError("Invalid URL.") from None

    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise ValueError("URL must start with http:// or https://.")

    return value


# ---------------------------------------------------------------------
# Skill-gap analysis
# ---------------------------------------------------------------------

SkillGapStatus = Literal["ok", "no_requirements", "job_unavailable"]


class SkillGapAnalyzeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_external_id: str = Field(min_length=1, max_length=200)


class JobRefOut(BaseModel):
    """The provider-verified reference to the analysed job."""

    external_id: str
    title: str
    company: str
    location: str
    url: str


class SkillGapOut(BaseModel):
    """Stable skill-gap response (see ``services.skill_gap`` for the
    honesty rules behind each status)."""

    status: SkillGapStatus
    resume_id: int
    user_id: int
    requested_external_id: str
    # ``None`` when the selected job could not be re-located in the
    # provider's current results; otherwise the verified job data only.
    job: JobRefOut | None
    requirement_source: Literal["job_description_skills"] | None
    methodology: str | None
    matched_skills: list[str]
    missing_skills: list[str]
    underrepresented_skills: list[str]
    skill_assessments: list["SkillAssessmentOut"] = Field(default_factory=list)
    priority_methodology: str | None = None
    candidate_skills: list[str]
    candidate_skill_count: int
    job_skill_count: int
    summary: str
    analysis_id: int | None = None
    analyzed_at: datetime | None = None


class SkillAssessmentOut(BaseModel):
    skill: str
    status: Literal["matched", "missing", "underrepresented"]
    priority: Literal["high", "medium", "standard", "low"]
    priority_reason: str
    job_evidence: str | None


# ---------------------------------------------------------------------
# Learning recommendations
# ---------------------------------------------------------------------


def _skill_name(value):
    text = _line(value)

    if isinstance(text, str) and (not text or len(text) > SKILL_NAME_MAX):
        raise ValueError(
            f"Skill name must be between 1 and {SKILL_NAME_MAX} characters."
        )

    return text


SkillName = Annotated[
    str,
    BeforeValidator(_skill_name),
    Field(min_length=1, max_length=SKILL_NAME_MAX),
]


class RecommendationsIn(BaseModel):
    """Skills to get learning recommendations for (the skill-gap
    ``missing_skills`` list). May be empty (returns no recommendations)."""

    model_config = ConfigDict(extra="forbid")

    skills: list[SkillName] = Field(
        default_factory=list, max_length=MAX_RECOMMENDED_SKILLS
    )


class ResourceOut(BaseModel):
    """A curated, first-party learning resource."""

    title: str = Field(min_length=1, max_length=200)
    provider: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=1, max_length=500)
    type: Literal["documentation", "course", "tutorial"]
    relevance: str = Field(min_length=1, max_length=500)

    @field_validator("url")
    @classmethod
    def _check_url(cls, value):
        return _resource_url(value)


class RecommendationOut(BaseModel):
    """One recommendation per unique normalized skill."""

    skill: str
    normalized_skill: str
    # ``None`` when no curated resource exists; the UI must then show
    # the general-guidance message, never an invented link.
    resource: ResourceOut | None
    suggestion: str | None


class RecommendationsOut(BaseModel):
    skill_count: int
    recommendations: list[RecommendationOut]
