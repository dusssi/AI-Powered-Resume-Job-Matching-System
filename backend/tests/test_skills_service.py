"""Unit tests for the pure skill helpers used by the PR 2B endpoints."""

from backend.app.services.skills import (
    is_genuine_rename,
    new_resume_skills,
    skills_missing_from_resume,
    tidy_skill_name,
    unique_skills,
)


# --- unique_skills ---------------------------------------------------

def test_unique_skills_dedupes_by_normalized_name_keeping_first_display():
    result = unique_skills(["Python", " python ", "PYTHON", "SQL"])

    assert result == [("Python", "python"), ("SQL", "sql")]


def test_unique_skills_tidies_whitespace_and_unicode_form():
    assert unique_skills(["  Node.js  ", "nODE.js"]) == [
        ("Node.js", "node.js")
    ]
    # NFKC folds full-width characters into their ASCII comparison form.
    assert unique_skills(["Ｐｙｔｈｏｎ", "python"]) == [
        ("Ｐｙｔｈｏｎ", "python")
    ]


def test_unique_skills_keeps_meaningful_punctuation_distinct():
    result = unique_skills(["C", "C++", "C#", ".NET"])

    assert [normalized for _display, normalized in result] == [
        "c", "c++", "c#", ".net",
    ]


def test_unique_skills_ignores_none_non_strings_and_blank_values():
    assert unique_skills(None) == []
    assert unique_skills([None, 3, {}, "", "   ", "SQL"]) == [("SQL", "sql")]


def test_unique_skills_rejects_a_malformed_non_list_payload():
    # A bare string must not be iterated as one-character skills.
    assert unique_skills("Python") == []
    assert unique_skills({"Python": True}) == []


# --- is_genuine_rename ------------------------------------------------

def test_case_only_and_spacing_only_edits_are_not_genuine_renames():
    assert is_genuine_rename("python", " Python ") is False
    assert is_genuine_rename("Node.JS", "node.js") is False
    assert is_genuine_rename("Ｃ＋＋", "c++") is False


def test_renames_that_change_the_name_are_genuine():
    assert is_genuine_rename("Python", "Python 3") is True
    assert is_genuine_rename("C", "C#") is True
    assert is_genuine_rename("Java", "JavaScript") is True


# --- new_resume_skills ------------------------------------------------

def test_new_resume_skills_excludes_already_stored_normalized_names():
    result = new_resume_skills(
        ["Python", "SQL", " python ", "Docker"],
        {"sql"},
    )

    assert result == [("Python", "python"), ("Docker", "docker")]


def test_new_resume_skills_handles_missing_resume_skills():
    assert new_resume_skills(None, {"sql"}) == []
    assert new_resume_skills(["SQL"], set()) == [("SQL", "sql")]


# --- skills_missing_from_resume --------------------------------------

def test_skills_missing_from_resume_compares_normalized_names():
    assert skills_missing_from_resume(
        ["python", "DOCKER"], ["Python", "Docker", "SQL"]
    ) == []


def test_skills_missing_from_resume_returns_display_names():
    assert skills_missing_from_resume(
        ["Python", "Kubernetes", "kubernetes"], ["python"]
    ) == ["Kubernetes"]


def test_skills_missing_from_resume_handles_empty_resume_list():
    assert skills_missing_from_resume(["SQL"], None) == ["SQL"]
    assert skills_missing_from_resume([], ["SQL"]) == []


# --- tidy_skill_name --------------------------------------------------

def test_tidy_skill_name_collapses_whitespace():
    assert tidy_skill_name("  Power   BI ") == "Power BI"
