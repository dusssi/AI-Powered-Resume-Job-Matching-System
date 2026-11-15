"""Traceability tests for the mandatory PROFESSIONAL SUMMARY (AC-21..AC-26)."""
import pytest

from backend.app.services.professional_summary import (
    DETERMINISTIC_DISCLOSURE,
    build_professional_summary,
    validate_llm_summary,
    verify_summary_traceability,
)


def test_summary_is_grounded_in_recorded_facts():
    result = build_professional_summary(
        headline="Backend engineer focused on Python and FastAPI",
        degree="Master of Computer Applications",
        verified_skills=["Python", "SQL", "FastAPI"],
        experience=["Backend Engineering Intern, Example Analytics"],
        target_title="Backend Engineer",
    )
    assert result.status == "grounded"
    assert result.source == "deterministic"
    assert result.disclosure == DETERMINISTIC_DISCLOSURE
    assert "not by AI" in result.disclosure
    assert "Python" in result.text
    assert "Backend Engineer" in result.text
    assert result.evidence
    assert not result.unsupported


def test_summary_never_invents_numbers_or_seniority():
    result = build_professional_summary(
        headline="Backend engineer",
        verified_skills=["Python"],
        experience=["Software Engineering Intern"],
    )
    assert result.status == "grounded"
    assert not any(char.isdigit() for char in result.text)
    for seniority in ("Senior", "Lead", "Principal", "Manager", "Director"):
        assert seniority not in result.text


def test_missing_evidence_asks_for_input_instead_of_filler():
    result = build_professional_summary(
        headline="", degree="", verified_skills=[], experience=[],
    )
    assert result.status == "needs_input"
    assert result.text == ""
    assert result.missing


def test_skills_alone_are_not_enough_without_a_role_or_degree():
    result = build_professional_summary(headline="", verified_skills=["Python"])
    assert result.status == "needs_input"
    assert "headline or degree" in result.missing


def test_traceability_flags_unknown_metrics_and_technologies():
    evidence = "Backend engineer. Python, SQL."
    assert verify_summary_traceability("Backend engineer using Python.", evidence) == []
    flagged = verify_summary_traceability(
        "Backend engineer who cut latency by 40% using Kubernetes.", evidence,
    )
    assert "40" in flagged
    assert "Kubernetes" in flagged


def test_llm_rewrite_must_pass_the_same_checks_and_disclose_itself():
    evidence = "Backend engineer\nPython\nSQL"
    accepted = validate_llm_summary(
        "Backend engineer who works with Python and SQL.", evidence,
    )
    assert accepted.status == "grounded"
    assert accepted.source == "llm"
    assert "AI" in accepted.disclosure

    rejected = validate_llm_summary(
        "Senior architect leading 12 engineers using Rust.", evidence,
    )
    assert rejected.status == "needs_input"
    assert rejected.unsupported


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_llm_output_is_rejected(value):
    assert validate_llm_summary(value, "Backend engineer").status == "needs_input"


def test_summary_stays_within_three_measured_lines():
    result = build_professional_summary(
        headline="Backend engineer focused on Python, FastAPI, SQL and cloud tooling",
        verified_skills=["Python", "SQL", "FastAPI", "Docker", "Git", "Linux", "Redis"],
        experience=["Backend Engineering Intern, Example Analytics"],
        target_title="Platform Engineer",
        career_goals="Grow into data platform engineering and reliability work",
    )
    from backend.app.services.resume_layout import CONTENT_WIDTH_PT, BODY_SIZE, _wrap_runs
    lines = _wrap_runs([(result.text, "regular")], CONTENT_WIDTH_PT, BODY_SIZE)
    assert result.status == "grounded"
    assert len(lines) <= 3
