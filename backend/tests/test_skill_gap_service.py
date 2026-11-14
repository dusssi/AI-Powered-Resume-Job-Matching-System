"""Unit tests for the pure skill-gap comparison service (Phase 4).

No database, HTTP or ML imports: ``services.skill_gap`` consumes
already-normalized candidate skills and already-extracted job skills,
so these tests exercise the comparison, the status handling and the
stable response shape directly.
"""

import pytest

from backend.app.services.skill_gap import (
    METHODOLOGY_NOTE,
    REQUIREMENT_SOURCE_DESCRIPTION,
    STATUS_JOB_UNAVAILABLE,
    STATUS_NO_REQUIREMENTS,
    STATUS_OK,
    build_skill_gap,
    clean_candidate_skills,
    clean_job_skills,
    split_skills,
)


JOB = {
    "external_id": "IN-PY-1",
    "title": "Senior Python Developer",
    "company": "TestCo",
    "location": "Delhi",
    "url": "https://jobs.example.test/IN-PY-1",
}

JOB_SKILLS = ["python", "docker", "kubernetes", "sql"]


# ---------------------------------------------------------------------
# clean_* helpers
# ---------------------------------------------------------------------


def test_clean_job_skills_dedupes_sorts_and_drops_garbage():
    assert clean_job_skills(["Docker", "docker", None, 42, " SQL "]) == [
        "docker",
        "sql",
    ]


def test_clean_job_skills_none_and_empty():
    assert clean_job_skills(None) == []
    assert clean_job_skills([]) == []


def test_clean_candidate_skills_drops_blank_and_dedupes():
    assert clean_candidate_skills([("Python", "python"), ("", "python")]) == [
        ("Python", "python")
    ]
    assert clean_candidate_skills(None) == []


# ---------------------------------------------------------------------
# split_skills
# ---------------------------------------------------------------------


def test_split_all_skills_present():
    candidate = [("Python", "python"), ("SQL", "sql")]
    matched, missing = split_skills(candidate, ["python", "sql", "git"])
    assert matched == ["python", "sql"]
    assert missing == ["git"]


def test_split_none_present():
    matched, missing = split_skills([("Java", "java")], JOB_SKILLS)
    assert matched == []
    assert missing == sorted(JOB_SKILLS)


def test_split_empty_candidate():
    matched, missing = split_skills([], JOB_SKILLS)
    assert matched == []
    assert missing == sorted(JOB_SKILLS)


def test_split_empty_job():
    matched, missing = split_skills([("Python", "python")], [])
    assert matched == []
    assert missing == []


def test_split_is_case_and_spacing_insensitive():
    candidate = [("  PYTHON ", "python"), ("C#", "c#")]
    matched, missing = split_skills(candidate, ["Python", "c++", "c#"])
    assert matched == ["c#", "python"]
    assert missing == ["c++"]


def test_split_unicode_compatible_forms_compare_equal():
    # Full-width letters normalize to ASCII under NFKC.
    candidate = [("\uff50ython", "python")]
    matched, _missing = split_skills(candidate, ["python"])
    assert matched == ["python"]


def test_split_results_are_sorted_and_deterministic():
    candidate = [("Python", "python")]
    a = split_skills(candidate, list(reversed(JOB_SKILLS)))
    b = split_skills(candidate, list(reversed(JOB_SKILLS)))
    assert a == b
    assert a[0] == sorted(a[0])
    assert a[1] == sorted(a[1])


# ---------------------------------------------------------------------
# build_skill_gap
# ---------------------------------------------------------------------

EXPECTED_KEYS = {
    "status",
    "resume_id",
    "user_id",
    "requested_external_id",
    "job",
    "requirement_source",
    "methodology",
    "matched_skills",
    "missing_skills",
    "underrepresented_skills",
    "skill_assessments",
    "priority_methodology",
    "candidate_skills",
    "candidate_skill_count",
    "job_skill_count",
    "summary",
    "analysis_id",
    "analyzed_at",
}


def test_ok_partial_match_payload_shape_and_values():
    result = build_skill_gap(
        resume_id=7,
        user_id=3,
        requested_external_id="IN-PY-1",
        job=JOB,
        job_skills=JOB_SKILLS,
        candidate_skills=[("Python", "python"), ("SQL", "sql"), ("Git", "git")],
    )

    assert set(result) == EXPECTED_KEYS
    assert result["status"] == STATUS_OK
    assert result["resume_id"] == 7
    assert result["user_id"] == 3
    assert result["requested_external_id"] == "IN-PY-1"
    assert result["job"] == JOB
    assert result["requirement_source"] == REQUIREMENT_SOURCE_DESCRIPTION
    assert result["methodology"] == METHODOLOGY_NOTE
    assert result["matched_skills"] == ["python", "sql"]
    assert result["missing_skills"] == ["docker", "kubernetes"]
    assert result["underrepresented_skills"] == []
    # Display names, stored order, from the profile.
    assert result["candidate_skills"] == ["Python", "SQL", "Git"]
    assert result["candidate_skill_count"] == 3
    assert result["job_skill_count"] == 4
    assert "3" in result["summary"] and "4" in result["summary"]


