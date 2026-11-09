"""Skill-gap analysis API (Phase 4 + snapshot resilience).

For a resume and one of its previously matched (live) jobs, compare
the candidate's confirmed profile skills with the skills detected in
the job description using the application's existing vocabulary
extractor.

How the job is located
----------------------
Matched jobs are snapshotted when the match pipeline runs
(``services.match_snapshot``). This endpoint first looks for the
stored snapshot for ``(resume_id, job_external_id)`` and analyses
that exact job text, so a selected job can still be explained even
after the live listing has disappeared from the provider.

Only when no snapshot exists does the endpoint re-derive the same
search query the match pipeline derived from the same resume
(``build_job_query``) and re-request the same provider page
(``results_per_page=20``, location ``India``) that
``build_live_job_index`` uses, then locates the job by
``external_id``.

If the job can be found neither in the snapshot store nor in the
provider's current results, the response is explicitly
``job_unavailable`` with empty matched/missing lists rather than a
computed (and therefore ungrounded) gap. Provider network/
configuration failures are reported as ``503`` so they are never
confused with a valid empty result.
"""

import logging

import requests
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai.skill_extractor import extract_skills
from ..database.connection import get_db
from ..jobs.job_fetcher import fetch_jobs
from ..jobs.job_normalizer import normalize_job
from ..jobs.job_text import create_job_text
from ..jobs.query_builder import build_job_query
from ..models.profile import CandidateProfile
from ..models.resume import Resume
from ..schemas.skill_gap import SkillGapAnalyzeIn, SkillGapOut
from ..services.auth import get_current_user_id
from ..services.match_snapshot import (
    find_job_snapshot,
    snapshot_as_job,
)
from ..services.skill_gap import build_skill_gap
from ..services.skill_gap_persistence import (
    save_skill_gap_analysis,
    skill_gap_analysis_as_dict,
)
from ..models.skill_gap_analysis import SkillGapAnalysis

logger = logging.getLogger(__name__)

# Must mirror the match pipeline (search_live_jobs / build_live_job_index)
# so the same provider page the candidate saw is requested again.
MATCH_PIPELINE_LOCATION = "India"
MATCH_PIPELINE_RESULTS_PER_PAGE = 20

_PROVIDER_UNAVAILABLE = "Job provider is unavailable. Please try again later."


def _no_store(response: Response) -> None:
    """Privacy: the response lists the caller's own profile skills and
    must never be cached (same convention as the profile router)."""

    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/jobs",
    tags=["Skill Gap"],
    dependencies=[Depends(_no_store)],
)


def _find_job(raw_jobs, external_id: str) -> dict | None:
    """Locate the selected job among raw provider entries.

    Non-dict entries (malformed provider payloads) are ignored rather
    than raising, and matching is by the provider's job ``id`` field.
    """

    if not isinstance(raw_jobs, list):
        return None

    for raw in raw_jobs:
        if isinstance(raw, dict) and raw.get("id") == external_id:
            return normalize_job(raw)

    return None


def _job_skills(job: dict | None):
    return extract_skills(create_job_text(job)) if job is not None else None


