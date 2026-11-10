"""Recruiter API (FR-12, FR-13, FR-14, FR-15).

Every route here is restricted to authenticated users whose
authoritative database role is ``recruiter`` (see
``services.auth.require_recruiter``); candidates are rejected
with ``403`` regardless of any frontend state.

Blind hiring
------------
A job posting's ``is_blind`` flag masks candidate direct
identifiers (name, contact details, location and profile
links) in every candidate-facing response for that job. Candidate
discovery is limited to candidates with an approved application for
the exact posting and uses only the resume version submitted for it.
Blind review exposes extracted skills, but withholds submitted resume
content. Name and location searches are rejected for blind postings.
"""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..ai.embedding_service import generate_embedding
from ..ai.skill_extractor import extract_skills
from ..database.connection import get_db
from ..models.application import (
    APPLICATION_RECRUITER_VISIBLE_STATUSES,
    Application,
)
from ..models.profile import CandidateProfile
from ..models.recruiter import (
    JobPosting,
    Shortlist,
)
from ..models.resume_version import ResumeVersion
from ..models.user import ROLE_CANDIDATE, User
from ..schemas.recruiter import (
    CandidateSummaryOut,
    JobPostingIn,
    JobPostingOut,
    JobPostingPatch,
    RankedCandidateOut,
    ShortlistIn,
    ShortlistOut,
    RecruiterActivityOut,
)
from ..services.auth import (
    get_current_user,
    require_recruiter,
)
from ..services.resume_export import resume_content_text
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
    "user_id",
    "candidate_user_id",
    "resume_id",
    "latest_resume_id",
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
    "professional_summary",
    "experience_level",
    "total_experience_years",
)


# ---------------------------------------------------------------------
# Candidate assembly (shared by directory, ranking and detail)
# ---------------------------------------------------------------------

def _eligible_application_rows(db: Session, posting_id: int):
    """Return exact-posting applications with an approved version."""

    return db.execute(
        select(Application, User, ResumeVersion)
        .join(User, User.id == Application.user_id)
        .join(
            ResumeVersion,
            (ResumeVersion.id == Application.resume_version_id)
            & (ResumeVersion.user_id == Application.user_id)
            & (ResumeVersion.job_target_key == Application.job_target_key),
        )
        .where(
            Application.job_posting_id == posting_id,
            Application.status.in_(APPLICATION_RECRUITER_VISIBLE_STATUSES),
            ResumeVersion.approval_status == "approved",
            ResumeVersion.approved_at.is_not(None),
            User.role == ROLE_CANDIDATE,
        )
        .order_by(Application.submitted_at.desc(), Application.id.desc())
    ).all()


def _candidate_summaries(db: Session, posting_id: int) -> list[dict]:
    """Build summaries only from versions submitted for this posting."""

    summaries: list[dict] = []

    for application, user, version in _eligible_application_rows(
        db, posting_id
    ):
        resume_text = resume_content_text(version.content or {})

        summaries.append(
            {
                "user_id": user.id,
                "name": user.name,
                "headline": None,
                "professional_summary": None,
                "phone": None,
                "current_city": None,
                "current_state": None,
                "current_country": None,
                "linkedin_url": None,
                "portfolio_url": None,
                "github_url": None,
                "experience_level": None,
                "total_experience_years": None,
                "preferred_domains_text": "",
                "skills": extract_skills(resume_text),
                "resume_text": resume_text,
                "resume_id": version.id,
                "resume_count": 1,
                "education": [],
                "experience": [],
                "projects": [],
                "certifications": [],
                "application": application,
                "resume_version": version,
                "candidate_ref": application.blind_reference,
            }
        )

    return summaries


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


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
            {
                **resume,
                "filename": None,
                "resume_id": None,
                "id": None,
                "user_id": None,
            }
            if isinstance(resume, dict)
            else resume
            for resume in resumes
        ]

    submitted_resume = masked.get("submitted_resume")
    if isinstance(submitted_resume, dict):
        masked["submitted_resume"] = {
            **submitted_resume,
            "content": {
                "redacted": True,
                "message": "Resume content is withheld during blind review.",
            },
        }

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
# Recruiter operational analytics (owned persisted records only)
# ---------------------------------------------------------------------

