from app.services.resume_tailoring import (
    build_job_specific_draft,
    validate_draft_statements,
)


def test_draft_reorders_exact_sources_and_never_rewrites_candidate_claims():
    source_text = """Professional Summary
Backend engineer focused on reliable Python services.
Skills
Python, FastAPI, PostgreSQL
Experience
Built API services for customer workflows.
Education
Bachelor of Science in Computer Science."""
    profile = {
        "id": 10,
        "headline": "Backend Engineer",
        "professional_summary": "I build dependable software.",
        "skills": [{"id": 21, "name": "Python", "category": "programming"}],
        "experience": [
            {
                "id": 31,
                "title": "Software Engineer",
                "company": "Example Corp",
                "description": "Implemented Python APIs.",
            }
        ],
        "education": [{"id": 41, "institution": "Example University", "degree": "BSc"}],
        "projects": [],
        "certifications": [],
    }

    draft = build_job_specific_draft(
        source_resume_id=7,
        source_filename="candidate.pdf",
        source_text=source_text,
        profile=profile,
        job_description="Required Skills\nPython and FastAPI. Must have Kubernetes.",
        job_title="Backend Engineer",
        job_reference="snapshot-99",
    )

    assert draft["generated_claims"] is False
    assert draft["source_preserved"] is True
    sections = {section["heading"]: section["items"] for section in draft["sections"]}
    summary_text = [item["text"] for item in sections["Professional Summary"]]
    assert "Backend engineer focused on reliable Python services." in summary_text
    assert "I build dependable software." in summary_text
    assert [item["text"] for item in sections["Skills"] if item["label"] is None] == [
        "Python, FastAPI, PostgreSQL"
    ]
    profile_item = next(item for item in sections["Experience"] if item["text"] == "Example Corp")
    assert profile_item["evidence"] == [
        {
            "source_type": "candidate_profile",
            "source_id": 31,
            "field": "experience.company",
            "excerpt": "Example Corp",
        }
    ]
    assert [gap["requirement"] for gap in draft["gaps"]] == ["kubernetes"]
    assert "only if you can support it" in draft["gaps"][0]["message"]


def test_source_section_repeats_remain_in_the_correct_section():
    draft = build_job_specific_draft(
        source_resume_id=1,
        source_filename="resume.pdf",
        source_text="Skills\nPython\nExperience\nBuilt APIs\nSkills\nFastAPI",
        profile=None,
        job_description="Must have Python and FastAPI.",
    )

    skill_items = next(section["items"] for section in draft["sections"] if section["heading"] == "Skills")
    assert [item["text"] for item in skill_items] == ["Python", "FastAPI"]


def test_statement_validation_distinguishes_exact_review_and_unsupported():
    evidence = [
        {"excerpt": "Built Python APIs for customer workflows."},
        {"excerpt": "Bachelor of Science in Computer Science."},
    ]
    result = validate_draft_statements(
        [
            {"text": "Built Python APIs for customer workflows."},
            {"text": "Built Python API systems for customers."},
            {"text": "Managed a team of 20 engineers."},
        ],
        evidence,
    )

    assert [item["status"] for item in result["statements"]] == [
        "source_match",
        "review",
        "unsupported",
    ]
    assert result["is_factuality_proof"] is False
    assert result["unsupported_count"] == 1
    assert result["review_count"] == 1


def test_missing_source_and_profile_produce_empty_claims_and_explicit_gaps():
    draft = build_job_specific_draft(
        source_resume_id=4,
        source_filename="empty.pdf",
        source_text="",
        profile=None,
        job_description="Must have Python and AWS.",
    )

    assert draft["sections"] == []
    assert draft["generated_claims"] is False
    assert {gap["requirement"] for gap in draft["gaps"]} == {"python", "aws"}
