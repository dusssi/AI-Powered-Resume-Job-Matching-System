"""Candidate Profile API (Stage 2, PR 2A + PR 2B).

CRUD over the Stage 1 profile data model plus an embedded completeness
score. PR 2A supplies the parent profile and the education / experience /
projects / certifications collections; PR 2B adds the skill collection,
resume-derived suggestions, and explicit from-resume confirmation. The
router is free of any ML import so it (and its tests) never pull in spaCy /
SentenceTransformer / FAISS; suggestions only read the skill list already
stored on the resume by the upload pipeline.

Paths follow the approved ``/profile/me`` convention. The parent profile
and its preference sub-resource are read via ``GET /profile/me`` and
``GET /profile/me/preferences``; collections are written under
``/profile/me/<collection>``.

Ownership & 404 contract
------------------------
Every endpoint is scoped to the authenticated user (``user_id`` from the
JWT). Item-level ``PATCH``/``DELETE`` on ``/profile/me/<collection>/<id>``
return an *identical* ``404 "Not found."`` for all of: the caller has no
profile, the id does not exist, the item was already deleted, or the item
belongs to another user. The lookup is ``id == <id> AND profile_id ==
<caller's profile>`` after confirming the caller owns a profile, so
foreign and missing rows collapse into the same response and no
existence/ownership information is leaked.
"""

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.profile import (
    CandidateProfile,
    ProfileCertification,
    ProfileEducation,
    ProfileExperience,
    ProfileLanguage,
    ProfileLeadership,
    ProfileProject,
    ProfileSkill,
    _utcnow,
)
from ..models.resume import Resume
from ..schemas.profile import (
    CertificationIn,
    CertificationOut,
    CertificationPatch,
    Completeness,
    Domain,
    LanguageIn,
    LanguageOut,
    LanguagePatch,
    LeadershipIn,
    LeadershipOut,
    LeadershipPatch,
    EducationIn,
    EducationOut,
    EducationPatch,
    EmploymentType,
    ExperienceIn,
    ExperienceOut,
    ExperienceLevel,
    ExperiencePatch,
    MAX_CERTIFICATIONS,
    MAX_EDUCATION,
    MAX_EXPERIENCE,
    MAX_LANGUAGES,
    MAX_LEADERSHIP,
    MAX_PREFERRED_LOCATIONS,
    MAX_PREFERRED_ROLES,
    MAX_PROJECTS,
    MAX_PROJECT_SKILLS,
    MAX_SKILLS,
    PreferencesUpdate,
    ProfileBasicsUpdate,
    ProfileOut,
    ProjectIn,
    ProjectOut,
    ProjectPatch,
    SKILL_NAME_MAX,
    SkillCategory,
    SkillFromResumeIn,
    SkillIn,
    SkillOut,
    SkillPatch,
    SkillProficiency,
    SkillSource,
    SkillSuggestionOut,
    LanguageProficiency,
    URL_MAX,
    WorkMode,
    merge_patch,
)
from ..services.auth import get_current_user_id, require_candidate
from ..services.completeness import compute_completeness
from ..services.skills import (
    is_genuine_rename,
    new_resume_skills,
    skills_missing_from_resume,
    unique_skills,
)
from ..utils.text import normalize_skill_name


def _no_store(response: Response) -> None:
    """Privacy: authenticated profile responses must never be cached."""

    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/profile",
    tags=["Candidate Profile"],
    dependencies=[Depends(_no_store), Depends(require_candidate)],
)

# Uniform message for item-level 404s (see module docstring).
_ITEM_NOT_FOUND = "Not found."
# Message for parent reads when the caller has no profile yet.
_PROFILE_NOT_FOUND = "Profile not found."
# Skill-specific errors (PR 2B).
_SKILL_CONFLICT = "This skill already exists in your profile."
_RESUME_NOT_FOUND = "Resume not found."
_SKILL_NOT_IN_RESUME = (
    "One or more selected skills are not present in the selected resume."
)


# ---------------------------------------------------------------------
# Profile lookup helpers
# ---------------------------------------------------------------------

def _get_profile(db: Session, user_id: int) -> CandidateProfile | None:
    return db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == user_id)
    )


def _require_profile(db: Session, user_id: int) -> CandidateProfile:
    profile = _get_profile(db, user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=_PROFILE_NOT_FOUND)
    return profile


def _get_or_create_profile(db: Session, user_id: int) -> CandidateProfile:
    profile = _get_profile(db, user_id)
    if profile is None:
        profile = CandidateProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    return profile


