import pytest

from backend.app.services.ats_analysis import analyze_resume_against_job


def test_ats_analysis_reports_scores_missing_terms_and_methodology():
    result = analyze_resume_against_job(
        resume_text=(
            "SUMMARY\nCandidate builds Python services.\n"
            "EXPERIENCE\nDeveloped FastAPI backend systems.\n"
            "SKILLS\nPython, FastAPI\n"
        ),
        job_description=(
            "Required skills:\nPython, FastAPI, PostgreSQL\n"
            "Preferred skills:\nDocker\nBuild reliable backend services."
        ),
    )

    assert result["overall_score"] is not None
    assert result["dimensions"]["required_terms"]["matched"] == ["python", "fastapi"]
    assert "postgresql" in result["dimensions"]["required_terms"]["missing"]
    assert result["dimensions"]["preferred_terms"]["missing"] == ["docker"]
    assert result["dimensions"]["section_checks"]["score"] == 50.0
    assert result["methodology"]["weights"] == {
        "required_terms": 50,
        "job_keywords": 25,
        "preferred_terms": 10,
        "section_checks": 15,
    }


def test_ats_analysis_rejects_empty_resume_and_oversized_job_description():
    with pytest.raises(ValueError, match="Resume text is required"):
        analyze_resume_against_job(
            resume_text="",
            job_description="A sufficiently long job description to analyze.",
        )
    with pytest.raises(ValueError, match="30 to 20,000"):
        analyze_resume_against_job(
            resume_text="Python experience",
            job_description="Too short",
        )
