import logging

import requests
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.resume import Resume
from ..jobs.live_job_search import rank_live_jobs
from ..jobs.query_builder import build_job_query
from ..services.auth import get_current_user_id, require_candidate
from ..services.match_snapshot import save_match_snapshots


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/jobs",
    tags=["Job Matching"],
    dependencies=[Depends(require_candidate)],
)


@router.get("/match/{resume_id}")
def match_resume_to_jobs(
    resume_id: int,
    top_k: int = 5,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    Find the top matching live jobs for the authenticated user's resume.
    """

    # Validate top_k
    if top_k < 1:
        raise HTTPException(
            status_code=400,
            detail="top_k must be at least 1.",
        )

    if top_k > 20:
        raise HTTPException(
            status_code=400,
            detail="top_k cannot be greater than 20.",
        )

    # Find resume belonging to authenticated user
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

    try:
        # Build live-job discovery query
        search_query = build_job_query(resume.extracted_text)

        # Search and rank live jobs. ``rank_live_jobs`` also
        # returns the full normalized provider records so the
        # ranked matches can be snapshotted for offline
        # skill-gap analysis.
        results, jobs = rank_live_jobs(
            resume_text=resume.extracted_text,
            top_k=top_k,
        )

        # Persist snapshots so explanations and skill-gap
        # analysis survive even if the live listings later
        # disappear from the provider. This is an enhancement:
        # a persistence failure must never break the response.
        try:
            save_match_snapshots(
                db,
                user_id=user_id,
                resume_id=resume_id,
                results=results,
                jobs=jobs,
            )
        except Exception:
            db.rollback()
            logger.exception(
                "Failed to persist match snapshots for "
                "resume %s (user %s)",
                resume_id,
                user_id,
            )

        return {
            "resume_id": resume_id,
            "user_id": user_id,
            "search_query": search_query,
            "results_count": len(results),
            "matches": results,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except requests.RequestException as exc:
        # Deliberately log only the exception class, never the
        # exception message or traceback: requests' HTTPError embeds
        # the full provider URL, whose query string carries
        # ADZUNA_APP_ID / ADZUNA_APP_KEY (set in job_fetcher), and
        # those must never reach the logs.
        logger.warning(
            "Job matching: provider request failed for resume %s "
            "(user %s, %s)",
            resume_id,
            user_id,
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=500,
            detail="Job matching failed. Please try again later.",
        )

    except Exception:
        # Non-provider failures (embedding/FAISS pipeline, etc.):
        # tracebacks cannot contain provider URLs or credentials,
        # so full logging is retained for debuggability.
        logger.exception(
            "Job matching failed for resume %s (user %s)",
            resume_id,
            user_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Job matching failed. Please try again later.",
        )
