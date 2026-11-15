"""Request/response schemas for source-grounded resume versions."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..services.resume_templates import (
    DEFAULT_TEMPLATE_ID,
    template_metadata,
)


class ResumeDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_resume_id: int = Field(gt=0)
    job_description: str | None = Field(default=None, min_length=30, max_length=20_000)
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def require_one_job_source(self):
        if (self.job_description is None) == (self.external_job_id is None):
            raise ValueError("Provide exactly one pasted job description or matched job ID.")
        return self


class DraftItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=5_000)


class DraftSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heading: str = Field(min_length=1, max_length=80)
    items: list[DraftItem] = Field(min_length=1, max_length=100)


class ResumeVersionCreate(ResumeDraftRequest):
    variant_name: str = Field(min_length=1, max_length=80)
    sections: list[DraftSection] = Field(min_length=1, max_length=20)
    template_id: Literal[
        "classic_professional",
        "modern_minimal",
        "tech_developer",
    ] = DEFAULT_TEMPLATE_ID


class ResumeVersionApprovalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_reviewed_statements: bool = False


class ResumeVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    source_resume_id: int
    version_number: int
    variant_name: str
    job_title: str
    content: dict
    approval_status: Literal["draft", "approved"]
    review_confirmed: bool
    created_at: datetime
    approved_at: datetime | None

    @field_validator("content", mode="before")
    @classmethod
    def provide_legacy_template_metadata(cls, value):
        if isinstance(value, dict) and "template_metadata" not in value:
            return {
                **value,
                "template_metadata": template_metadata(),
            }
        return value
