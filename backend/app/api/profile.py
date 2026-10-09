"""Candidate Profile API (Stage 2, PR 2A).

CRUD over the Stage 1 profile data model plus an embedded completeness
score. Skill routes are intentionally NOT part of PR 2A -- they land in
PR 2B. The router is free of any ML import so it (and its tests) never
pull in spaCy / SentenceTransformer / FAISS.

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

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.profile import (
    CandidateProfile,
    ProfileCertification,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
    _utcnow,
)
from ..schemas.profile import (
    CertificationIn,
    CertificationOut,
    CertificationPatch,
    Completeness,
    Domain,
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
    MAX_PREFERRED_LOCATIONS,
    MAX_PREFERRED_ROLES,
    MAX_PROJECTS,
    MAX_PROJECT_SKILLS,
    PreferencesUpdate,
    ProfileBasicsUpdate,
    ProfileOut,
    ProjectIn,
    ProjectOut,
    ProjectPatch,
    SKILL_NAME_MAX,
    SkillCategory,
    SkillProficiency,
    URL_MAX,
    WorkMode,
    merge_patch,
)
from ..services.auth import get_current_user_id
from ..services.completeness import compute_completeness


def _no_store(response: Response) -> None:
    """Privacy: authenticated profile responses must never be cached."""

    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/profile",
    tags=["Candidate Profile"],
    dependencies=[Depends(_no_store)],
)

# Uniform message for item-level 404s (see module docstring).
_ITEM_NOT_FOUND = "Not found."
# Message for parent reads when the caller has no profile yet.
_PROFILE_NOT_FOUND = "Profile not found."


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
        "limits": {
            "max_education": MAX_EDUCATION,
            "max_experience": MAX_EXPERIENCE,
            "max_projects": MAX_PROJECTS,
            "max_certifications": MAX_CERTIFICATIONS,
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
