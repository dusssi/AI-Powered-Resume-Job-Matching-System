from sentence_transformers import util

from ..services.scoring import (  # noqa: F401 - re-exported for existing callers
    FORMULA,
    SEMANTIC_WEIGHT,
    SKILL_WEIGHT,
    calculate_hybrid_score,
)
from .embedding_service import generate_embedding


def calculate_similarity(text1: str, text2: str) -> float:
    """
    Calculate semantic similarity between two texts
    using Sentence-BERT.
    """

    embedding1 = generate_embedding(text1)
    embedding2 = generate_embedding(text2)

    similarity = util.cos_sim(
        embedding1,
        embedding2,
    )

    return float(similarity.item())


def calculate_skill_match(
    resume_skills: list[str],
    required_skills: list[str] | None,
) -> float:
    """
    Calculate a balanced skill compatibility score.

    The score considers both:
    1. How much of the resume skill set matches the job.
    2. How much of the detected job skill set matches the resume.
    """

    if not resume_skills or not required_skills:
        return 0.0

    resume_skill_set = {
        skill.strip().lower()
        for skill in resume_skills
        if skill.strip()
    }

    required_skill_set = {
        skill.strip().lower()
        for skill in required_skills
        if skill.strip()
    }

    if not resume_skill_set or not required_skill_set:
        return 0.0

    matched_skills = resume_skill_set.intersection(
        required_skill_set
    )

    resume_coverage = (
        len(matched_skills) / len(resume_skill_set)
    )

    job_coverage = (
        len(matched_skills) / len(required_skill_set)
    )

    return (resume_coverage + job_coverage) / 2
