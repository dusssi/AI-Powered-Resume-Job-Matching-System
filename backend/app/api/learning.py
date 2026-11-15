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