@router.get("/analytics")
def recruiter_analytics(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return aggregate counts for this recruiter's own persisted records.

    This is an operational snapshot, not a predictive hiring score. Saved-only
    opportunities are excluded from recruiter-visible application totals.
    No candidate identifiers or resume content are returned.
    """
    _no_store(response)
    total_jobs = db.scalar(
        select(func.count(JobPosting.id)).where(JobPosting.recruiter_id == user.id)
    ) or 0
    active_jobs = db.scalar(
        select(func.count(JobPosting.id)).where(
            JobPosting.recruiter_id == user.id,
            JobPosting.is_active.is_(True),
        )
    ) or 0

    application_rows = db.execute(
        select(Application.status, func.count(Application.id))
        .join(JobPosting, Application.job_posting_id == JobPosting.id)
        .where(
            JobPosting.recruiter_id == user.id,
            Application.status.in_(APPLICATION_RECRUITER_VISIBLE_STATUSES),
        )
        .group_by(Application.status)
    ).all()
    applications_by_status = {status: count for status, count in application_rows}
    applications_total = sum(applications_by_status.values())

    shortlist_rows = db.execute(
        select(Shortlist.status, func.count(Shortlist.id))
        .join(JobPosting, Shortlist.job_posting_id == JobPosting.id)
        .where(JobPosting.recruiter_id == user.id)
        .group_by(Shortlist.status)
    ).all()
    shortlist_by_status = {status: count for status, count in shortlist_rows}
    shortlist_total = sum(shortlist_by_status.values())

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "jobs": {"total": int(total_jobs), "active": int(active_jobs)},
        "applications": {
            "total": int(applications_total),
            "by_status": applications_by_status,
        },
        "shortlist": {
            "total": int(shortlist_total),
            "by_status": shortlist_by_status,
        },
        "definitions": {
            "applications": "Persisted applications on this recruiter's postings in recruiter-visible statuses; saved-only and withdrawn records are excluded.",
            "shortlist": "Persisted shortlist review records on this recruiter's postings.",
            "jobs": "Job postings owned by the authenticated recruiter.",
        },
    }


@router.get("/activity", response_model=list[RecruiterActivityOut])
def recruiter_activity(
    response: Response,
    limit: int = Query(default=10, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return recent owned-posting application activity without candidate PII."""
    _no_store(response)
    rows = db.execute(
        select(Application, JobPosting)
        .join(JobPosting, Application.job_posting_id == JobPosting.id)
        .join(
            ResumeVersion,
            (ResumeVersion.id == Application.resume_version_id)
            & (ResumeVersion.user_id == Application.user_id)
            & (ResumeVersion.job_target_key == Application.job_target_key),
        )
        .where(
            JobPosting.recruiter_id == user.id,
            Application.status.in_(APPLICATION_RECRUITER_VISIBLE_STATUSES),
            ResumeVersion.approval_status == "approved",
            ResumeVersion.approved_at.is_not(None),
        )
        .order_by(Application.last_activity_at.desc(), Application.id.desc())
        .limit(limit)
    ).all()

    return [
        {
            "application_id": application.id,
            "job_posting_id": posting.id,
            "job_title": application.job_title,
            # Use only the per-application pseudonymous reference. Never expose
            # candidate names, emails, account IDs or resume content in this feed.
            "candidate_reference": str(application.blind_reference),
            "status": application.status,
            "activity_at": application.last_activity_at,
        }
        for application, posting in rows
    ]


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
    return _posting_out(_get_owned_posting(db, user.id, posting_id))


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
        "preferred_skills": posting.preferred_skills or [],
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
    response: Response,
    q: str | None = Query(default=None, max_length=200),
    skill: str | None = Query(default=None, max_length=80),
    location: str | None = Query(default=None, max_length=200),
    experience_level: str | None = Query(default=None, max_length=30),
    domain: str | None = Query(default=None, max_length=80),
    job_id: int = Query(..., ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _no_store(response)
    posting = _get_owned_posting(db, user.id, job_id)
    blind = posting.is_blind

    if location or experience_level or domain:
        raise HTTPException(
            status_code=422,
            detail=(
                "Location, experience, and domain filters require candidate "
                "profile sharing that is not currently configured."
            ),
        )

    if blind and q:
        raise HTTPException(
            status_code=422,
            detail="Text search is unavailable during blind review.",
        )

    summaries = _candidate_summaries(db, posting.id)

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
        "candidate_ref": item["candidate_ref"] if blind else None,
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
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _no_store(response)
    posting = _get_owned_posting(db, user.id, posting_id)

    summaries = _candidate_summaries(db, posting.id)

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
            "preferred_skills": posting.preferred_skills or [],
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
        matched_preferred_skills=entry["matched_preferred_skills"],
        missing_preferred_skills=entry["missing_preferred_skills"],
    )

    data = {
        "user_id": summary["user_id"],
        "candidate_ref": summary["candidate_ref"] if blind else None,
        "name": summary["name"],
        "headline": summary["headline"],
        "match_score": entry["hybrid_score"],
        "semantic_score": entry["semantic_score"],
        "skill_match": entry["skill_match"],
        "matched_skills": entry["matched_skills"],
        "missing_skills": entry["missing_skills"],
        "matched_preferred_skills": entry["matched_preferred_skills"],
        "missing_preferred_skills": entry["missing_preferred_skills"],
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
            Shortlist.job_posting_id == posting_id,
            Shortlist.candidate_user_id.in_(
                select(Application.user_id)
                .join(
                    ResumeVersion,
                    (ResumeVersion.id == Application.resume_version_id)
                    & (ResumeVersion.user_id == Application.user_id)
                    & (ResumeVersion.job_target_key == Application.job_target_key),
                )
                .where(
                    Application.job_posting_id == posting_id,
                    Application.status.in_(APPLICATION_RECRUITER_VISIBLE_STATUSES),
                    ResumeVersion.approval_status == "approved",
                    ResumeVersion.approved_at.is_not(None),
                )
            ),
        )
    ).all()

    return {row.candidate_user_id: row.status for row in rows}


