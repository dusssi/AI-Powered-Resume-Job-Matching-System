from app.services.ats_analysis import (
    analyze_resume_against_job,
    canonical_skill,
    parse_job_description,
)


def test_job_parser_extracts_required_preferred_qualifications_and_duties():
    parsed = parse_job_description(
        """Required Qualifications
        Must have Python and Postgres experience.
        Preferred Skills
        Nice to have Kubernetes and AWS.
        Responsibilities
        Build and deploy data services.
        Bachelor's degree required. 5+ years of experience preferred."""
    )

    assert parsed["required_skills"] == ["python", "postgresql"]
    assert parsed["preferred_skills"] == ["kubernetes", "aws"]
    assert any(item.casefold().startswith("bachelor's degree") for item in parsed["qualifications"])
    assert parsed["experience_requirements"] == ["5+ years"]
    assert any("Build and deploy" in item for item in parsed["responsibilities"])
    assert parsed["method"] == "section_and_phrase_rules_v1"


def test_skill_aliases_normalize_and_job_mentions_deduplicate():
    assert canonical_skill("  NodeJS ") == "node.js"
    assert canonical_skill("Postgres") == "postgresql"
    parsed = parse_job_description(
        "Must have JavaScript, JS, and Node.js. Preferably use NodeJS."
    )
    assert parsed["required_skills"] == ["javascript", "node.js"]
    assert parsed["preferred_skills"] == []
    assert parsed["mentioned_skills"] == []


def test_analysis_is_deterministic_evidence_based_and_explains_dimensions():
    job = """Required Skills
    Python and PostgreSQL are required.
    Preferred Skills
    Nice to have Kubernetes.
    Responsibilities
    Build Python services and maintain PostgreSQL data systems.
    Qualifications
    Bachelor's degree in computer science."""
    evidence = {
        "profile": {
            "skills": [{"name": "Python"}, {"name": "Postgres"}],
            "experience": [
                {"title": "Backend Engineer", "description": "Built Python services with PostgreSQL."}
            ],
            "education": [{"degree": "Bachelor's degree", "field_of_study": "Computer Science"}],
        },
    }
    first = analyze_resume_against_job(job_description=job, resume_text="", candidate_evidence=evidence)
    second = analyze_resume_against_job(job_description=job, resume_text="", candidate_evidence=evidence)

    assert first == second
    assert first["overall_score"] is not None
    assert first["effective_weight"] == 90  # no source resume text means formatting is not evaluated
    assert first["dimensions"]["required_skills"]["score"] == 100
    assert first["dimensions"]["required_skills"]["evidence_sources"] == {
        "python": ["candidate_profile.skill"],
        "postgresql": ["candidate_profile.skill"],
    }
    assert first["dimensions"]["preferred_skills"]["missing"] == ["kubernetes"]
    assert first["dimensions"]["experience_relevance"]["score"] is not None
    assert first["dimensions"]["qualifications"]["score"] is not None
    assert first["methodology"]["proprietary_ats_replica"] is False
    assert sum(first["methodology"]["weights"].values()) == 100


def test_unknown_requirements_are_not_claimed_as_candidate_skills():
    result = analyze_resume_against_job(
        job_description="Requirements: Must have Rust and Terraform.",
        resume_text="Experienced Python developer.",
    )

    assert result["dimensions"]["required_skills"]["matched"] == []
    assert result["dimensions"]["required_skills"]["missing"] == ["rust", "terraform"]


def test_analysis_surfaces_partial_matches_for_manual_review():
    result = analyze_resume_against_job(
        job_description="Must have machine learning and a Bachelor's degree in Computer Science.",
        resume_text="Machine systems developer. B.Sc. Computer Science.",
    )

    assert result["dimensions"]["required_skills"]["partially_matched"] == ["machine learning"]
    assert result["dimensions"]["required_skills"]["missing"] == []
    assert result["dimensions"]["qualifications"]["partially_matched"]
    assert result["dimensions"]["qualifications"]["missing"] == []


def test_missing_job_dimensions_are_excluded_and_weights_renormalize():
    result = analyze_resume_against_job(
        job_description="We are.",
        resume_text="Professional Summary\nPython developer with 5 years experience.\n- Built services.",
    )

    assert result["dimensions"]["required_skills"]["score"] is None
    assert result["dimensions"]["preferred_skills"]["score"] is None
    assert result["dimensions"]["experience_relevance"]["score"] is None
    assert result["dimensions"]["qualifications"]["score"] is None
    assert result["dimensions"]["formatting_readability"]["score"] is not None
    assert result["overall_score"] == result["dimensions"]["formatting_readability"]["score"]
    assert result["effective_weight"] == 10  # readability only; every unavailable dimension is excluded


def test_empty_job_and_resume_returns_no_overall_score():
    result = analyze_resume_against_job(job_description="", resume_text="")

    assert result["overall_score"] is None
    assert result["effective_weight"] == 0
    assert set(result["excluded_dimensions"]) == set(result["dimensions"])


def test_absent_candidate_evidence_does_not_score_requirements_as_missing():
    result = analyze_resume_against_job(
        job_description="Must have Python, a bachelor's degree, and 5 years of experience.",
        resume_text="",
    )

    assert result["overall_score"] is None
    assert result["dimensions"]["required_skills"]["score"] is None
    assert result["dimensions"]["keyword_coverage"]["score"] is None
    assert result["dimensions"]["qualifications"]["score"] is None
    assert "required_skills" in result["excluded_dimensions"]