def test_beginner_profile_skill_is_reported_as_underrepresented_only_when_job_requires_it():
    result = build_skill_gap(
        resume_id=7,
        user_id=3,
        requested_external_id="IN-PY-1",
        job=JOB,
        job_skills=JOB_SKILLS,
        candidate_skills=[("Python", "python", "beginner"), ("Git", "git", "beginner")],
    )

    assert result["matched_skills"] == ["python"]
    assert result["underrepresented_skills"] == ["python"]
    assert "git" not in result["underrepresented_skills"]
    assessment = next(item for item in result["skill_assessments"] if item["skill"] == "python")
    assert assessment["status"] == "underrepresented"


def test_priority_signals_use_explicit_job_wording_and_expose_evidence():
    result = build_skill_gap(
        resume_id=7,
        user_id=3,
        requested_external_id="IN-PY-1",
        job={**JOB, "description": "Python is required. Docker is preferred. Kubernetes matters. We use Kubernetes daily."},
        job_skills=["python", "docker", "kubernetes", "sql"],
        candidate_skills=[],
    )
    by_skill = {item["skill"]: item for item in result["skill_assessments"]}
    assert by_skill["python"]["priority"] == "high"
    assert by_skill["python"]["status"] == "missing"
    assert "required" in by_skill["python"]["job_evidence"].lower()
    assert by_skill["docker"]["priority"] == "low"
    assert by_skill["kubernetes"]["priority"] == "medium"
    assert by_skill["sql"]["priority"] == "standard"
    assert "not an employer's formal ranking" in result["priority_methodology"]


def test_priority_wording_does_not_transfer_to_a_different_skill_in_same_sentence():
    result = build_skill_gap(
        resume_id=7,
        user_id=3,
        requested_external_id="IN-PY-1",
        job={**JOB, "description": "Python is required; Docker is preferred."},
        job_skills=["python", "docker"],
        candidate_skills=[],
    )
    by_skill = {item["skill"]: item for item in result["skill_assessments"]}
    assert by_skill["python"]["priority"] == "high"
    assert by_skill["docker"]["priority"] == "low"


def test_ok_all_skills_present():
    result = build_skill_gap(
        resume_id=1,
        user_id=1,
        requested_external_id="IN-PY-1",
        job=JOB,
        job_skills=JOB_SKILLS,
        candidate_skills=[
            ("Python", "python"),
            ("Docker", "docker"),
            ("Kubernetes", "kubernetes"),
            ("SQL", "sql"),
        ],
    )
    assert result["status"] == STATUS_OK
    assert result["matched_skills"] == sorted(JOB_SKILLS)
    assert result["missing_skills"] == []
    assert "0 are new" in result["summary"]


def test_ok_empty_candidate_skills_is_honest():
    result = build_skill_gap(
        resume_id=1,
        user_id=1,
        requested_external_id="IN-PY-1",
        job=JOB,
        job_skills=JOB_SKILLS,
        candidate_skills=[],
    )
    assert result["status"] == STATUS_OK
    assert result["matched_skills"] == []
    assert result["missing_skills"] == sorted(JOB_SKILLS)
    assert result["candidate_skill_count"] == 0
    assert "no skills yet" in result["summary"]


def test_no_requirements_when_description_has_no_recognized_skills():
    result = build_skill_gap(
        resume_id=1,
        user_id=1,
        requested_external_id="IN-GEN-1",
        job={**JOB, "external_id": "IN-GEN-1", "title": "Team Member"},
        job_skills=[],
        candidate_skills=[("Python", "python")],
    )
    assert result["status"] == STATUS_NO_REQUIREMENTS
    assert result["job"] is not None
    assert result["requirement_source"] == REQUIREMENT_SOURCE_DESCRIPTION
    assert result["methodology"] == METHODOLOGY_NOTE
    assert result["matched_skills"] == []
    assert result["missing_skills"] == []
    assert result["job_skill_count"] == 0
    assert "no recognized skills" in result["summary"]


def test_job_unavailable_returns_empty_gaps_and_null_job():
    result = build_skill_gap(
        resume_id=1,
        user_id=1,
        requested_external_id="IN-GONE",
        job=None,
        job_skills=None,
        candidate_skills=[("Python", "python")],
    )
    assert result["status"] == STATUS_JOB_UNAVAILABLE
    assert result["job"] is None
    assert result["requested_external_id"] == "IN-GONE"
    assert result["requirement_source"] is None
    assert result["methodology"] is None
    assert result["matched_skills"] == []
    assert result["missing_skills"] == []
    assert result["job_skill_count"] == 0
    assert "could not be verified" in result["summary"]


def test_build_is_deterministic_for_identical_input():
    kwargs = dict(
        resume_id=2,
        user_id=2,
        requested_external_id="IN-PY-1",
        job=JOB,
        job_skills=list(reversed(JOB_SKILLS)),
        candidate_skills=[("Python", "python")],
    )
    assert build_skill_gap(**kwargs) == build_skill_gap(**kwargs)


@pytest.mark.parametrize(
    "status, kwargs",
    [
        (STATUS_OK, {}),
    ],
)
def test_status_values_are_stable_literals(status, kwargs):
    result = build_skill_gap(
        resume_id=1,
        user_id=1,
        requested_external_id="IN-PY-1",
        job=JOB,
        job_skills=JOB_SKILLS,
        candidate_skills=[("Python", "python")],
    )
    assert result["status"] == status
