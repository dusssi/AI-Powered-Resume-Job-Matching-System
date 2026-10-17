"""Skill-gap analysis API (Phase 4).

For a resume and one of its previously matched (live) jobs, compare the
candidate's confirmed profile skills with the skills detected in the
job description using the application's existing vocabulary extractor.

Why the job is re-fetched
-------------------------
Matched jobs are **not persisted**: the MVP job-matching pipeline fetches
Adzuna live on every request and returns only references
(``external_id``/title/company/location/url) plus scores. To analyse a
selected job honestly, this endpoint re-derives the *same* search query
the match pipeline derived from the same resume
(``build_job_query``) and re-requests the *same* provider page
(``results_per_page=20``, location ``India``) that
``build_live_job_index`` uses, then locates the job by ``external_id``.

If the provider no longer returns that job, the response says so
(``status="job_unavailable"``) instead of computing an ungrounded gap.
Provider network/configuration failures are reported as ``503`` so they
are never confused with a valid empty result.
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
from ..schemas.skill_gap import SkillGapOut
from ..services.auth import get_current_user_id
from ..services.skill_gap import build_skill_gap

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


@router.get("/skill-gap/{resume_id}", response_model=SkillGapOut)
def analyze_skill_gap(
    resume_id: int,
    job_external_id: str = Query(
        ..., min_length=1, max_length=200, description="Job id from a match result"
    ),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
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

    # Candidate skills come from the confirmed profile skill list only.
    profile = db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == user_id)
    )

    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not found.")

    candidate_skills = [
        (skill.name, skill.normalized_name) for skill in profile.skills
    ]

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

    job_skills = extract_skills(create_job_text(job)) if job is not None else None

    return build_skill_gap(
        resume_id=resume_id,
        user_id=user_id,
        requested_external_id=job_external_id,
        job=job,
        job_skills=job_skills,
        candidate_skills=candidate_skills,
    )
