"""Learning-recommendations API (Phase 4).

Consumes a list of skills (in practice, the ``missing_skills`` returned
by the skill-gap analysis) and returns one recommendation per unique
normalized skill: the project-curated first-party resource when one
exists, otherwise a clearly-labelled general-guidance entry without an
invented link. The mapping is static, deterministic and offline; no
third-party resource metadata (prices, ratings, durations) is ever
returned.
"""

from fastapi import APIRouter, Depends

from ..schemas.skill_gap import RecommendationsIn, RecommendationsOut
from ..services.auth import get_current_user_id, require_candidate
from ..services.learning import build_recommendations
from fastapi import HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..database.connection import get_db
from ..models.profile import CandidateProfile
from ..models.resume import Resume
from ..models.matched_job import MatchedJob
from ..schemas.course_catalog import CatalogQuery
from ..services.course_catalog import recommend
from ..data.course_catalog import CATALOG


router = APIRouter(
    prefix="/learning",
    tags=["Learning"],
    dependencies=[Depends(require_candidate)],
)


@router.post("/recommendations", response_model=RecommendationsOut)
def get_learning_recommendations(
    body: RecommendationsIn,
    user_id: int = Depends(get_current_user_id),
):
    """Recommend learning resources for the given missing skills."""

    recommendations = build_recommendations(body.skills)

    return {
        "skill_count": len(recommendations),
        "recommendations": recommendations,
    }


@router.get("/catalog/options")
def catalog_options():
    return {"providers": sorted({r["provider"] for r in CATALOG}),
            "skills": sorted({s for r in CATALOG for s in r["skills"]})}


@router.post("/catalog")
def discover(body: CatalogQuery, response: Response,
             user_id: int = Depends(get_current_user_id), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))
    known = [s.name for s in profile.skills] if profile else []
    if body.resume_id is not None:
        resume = db.scalar(select(Resume).where(Resume.id == body.resume_id, Resume.user_id == user_id))
        if resume is None:
            raise HTTPException(404, "Resume not found.")
        known.extend(resume.skills or [])
    if body.external_job_id:
        if body.resume_id is None:
            raise HTTPException(422, "Select a resume for the matched job.")
        job = db.scalar(select(MatchedJob).where(MatchedJob.user_id == user_id,
                        MatchedJob.resume_id == body.resume_id, MatchedJob.external_id == body.external_job_id))
        if job is None:
            raise HTTPException(404, "Matched job not found.")
        body = body.model_copy(update={"job_description": job.description, "target_role": body.target_role or job.title})
    return recommend(body, known, profile.preferred_roles if profile else [])
