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


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_version_id: int = Field(gt=0)
    status: ApplicationStatus | None = None
    notes: str | None = Field(default=None, max_length=2000)
    follow_up_at: datetime | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    resume_version_id: int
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
    submitted_at: datetime
    last_activity_at: datetime
    created_at: datetime
    updated_at: datetime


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


class ApplicationRecruiterOut(ApplicationOut):
    candidate_name: str
    candidate_email: str
    approved_resume: dict
