"""Profile/source to canonical-document mapping tests."""
from datetime import date
from types import SimpleNamespace

from backend.app.services.resume_content import (
    contact_lines,
    document_from_profile,
    document_from_sections,
    document_from_source_text,
    missing_sections,
)

PROFILE = SimpleNamespace(
    headline="Backend engineer",
    phone="+91-90000-00000",
    current_city="Hisar",
    current_country="India",
    linkedin_url="linkedin.com/in/example",
    github_url=None,
    portfolio_url=None,
    education=[SimpleNamespace(
        institution="Example Institute of Technology",
        degree="Master of Computer Applications",
        field_of_study="Artificial Intelligence",
        end_date=date(2027, 6, 1),
        grade="",
    )],
    experience=[SimpleNamespace(
        title="Backend Engineering Intern",
        company="Example Analytics",
        start_date=date(2024, 5, 1),
        end_date=date(2024, 6, 1),
        description="Built FastAPI endpoints.\nAdded deterministic tests.",
    )],
    skills=[
        SimpleNamespace(name="Python", category="computer"),
        SimpleNamespace(name="SQL", category="computer"),
        SimpleNamespace(name="English", category="language"),
    ],
    projects=[SimpleNamespace(
        name="Reporting Service", technologies="Python, SQLite",
        description="Documented API.", start_date=None, end_date=None,
    )],
    certifications=[SimpleNamespace(
        name="NPTEL: Machine Learning", issuing_organization="NPTEL",
    )],
)


def test_profile_document_uses_canonical_sections_and_dates():
    document = document_from_profile(
        PROFILE, user=SimpleNamespace(name="Aarav Sharma", email="a@example.test"),
        name="Aarav Sharma", target_title="Backend Engineer",
    )
    assert document["name"] == "Aarav Sharma"
    keys = [section["key"] for section in document["sections"]]
    assert keys == ["education", "experience", "skills", "certifications", "projects"]

    education = document["sections"][0]["items"]
    assert education[0]["kind"] == "primary"
    assert education[0]["date"] == "Jun 2027"
    assert education[1]["kind"] == "secondary"

    experience = document["sections"][1]["items"]
    assert experience[0]["date"] == "May 2024 - Jun 2024"
    assert [item["kind"] for item in experience[1:]] == ["bullet", "bullet"]

    skills = document["sections"][2]["items"]
    assert skills[0]["text"].startswith("Computer:")
    assert skills[1]["text"].startswith("Language:")


def test_contact_lines_skip_missing_values():
    lines = contact_lines(PROFILE, SimpleNamespace(email="a@example.test"))
    assert lines[0] == "+91-90000-00000 | a@example.test | Hisar, India"
    assert lines[1] == "LinkedIn: linkedin.com/in/example"
    assert len(lines) <= 3


def test_source_text_splits_on_recognised_headings():
    text = (
        "EDUCATION\nExample Institute of Technology\n"
        "EXPERIENCE\nBuilt Python APIs.\n"
        "SKILLS AND INTERESTS\nComputer: Python, SQL\n"
    )
    document, unmapped = document_from_source_text(text, name="Aarav Sharma")
    keys = [section["key"] for section in document["sections"]]
    assert keys == ["education", "experience", "skills"]
    assert unmapped == []


def test_content_before_the_first_heading_is_reported_not_dropped():
    text = "Leftover line\nEDUCATION\nExample Institute\n"
    document, unmapped = document_from_source_text(text, name="Aarav Sharma")
    assert [section["key"] for section in document["sections"]] == ["education"]
    assert unmapped and unmapped[0]["items"][0]["text"] == "Leftover line"


def test_unknown_sections_are_reported_as_unmapped():
    document, unmapped = document_from_sections([
        {"heading": "Education", "items": [{"text": "Example Institute"}]},
        {"heading": "Publications", "items": [{"text": "A paper."}]},
    ], name="Aarav Sharma")
    assert [section["key"] for section in document["sections"]] == ["education"]
    assert unmapped == [{"heading": "Publications", "items": [{"text": "A paper."}]}]


def test_missing_sections_lists_education_and_summary():
    document, _ = document_from_sections(
        [{"heading": "Experience", "items": [{"text": "Built APIs."}]}],
        name="Aarav Sharma",
    )
    missing = {entry["field"] for entry in missing_sections(document)}
    assert missing == {"education", "summary"}
