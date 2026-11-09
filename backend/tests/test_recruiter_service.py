"""Unit tests for the recruiter ranking/search service.

The service is pure: no database, HTTP or ML. The only
external dependency is the injected ``embed`` function, so
the locked 70/30 hybrid formula, skill overlap, explanation
building and directory filtering are all verified
deterministically here.

``sentence_transformers`` is stubbed because
``services.recruiter`` imports ``ai.matching_service``,
which imports ``sentence_transformers.util`` at module load.
"""

import sys
import types

import pytest


def _ensure_module(name, **attrs):
    if name in sys.modules:
        return sys.modules[name]
    try:
        __import__(name)
        return sys.modules[name]
    except Exception:
        module = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(module, key, value)
        sys.modules[name] = module
        return module


_st_util = types.ModuleType("sentence_transformers.util")
_st_util.cos_sim = lambda a, b: [[1.0]]

_ensure_module(
    "sentence_transformers",
    SentenceTransformer=lambda *args, **kwargs: None,
    util=_st_util,
)
sys.modules.setdefault("sentence_transformers.util", _st_util)

from backend.app.services.recruiter import (  # noqa: E402
    build_ranking_explanation,
    cosine_similarity,
    filter_candidates,
    rank_candidates,
    score_candidate,
)


# A deterministic embedder: every text maps to the same
# unit vector, so semantic similarity is always 1.0.
def _unit_embed(_text):
    return [1.0, 0.0, 0.0]


# An embedder whose direction depends on content, so
# semantic similarity is controllable per candidate.
def _directional_embed(text):
    if "python" in text.casefold():
        return [1.0, 0.0]
    return [0.0, 1.0]


# ---------------------------------------------------------------------
# Cosine similarity
# ---------------------------------------------------------------------

def test_cosine_similarity_identical_vectors_is_one():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0


def test_cosine_similarity_orthogonal_is_zero():
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0


def test_cosine_similarity_opposite_is_minus_one():
    assert cosine_similarity([1.0, 0.0], [-1.0, 0.0]) == -1.0


def test_cosine_similarity_handles_empty_vectors():
    assert cosine_similarity([], [1.0]) == 0.0
    assert cosine_similarity([1.0], []) == 0.0
    assert cosine_similarity([], []) == 0.0


def test_cosine_similarity_zero_vector_is_zero():
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0


# ---------------------------------------------------------------------
# The locked hybrid formula (70% semantic + 30% skill)
# ---------------------------------------------------------------------

def test_score_candidate_uses_locked_weights():
    # Semantic = 1.0 (identical direction).
    # Skills: candidate {python, sql} vs job {python, sql, docker}
    #   resume_coverage = 2/2 = 1.0
    #   job_coverage    = 2/3
    #   skill           = (1.0 + 2/3) / 2 = 5/6
    result = score_candidate(
        job_text="Python developer",
        job_skills=["Python", "SQL", "Docker"],
        candidate_text="I use Python",
        candidate_skills=["Python", "SQL"],
        embed=_unit_embed,
    )

    assert result["semantic_score"] == 1.0
    # Scores are rounded to 4 decimals by the service.
    # (Plain abs comparisons are used deliberately: the
    # integration suite installs a minimal numpy stub, and
    # pytest.approx's numpy integration then fails on it.)
    assert abs(result["skill_match"] - 5 / 6) < 1e-3
    # hybrid = 0.7 * 1.0 + 0.3 * (5/6)
    assert abs(result["hybrid_score"] - (0.7 + 0.3 * 5 / 6)) < 1e-3
    assert result["matched_skills"] == ["python", "sql"]
    assert result["missing_skills"] == ["docker"]


def test_score_candidate_empty_text_gives_zero_semantic():
    result = score_candidate(
        job_text="",
        job_skills=["Python"],
        candidate_text="",
        candidate_skills=["Python"],
        embed=_unit_embed,
    )

    assert result["semantic_score"] == 0.0
    # Skill component still computed: perfect overlap.
    assert result["skill_match"] == 1.0
    assert result["hybrid_score"] == 0.3


def test_score_candidate_no_skills_is_zero_skill():
    result = score_candidate(
        job_text="Python developer",
        job_skills=[],
        candidate_text="I use Python",
        candidate_skills=["Python"],
        embed=_unit_embed,
    )

    assert result["semantic_score"] == 1.0
    assert result["skill_match"] == 0.0
    assert result["hybrid_score"] == 0.7


def test_score_candidate_is_bounded():
    result = score_candidate(
        job_text="Python developer",
        job_skills=["Python"],
        candidate_text="I use Python",
        candidate_skills=["Python"],
        embed=_unit_embed,
    )

    for key in ("semantic_score", "skill_match", "hybrid_score"):
        assert 0.0 <= result[key] <= 1.0


# ---------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------

def test_rank_candidates_orders_by_hybrid_desc():
    job = {
        "title": "Python Developer",
        "description": "Build APIs with Python.",
        "required_skills": ["Python"],
    }

    candidates = [
        {
            "user_id": 1,
            "resume_text": "Java developer",
            "skills": ["Java"],
        },
        {
            "user_id": 2,
            "resume_text": "Python developer",
            "skills": ["Python"],
        },
    ]

    ranked = rank_candidates(job, candidates, _directional_embed)

    assert [entry["user_id"] for entry in ranked] == [2, 1]
    # The Python candidate has perfect semantic + skill.
    assert ranked[0]["hybrid_score"] == 1.0


