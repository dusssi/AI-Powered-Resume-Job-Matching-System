"""Request and response schemas for immutable resume versions."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ResumeVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant_name: str = Field(min_length=1, max_length=80)
    content: dict[str, str] = Field(min_length=1, max_length=20)

    @field_validator("variant_name")
    @classmethod
    def tidy_variant_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Variant name must not be blank.")
        return value

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: dict[str, str]) -> dict[str, str]:
        cleaned = {}
        for key, text in value.items():
            clean_key = " ".join(key.split())
            if not clean_key or len(clean_key) > 60:
                raise ValueError("Section names must contain 1–60 characters.")
            if not isinstance(text, str) or len(text) > 20000:
                raise ValueError("Each section must be text of at most 20,000 characters.")
            cleaned[clean_key] = text
        if not cleaned:
            raise ValueError("At least one non-empty section is required.")
        return cleaned


class ResumeVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    source_resume_id: int
    version_number: int
    variant_name: str
    content: dict[str, str]
    created_at: datetime
