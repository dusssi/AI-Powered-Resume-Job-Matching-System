"""Candidate-owned deterministic ATS-style resume comparison API."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import User
from ..schemas.resume_version import ResumeDraftRequest
from ..services.auth import require_candidate
from ..services.resume_workflow import (
    build_analysis,
    get_candidate_profile_data,
    get_job_target,
    get_owned_resume,
)


router = APIRouter(
    prefix="/ats",
    tags=["ATS Analysis"],
    dependencies=[Depends(require_candidate)],
)


@router.post("/analyze")
def analyze_selected_job(
    payload: ResumeDraftRequest,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Return deterministic scores using only the caller's resume/profile/job."""

    response.headers["Cache-Control"] = "no-store"
    resume = get_owned_resume(db, user.id, payload.source_resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")
    job = get_job_target(
        db,
        user_id=user.id,
        source_resume_id=resume.id,
        external_job_id=payload.external_job_id,
        job_posting_id=payload.job_posting_id,
        target_mode=payload.target_mode,
        target_role=payload.target_role,
        job_description=payload.job_description,
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Selected job not found.")
    if len(job["description"]) > 100_000:
        raise HTTPException(status_code=413, detail="Job description is too large to analyze.")

    profile = get_candidate_profile_data(db, user.id)
    return {
        "source_resume_id": resume.id,
        "job": {
            "job_posting_id": job["job_posting_id"],
            "external_job_id": job["external_job_id"],
            "title": job["title"],
            "company": job["company"],
            "target_mode": job.get("target_mode"),
        },
        "analysis": build_analysis(resume, profile, job),
    }