# ---------------------------------------------------------------------
# Candidate detail (job-scoped so blind hiring applies)
# ---------------------------------------------------------------------

@router.get("/candidates/{candidate_identifier}")
def get_candidate_detail(
    candidate_identifier: str,
    response: Response,
    job_id: int = Query(..., ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _no_store(response)
    posting = _get_owned_posting(db, user.id, job_id)

    summaries = _candidate_summaries(db, posting.id)
    if posting.is_blind:
        summary = next(
            (item for item in summaries if item["candidate_ref"] == candidate_identifier),
            None,
        )
    else:
        try:
            candidate_user_id = int(candidate_identifier)
        except ValueError:
            candidate_user_id = -1
        summary = next(
            (item for item in summaries if item["user_id"] == candidate_user_id),
            None,
        )

    if summary is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found.",
        )

    version = summary["resume_version"]
    detail = {
        "candidate_ref": summary["candidate_ref"] if posting.is_blind else None,
        "name": summary["name"],
        "skills": summary["skills"],
        "headline": None,
        "professional_summary": None,
        "current_city": None,
        "current_state": None,
        "current_country": None,
        "phone": None,
        "linkedin_url": None,
        "portfolio_url": None,
        "github_url": None,
        "experience_level": None,
        "total_experience_years": None,
        "education": [],
        "experience": [],
        "projects": [],
        "certifications": [],
        "resumes": [
            {
                "resume_id": None if posting.is_blind else version.id,
                "filename": None,
                "skills": summary["skills"],
                "uploaded_at": summary["application"].submitted_at,
                # Candidate-controlled labels can contain identifying details.
                "variant_name": (
                    "Blind review resume" if posting.is_blind else version.variant_name
                ),
                "version_number": version.version_number,
            }
        ],
        "submitted_resume": {
            # Never expose candidate-authored resume labels in blind review.
            "variant_name": (
                "Blind review resume" if posting.is_blind else version.variant_name
            ),
            "version_number": version.version_number,
            "content": version.content,
        },
        "profile_sharing_enabled": (
            summary["application"].profile_sharing_enabled
            if not posting.is_blind
            else False
        ),
    }

    if detail["profile_sharing_enabled"]:
        profile = db.scalar(
            select(CandidateProfile).where(
                CandidateProfile.user_id == summary["user_id"]
            )
        )
        if profile is not None:
            detail.update(
                {
                    "headline": profile.headline,
                    "professional_summary": profile.professional_summary,
                    "current_city": profile.current_city,
                    "current_state": profile.current_state,
                    "current_country": profile.current_country,
                    "phone": profile.phone,
                    "linkedin_url": profile.linkedin_url,
                    "portfolio_url": profile.portfolio_url,
                    "github_url": profile.github_url,
                }
            )

    detail = _apply_blind(detail, posting.is_blind)

    return detail


# ---------------------------------------------------------------------
# Shortlisting (FR-13)
# ---------------------------------------------------------------------

@router.get("/jobs/{posting_id}/shortlist", response_model=list[ShortlistOut])
def list_shortlist(
    posting_id: int,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _no_store(response)
    posting = _get_owned_posting(db, user.id, posting_id)

    rows = db.execute(
        select(Shortlist, User.name, Application.blind_reference)
        .join(User, User.id == Shortlist.candidate_user_id)
        .join(
            Application,
            (Application.user_id == Shortlist.candidate_user_id)
            & (Application.job_posting_id == Shortlist.job_posting_id),
        )
        .where(Shortlist.job_posting_id == posting_id)
        .where(
            Shortlist.candidate_user_id.in_(
                select(Application.user_id)
                .join(
                    ResumeVersion,
                    (ResumeVersion.id == Application.resume_version_id)
                    & (ResumeVersion.user_id == Application.user_id)
                    & (ResumeVersion.job_target_key == Application.job_target_key),
                )
                .where(
                    Application.job_posting_id == posting.id,
                    Application.status.in_(APPLICATION_RECRUITER_VISIBLE_STATUSES),
                    ResumeVersion.approval_status == "approved",
                    ResumeVersion.approved_at.is_not(None),
                )
            )
        )
        .order_by(Shortlist.updated_at.desc())
    ).all()

    return [
        _shortlist_out(
            row,
            candidate_name,
            candidate_ref=candidate_ref,
            blind=posting.is_blind,
        )
        for row, candidate_name, candidate_ref in rows
    ]


@router.post(
    "/jobs/{posting_id}/shortlist/{candidate_identifier}",
    response_model=ShortlistOut,
    status_code=status.HTTP_201_CREATED,
)
def upsert_shortlist(
    posting_id: int,
    candidate_identifier: str,
    body: ShortlistIn,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _no_store(response)
    posting = _get_owned_posting(db, user.id, posting_id)

    summaries = _candidate_summaries(db, posting.id)
    if posting.is_blind:
        candidate = next(
            (item for item in summaries if item["candidate_ref"] == candidate_identifier),
            None,
        )
    else:
        try:
            candidate_user_id = int(candidate_identifier)
        except ValueError:
            candidate_user_id = -1
        candidate = next(
            (item for item in summaries if item["user_id"] == candidate_user_id),
            None,
        )

    if candidate is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found for an eligible application.",
        )
    candidate_user_id = candidate["user_id"]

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
        candidate["name"],
        candidate_ref=candidate["candidate_ref"],
        blind=posting.is_blind,
    )


@router.delete(
    "/jobs/{posting_id}/shortlist/{candidate_identifier}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_shortlist(
    posting_id: int,
    candidate_identifier: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    posting = _get_owned_posting(db, user.id, posting_id)

    # A shortlist can only be changed while the candidate still has an
    # eligible, approved application for this exact posting. Resolve both
    # blind and non-blind identifiers through the same server-side source
    # used by directory, ranking, detail, and shortlist creation.
    summaries = _candidate_summaries(db, posting.id)
    if posting.is_blind:
        candidate = next(
            (item for item in summaries if item["candidate_ref"] == candidate_identifier),
            None,
        )
    else:
        try:
            candidate_user_id = int(candidate_identifier)
        except ValueError:
            candidate_user_id = -1
        candidate = next(
            (item for item in summaries if item["user_id"] == candidate_user_id),
            None,
        )

    if candidate is None:
        return None

    row = db.scalar(
        select(Shortlist).where(
            Shortlist.job_posting_id == posting_id,
            Shortlist.candidate_user_id == candidate["user_id"],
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
    candidate_ref: str | None = None,
    blind: bool = False,
) -> dict:
    # Blind hiring is job-scoped and must cover the review list too:
    # otherwise the shortlist response would reveal the name hidden by
    # the ranking and detail endpoints for the same posting.
    return {
        "id": row.id,
        "job_posting_id": row.job_posting_id,
        "candidate_user_id": None if blind else row.candidate_user_id,
        "candidate_ref": candidate_ref if blind else None,
        "candidate_name": "Hidden candidate" if blind else candidate_name,
        "status": row.status,
        "note": row.note,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }
