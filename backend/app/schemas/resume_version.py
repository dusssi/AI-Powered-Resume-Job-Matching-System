"""Bounded request/response models for job-specific resume versions."""

from datetime import datetime
from typing import Any, Literal
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


TargetMode = Literal["job_posting", "external_job", "role", "description"]


def _validate_target_fields(values: dict) -> None:
    mode = values.get("target_mode")
    posting_id = values.get("job_posting_id")
    external_id = values.get("external_job_id")
    role = values.get("target_role")
    description = values.get("job_description")

    if mode is None:
        if (posting_id is None) == (external_id is None) or role is not None or description is not None:
            raise ValueError("Provide exactly one existing job target.")
        return

    if mode == "job_posting":
        valid = posting_id is not None and external_id is None and role is None and description is None
    elif mode == "external_job":
        valid = external_id is not None and posting_id is None and role is None and description is None
    elif mode == "role":
        valid = posting_id is None and external_id is None and bool(role) and description is None
    else:
        valid = (
            posting_id is None
            and external_id is None
            and bool(role)
            and description is not None
            and 30 <= len(description) <= 20_000
        )
    if not valid:
        raise ValueError("Target fields do not match the selected target mode.")


class ResumeDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_resume_id: int = Field(gt=0)
    target_mode: TargetMode | None = None
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)
    job_posting_id: int | None = Field(default=None, gt=0)
    target_role: str | None = Field(default=None, max_length=255)
    job_description: str | None = Field(default=None, max_length=20_000)

    @field_validator("target_role", mode="before")
    @classmethod
    def normalize_target_role(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("target_role must be text.")
        value = unicodedata.normalize("NFC", value)
        return " ".join(value.split())

    @field_validator("job_description", mode="before")
    @classmethod
    def normalize_job_description(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("job_description must be text.")
        value = unicodedata.normalize("NFC", value.replace("\x00", ""))
        return value.replace("\r\n", "\n").replace("\r", "\n").strip()

    @model_validator(mode="after")
    def validate_target(self):
        _validate_target_fields(self.model_dump())
        if self.target_mode in ("role", "description") and (
            not self.target_role or len(self.target_role) > 120
        ):
            raise ValueError("target_role must contain between 1 and 120 characters.")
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
    target_mode: TargetMode | None = None
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)
    job_posting_id: int | None = Field(default=None, gt=0)
    target_role: str | None = Field(default=None, max_length=255)
    job_description: str | None = Field(default=None, max_length=20_000)
    variant_name: str = Field(min_length=1, max_length=100)
    sections: list[ResumeVersionSectionIn] = Field(min_length=1, max_length=20)

    @field_validator("target_role", mode="before")
    @classmethod
    def normalize_target_role(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("target_role must be text.")
        value = unicodedata.normalize("NFC", value)
        return " ".join(value.split())

    @field_validator("job_description", mode="before")
    @classmethod
    def normalize_job_description(cls, value):
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("job_description must be text.")
        value = unicodedata.normalize("NFC", value.replace("\x00", ""))
        return value.replace("\r\n", "\n").replace("\r", "\n").strip()

    @model_validator(mode="after")
    def validate_target(self):
        _validate_target_fields(self.model_dump())
        if self.target_mode in ("role", "description") and (
            not self.target_role or len(self.target_role) > 120
        ):
            raise ValueError("target_role must contain between 1 and 120 characters.")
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
    target_mode: str
    target_role: str | None
    job_title: str
    job_company: str | None
    job_url: str | None
    job_description: str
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
