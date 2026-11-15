"""Candidate-only ATS-style resume analysis endpoint."""
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.resume import Resume
from ..models.user import User
from ..services.ats_analysis import analyze_resume_against_job
from ..services.auth import require_candidate

router = APIRouter(prefix="/ats", tags=["ATS Analysis"])


class ATSAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_id: int | None = Field(default=None, gt=0)
    resume_text: str | None = Field(default=None, max_length=1_000_000)
    job_description: str = Field(min_length=30, max_length=20_000)

    @model_validator(mode="after")
    def require_one_resume_source(self):
        if (self.resume_id is None) == (self.resume_text is None):
            raise ValueError("Provide exactly one saved resume_id or resume_text.")
        return self


@router.post("/analyze")
def analyze_ats(
    payload: ATSAnalysisRequest,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    resume_text = payload.resume_text or ""
    if payload.resume_id is not None:
        resume = db.scalar(select(Resume).where(
            Resume.id == payload.resume_id,
            Resume.user_id == user.id,
        ))
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found.")
        resume_text = resume.extracted_text or ""
    try:
        result = analyze_resume_against_job(
            resume_text=resume_text,
            job_description=payload.job_description,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        **result,
        "resume_id": payload.resume_id,
        "resume_source": "saved_resume" if payload.resume_id else "pasted_text",
    }
