from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CatalogQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skills: list[str] = Field(default_factory=list, max_length=50)
    target_role: str = Field(default="", max_length=200)
    job_description: str = Field(default="", max_length=20000)
    resume_id: int | None = Field(default=None, gt=0)
    external_job_id: str | None = Field(default=None, min_length=1, max_length=100)
    access_price: Literal["free", "paid", "mixed", "unknown"] | None = None
    certificate_price: Literal["free", "paid", "included", "none", "unknown"] | None = None
    certification_type: Literal["completion", "professional", "badge", "none", "unknown"] | None = None
    provider: str | None = Field(default=None, max_length=200)
    skill: str | None = Field(default=None, max_length=80)
    difficulty: Literal["beginner", "intermediate", "advanced"] | None = None
    max_duration_minutes: int | None = Field(default=None, gt=0, le=100000)