def _profile_or_404_for_item(db: Session, user_id: int) -> CandidateProfile:
    """Resolve the profile for an item operation, using the uniform 404.

    A missing profile here yields the same ``_ITEM_NOT_FOUND`` message as a
    missing item, so PATCH/DELETE never reveal whether the caller has a
    profile.
    """

    profile = _get_profile(db, user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=_ITEM_NOT_FOUND)
    return profile


def _owned_item_or_404(db: Session, profile, model, item_id: int):
    """Return an item only if it belongs to ``profile``; else uniform 404.

    Combined with :func:`_profile_or_404_for_item`, this collapses
    no-profile / missing / deleted / foreign into one ``404 "Not found."``.
    """

    item = db.scalar(
        select(model).where(model.id == item_id, model.profile_id == profile.id)
    )
    if item is None:
        raise HTTPException(status_code=404, detail=_ITEM_NOT_FOUND)
    return item


def _count_children(db: Session, profile_id: int, model) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(model)
            .where(model.profile_id == profile_id)
        )
        or 0
    )


def _enforce_cap(
    db: Session, profile: CandidateProfile, model, cap: int, label: str
) -> None:
    """Reject creating a child beyond the advertised per-collection cap."""

    if _count_children(db, profile.id, model) >= cap:
        raise HTTPException(
            status_code=400,
            detail=f"You can save at most {cap} {label} entries.",
        )


def _existing_skill_normalized(db: Session, profile_id: int) -> set[str]:
    """Return the normalized names of every skill already on the profile."""

    return set(
        db.scalars(
            select(ProfileSkill.normalized_name).where(
                ProfileSkill.profile_id == profile_id
            )
        ).all()
    )


def _find_skill_by_normalized(
    db: Session,
    profile_id: int,
    normalized: str,
    exclude_id: int | None = None,
):
    """Find a profile skill by comparison form, optionally excluding one row."""

    statement = select(ProfileSkill).where(
        ProfileSkill.profile_id == profile_id,
        ProfileSkill.normalized_name == normalized,
    )

    if exclude_id is not None:
        statement = statement.where(ProfileSkill.id != exclude_id)

    return db.scalar(statement)


def _owned_resume_or_404(db: Session, user_id: int, resume_id: int) -> Resume:
    """Resolve a resume owned by the caller, else the uniform resume 404.

    Missing and foreign-owned resumes collapse into one response so the
    endpoint never reveals whether another user's resume exists.
    """

    resume = db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )

    if resume is None:
        raise HTTPException(status_code=404, detail=_RESUME_NOT_FOUND)

    return resume


def _commit_or_skill_conflict(db: Session) -> None:
    """Commit, translating the skill unique-constraint race into a 409.

    Any other integrity failure is re-raised (and surfaces as a server
    error) instead of being misreported as a duplicate skill.
    """

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()

        if "normalized_name" not in str(getattr(exc, "orig", exc)):
            raise

        raise HTTPException(status_code=409, detail=_SKILL_CONFLICT)


def _commit_or_language_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "normalized_name" not in str(getattr(exc, "orig", exc)):
            raise
        raise HTTPException(
            status_code=409,
            detail="This language already exists in your profile.",
        )


def _touch(profile: CandidateProfile) -> None:
    """Refresh the parent's updated_at using the model's UTC convention."""

    profile.updated_at = _utcnow()


def _to_profile_out(profile: CandidateProfile) -> ProfileOut:
    out = ProfileOut.model_validate(profile)
    out.completeness = compute_completeness(profile)
    return out


def _apply_model(row, values: dict) -> None:
    """Copy validated create-model fields onto an ORM row."""

    for field, value in values.items():
        setattr(row, field, value)


# ---------------------------------------------------------------------
# Form vocabularies (PR 2A): enum options + limits for the profile UI
# ---------------------------------------------------------------------

@router.get("/options")
def get_options(user_id: int = Depends(get_current_user_id)):
    return {
        "domains": [d.value for d in Domain],
        "work_modes": [w.value for w in WorkMode],
        "experience_levels": [e.value for e in ExperienceLevel],
        "employment_types": [t.value for t in EmploymentType],
        "skill_categories": [c.value for c in SkillCategory],
        "skill_proficiencies": [p.value for p in SkillProficiency],
        "language_proficiencies": [p.value for p in LanguageProficiency],
        "limits": {
            "max_education": MAX_EDUCATION,
            "max_experience": MAX_EXPERIENCE,
            "max_projects": MAX_PROJECTS,
            "max_certifications": MAX_CERTIFICATIONS,
            "max_leadership": MAX_LEADERSHIP,
            "max_languages": MAX_LANGUAGES,
            "max_preferred_roles": MAX_PREFERRED_ROLES,
            "max_preferred_locations": MAX_PREFERRED_LOCATIONS,
            "max_project_skills": MAX_PROJECT_SKILLS,
            "skill_name_max": SKILL_NAME_MAX,
            "url_max": URL_MAX,
        },
    }


