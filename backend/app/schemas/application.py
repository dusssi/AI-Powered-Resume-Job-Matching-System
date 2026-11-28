"""Application lifecycle request and response schemas."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_posting_id: int | None = Field(default=None, gt=0)
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)
    resume_id: int | None = Field(default=None, gt=0)
    resume_version_id: int | None = Field(default=None, gt=0)
    action: Literal["save", "apply"] = "apply"
    notes: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def require_one_job(self):
        if (self.job_posting_id is None) == (self.external_job_id is None):
            raise ValueError("Provide exactly one job posting or matched job ID.")
        if (
            self.action == "apply"
            and self.resume_id is None
            and self.resume_version_id is None
        ):
            raise ValueError(
                "Select an original resume or approved resume version before applying."
            )
        return self


class CandidateApplicationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["withdrawn"] | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set:
            raise ValueError("Provide a status or notes update.")
        return self


class RecruiterApplicationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["in_review", "assessment", "interview", "rejected", "offer"]


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    job_posting_id: int | None
    external_job_id: str | None
    resume_id: int | None
    resume_version_id: int | None = None
    job_title: str
    job_company: str | None
    job_url: str | None
    status: str
    notes: str
    status_history: list[dict]
    saved_at: datetime | None
    submitted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class RecruiterApplicationOut(BaseModel):
    id: int
    job_posting_id: int
    job_title: str
    candidate_name: str
    candidate_email: str
    candidate_phone: str | None = None
    candidate_location: str | None = None
    resume_id: int | None = None
    resume_version_id: int | None = None
    resume_name: str | None = None
    resume_variant_name: str | None = None
    resume_available: bool = False
    blind_hiring: bool = False
    candidate_profile: dict | None = None
    cover_letter: str = ""
    status_history: list[dict] = Field(default_factory=list)
    status: str
    submitted_at: datetime | None
    updated_at: datetime
