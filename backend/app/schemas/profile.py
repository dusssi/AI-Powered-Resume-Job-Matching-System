"""Pydantic schemas for the candidate profile.

Pure Pydantic: this module must not import models, database or any ML
library. Request models reject unknown fields (``extra="forbid"``), so
client-supplied ``id``, ``user_id``, ``profile_id``, ``source`` or
``source_resume_id`` are refused with a 422.
"""

import re
import unicodedata
from datetime import date, datetime
from enum import Enum
from typing import Annotated, ClassVar, Literal, Mapping
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
    field_validator,
)

from ..utils.text import normalize_skill_name


# ---------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------

class _FlexibleEnum(str, Enum):
    """String enum that also accepts "Customer Support", "hr " etc."""

    @classmethod
    def _missing_(cls, value):
        if isinstance(value, str):
            key = re.sub(r"[\s\-]+", "_", value.strip().lower())

            for member in cls:
                if member.value == key:
                    return member

        return None


class Domain(_FlexibleEnum):
    technology = "technology"
    finance = "finance"
    sales = "sales"
    marketing = "marketing"
    hr = "hr"
    operations = "operations"
    education = "education"
    healthcare = "healthcare"
    design = "design"
    customer_support = "customer_support"
    other = "other"


class WorkMode(_FlexibleEnum):
    onsite = "onsite"
    hybrid = "hybrid"
    remote = "remote"


class ExperienceLevel(_FlexibleEnum):
    student = "student"
    entry = "entry"
    junior = "junior"
    mid = "mid"
    senior = "senior"
    lead = "lead"
    executive = "executive"


class EmploymentType(_FlexibleEnum):
    full_time = "full_time"
    part_time = "part_time"
    internship = "internship"
    contract = "contract"
    freelance = "freelance"
    volunteer = "volunteer"


class SkillCategory(_FlexibleEnum):
    technical = "technical"
    soft = "soft"
    domain = "domain"