# ---------------------------------------------------------------------
# Profile (parent) + preferences
# ---------------------------------------------------------------------

@router.get("/me", response_model=ProfileOut)
def get_profile(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _require_profile(db, user_id)
    return _to_profile_out(profile)


@router.put("/me", response_model=ProfileOut)
def put_profile(
    body: ProfileBasicsUpdate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)

    profile.headline = body.headline
    profile.professional_summary = body.professional_summary
    profile.current_city = body.current_city
    profile.current_state = body.current_state
    profile.current_country = body.current_country
    profile.phone = body.phone
    profile.linkedin_url = body.linkedin_url
    profile.portfolio_url = body.portfolio_url
    profile.github_url = body.github_url
    profile.experience_level = (
        body.experience_level.value if body.experience_level else None
    )
    profile.total_experience_years = body.total_experience_years

    db.commit()
    db.refresh(profile)
    return _to_profile_out(profile)


@router.get("/me/preferences", response_model=ProfileOut)
def get_preferences(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    # Returns the existing ProfileOut model (no dedicated PreferencesOut).
    profile = _require_profile(db, user_id)
    return _to_profile_out(profile)


@router.put("/me/preferences", response_model=ProfileOut)
def put_preferences(
    body: PreferencesUpdate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)

    profile.preferred_domains = [d.value for d in body.preferred_domains]
    profile.preferred_roles = list(body.preferred_roles)
    profile.preferred_locations = [
        loc.model_dump() for loc in body.preferred_locations
    ]
    profile.preferred_work_modes = [w.value for w in body.preferred_work_modes]
    profile.open_to_relocation = body.open_to_relocation
    profile.career_goals = body.career_goals

    db.commit()
    db.refresh(profile)
    return _to_profile_out(profile)


# ---------------------------------------------------------------------
# Education  (POST / PATCH / DELETE only; reads via GET /profile/me)
# ---------------------------------------------------------------------

@router.post("/me/education", response_model=EducationOut, status_code=status.HTTP_201_CREATED)
def create_education(
    body: EducationIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    _enforce_cap(db, profile, ProfileEducation, MAX_EDUCATION, "education")
    row = ProfileEducation(profile_id=profile.id, **body.model_dump())
    db.add(row)
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/me/education/{item_id}", response_model=EducationOut)
def update_education(
    item_id: int,
    body: EducationPatch,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileEducation, item_id)
    validated = merge_patch(body, {f: getattr(row, f) for f in EducationIn.model_fields})
    _apply_model(row, validated.model_dump())
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/me/education/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_education(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileEducation, item_id)
    db.delete(row)
    _touch(profile)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------

@router.post("/me/experience", response_model=ExperienceOut, status_code=status.HTTP_201_CREATED)
def create_experience(
    body: ExperienceIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    _enforce_cap(db, profile, ProfileExperience, MAX_EXPERIENCE, "experience")
    row = ProfileExperience(profile_id=profile.id, **body.model_dump())
    db.add(row)
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/me/experience/{item_id}", response_model=ExperienceOut)
def update_experience(
    item_id: int,
    body: ExperiencePatch,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileExperience, item_id)
    validated = merge_patch(body, {f: getattr(row, f) for f in ExperienceIn.model_fields})
    _apply_model(row, validated.model_dump())
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/me/experience/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experience(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileExperience, item_id)
    db.delete(row)
    _touch(profile)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------

@router.post("/me/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    _enforce_cap(db, profile, ProfileProject, MAX_PROJECTS, "projects")
    row = ProfileProject(profile_id=profile.id, **body.model_dump())
    db.add(row)
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/me/projects/{item_id}", response_model=ProjectOut)
def update_project(
    item_id: int,
    body: ProjectPatch,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileProject, item_id)
    validated = merge_patch(body, {f: getattr(row, f) for f in ProjectIn.model_fields})
    _apply_model(row, validated.model_dump())
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/me/projects/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileProject, item_id)
    db.delete(row)
    _touch(profile)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------

@router.post("/me/certifications", response_model=CertificationOut, status_code=status.HTTP_201_CREATED)
def create_certification(
    body: CertificationIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    _enforce_cap(db, profile, ProfileCertification, MAX_CERTIFICATIONS, "certifications")
    row = ProfileCertification(profile_id=profile.id, **body.model_dump())
    db.add(row)
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/me/certifications/{item_id}", response_model=CertificationOut)
def update_certification(
    item_id: int,
    body: CertificationPatch,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileCertification, item_id)
    validated = merge_patch(body, {f: getattr(row, f) for f in CertificationIn.model_fields})
    _apply_model(row, validated.model_dump())
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/me/certifications/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_certification(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileCertification, item_id)
    db.delete(row)
    _touch(profile)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Skills (PR 2B)
#
# Provenance is server-controlled: a manual create is always
# ``candidate`` with no resume reference, while from-resume confirmation
# is always ``resume_confirmed`` pointing at the caller's own resume.
# Request bodies reject ``source`` / ``source_resume_id`` (extra="forbid").
#
# A genuine rename (a change beyond case/whitespace) of a
# ``resume_confirmed`` skill resets its provenance to ``candidate``,
# because the new name no longer matches what the resume evidenced. A
# cosmetic rename preserves provenance. Deleting the source resume keeps
# the skill and its ``resume_confirmed`` source while the FK nulls
# ``source_resume_id``.
# ---------------------------------------------------------------------

@router.get("/me/skills", response_model=list[SkillOut])
def list_skills(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _require_profile(db, user_id)
    rows = db.scalars(
        select(ProfileSkill)
        .where(ProfileSkill.profile_id == profile.id)
        .order_by(ProfileSkill.id)
    ).all()
    return list(rows)


@router.post(
    "/me/skills",
    response_model=SkillOut,
    status_code=status.HTTP_201_CREATED,
)
def create_skill(
    body: SkillIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)

    if _find_skill_by_normalized(
        db, profile.id, normalize_skill_name(body.name)
    ) is not None:
        raise HTTPException(status_code=409, detail=_SKILL_CONFLICT)

    _enforce_cap(db, profile, ProfileSkill, MAX_SKILLS, "skills")

    row = ProfileSkill(
        profile_id=profile.id,
        name=body.name,
        category=body.category.value,
        proficiency=body.proficiency.value if body.proficiency else None,
        source=SkillSource.candidate.value,
        source_resume_id=None,
    )
    db.add(row)
    _touch(profile)
    _commit_or_skill_conflict(db)
    db.refresh(row)
    return row


@router.get("/me/skill-suggestions", response_model=list[SkillSuggestionOut])
def get_skill_suggestions(
    resume_id: int = Query(..., ge=1),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Suggest resume skills the profile does not already contain.

    Suggestions are read-only: nothing is stored until the candidate
    explicitly confirms them through ``POST /me/skills/from-resume``.
    """

    profile = _require_profile(db, user_id)
    resume = _owned_resume_or_404(db, user_id, resume_id)
    existing = _existing_skill_normalized(db, profile.id)

    return [
        SkillSuggestionOut(
            name=display,
            category=SkillCategory.technical,
            resume_id=resume.id,
        )
        for display, _normalized in new_resume_skills(resume.skills, existing)
    ]


@router.post("/me/skills/from-resume", response_model=list[SkillOut])
def confirm_resume_skills(
    body: SkillFromResumeIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Explicitly confirm a subset of a resume's skills, atomically.

    Every requested skill must already be present on the caller's resume.
    Skills already on the profile are left untouched, which makes repeated
    confirmations idempotent. Validation happens before any row is added,
    and the batch is written with a single commit, so a failure writes
    nothing at all.
    """

    resume = _owned_resume_or_404(db, user_id, body.resume_id)

    if skills_missing_from_resume(body.skills, resume.skills):
        raise HTTPException(status_code=400, detail=_SKILL_NOT_IN_RESUME)

    profile = _get_or_create_profile(db, user_id)

    existing_rows = db.scalars(
        select(ProfileSkill)
        .where(ProfileSkill.profile_id == profile.id)
        .order_by(ProfileSkill.id)
    ).all()
    existing = {row.normalized_name: row for row in existing_rows}

    requested = unique_skills(body.skills)
    new_skills = [
        (display, normalized)
        for display, normalized in requested
        if normalized not in existing
    ]

    if len(existing_rows) + len(new_skills) > MAX_SKILLS:
        raise HTTPException(
            status_code=400,
            detail=f"You can save at most {MAX_SKILLS} skills entries.",
        )

    created: list[tuple[str, ProfileSkill]] = []

    for display, normalized in new_skills:
        row = ProfileSkill(
            profile_id=profile.id,
            name=display,
            category=body.category.value,
            proficiency=None,
            source=SkillSource.resume_confirmed.value,
            source_resume_id=resume.id,
        )
        db.add(row)
        created.append((normalized, row))

    if created:
        _touch(profile)
        _commit_or_skill_conflict(db)

        for _normalized, row in created:
            db.refresh(row)

    rows = dict(existing)
    rows.update({normalized: row for normalized, row in created})

    return [rows[normalized] for _display, normalized in requested]


@router.get("/me/skills/{item_id}", response_model=SkillOut)
def get_skill(
    item_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    return _owned_item_or_404(db, profile, ProfileSkill, item_id)


@router.patch("/me/skills/{item_id}", response_model=SkillOut)
def update_skill(
    item_id: int,
    body: SkillPatch,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileSkill, item_id)

    validated = merge_patch(
        body, {field: getattr(row, field) for field in SkillIn.model_fields}
    )
    renamed = is_genuine_rename(row.name, validated.name)

    if renamed:
        if _find_skill_by_normalized(
            db,
            profile.id,
            normalize_skill_name(validated.name),
            exclude_id=row.id,
        ) is not None:
            raise HTTPException(status_code=409, detail=_SKILL_CONFLICT)

        # The stored name no longer matches the resume evidence.
        if row.source == SkillSource.resume_confirmed.value:
            row.source = SkillSource.candidate.value
            row.source_resume_id = None

    _apply_model(row, validated.model_dump())
    _touch(profile)
    _commit_or_skill_conflict(db)
    db.refresh(row)
    return row


@router.delete("/me/skills/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileSkill, item_id)
    db.delete(row)
    _touch(profile)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Leadership experience
# ---------------------------------------------------------------------

@router.post("/me/leadership", response_model=LeadershipOut, status_code=status.HTTP_201_CREATED)
def create_leadership(
    body: LeadershipIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    _enforce_cap(db, profile, ProfileLeadership, MAX_LEADERSHIP, "leadership")
    row = ProfileLeadership(profile_id=profile.id, **body.model_dump())
    db.add(row)
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/me/leadership/{item_id}", response_model=LeadershipOut)
def update_leadership(
    item_id: int,
    body: LeadershipPatch,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileLeadership, item_id)
    validated = merge_patch(body, {f: getattr(row, f) for f in LeadershipIn.model_fields})
    _apply_model(row, validated.model_dump())
    _touch(profile)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/me/leadership/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_leadership(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileLeadership, item_id)
    db.delete(row)
    _touch(profile)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Languages
# ---------------------------------------------------------------------

@router.post("/me/languages", response_model=LanguageOut, status_code=status.HTTP_201_CREATED)
def create_language(
    body: LanguageIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    _enforce_cap(db, profile, ProfileLanguage, MAX_LANGUAGES, "languages")
    normalized = " ".join(body.language.split()).casefold()
    existing = db.scalar(
        select(ProfileLanguage.id).where(
            ProfileLanguage.profile_id == profile.id,
            ProfileLanguage.normalized_name == normalized,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="This language already exists in your profile.",
        )
    row = ProfileLanguage(
        profile_id=profile.id,
        language=body.language,
        normalized_name=normalized,
        proficiency=body.proficiency.value,
    )
    db.add(row)
    _touch(profile)
    _commit_or_language_conflict(db)
    db.refresh(row)
    return row


@router.patch("/me/languages/{item_id}", response_model=LanguageOut)
def update_language(
    item_id: int,
    body: LanguagePatch,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileLanguage, item_id)
    validated = merge_patch(body, {f: getattr(row, f) for f in LanguageIn.model_fields})
    values = validated.model_dump()
    if "language" in values and values["language"] is not None:
        values["normalized_name"] = " ".join(values["language"].split()).casefold()
        existing = db.scalar(
            select(ProfileLanguage.id).where(
                ProfileLanguage.profile_id == profile.id,
                ProfileLanguage.normalized_name == values["normalized_name"],
                ProfileLanguage.id != row.id,
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=409,
                detail="This language already exists in your profile.",
            )
    if "proficiency" in values and values["proficiency"] is not None:
        values["proficiency"] = values["proficiency"].value
    _apply_model(row, values)
    _touch(profile)
    _commit_or_language_conflict(db)
    db.refresh(row)
    return row


@router.delete("/me/languages/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_language(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileLanguage, item_id)
    db.delete(row)
    _touch(profile)
    db.commit()
    return None
