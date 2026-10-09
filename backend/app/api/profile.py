"""Candidate Profile API (Stage 2, PR 2A).

CRUD over the Stage 1 profile data model plus a completeness score. The
router is intentionally free of any ML import so it (and its tests) never
pull in spaCy / SentenceTransformer / FAISS.

Ownership & 404 contract
------------------------
Every endpoint is scoped to the authenticated user (``user_id`` from the
JWT). Item-level reads/updates/deletes (``GET/PATCH/DELETE
/profile/<entity>/<id>``) return an *identical* ``404 "Not found."`` for
all of: the caller has no profile, the id does not exist, the item was
already deleted, or the item belongs to another user. The lookup is done
as ``id == <id> AND profile_id == <caller's profile>`` after confirming
the caller owns a profile, so foreign and missing rows collapse into the
same response and no existence/ownership information is leaked.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.profile import (
    CandidateProfile,
    ProfileCertification,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
    ProfileSkill,
)
from ..models.resume import Resume
from ..schemas.profile import (
    CertificationIn,
    CertificationOut,
    CertificationPatch,
    Completeness,
    EducationIn,
    EducationOut,
    EducationPatch,
    ExperienceIn,
    ExperienceOut,
    ExperiencePatch,
    PreferencesUpdate,
    ProfileBasicsUpdate,
    ProfileOut,
    ProjectIn,
    ProjectOut,
    ProjectPatch,
    SkillFromResumeIn,
    SkillIn,
    SkillOut,
    SkillPatch,
    SkillSuggestionOut,
    merge_patch,
)
from ..services.auth import get_current_user_id
from ..services.completeness import compute_completeness
from ..utils.text import normalize_skill_name


router = APIRouter(prefix="/profile", tags=["Candidate Profile"])

# Uniform message for item-level 404s (see module docstring).
_ITEM_NOT_FOUND = "Not found."
# Message for parent/list reads when the caller has no profile yet.
_PROFILE_NOT_FOUND = "Profile not found."
# Duplicate skill (unique per profile on the normalized name).
_SKILL_DUPLICATE = "A skill with this name already exists."
# A resume the caller does not own (or that does not exist).
_RESUME_NOT_FOUND = "Resume not found for this user."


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


def _owned_item_or_404(db: Session, profile, model, item_id: int):
    """Return an item only if it belongs to ``profile``; else 404.

    Callers that first resolve ``profile`` via ``_require_profile`` get the
    required uniform 404 across no-profile / missing / deleted / foreign.
    """

    item = db.scalar(
        select(model).where(model.id == item_id, model.profile_id == profile.id)
    )
    if item is None:
        raise HTTPException(status_code=404, detail=_ITEM_NOT_FOUND)
    return item


def _profile_or_404_for_item(db: Session, user_id: int) -> CandidateProfile:
    """Resolve the profile for an item operation, using the uniform 404.

    Unlike :func:`_require_profile`, a missing profile here yields the same
    ``_ITEM_NOT_FOUND`` message as a missing item, so PATCH/DELETE never
    reveal whether the caller has a profile.
    """

    profile = _get_profile(db, user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=_ITEM_NOT_FOUND)
    return profile


def _to_profile_out(profile: CandidateProfile) -> ProfileOut:
    out = ProfileOut.model_validate(profile)
    out.completeness = compute_completeness(profile)
    return out


def _apply_model(row, values: dict) -> None:
    """Copy validated create-model fields onto an ORM row."""

    for field, value in values.items():
        setattr(row, field, value)


# ---------------------------------------------------------------------
# Profile (parent) + completeness
# ---------------------------------------------------------------------

@router.get("", response_model=ProfileOut)
def get_profile(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _require_profile(db, user_id)
    return _to_profile_out(profile)


@router.get("/completeness", response_model=Completeness)
def get_completeness(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _require_profile(db, user_id)
    return compute_completeness(profile)


@router.put("/basics", response_model=ProfileOut)
def put_basics(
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


@router.put("/preferences", response_model=ProfileOut)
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
# Education
# ---------------------------------------------------------------------

@router.get("/education", response_model=list[EducationOut])
def list_education(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _require_profile(db, user_id)
    return list(profile.education)


@router.post("/education", response_model=EducationOut, status_code=status.HTTP_201_CREATED)
def create_education(
    body: EducationIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    row = ProfileEducation(profile_id=profile.id, **body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/education/{item_id}", response_model=EducationOut)
def get_education(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    return _owned_item_or_404(db, profile, ProfileEducation, item_id)


@router.patch("/education/{item_id}", response_model=EducationOut)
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
    db.commit()
    db.refresh(row)
    return row


@router.delete("/education/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_education(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileEducation, item_id)
    db.delete(row)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------

@router.get("/experience", response_model=list[ExperienceOut])
def list_experience(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _require_profile(db, user_id)
    return list(profile.experience)


@router.post("/experience", response_model=ExperienceOut, status_code=status.HTTP_201_CREATED)
def create_experience(
    body: ExperienceIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    row = ProfileExperience(profile_id=profile.id, **body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/experience/{item_id}", response_model=ExperienceOut)
def get_experience(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    return _owned_item_or_404(db, profile, ProfileExperience, item_id)


@router.patch("/experience/{item_id}", response_model=ExperienceOut)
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
    db.commit()
    db.refresh(row)
    return row


@router.delete("/experience/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_experience(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileExperience, item_id)
    db.delete(row)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------

@router.get("/skills", response_model=list[SkillOut])
def list_skills(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _require_profile(db, user_id)
    return list(profile.skills)


def _existing_skill(db: Session, profile_id: int, normalized: str) -> ProfileSkill | None:
    return db.scalar(
        select(ProfileSkill).where(
            ProfileSkill.profile_id == profile_id,
            ProfileSkill.normalized_name == normalized,
        )
    )


@router.post("/skills", response_model=SkillOut, status_code=status.HTTP_201_CREATED)
def create_skill(
    body: SkillIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    if _existing_skill(db, profile.id, normalize_skill_name(body.name)):
        raise HTTPException(status_code=409, detail=_SKILL_DUPLICATE)
    row = ProfileSkill(
        profile_id=profile.id,
        name=body.name,
        category=body.category.value,
        proficiency=body.proficiency.value if body.proficiency else None,
        source="candidate",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/skills/suggestions", response_model=list[SkillSuggestionOut])
def skill_suggestions(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    """Resume-derived skill suggestions not yet in the profile.

    Read-only; never auto-stored. Does not require an existing profile --
    it only inspects the caller's resumes. Existing profile skills (by
    normalized name) are excluded.
    """

    profile = _get_profile(db, user_id)
    taken = {
        s.normalized_name for s in (profile.skills if profile else [])
    }

    suggestions: list[SkillSuggestionOut] = []
    seen: set[str] = set()
    resumes = db.scalars(
        select(Resume).where(Resume.user_id == user_id).order_by(Resume.uploaded_at.desc())
    ).all()
    for resume in resumes:
        for name in resume.skills or []:
            normalized = normalize_skill_name(name)
            if not normalized or normalized in taken or normalized in seen:
                continue
            seen.add(normalized)
            suggestions.append(
                SkillSuggestionOut(name=name, resume_id=resume.id)
            )
    return suggestions


@router.post("/skills/from-resume", response_model=list[SkillOut], status_code=status.HTTP_201_CREATED)
def confirm_skills_from_resume(
    body: SkillFromResumeIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    resume = db.scalar(
        select(Resume).where(Resume.id == body.resume_id, Resume.user_id == user_id)
    )
    if resume is None:
        raise HTTPException(status_code=404, detail=_RESUME_NOT_FOUND)

    profile = _get_or_create_profile(db, user_id)
    created: list[ProfileSkill] = []
    for name in body.skills:
        normalized = normalize_skill_name(name)
        if _existing_skill(db, profile.id, normalized):
            continue  # idempotent: already confirmed / present
        row = ProfileSkill(
            profile_id=profile.id,
            name=name,
            category=body.category.value,
            source="resume_confirmed",
            source_resume_id=resume.id,
        )
        db.add(row)
        created.append(row)

    db.commit()
    for row in created:
        db.refresh(row)
    return created


@router.get("/skills/{item_id}", response_model=SkillOut)
def get_skill(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    return _owned_item_or_404(db, profile, ProfileSkill, item_id)


@router.patch("/skills/{item_id}", response_model=SkillOut)
def update_skill(
    item_id: int,
    body: SkillPatch,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileSkill, item_id)
    validated = merge_patch(body, {f: getattr(row, f) for f in SkillIn.model_fields})

    final_name = validated.name
    clash = db.scalar(
        select(ProfileSkill).where(
            ProfileSkill.profile_id == profile.id,
            ProfileSkill.normalized_name == normalize_skill_name(final_name),
            ProfileSkill.id != row.id,
        )
    )
    if clash is not None:
        raise HTTPException(status_code=409, detail=_SKILL_DUPLICATE)

    row.name = final_name  # validator recomputes normalized_name
    row.category = validated.category.value
    row.proficiency = validated.proficiency.value if validated.proficiency else None
    db.commit()
    db.refresh(row)
    return row


@router.delete("/skills/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_skill(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileSkill, item_id)
    db.delete(row)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------

@router.get("/projects", response_model=list[ProjectOut])
def list_projects(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _require_profile(db, user_id)
    return list(profile.projects)


@router.post("/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    row = ProfileProject(profile_id=profile.id, **body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/projects/{item_id}", response_model=ProjectOut)
def get_project(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    return _owned_item_or_404(db, profile, ProfileProject, item_id)


@router.patch("/projects/{item_id}", response_model=ProjectOut)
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
    db.commit()
    db.refresh(row)
    return row


@router.delete("/projects/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileProject, item_id)
    db.delete(row)
    db.commit()
    return None


# ---------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------

@router.get("/certifications", response_model=list[CertificationOut])
def list_certifications(user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _require_profile(db, user_id)
    return list(profile.certifications)


@router.post("/certifications", response_model=CertificationOut, status_code=status.HTTP_201_CREATED)
def create_certification(
    body: CertificationIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, user_id)
    row = ProfileCertification(profile_id=profile.id, **body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/certifications/{item_id}", response_model=CertificationOut)
def get_certification(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    return _owned_item_or_404(db, profile, ProfileCertification, item_id)


@router.patch("/certifications/{item_id}", response_model=CertificationOut)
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
    db.commit()
    db.refresh(row)
    return row


@router.delete("/certifications/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_certification(item_id: int, user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    profile = _profile_or_404_for_item(db, user_id)
    row = _owned_item_or_404(db, profile, ProfileCertification, item_id)
    db.delete(row)
    db.commit()
    return None