def _analyze_skill_gap(
    resume_id: int,
    job_external_id: str,
    user_id: int,
    db: Session,
    *,
    persist: bool,
):
    """Analyse the skill gap between the caller's profile and one of
    their matched jobs (see module docstring for grounding rules)."""

    # Ownership: missing and foreign resumes collapse into one 404.
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == user_id,
        )
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found for this user.",
        )

    if not resume.extracted_text:
        raise HTTPException(
            status_code=400,
            detail="Resume does not contain extracted text.",
        )

    # Prefer skills the candidate has confirmed on their profile. Newly
    # registered users may not have a profile yet, so fall back to skills
    # extracted from this user's selected resume instead of failing with
    # "Profile not found". This keeps the analysis grounded in the resume
    # and avoids inventing profile data.
    profile = db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == user_id)
    )

    profile_skills = [
        (skill.name, skill.normalized_name, skill.proficiency)
        for skill in (profile.skills if profile is not None else [])
    ]

    if profile_skills:
        candidate_skills = profile_skills
    else:
        from ..utils.text import normalize_skill_name

        resume_skills = resume.skills or extract_skills(resume.extracted_text)
        candidate_skills = [
            (skill, normalize_skill_name(skill), None)
            for skill in resume_skills
            if isinstance(skill, str) and skill.strip()
        ]

    # Prefer the stored snapshot of the exact job the candidate
    # matched, so the analysis stays available offline. Only when no
    # snapshot exists do we re-request the provider.
    snapshot = find_job_snapshot(
        db, resume_id=resume_id, external_id=job_external_id
    )

    if snapshot is not None:
        job = snapshot_as_job(snapshot)
    else:
        # Re-derive the exact search query the match pipeline used.
        keyword = build_job_query(resume.extracted_text)

        try:
            raw_jobs = fetch_jobs(
                keyword,
                MATCH_PIPELINE_LOCATION,
                MATCH_PIPELINE_RESULTS_PER_PAGE,
            )
        except ValueError:
            # Missing provider credentials: a server configuration problem,
            # distinct from a valid empty result.
            logger.warning(
                "Skill gap analysis: job provider unavailable for resume %s",
                resume_id,
            )
            raise HTTPException(status_code=503, detail=_PROVIDER_UNAVAILABLE)

        except requests.RequestException as exc:
            # Deliberately log only the exception class, never the exception
            # message or traceback: requests' HTTPError embeds the full
            # provider URL, whose query string carries ADZUNA_APP_ID /
            # ADZUNA_APP_KEY credentials (set in job_fetcher), and those
            # must never reach the logs.
            logger.warning(
                "Skill gap analysis: job provider request failed for "
                "resume %s (%s)",
                resume_id,
                type(exc).__name__,
            )
            raise HTTPException(status_code=503, detail=_PROVIDER_UNAVAILABLE)

        job = _find_job(raw_jobs, job_external_id)

    job_skills = _job_skills(job)

    result = build_skill_gap(
        resume_id=resume_id,
        user_id=user_id,
        requested_external_id=job_external_id,
        job=job,
        job_skills=job_skills,
        candidate_skills=candidate_skills,
    )
    # A provider miss is not a new analysis and must not replace a previously
    # grounded snapshot. Successful and explicit no-requirements results are.
    if persist and result["status"] in {"ok", "no_requirements"}:
        row = save_skill_gap_analysis(db, result)
        result["analysis_id"] = row.id
        result["analyzed_at"] = row.updated_at
    return result


@router.get("/skill-gap/{resume_id}", response_model=SkillGapOut)
def analyze_skill_gap(
    resume_id: int,
    job_external_id: str = Query(
        ..., min_length=1, max_length=200, description="Job id from a match result"
    ),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Compute a read-only analysis for backward compatibility."""
    return _analyze_skill_gap(
        resume_id, job_external_id, user_id, db, persist=False
    )


@router.post("/skill-gap/{resume_id}", response_model=SkillGapOut)
def create_skill_gap_analysis(
    resume_id: int,
    body: SkillGapAnalyzeIn,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Compute and persist the latest analysis for this resume/job pair."""
    return _analyze_skill_gap(
        resume_id, body.job_external_id, user_id, db, persist=True
    )


@router.get("/skill-gap/{resume_id}/history", response_model=list[SkillGapOut])
def get_skill_gap_history(
    resume_id: int,
    limit: int = Query(20, ge=1, le=100),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Return the caller's persisted latest analyses for an owned resume."""
    resume = db.scalar(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found for this user.")
    rows = db.scalars(
        select(SkillGapAnalysis)
        .where(
            SkillGapAnalysis.resume_id == resume_id,
            SkillGapAnalysis.user_id == user_id,
        )
        .order_by(SkillGapAnalysis.updated_at.desc(), SkillGapAnalysis.id.desc())
        .limit(limit)
    ).all()
    return [skill_gap_analysis_as_dict(row) for row in rows]
