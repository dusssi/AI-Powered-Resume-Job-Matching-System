"""Learning-recommendation logic (Phase 4).

Consumes the missing skills produced by the skill-gap analysis and
returns, for each unique normalized skill, either the project-curated
first-party resource (official documentation or first-party course) or
a clearly-labelled general-guidance entry with **no** invented link.

The logic is pure and deterministic: no network access, no ML. The
curated data lives separately in ``backend.app.data.
learning_resources``; the curation policy is documented there.
"""

from ..data.learning_resources import CURATED_RESOURCES
from ..services.skills import unique_skills


def _suggestion_for(display: str) -> str:
    return (
        f"No curated learning resource is available for {display} yet. "
        "Look for the official documentation or a structured course on "
        "this topic."
    )


def build_recommendations(skill_names) -> list[dict]:
    """Return one recommendation entry per unique normalized skill.

    ``skill_names`` may be ``None`` and may contain non-strings,
    duplicates and case/whitespace variants (all handled by
    :func:`unique_skills`, first display spelling wins). Each entry has
    exactly the fields of ``RecommendationOut``:

    * ``skill`` / ``normalized_skill`` -- the requested skill
    * ``resource`` -- the curated resource dict, or ``None`` when no
      curated resource exists for the skill
    * ``suggestion`` -- general guidance text, present only when
      ``resource`` is ``None``
    """

    recommendations: list[dict] = []

    for display, normalized in unique_skills(skill_names):
        resource = CURATED_RESOURCES.get(normalized)

        recommendations.append(
            {
                "skill": display,
                "normalized_skill": normalized,
                "resource": resource,
                "suggestion": None if resource is not None else _suggestion_for(display),
            }
        )

    return recommendations
