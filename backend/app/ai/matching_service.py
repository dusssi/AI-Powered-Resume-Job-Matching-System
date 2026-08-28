from sentence_transformers import util

from .embedding_service import generate_embedding


SEMANTIC_WEIGHT = 0.70
SKILL_WEIGHT = 0.30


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
    Calculate the proportion of required job skills
    that are present in the resume.
    """

    if not required_skills:
        return 0.0

    resume_skill_set = {
        skill.strip().lower()
        for skill in resume_skills
    }

    required_skill_set = {
        skill.strip().lower()
        for skill in required_skills
    }

    if not required_skill_set:
        return 0.0

    matched_skills = resume_skill_set.intersection(
        required_skill_set
    )

    return len(matched_skills) / len(required_skill_set)


def calculate_hybrid_score(
    semantic_score: float,
    skill_score: float,
) -> float:
    """
    Combine semantic similarity and skill overlap
    into a single hybrid score.
    """

    return (
        SEMANTIC_WEIGHT * semantic_score
        + SKILL_WEIGHT * skill_score
    )