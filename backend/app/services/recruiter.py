"""Recruiter-side pure logic: candidate ranking and search.

This module has no database, HTTP or ML imports. It consumes
already-loaded candidate summaries and a job posting, plus an
injected embedding function, and produces deterministic,
unit-testable rankings. The API layer owns authentication,
authorization, ownership and blind-hiring masking.

Scoring uses the application's locked hybrid formula --
``0.70 x semantic similarity + 0.30 x skill compatibility`` --
reusing the exact weights and skill-matching helper from the
candidate matching pipeline so both sides of the product score
consistently.
"""

import math

from ..ai.matching_service import (
    SEMANTIC_WEIGHT,
    SKILL_WEIGHT,
    calculate_skill_match,
)
from ..utils.text import normalize_skill_name


def cosine_similarity(vector_a, vector_b) -> float:
    """Cosine similarity between two dense vectors.

    Sentence-BERT embeddings are produced normalized, so this
    is effectively the inner product, but the helper stays
    correct for any input and never divides by zero.
    """

    if not vector_a or not vector_b:
        return 0.0

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0

    for a, b in zip(vector_a, vector_b):
        dot += a * b
        norm_a += a * a
        norm_b += b * b

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def _normalized_set(skills) -> set[str]:
    return {
        normalize_skill_name(skill)
        for skill in (skills or [])
        if isinstance(skill, str) and skill.strip()
    }


def score_candidate(
    *,
    job_text: str,
    job_skills,
    candidate_text: str,
    candidate_skills,
    preferred_skills=None,
    embed,
) -> dict:
    """Score one candidate against one job posting.

    ``embed`` maps text to a dense vector. Empty text on either
    side yields a zero semantic score rather than an error, so
    candidates without a resume or jobs without a description
    are handled honestly instead of crashing.
    """

    job_skills_list = [
        skill for skill in (job_skills or [])
        if isinstance(skill, str) and skill.strip()
    ]
    candidate_skills_list = [
        skill for skill in (candidate_skills or [])
        if isinstance(skill, str) and skill.strip()
    ]

    # Semantic component (70%).
    if job_text.strip() and candidate_text.strip():
        semantic = cosine_similarity(
            embed(job_text),
            embed(candidate_text),
        )
    else:
        semantic = 0.0

    # Skill component (30%).
    skill = calculate_skill_match(
        candidate_skills_list,
        job_skills_list,
    )

    hybrid = (
        SEMANTIC_WEIGHT * semantic
        + SKILL_WEIGHT * skill
    )

    candidate_set = _normalized_set(candidate_skills_list)
    job_set = _normalized_set(job_skills_list)
    preferred_set = _normalized_set(preferred_skills or [])

    matched = sorted(candidate_set & job_set)
    missing = sorted(job_set - candidate_set)

    return {
        "semantic_score": round(semantic, 4),
        "skill_match": round(skill, 4),
        "hybrid_score": round(hybrid, 4),
        "matched_skills": matched,
        "missing_skills": missing,
        "matched_preferred_skills": sorted(candidate_set & preferred_set),
        "missing_preferred_skills": sorted(preferred_set - candidate_set),
    }


def rank_candidates(job, candidates, embed) -> list[dict]:
    """Rank candidate summaries against a job posting.

    ``job`` is a dict with ``title``, ``description`` and
    ``required_skills``. ``candidates`` is a list of dicts with
    ``user_id`` and, optionally, ``resume_text`` and ``skills``.
    The returned list is sorted by the hybrid score, descending,
    and each entry carries the scoring evidence.
    """

    job_text = (
        f"{job.get('title', '')}\n{job.get('description', '')}"
    ).strip()
    job_skills = job.get("required_skills") or []
    preferred_skills = job.get("preferred_skills") or []

    ranked = []

    for candidate in candidates:
        resume_text = candidate.get("resume_text") or ""
        headline = candidate.get("headline") or ""
        # Fall back to the profile headline when no resume text
        # exists so the candidate is still scored (lower quality,
        # honestly reflected by a near-zero semantic score).
        candidate_text = resume_text.strip() or headline.strip()

        scores = score_candidate(
            job_text=job_text,
            job_skills=job_skills,
            candidate_text=candidate_text,
            candidate_skills=candidate.get("skills") or [],
            preferred_skills=preferred_skills,
            embed=embed,
        )

        entry = {
            "user_id": candidate.get("user_id"),
            **scores,
        }
        ranked.append(entry)

    ranked.sort(
        key=lambda item: item["hybrid_score"],
        reverse=True,
    )

    return ranked


def build_ranking_explanation(
    *,
    matched_skills,
    missing_skills,
    job_skill_count: int,
    matched_preferred_skills=None,
    missing_preferred_skills=None,
) -> str:
    """Human-readable evidence for one candidate's score.

    The text only claims what was actually compared: the
    detected job skills and the candidate's demonstrated
    skills. It never asserts a hiring probability.
    """

    matched = matched_skills or []
    missing = missing_skills or []

    parts = []

    if job_skill_count == 0:
        parts.append(
            "No recognized technical skills were detected in this job "
            "posting. No required skills were listed, so preferred skills "
            "do not count as mandatory requirements. The skill compatibility "
            "component remains based on required skills only."
        )
    elif matched:
        shown = ", ".join(matched[:5])
        more = len(matched) - 5
        parts.append(
            f"{len(matched)} of {job_skill_count} detected job "
            f"skills match the candidate's demonstrated skills "
            f"({shown}{', …' if more > 0 else ''})."
        )
    else:
        parts.append(
            "None of the detected job skills were found in the "
            "candidate's resume or profile."
        )

    if missing:
        shown = ", ".join(missing[:5])
        more = len(missing) - 5
        parts.append(
            f"{len(missing)} required skill(s) were not detected "
            f"for this candidate ({shown}{', …' if more > 0 else ''})."
        )

    parts.append(
        "The final score combines semantic similarity (70%) and "
        "skill compatibility (30%); it is decision support for "
        "human review, not a hiring recommendation."
    )

    preferred = matched_preferred_skills or []
    if preferred:
        parts.append(
            "Preferred skills found in the submitted resume: "
            + ", ".join(preferred[:5])
            + ". Preferred skills are informational and do not affect the 70/30 score."
        )
    missing_preferred = missing_preferred_skills or []
    if missing_preferred:
        parts.append(
            "Preferred skills not detected in the submitted resume: "
            + ", ".join(missing_preferred[:5])
            + ". These are optional and do not affect the 70/30 score."
        )
    return " ".join(parts)


def filter_candidates(
    candidates,
    *,
    query: str | None = None,
    skill: str | None = None,
    location: str | None = None,
    experience_level: str | None = None,
    domain: str | None = None,
) -> list[dict]:
    """Filter candidate summaries on supported fields only.

    Every filter is optional; an empty or blank filter value is
    ignored so the directory lists all candidates by default.
    Text matching is case-insensitive and matches against the
    name, headline, city/state/country and skills.
    """

    def _clean(value) -> str:
        return str(value or "").strip().casefold()

    query_term = _clean(query)
    skill_term = _clean(skill)
    location_term = _clean(location)
    experience_term = _clean(experience_level)
    domain_term = _clean(domain)

    filtered = []

    for candidate in candidates:
        if query_term:
            haystack = " ".join(
                _clean(candidate.get(field))
                for field in (
                    "name",
                    "headline",
                    "current_city",
                    "current_state",
                    "current_country",
                )
            )
            haystack += " " + " ".join(
                _clean(skill)
                for skill in (candidate.get("skills") or [])
            )
            if query_term not in haystack:
                continue

        if skill_term:
            candidate_skills = {
                _clean(skill)
                for skill in (candidate.get("skills") or [])
            }
            if not any(
                skill_term in candidate_skill
                for candidate_skill in candidate_skills
            ):
                continue

        if location_term:
            location_text = " ".join(
                _clean(candidate.get(field))
                for field in (
                    "current_city",
                    "current_state",
                    "current_country",
                )
            )
            if location_term not in location_text:
                continue

        if experience_term and _clean(
            candidate.get("experience_level")
        ) != experience_term:
            continue

        if domain_term and domain_term not in (
            _clean(candidate.get("preferred_domains_text"))
        ):
            continue

        filtered.append(candidate)

    return filtered