class SkillProficiency(_FlexibleEnum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"
    expert = "expert"


class SkillSource(_FlexibleEnum):
    candidate = "candidate"
    resume_confirmed = "resume_confirmed"


class LanguageProficiency(_FlexibleEnum):
    basic = "basic"
    conversational = "conversational"
    professional = "professional"
    fluent = "fluent"
    native = "native"


# ---------------------------------------------------------------------
# Limits
# ---------------------------------------------------------------------

MAX_EDUCATION = 20
MAX_EXPERIENCE = 30
MAX_SKILLS = 100
MAX_PROJECTS = 30
MAX_CERTIFICATIONS = 30
MAX_LEADERSHIP = 20
MAX_LANGUAGES = 20
MAX_PREFERRED_ROLES = 10
MAX_PREFERRED_LOCATIONS = 10
MAX_PROJECT_SKILLS = 30

SKILL_NAME_MAX = 80
URL_MAX = 500


# ---------------------------------------------------------------------
# Text / value cleaning
# ---------------------------------------------------------------------

def _has_control_chars(text: str, allowed: str = "") -> bool:
    return any(
        unicodedata.category(ch) == "Cc" and ch not in allowed
        for ch in text
    )


def _line(value):
    """Single-line text: collapse all whitespace, reject control chars."""

    if not isinstance(value, str):
        return value

    text = re.sub(r"\s+", " ", value).strip()

    if _has_control_chars(text):
        raise ValueError("Control characters are not allowed.")

    return text


def _opt_line(value):
    text = _line(value)

    return None if text == "" else text


def _opt_multiline(value):
    """Multi-line text: keep paragraphs, tidy spaces, reject control chars."""

    if not isinstance(value, str):
        return value

    text = value.replace("\r\n", "\n").replace("\r", "\n")

    if _has_control_chars(text, allowed="\n\t"):
        raise ValueError("Control characters are not allowed.")

    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()

    return text or None


def _opt_url(value):
    text = _opt_line(value)

    if text is None:
        return None

    if " " in text:
        raise ValueError("URL must not contain spaces.")

    try:
        parts = urlsplit(text)
        parts.port  # raises ValueError for an invalid port
    except ValueError:
        raise ValueError("Invalid URL.")

    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise ValueError("URL must start with http:// or https://.")

    return text


_PHONE_FORMAT = re.compile(
    r"\+?[\d\s().\-]+(?:\s*(?:x|ext\.?)\s*\d{1,6})?", re.IGNORECASE
)


def _opt_phone(value):
    text = _opt_line(value)

    if text is None:
        return None

    if not _PHONE_FORMAT.fullmatch(text):
        raise ValueError("Invalid phone number.")

    # Count digits before any extension (E.164 allows at most 15).
    main_part = re.split(r"x|ext", text, maxsplit=1, flags=re.I)[0]
    digits = sum(ch.isdigit() for ch in main_part)

    if not 7 <= digits <= 15:
        raise ValueError("Phone number must contain 7 to 15 digits.")

    return text


def _req(max_length: int):
    return Annotated[
        str,
        BeforeValidator(_line),
        Field(min_length=1, max_length=max_length),
    ]


def _opt(max_length: int):
    return Annotated[
        Annotated[str, Field(max_length=max_length)] | None,
        BeforeValidator(_opt_line),
    ]


def _multiline(max_length: int):
    return Annotated[
        Annotated[str, Field(max_length=max_length)] | None,
        BeforeValidator(_opt_multiline),
    ]


OptUrl = Annotated[
    Annotated[str, Field(max_length=URL_MAX)] | None,
    BeforeValidator(_opt_url),
]
OptPhone = Annotated[
    Annotated[str, Field(max_length=30)] | None,
    BeforeValidator(_opt_phone),
]
SortOrder = Annotated[int, Field(ge=0, le=10_000)]
ExperienceYears = Annotated[float, Field(ge=0, le=60)]


def _dedupe(items, key=lambda item: item):
    seen = set()
    result = []

    for item in items:
        k = key(item)

        if k not in seen:
            seen.add(k)
            result.append(item)

    return result


def _casefold(text: str) -> str:
    return text.casefold()


# ---------------------------------------------------------------------
# Cross-field rules (reusable for create, patch-with-both-fields and the
# merged state of a stored row + patch)
# ---------------------------------------------------------------------

def _check_order(start, end, label: str = "end_date") -> None:
    if start is not None and end is not None and end < start:
        raise ValueError(f"{label} must not be before the start date.")


def _check_current(is_current, end_date) -> None:
    if is_current and end_date is not None:
        raise ValueError("end_date must be empty when is_current is true.")


# ---------------------------------------------------------------------
# Bases
# ---------------------------------------------------------------------

class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _PatchBase(_Strict):
    """Base for PATCH bodies.

    Every field is optional. Fields that are not part of the payload are
    left untouched (``model_fields_set``), an explicit ``null`` clears a
    nullable field, and a non-nullable field cannot be set to ``null``.

    Cross-field rules are only evaluated on this model for values that
    are actually present in the payload. Rules that depend on stored
    values must be checked on the merged result with :func:`merge_patch`.
    """

    _in_model: ClassVar[type[BaseModel]]
    _non_nullable: ClassVar[frozenset[str]] = frozenset()
    # (flag_field, end_field): setting the flag to true without sending
    # the end field clears the stored end value.
    _clear_end_when: ClassVar[tuple[str, str] | None] = None

    @model_validator(mode="after")
    def _check_patch(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        for name in self.model_fields_set & self._non_nullable:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")

        return self


def merge_patch(patch: _PatchBase, current: Mapping) -> BaseModel:
    """Validate a PATCH against the stored row.

    ``current`` maps field names to the stored values (extra keys such as
    ``id`` are ignored). The patch is applied on top and the result is
    validated with the matching create model, so cross-field rules are
    evaluated on the final state rather than on the partial payload.
    Returns the validated create model.
    """

    in_model = patch._in_model
    data = {k: v for k, v in current.items() if k in in_model.model_fields}
    changes = patch.model_dump(exclude_unset=True)
    data.update(changes)

    if patch._clear_end_when is not None:
        flag, end_field = patch._clear_end_when

        if changes.get(flag) is True and end_field not in changes:
            data[end_field] = None

    return in_model.model_validate(data)


# ---------------------------------------------------------------------
# Profile basics and preferences (PUT bodies)
# ---------------------------------------------------------------------

class ProfileBasicsUpdate(_Strict):
    headline: _opt(150) = None
    professional_summary: _multiline(2000) = None
    current_city: _opt(100) = None
    current_state: _opt(100) = None
    current_country: _opt(100) = None
    phone: OptPhone = None
    linkedin_url: OptUrl = None
    portfolio_url: OptUrl = None
    github_url: OptUrl = None
    experience_level: ExperienceLevel | None = None
    total_experience_years: ExperienceYears | None = None

    @field_validator("total_experience_years")
    @classmethod
    def _round_years(cls, value):
        return None if value is None else round(value, 1)


class PreferredLocation(_Strict):
    city: _opt(100) = None
    state: _opt(100) = None
    country: _opt(100) = None

    @model_validator(mode="after")
    def _not_empty(self):
        if not (self.city or self.state or self.country):
            raise ValueError(
                "A location needs at least a city, state or country."
            )

        return self


class PreferencesUpdate(_Strict):
    """PUT body: replaces all preferences (omitted lists become empty)."""

    preferred_domains: list[Domain] = Field(
        default_factory=list, max_length=len(Domain)
    )
    preferred_roles: list[_req(80)] = Field(
        default_factory=list, max_length=MAX_PREFERRED_ROLES
    )
    preferred_locations: list[PreferredLocation] = Field(
        default_factory=list, max_length=MAX_PREFERRED_LOCATIONS
    )
    preferred_work_modes: list[WorkMode] = Field(
        default_factory=list, max_length=len(WorkMode)
    )
    open_to_relocation: bool = False
    career_goals: _multiline(1500) = None

    @field_validator("preferred_domains", "preferred_work_modes")
    @classmethod
    def _dedupe_enums(cls, value):
        return _dedupe(value)

    @field_validator("preferred_roles")
    @classmethod
    def _dedupe_roles(cls, value):
        return _dedupe(value, key=_casefold)

    @field_validator("preferred_locations")
    @classmethod
    def _dedupe_locations(cls, value):
        return _dedupe(
            value,
            key=lambda loc: tuple(
                (part or "").casefold()
                for part in (loc.city, loc.state, loc.country)
            ),
        )


# ---------------------------------------------------------------------
# Education
# ---------------------------------------------------------------------

class EducationIn(_Strict):
    institution: _req(200)
    degree: _opt(150) = None
    field_of_study: _opt(150) = None
    start_date: date | None = None
    # May be a future / expected graduation date, also while ongoing.
    end_date: date | None = None
    is_ongoing: bool = False
    grade: _opt(50) = None
    description: _multiline(2000) = None
    sort_order: SortOrder = 0

    @model_validator(mode="after")
    def _dates(self):
        _check_order(self.start_date, self.end_date)
        return self


class EducationPatch(_PatchBase):
    _in_model = EducationIn
    _non_nullable = frozenset({"institution", "is_ongoing", "sort_order"})

    institution: _req(200) | None = None
    degree: _opt(150) = None
    field_of_study: _opt(150) = None
    start_date: date | None = None
    end_date: date | None = None
    is_ongoing: bool | None = None
    grade: _opt(50) = None
    description: _multiline(2000) = None
    sort_order: SortOrder | None = None

    @model_validator(mode="after")
    def _dates(self):
        if {"start_date", "end_date"} <= self.model_fields_set:
            _check_order(self.start_date, self.end_date)

        return self


# ---------------------------------------------------------------------
# Experience (jobs and internships)
# ---------------------------------------------------------------------

class ExperienceIn(_Strict):
    employment_type: EmploymentType
    company: _req(200)
    title: _req(200)
    location: _opt(200) = None
    work_mode: WorkMode | None = None
    start_date: date
    end_date: date | None = None
    is_current: bool = False
    description: _multiline(3000) = None
    sort_order: SortOrder = 0

    @model_validator(mode="after")
    def _dates(self):
        _check_current(self.is_current, self.end_date)
        _check_order(self.start_date, self.end_date)
        return self


class ExperiencePatch(_PatchBase):
    _in_model = ExperienceIn
    _non_nullable = frozenset(
        {
            "employment_type",
            "company",
            "title",
            "start_date",
            "is_current",
            "sort_order",
        }
    )
    _clear_end_when = ("is_current", "end_date")

    employment_type: EmploymentType | None = None
    company: _req(200) | None = None
    title: _req(200) | None = None
    location: _opt(200) = None
    work_mode: WorkMode | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None
    description: _multiline(3000) = None
    sort_order: SortOrder | None = None

    @model_validator(mode="after")
    def _dates(self):
        fields = self.model_fields_set

        # Only compare values that are present in this payload; the
        # remaining combinations are checked by merge_patch().
        if "is_current" in fields and "end_date" in fields:
            _check_current(self.is_current, self.end_date)

        if {"start_date", "end_date"} <= fields:
            _check_order(self.start_date, self.end_date)

        return self


# ---------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------

def _skill_name(value):
    text = _line(value)

    if isinstance(text, str) and len(normalize_skill_name(text)) > SKILL_NAME_MAX:
        raise ValueError(
            f"Skill name must be at most {SKILL_NAME_MAX} characters."
        )

    return text


SkillName = Annotated[
    str,
    BeforeValidator(_skill_name),
    Field(min_length=1, max_length=SKILL_NAME_MAX),
]


class SkillIn(_Strict):
    # No "source" / "source_resume_id": the server decides provenance.
    name: SkillName
    category: SkillCategory = SkillCategory.technical
    proficiency: SkillProficiency | None = None


class SkillPatch(_PatchBase):
    _in_model = SkillIn
    _non_nullable = frozenset({"name", "category"})

    name: SkillName | None = None
    category: SkillCategory | None = None
    proficiency: SkillProficiency | None = None


class SkillFromResumeIn(_Strict):
    """Explicit candidate confirmation of resume-suggested skills."""

    resume_id: Annotated[int, Field(ge=1)]
    skills: list[SkillName] = Field(min_length=1, max_length=MAX_SKILLS)
    category: SkillCategory = SkillCategory.technical

    @field_validator("skills")
    @classmethod
    def _dedupe_skills(cls, value):
        return _dedupe(value, key=normalize_skill_name)


# ---------------------------------------------------------------------
# Projects and certifications
# ---------------------------------------------------------------------

class ProjectIn(_Strict):
    name: _req(200)
    role: _opt(150) = None
    description: _multiline(3000) = None
    url: OptUrl = None
    start_date: date | None = None
    end_date: date | None = None
    skills: list[SkillName] = Field(
        default_factory=list, max_length=MAX_PROJECT_SKILLS
    )
    sort_order: SortOrder = 0

    @field_validator("skills")
    @classmethod
    def _dedupe_skills(cls, value):
        return _dedupe(value, key=normalize_skill_name)

    @model_validator(mode="after")
    def _dates(self):
        _check_order(self.start_date, self.end_date)
        return self


class ProjectPatch(_PatchBase):
    _in_model = ProjectIn
    _non_nullable = frozenset({"name", "skills", "sort_order"})

    name: _req(200) | None = None
    role: _opt(150) = None
    description: _multiline(3000) = None
    url: OptUrl = None
    start_date: date | None = None
    end_date: date | None = None
    skills: list[SkillName] | None = Field(
        default=None, max_length=MAX_PROJECT_SKILLS
    )
    sort_order: SortOrder | None = None

    @field_validator("skills")
    @classmethod
    def _dedupe_skills(cls, value):
        return None if value is None else _dedupe(
            value, key=normalize_skill_name
        )

    @model_validator(mode="after")
    def _dates(self):
        if {"start_date", "end_date"} <= self.model_fields_set:
            _check_order(self.start_date, self.end_date)

        return self


class CertificationIn(_Strict):
    name: _req(200)
    issuing_organization: _opt(200) = None
    issue_date: date | None = None
    expiry_date: date | None = None
    credential_id: _opt(100) = None
    credential_url: OptUrl = None

    @model_validator(mode="after")
    def _dates(self):
        _check_order(self.issue_date, self.expiry_date, "expiry_date")
        return self


class CertificationPatch(_PatchBase):
    _in_model = CertificationIn
    _non_nullable = frozenset({"name"})

    name: _req(200) | None = None
    issuing_organization: _opt(200) = None
    issue_date: date | None = None
    expiry_date: date | None = None
    credential_id: _opt(100) = None
    credential_url: OptUrl = None

    @model_validator(mode="after")
    def _dates(self):
        if {"issue_date", "expiry_date"} <= self.model_fields_set:
            _check_order(self.issue_date, self.expiry_date, "expiry_date")

        return self



# ---------------------------------------------------------------------
# Leadership experience and languages
# ---------------------------------------------------------------------

class LeadershipIn(_Strict):
    title: _req(200)
    organization: _opt(200) = None
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool = False
    description: _multiline(2000) = None
    sort_order: SortOrder = 0

    @model_validator(mode="after")
    def _dates(self):
        _check_current(self.is_current, self.end_date)
        _check_order(self.start_date, self.end_date)
        return self


class LeadershipPatch(_PatchBase):
    _in_model = LeadershipIn
    _non_nullable = frozenset({"title", "is_current", "sort_order"})
    _clear_end_when = ("is_current", "end_date")

    title: _req(200) | None = None
    organization: _opt(200) = None
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool | None = None
    description: _multiline(2000) = None
    sort_order: SortOrder | None = None

    @model_validator(mode="after")
    def _dates(self):
        fields = self.model_fields_set

        if "is_current" in fields and "end_date" in fields:
            _check_current(self.is_current, self.end_date)

        if {"start_date", "end_date"} <= fields:
            _check_order(self.start_date, self.end_date)

        return self


class LanguageIn(_Strict):
    language: _req(80)
    proficiency: LanguageProficiency = LanguageProficiency.professional


class LanguagePatch(_PatchBase):
    _in_model = LanguageIn
    _non_nullable = frozenset({"language", "proficiency"})

    language: _req(80) | None = None
    proficiency: LanguageProficiency | None = None


# ---------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------

class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EducationOut(_Out):
    id: int
    institution: str
    degree: str | None
    field_of_study: str | None
    start_date: date | None
    end_date: date | None
    is_ongoing: bool
    grade: str | None
    description: str | None
    sort_order: int


class ExperienceOut(_Out):
    id: int
    employment_type: EmploymentType
    company: str
    title: str
    location: str | None
    work_mode: WorkMode | None
    start_date: date
    end_date: date | None
    is_current: bool
    description: str | None
    sort_order: int


class SkillOut(_Out):
    id: int
    name: str
    category: SkillCategory
    proficiency: SkillProficiency | None
    source: SkillSource
    source_resume_id: int | None


class SkillSuggestionOut(BaseModel):
    """Read-only resume-derived suggestion; never stored automatically."""

    name: str
    category: SkillCategory = SkillCategory.technical
    source: Literal["resume"] = "resume"
    resume_id: int


class ProjectOut(_Out):
    id: int
    name: str
    role: str | None
    description: str | None
    url: str | None
    start_date: date | None
    end_date: date | None
    skills: list[str]
    sort_order: int


class CertificationOut(_Out):
    id: int
    name: str
    issuing_organization: str | None
    issue_date: date | None
    expiry_date: date | None
    credential_id: str | None
    credential_url: str | None


class LeadershipOut(_Out):
    id: int
    title: str
    organization: str | None
    start_date: date | None
    end_date: date | None
    is_current: bool
    description: str | None
    sort_order: int


class LanguageOut(_Out):
    id: int
    language: str
    proficiency: LanguageProficiency


class Completeness(BaseModel):
    percent: Annotated[int, Field(ge=0, le=100)]
    missing_sections: list[str]


class ProfileOut(_Out):
    id: int
    user_id: int

    headline: str | None
    professional_summary: str | None
    current_city: str | None
    current_state: str | None
    current_country: str | None
    phone: str | None
    linkedin_url: str | None
    portfolio_url: str | None
    github_url: str | None
    experience_level: ExperienceLevel | None
    total_experience_years: float | None

    career_goals: str | None
    preferred_domains: list[Domain]
    preferred_roles: list[str]
    preferred_locations: list[PreferredLocation]
    preferred_work_modes: list[WorkMode]
    open_to_relocation: bool

    education: list[EducationOut]
    experience: list[ExperienceOut]
    skills: list[SkillOut]
    projects: list[ProjectOut]
    certifications: list[CertificationOut]
    leadership: list[LeadershipOut] = Field(default_factory=list)
    languages: list[LanguageOut] = Field(default_factory=list)

    completeness: Completeness | None = None
    created_at: datetime
    updated_at: datetime
