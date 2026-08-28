from fastapi import APIRouter, HTTPException

from ..ai.search_jobs import search_jobs_for_resume

router = APIRouter(
    prefix="/jobs",
    tags=["Job Matching"],
)


@router.get("/match/{resume_id}")
def match_resume_to_jobs(
    resume_id: int,
    top_k: int = 5,
):
    """
    Find the top matching jobs for a resume using
    Sentence-BERT, FAISS, and hybrid skill matching.
    """

    if top_k < 1:
        raise HTTPException(
            status_code=400,
            detail="top_k must be at least 1.",
        )

    try:
        results = search_jobs_for_resume(
            resume_id=resume_id,
            top_k=top_k,
        )

        return {
            "resume_id": resume_id,
            "matches": results,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )