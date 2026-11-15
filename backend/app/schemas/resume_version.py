"""Request/response schemas for source-grounded resume versions."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..services.resume_templates import (
    DEFAULT_TEMPLATE_ID,
    template_metadata,
)


class ResumeDraftRequest(BaseModel):
    """Draft request.

    ``input_mode`` selects the grounding source:

    * ``source_resume`` (default, backwards compatible) - reorder exact lines
      from the uploaded resume and require exactly one job source;
    * ``profile`` - build the draft from the candidate's saved profile records;
    * ``target_role`` - profile records, ordered and summarised for a target
      role/domain that is persisted with the version.

    Every mode still records the source resume for provenance and immutability.
    """

    model_config = ConfigDict(extra="forbid")

    source_resume_id: int = Field(gt=0)
    job_description: str | None = Field(default=None, min_length=30, max_length=20_000)
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)
    input_mode: Literal["source_resume", "profile", "target_role"] = "source_resume"
    target_role: str | None = Field(default=None, min_length=1, max_length=80)
    target_domain: str | None = Field(default=None, min_length=1, max_length=80)

    @model_validator(mode="after")
    def validate_job_source_per_mode(self):
        has_job = self.job_description is not None or self.external_job_id is not None
        if self.job_description is not None and self.external_job_id is not None:
            raise ValueError("Provide exactly one pasted job description or matched job ID.")
        if self.input_mode == "source_resume" and not has_job:
            raise ValueError("Provide exactly one pasted job description or matched job ID.")
        if self.input_mode == "target_role" and not (self.target_role or self.target_domain):
            raise ValueError("Provide a target role or a target domain.")
        return self


class DraftItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=5_000)


class DraftSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heading: str = Field(min_length=1, max_length=80)
    items: list[DraftItem] = Field(min_length=1, max_length=100)


class ResumeVersionUpdate(BaseModel):
    """Edit a draft version; approved versions are immutable."""

    model_config = ConfigDict(extra="forbid")

    variant_name: str | None = Field(default=None, min_length=1, max_length=80)
    sections: list[DraftSection] = Field(min_length=1, max_length=20)
    summary_text: str | None = Field(default=None, min_length=1, max_length=2_000)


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
