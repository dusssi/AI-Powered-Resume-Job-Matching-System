"""Schemas for candidate applications and recruiter status updates."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ApplicationStatus = Literal[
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
    status: ApplicationStatus
    submitted_at: datetime
    created_at: datetime
    updated_at: datetime


class ApplicationStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ApplicationStatus


class ApplicationRecruiterOut(ApplicationOut):
    candidate_name: str
    candidate_email: str
    approved_resume: dict
