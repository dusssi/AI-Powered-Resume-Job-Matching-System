"""Recruiter API (FR-12, FR-13, FR-14, FR-15).

Every route here is restricted to authenticated users whose
authoritative database role is ``recruiter`` (see
``services.auth.require_recruiter``); candidates are rejected
with ``403`` regardless of any frontend state.

Blind hiring
------------
A job posting's ``is_blind`` flag masks candidate direct
identifiers (name, contact details, location and profile
links) in every candidate-facing response for that job.
Job-relevant qualifications -- headline, skills, experience,
education, projects and certifications -- remain visible.
Raw resume text is withheld in blind mode because it usually
contains the candidate's name and contact details; the parsed
skills and structured profile remain available. Turning the
flag off is the explicit, auditable action that reveals
identifiers.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai.embedding_service import generate_embedding
from ..database.connection import get_db
from ..models.profile import CandidateProfile
from ..models.recruiter import (
    JobPosting,
    SHORTLIST_NEW,
    SHORTLIST_STATUSES,
    Shortlist,
)
from ..models.resume import Resume
from ..models.resume_version import ResumeVersion
from ..models.user import ROLE_CANDIDATE, User
from ..schemas.recruiter import (
    CandidateDetailOut,
    CandidateSummaryOut,
    JobPostingIn,
    JobPostingOut,
    JobPostingPatch,
    RankedCandidateOut,
    ShortlistIn,
    ShortlistOut,
)
from ..services.auth import (
    get_current_user,
    require_recruiter,
)
from ..services.recruiter import (
    build_ranking_explanation,
    filter_candidates,
    rank_candidates,
)
from ..utils.text import normalize_skill_name


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/recruiter",
    tags=["Recruiter"],
    dependencies=[Depends(require_recruiter)],
)

_NO_STORE_FIELDS = (
    "name",
    "email",
    "phone",
    "linkedin_url",
    "portfolio_url",
    "github_url",
    "current_city",
    "current_state",
    "current_country",
    # Ranked results flatten the location into one field, so it needs
    # the same treatment as the structured city/state/country values.
    "current_location",
)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


# ---------------------------------------------------------------------
# Candidate assembly (shared by directory, ranking and detail)
# ---------------------------------------------------------------------

def _candidate_summaries(db: Session) -> list[dict]:
    """Load every candidate with their profile and resumes."""

    users = db.scalars(
        select(User).where(User.role == ROLE_CANDIDATE)
    ).all()

    summaries: list[dict] = []

    for user in users:
        profile = db.scalar(
            select(CandidateProfile).where(
                CandidateProfile.user_id == user.id
            )
        )
        resumes = db.scalars(
            select(Resume)
            .where(Resume.user_id == user.id)
            .order_by(Resume.uploaded_at.desc())
        ).all()
        latest = resumes[0] if resumes else None

        skills: set[str] = set()

        if profile is not None:
            for skill in profile.skills:
                skills.add(skill.name)

        for resume in resumes:
            for skill in (resume.skills or []):
                skills.add(skill)

        summaries.append(
            {
                "user_id": user.id,
                "name": user.name,
                "email": user.email,
                "phone": profile.phone if profile else None,
                "headline": profile.headline if profile else None,
                "professional_summary": (
                    profile.professional_summary if profile else None
                ),
                "current_city": profile.current_city if profile else None,
                "current_state": profile.current_state if profile else None,
                "current_country": (
                    profile.current_country if profile else None
                ),
                "linkedin_url": profile.linkedin_url if profile else None,
                "portfolio_url": profile.portfolio_url if profile else None,
                "github_url": profile.github_url if profile else None,
                "experience_level": (
                    profile.experience_level if profile else None
                ),
                "total_experience_years": (
                    float(profile.total_experience_years)
                    if profile is not None
                    and profile.total_experience_years is not None
                    else None
                ),
                "preferred_domains_text": ",".join(
                    profile.preferred_domains or []
                )
                if profile
                else "",
                "skills": sorted(skills),
                "resume_text": (
                    latest.extracted_text if latest else ""
                ),
                "resume_id": latest.id if latest else None,
                "resume_count": len(resumes),
                # Structured collections for the detail view.
                "education": _collection(profile, "education"),
                "experience": _collection(profile, "experience"),
                "projects": _collection(profile, "projects"),
                "certifications": _collection(profile, "certifications"),
            }
        )

    return summaries


def _collection(profile, name):
    if profile is None:
        return []
    return [
        _public_child(row)
        for row in getattr(profile, name)
    ]


def _public_child(row) -> dict:
    """A profile sub-record as a plain dict."""

    return {
        column: getattr(row, column)
        for column in row.__table__.columns.keys()
        if column not in ("profile_id",)
    }


def _apply_blind(data: dict, blind: bool) -> dict:
    """Mask direct identifiers when blind hiring is active."""

    if not blind:
        return data

    masked = dict(data)

    for field in _NO_STORE_FIELDS:
        if field in masked:
            masked[field] = None

    masked["name"] = "Hidden candidate"

    # Raw resume text is withheld in blind mode (it usually
    # contains the candidate's name and contact details).
    masked.pop("resume_text", None)

    # Resume filenames frequently contain the candidate's name, so the
    # metadata list keeps only neutral facts (id, upload time, parsed
    # skills and size) while the filename is removed entirely.
    resumes = masked.get("resumes")
    if isinstance(resumes, list):
        masked["resumes"] = [
            {**resume, "filename": None}
            if isinstance(resume, dict)
            else resume
            for resume in resumes
        ]

    return masked


def _get_owned_posting(db: Session, recruiter_id: int, posting_id: int):
    posting = db.scalar(
        select(JobPosting).where(
            JobPosting.id == posting_id,
            JobPosting.recruiter_id == recruiter_id,
        )
    )

    if posting is None:
        raise HTTPException(
            status_code=404,
            detail="Job posting not found.",
        )

    return posting


# ---------------------------------------------------------------------
# Job postings (recruiter-owned)
# ---------------------------------------------------------------------

@router.get("/jobs", response_model=list[JobPostingOut])
def list_job_postings(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    postings = db.scalars(
        select(JobPosting)
        .where(JobPosting.recruiter_id == user.id)
        .order_by(JobPosting.created_at.desc())
    ).all()

    return [_posting_out(p) for p in postings]


@router.post(
    "/jobs",
    response_model=JobPostingOut,
    status_code=status.HTTP_201_CREATED,
)
def create_job_posting(
    body: JobPostingIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posting = JobPosting(
        recruiter_id=user.id,
        **body.model_dump(),
    )

    db.add(posting)
    db.commit()
    db.refresh(posting)

    return _posting_out(posting)


@router.get("/jobs/{posting_id}", response_model=JobPostingOut)
def get_job_posting(
    posting_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _posting_out(
        _get_owned_posting(db, user.id, posting_id)
    )


@router.patch("/jobs/{posting_id}", response_model=JobPostingOut)
def update_job_posting(
    posting_id: int,
    body: JobPostingPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posting = _get_owned_posting(db, user.id, posting_id)

    updates = body.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(posting, field, value)

    db.commit()
    db.refresh(posting)

    return _posting_out(posting)


@router.delete("/jobs/{posting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job_posting(
    posting_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posting = _get_owned_posting(db, user.id, posting_id)

    # Preserve job snapshots referenced by saved resume versions or
    # applications; callers can deactivate the posting instead.
    if db.scalar(
        select(ResumeVersion.id)
        .where(ResumeVersion.job_posting_id == posting.id)
        .limit(1)
    ) is not None:
        raise HTTPException(
            status_code=409,
            detail="This job has saved resume versions or applications and cannot be deleted. Deactivate it instead.",
        )

    db.delete(posting)
    db.commit()

    return None


def _posting_out(posting: JobPosting) -> dict:
    return {
        "id": posting.id,
        "recruiter_id": posting.recruiter_id,
        "title": posting.title,
        "description": posting.description,
        "required_skills": posting.required_skills or [],
        "company": posting.company,
        "location": posting.location,
        "work_mode": posting.work_mode,
        "employment_type": posting.employment_type,
        "is_blind": posting.is_blind,
        "is_active": posting.is_active,
        "created_at": posting.created_at,
        "updated_at": posting.updated_at,
    }


# ---------------------------------------------------------------------
# Candidate directory (search + filters, FR-16)
# ---------------------------------------------------------------------

@router.get("/candidates", response_model=list[CandidateSummaryOut])
def search_candidates(
    q: str | None = Query(default=None, max_length=200),
    skill: str | None = Query(default=None, max_length=80),
    location: str | None = Query(default=None, max_length=200),
    experience_level: str | None = Query(default=None, max_length=30),
    domain: str | None = Query(default=None, max_length=80),
    job_id: int | None = Query(default=None, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # The directory is job-agnostic by default, but when the caller
    # supplies an owned posting its blind-hiring flag applies to the
    # results. Ownership is enforced by _get_owned_posting, so a
    # recruiter cannot learn another recruiter's posting mode.
    posting = (
        _get_owned_posting(db, user.id, job_id)
        if job_id is not None
        else None
    )
    blind = bool(posting is not None and posting.is_blind)

    summaries = _candidate_summaries(db)

    filtered = filter_candidates(
        summaries,
        query=q,
        skill=skill,
        location=location,
        experience_level=experience_level,
        domain=domain,
    )

    return [
        _candidate_summary_out(item, blind=blind)
        for item in filtered
    ]


def _candidate_summary_out(item: dict, *, blind: bool) -> dict:
    data = {
        "user_id": item["user_id"],
        "name": item["name"],
        "headline": item["headline"],
        "current_city": item["current_city"],
        "current_state": item["current_state"],
        "current_country": item["current_country"],
        "experience_level": item["experience_level"],
        "total_experience_years": item["total_experience_years"],
        "skills": item["skills"],
        "resume_count": item["resume_count"],
        "latest_resume_id": item["resume_id"],
    }

    return _apply_blind(data, blind)


# ---------------------------------------------------------------------
# Ranked candidates for one job posting (FR-12, FR-15)
# ---------------------------------------------------------------------

@router.get("/jobs/{posting_id}/candidates")
def rank_candidates_for_job(
    posting_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posting = _get_owned_posting(db, user.id, posting_id)

    summaries = _candidate_summaries(db)

    if not summaries:
        return {
            "job_id": posting.id,
            "job_title": posting.title,
            "is_blind": posting.is_blind,
            "candidate_count": 0,
            "candidates": [],
        }

    ranked = rank_candidates(
        job={
            "title": posting.title,
            "description": posting.description,
            "required_skills": posting.required_skills or [],
        },
        candidates=summaries,
        embed=generate_embedding,
    )

    by_user = {item["user_id"]: item for item in summaries}

    shortlist_states = _shortlist_states(db, posting.id)

    job_skill_count = len(
        {
            normalize_skill_name(skill)
            for skill in (posting.required_skills or [])
            if isinstance(skill, str) and skill.strip()
        }
    )

    candidates = []

    for entry in ranked:
        summary = by_user.get(entry["user_id"])

        if summary is None:
            continue

        candidates.append(
            _ranked_candidate_out(
                entry=entry,
                summary=summary,
                blind=posting.is_blind,
                shortlist_status=shortlist_states.get(
                    entry["user_id"]
                ),
                job_skill_count=job_skill_count,
            )
        )

    return {
        "job_id": posting.id,
        "job_title": posting.title,
        "is_blind": posting.is_blind,
        "candidate_count": len(candidates),
        "candidates": candidates,
    }


def _ranked_candidate_out(
    *, entry, summary, blind: bool, shortlist_status,
    job_skill_count: int,
) -> dict:
    explanation = build_ranking_explanation(
        matched_skills=entry["matched_skills"],
        missing_skills=entry["missing_skills"],
        job_skill_count=job_skill_count,
    )

    data = {
        "user_id": summary["user_id"],
        "name": summary["name"],
        "headline": summary["headline"],
        "match_score": entry["hybrid_score"],
        "semantic_score": entry["semantic_score"],
        "skill_match": entry["skill_match"],
        "matched_skills": entry["matched_skills"],
        "missing_skills": entry["missing_skills"],
        "explanation": explanation,
        "skills": summary["skills"],
        "experience_level": summary["experience_level"],
        "total_experience_years": summary["total_experience_years"],
        "current_location": _location_label(summary),
        "resume_id": summary["resume_id"],
        "shortlist_status": shortlist_status,
    }

    return _apply_blind(data, blind)


def _location_label(summary) -> str | None:
    parts = [
        summary.get("current_city"),
        summary.get("current_state"),
        summary.get("current_country"),
    ]
    parts = [part for part in parts if part]
    return ", ".join(parts) if parts else None


def _shortlist_states(db: Session, posting_id: int) -> dict[int, str]:
    rows = db.scalars(
        select(Shortlist).where(
            Shortlist.job_posting_id == posting_id
        )
    ).all()

    return {row.candidate_user_id: row.status for row in rows}


# ---------------------------------------------------------------------
# Candidate detail (job-scoped so blind hiring applies)
# ---------------------------------------------------------------------

@router.get("/candidates/{candidate_user_id}")
def get_candidate_detail(
    candidate_user_id: int,
    job_id: int = Query(..., ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posting = _get_owned_posting(db, user.id, job_id)

    summaries = _candidate_summaries(db)
    summary = next(
        (
            item
            for item in summaries
            if item["user_id"] == candidate_user_id
        ),
        None,
    )

    if summary is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found.",
        )

    detail = {
        "user_id": summary["user_id"],
        "name": summary["name"],
        "headline": summary["headline"],
        "professional_summary": summary["professional_summary"],
        "current_city": summary["current_city"],
        "current_state": summary["current_state"],
        "current_country": summary["current_country"],
        "phone": summary["phone"],
        "linkedin_url": summary["linkedin_url"],
        "portfolio_url": summary["portfolio_url"],
        "github_url": summary["github_url"],
        "experience_level": summary["experience_level"],
        "total_experience_years": summary["total_experience_years"],
        "skills": summary["skills"],
        "education": summary["education"],
        "experience": summary["experience"],
        "projects": summary["projects"],
        "certifications": summary["certifications"],
        "resumes": _resume_metadata(db, candidate_user_id),
    }

    detail = _apply_blind(detail, posting.is_blind)

    return detail


def _resume_metadata(db: Session, user_id: int) -> list[dict]:
    resumes = db.scalars(
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(Resume.uploaded_at.desc())
    ).all()

    return [
        {
            "resume_id": resume.id,
            "filename": resume.filename,
            "skills": resume.skills or [],
            "extracted_characters": len(
                resume.extracted_text or ""
            ),
            "uploaded_at": resume.uploaded_at,
        }
        for resume in resumes
    ]


# ---------------------------------------------------------------------
# Shortlisting (FR-13)
# ---------------------------------------------------------------------

@router.get("/jobs/{posting_id}/shortlist", response_model=list[ShortlistOut])
def list_shortlist(
    posting_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posting = _get_owned_posting(db, user.id, posting_id)

    rows = db.scalars(
        select(Shortlist)
        .where(Shortlist.job_posting_id == posting_id)
        .order_by(Shortlist.updated_at.desc())
    ).all()

    names = {
        row.id: row.name
        for row in db.scalars(
            select(User).where(User.role == ROLE_CANDIDATE)
        )
    }

    return [
        _shortlist_out(
            row,
            names.get(row.candidate_user_id, "Candidate"),
            blind=posting.is_blind,
        )
        for row in rows
    ]


@router.post(
    "/jobs/{posting_id}/shortlist/{candidate_user_id}",
    response_model=ShortlistOut,
    status_code=status.HTTP_201_CREATED,
)
def upsert_shortlist(
    posting_id: int,
    candidate_user_id: int,
    body: ShortlistIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posting = _get_owned_posting(db, user.id, posting_id)

    candidate = db.scalar(
        select(User).where(
            User.id == candidate_user_id,
            User.role == ROLE_CANDIDATE,
        )
    )

    if candidate is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found.",
        )

    row = db.scalar(
        select(Shortlist).where(
            Shortlist.job_posting_id == posting_id,
            Shortlist.candidate_user_id == candidate_user_id,
        )
    )

    if row is None:
        row = Shortlist(
            job_posting_id=posting_id,
            candidate_user_id=candidate_user_id,
            status=body.status,
            note=body.note,
        )
        db.add(row)
    else:
        row.status = body.status
        row.note = body.note

    db.commit()
    db.refresh(row)

    return _shortlist_out(
        row,
        candidate.name,
        blind=posting.is_blind,
    )


@router.delete(
    "/jobs/{posting_id}/shortlist/{candidate_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_shortlist(
    posting_id: int,
    candidate_user_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_owned_posting(db, user.id, posting_id)

    row = db.scalar(
        select(Shortlist).where(
            Shortlist.job_posting_id == posting_id,
            Shortlist.candidate_user_id == candidate_user_id,
        )
    )

    if row is not None:
        db.delete(row)
        db.commit()

    return None


def _shortlist_out(
    row: Shortlist,
    candidate_name: str,
    *,
    blind: bool = False,
) -> dict:
    # Blind hiring is job-scoped and must cover the review list too:
    # otherwise the shortlist response would reveal the name hidden by
    # the ranking and detail endpoints for the same posting.
    return {
        "id": row.id,
        "job_posting_id": row.job_posting_id,
        "candidate_user_id": row.candidate_user_id,
        "candidate_name": "Hidden candidate" if blind else candidate_name,
        "status": row.status,
        "note": row.note,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }
