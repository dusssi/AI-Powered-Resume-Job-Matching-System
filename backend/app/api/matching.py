import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.resume import Resume
from ..jobs.live_job_search import search_live_jobs
from ..jobs.query_builder import build_job_query
from ..services.auth import get_current_user_id


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/jobs",
    tags=["Job Matching"],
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
        search_query = build_job_query(
            resume.extracted_text
        )

        # Search and rank live jobs
        results = search_live_jobs(
            resume_text=resume.extracted_text,
            top_k=top_k,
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

    except Exception:
        logger.exception(
            "Job matching failed for resume %s (user %s)",
            resume_id,
            user_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Job matching failed. Please try again later.",
        )