"""Schemas for source-grounded resume draft preview and claim review."""
from pydantic import BaseModel, ConfigDict, Field

class ResumeDraftPreviewOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_resume_id: int
    source_filename: str
    sections: dict[str, str]
    generated_by: str = "deterministic_source_structuring"
    generated_claims: bool = False
    disclaimer: str

class ResumeClaimCheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=20000)

class ResumeClaimCheckOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: str
    is_factuality_proof: bool
    disclaimer: str
    statements: list[dict]
    unsupported_count: int
    review_count: int
