"""Bounded request/response models for job-specific resume versions."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ResumeDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_resume_id: int = Field(gt=0)
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)
    job_posting_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def exactly_one_job_target(self):
        if (self.external_job_id is None) == (self.job_posting_id is None):
            raise ValueError("Provide exactly one job target.")
        return self


class ResumeVersionItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=20_000)


class ResumeVersionSectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heading: str = Field(min_length=1, max_length=80)
    items: list[ResumeVersionItemIn] = Field(min_length=1, max_length=100)


class ResumeVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_resume_id: int = Field(gt=0)
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)
    job_posting_id: int | None = Field(default=None, gt=0)
    variant_name: str = Field(min_length=1, max_length=100)
    sections: list[ResumeVersionSectionIn] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def exactly_one_job_target(self):
        if (self.external_job_id is None) == (self.job_posting_id is None):
            raise ValueError("Provide exactly one job target.")
        if not self.variant_name.strip():
            raise ValueError("variant_name must not be blank.")
        return self


class ResumeVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    source_resume_id: int
    job_posting_id: int | None
    external_job_id: str | None
    job_title: str
    job_company: str | None
    job_url: str | None
    version_number: int
    variant_name: str
    content: dict[str, Any]
    analysis: dict[str, Any]
    approval_status: str
    review_confirmed: bool
    approved_at: datetime | None
    created_at: datetime


class ResumeVersionApprovalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_reviewed_statements: bool = False