def test_preferred_skills_are_explained_but_do_not_change_required_skill_score():
    candidates = [
        {"user_id": 1, "resume_text": "Python engineer", "skills": ["Python"]}
    ]
    required_only = rank_candidates(
        {"title": "Engineer", "description": "Build systems", "required_skills": ["Python"]},
        candidates,
        _directional_embed,
    )[0]
    with_preferred = rank_candidates(
        {"title": "Engineer", "description": "Build systems", "required_skills": ["Python"], "preferred_skills": ["Docker"]},
        candidates,
        _directional_embed,
    )[0]

    assert with_preferred["hybrid_score"] == required_only["hybrid_score"]
    assert with_preferred["missing_skills"] == []
    assert with_preferred["missing_preferred_skills"] == ["docker"]
    explanation = build_ranking_explanation(
        matched_skills=with_preferred["matched_skills"],
        missing_skills=with_preferred["missing_skills"],
        job_skill_count=1,
        matched_preferred_skills=with_preferred["matched_preferred_skills"],
        missing_preferred_skills=with_preferred["missing_preferred_skills"],
    )
    assert "preferred" in explanation.casefold()
    assert "do not affect" in explanation


def test_rank_candidate_falls_back_to_headline_without_resume():
    job = {
        "title": "Python Developer",
        "description": "Python APIs.",
        "required_skills": ["Python"],
    }

    candidates = [
        {
            "user_id": 9,
            "resume_text": "",
            "headline": "Python developer",
            "skills": ["Python"],
        },
    ]

    ranked = rank_candidates(job, candidates, _directional_embed)

    # Headline text is used, so semantic similarity is 1.0.
    assert ranked[0]["semantic_score"] == 1.0
    assert ranked[0]["matched_skills"] == ["python"]


def test_rank_candidates_empty_candidate_list():
    assert rank_candidates(
        {"title": "T", "description": "D", "required_skills": []},
        [],
        _unit_embed,
    ) == []


# ---------------------------------------------------------------------
# Explanation building
# ---------------------------------------------------------------------

def test_explanation_reports_matched_and_missing():
    text = build_ranking_explanation(
        matched_skills=["python", "sql"],
        missing_skills=["docker"],
        job_skill_count=3,
    )

    assert "2 of 3" in text
    assert "python" in text
    assert "1 required skill" in text
    assert "docker" in text
    # The score must never be presented as a hiring outcome.
    assert "not a hiring recommendation" in text


def test_explanation_when_no_job_skills_detected():
    text = build_ranking_explanation(
        matched_skills=[],
        missing_skills=[],
        job_skill_count=0,
    )

    assert "No recognized technical skills" in text


def test_explanation_when_no_skills_match():
    text = build_ranking_explanation(
        matched_skills=[],
        missing_skills=["python"],
        job_skill_count=1,
    )

    assert "None of the detected job skills" in text


# ---------------------------------------------------------------------
# Directory filtering
# ---------------------------------------------------------------------

def _candidates():
    return [
        {
            "user_id": 1,
            "name": "Aarav Sharma",
            "headline": "Python Developer",
            "current_city": "Bengaluru",
            "current_state": "Karnataka",
            "current_country": "India",
            "experience_level": "mid",
            "skills": ["Python", "FastAPI"],
            "preferred_domains_text": "technology",
        },
        {
            "user_id": 2,
            "name": "Diya Patel",
            "headline": "Data Analyst",
            "current_city": "Pune",
            "current_state": "Maharashtra",
            "current_country": "India",
            "experience_level": "junior",
            "skills": ["SQL", "Power BI"],
            "preferred_domains_text": "data",
        },
    ]


def test_filter_no_filters_returns_all():
    assert len(filter_candidates(_candidates())) == 2


def test_filter_by_query_matches_name_and_skills():
    assert len(filter_candidates(_candidates(), query="aarav")) == 1
    assert len(filter_candidates(_candidates(), query="fastapi")) == 1
    assert len(filter_candidates(_candidates(), query="sql")) == 1


def test_filter_by_skill_is_case_insensitive():
    result = filter_candidates(_candidates(), skill="PYTHON")
    assert [c["user_id"] for c in result] == [1]


def test_filter_by_location():
    result = filter_candidates(_candidates(), location="maharashtra")
    assert [c["user_id"] for c in result] == [2]


def test_filter_by_experience_level():
    result = filter_candidates(_candidates(), experience_level="junior")
    assert [c["user_id"] for c in result] == [2]


def test_filter_by_domain():
    result = filter_candidates(_candidates(), domain="data")
    assert [c["user_id"] for c in result] == [2]


def test_filter_combines_with_and_semantics():
    result = filter_candidates(
        _candidates(), query="developer", skill="python"
    )
    assert [c["user_id"] for c in result] == [1]


def test_filter_blank_values_are_ignored():
    assert len(
        filter_candidates(
            _candidates(), query="  ", skill="", location=None
        )
    ) == 2


def test_filter_no_match_returns_empty():
    assert filter_candidates(_candidates(), query="zzzz") == []
