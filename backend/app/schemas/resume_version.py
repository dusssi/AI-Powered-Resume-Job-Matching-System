"""Request/response schemas for source-grounded resume versions."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

from ..services.resume_templates import (
    DEFAULT_TEMPLATE_ID,
    template_metadata,
)


class ResumeDesign(BaseModel):
    model_config = ConfigDict(extra="forbid")
    font_family: Literal['serif', 'sans', 'mono'] = 'sans'
    accent: str = Field(default='245C45', pattern=r'^[0-9A-Fa-f]{6}$')
    font_size: float = Field(default=11, ge=9, le=14)
    line_spacing: float = Field(default=1.35, ge=1.1, le=1.8)
    margin: float = Field(default=48, ge=28, le=72)
    page_size: Literal['A4', 'Letter'] = 'A4'
    layout: Literal['one_page', 'multi_page'] = 'multi_page'
    hidden_sections: list[str] = Field(default_factory=list, max_length=20)
    section_order: list[str] = Field(default_factory=list, max_length=20)
    sidebar_color: str = Field(default='245C45', pattern=r'^[0-9A-Fa-f]{6}$')
    sidebar_width: float = Field(default=170, ge=120, le=220)
    column_assignment: dict[str, Literal['left', 'right']] = Field(default_factory=dict, max_length=20)


def validate_template(value):
    from ..services.resume_templates import TEMPLATES
    if value is not None and value not in TEMPLATES:
        raise ValueError('Unsupported resume template.')
    return value


class ConfirmedFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=5000)
    section: str = Field(default="Custom section", min_length=1, max_length=80)
    confirmed: StrictBool
    origin: Literal['manual', 'ai_review'] = 'manual'
    supporting_quotes: list[str] = Field(default_factory=list, max_length=20)
    candidate_status: Literal['has_skill', 'project_support', 'education_support',
                             'currently_learning', 'missing', 'skipped'] = 'has_skill'

    @field_validator("confirmed")
    @classmethod
    def require_confirmation(cls, value):
        if value is not True:
            raise ValueError("Explicitly confirm each new fact. AI output cannot self-confirm.")
        return value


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
    confirmed_facts: list[ConfirmedFact] = Field(default_factory=list, max_length=100)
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


class ResumeHeader(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    contact_lines: list[str] = Field(default_factory=list, max_length=3)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        return " ".join(value.split()) if isinstance(value, str) else value

    @field_validator("contact_lines", mode="before")
    @classmethod
    def normalize_contacts(cls, value):
        if not isinstance(value, list):
            return value
        lines = [" ".join(line.split()) for line in value if isinstance(line, str)]
        if any(len(line) > 200 for line in lines):
            raise ValueError("Each contact line must be 200 characters or fewer.")
        return [line for line in lines if line]


class ResumeVersionUpdate(BaseModel):
    """Edit a draft version; approved versions are immutable."""

    model_config = ConfigDict(extra="forbid")

    variant_name: str | None = Field(default=None, min_length=1, max_length=80)
    sections: list[DraftSection] = Field(min_length=1, max_length=20)
    summary_text: str | None = Field(default=None, min_length=1, max_length=2_000)
    template_id: str | None = None
    design: ResumeDesign | None = None
    header: ResumeHeader | None = None
    _template = field_validator("template_id")(validate_template)


class ResumeVersionCreate(ResumeDraftRequest):
    variant_name: str = Field(min_length=1, max_length=80)
    sections: list[DraftSection] = Field(min_length=1, max_length=20)
    template_id: str = DEFAULT_TEMPLATE_ID
    design: ResumeDesign | None = None
    header: ResumeHeader | None = None
    _template = field_validator("template_id")(validate_template)



class ResumePdfPreviewRequest(ResumeDraftRequest):
    template_id: str = DEFAULT_TEMPLATE_ID
    design: ResumeDesign | None = None
    header: ResumeHeader | None = None
    _template = field_validator("template_id")(validate_template)
    sections: list[DraftSection] | None = Field(default=None, min_length=1, max_length=20)


class ResumeGenerationRequest(ResumePdfPreviewRequest):
    scope: str | None = Field(default=None, min_length=1, max_length=80)
    action: Literal['Optimize for target JD', 'Rewrite professionally', 'Make concise', 'Expand with supported information', 'Generate alternative wording'] = 'Optimize for target JD'
    target_company: str | None = Field(default=None, max_length=120)


class ResumeVersionApprovalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_reviewed_statements: StrictBool

    @field_validator("confirm_reviewed_statements")
    @classmethod
    def require_explicit_confirmation(cls, value):
        if value is not True:
            raise ValueError("Confirm that all resume statements are accurate before approval.")
        return value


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
