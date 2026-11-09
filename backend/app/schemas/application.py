"""Schemas for candidate applications and recruiter status updates."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ApplicationStatus = Literal[
    "saved",
    "applied",
    "assessment",
    "submitted",
    "in_review",
    "interview",
    "rejected",
    "offer",
    "withdrawn",
]


class SaveOpportunity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_posting_id: int | None = Field(default=None, gt=0)
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_exactly_one_job_target(self):
        if (self.job_posting_id is None) == (self.external_job_id is None):
            raise ValueError("Provide exactly one job_posting_id or external_job_id.")
        return self


class ApplySavedOpportunity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resume_version_id: int = Field(gt=0)


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_version_id: int = Field(gt=0)
    status: ApplicationStatus | None = None
    notes: str | None = Field(default=None, max_length=2000)
    follow_up_at: datetime | None = None


class ProfileConsentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class ProfileConsentOut(BaseModel):
    application_id: int
    job_posting_id: int
    enabled: bool
    updated_at: datetime | None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    resume_version_id: int | None
    job_posting_id: int | None
    external_job_id: str | None
    job_title: str
    job_company: str | None
    job_url: str | None
    notes: str = ""
    follow_up_at: datetime | None = None
    archived_at: datetime | None = None
    status: ApplicationStatus
    status_history: list[dict] = Field(default_factory=list)
    saved_at: datetime | None = None
    submitted_at: datetime
    last_activity_at: datetime
    created_at: datetime
    updated_at: datetime
    profile_sharing_enabled: bool = False
    profile_sharing_updated_at: datetime | None = None


class ApplicationStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ApplicationStatus | None = None
    notes: str | None = Field(default=None, max_length=2000)
    follow_up_at: datetime | None = None

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one application field must be provided.")
        return self


class ApplicationRecruiterOut(BaseModel):
    """Allow-listed application fields that are safe for the owning recruiter."""

    id: int
    user_id: int | None
    resume_version_id: int | None
    job_posting_id: int
    job_title: str
    job_company: str | None
    status: ApplicationStatus
    submitted_at: datetime
    last_activity_at: datetime
    created_at: datetime
    updated_at: datetime
    profile_sharing_enabled: bool = False
    profile_sharing_updated_at: datetime | None = None
    candidate_ref: str | None = None
    candidate_name: str
    candidate_email: str | None
    approved_resume: dict


class RecruiterApplicationStatusOut(BaseModel):
    """Minimal status mutation result; never serialize candidate-private fields."""

    id: int
    user_id: int | None
    resume_version_id: int | None
    job_posting_id: int
    status: ApplicationStatus
    last_activity_at: datetime
    updated_at: datetime
    profile_sharing_enabled: bool = False
    profile_sharing_updated_at: datetime | None = None
    candidate_ref: str | None = None
