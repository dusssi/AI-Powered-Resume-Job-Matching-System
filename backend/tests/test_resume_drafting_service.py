from backend.app.services.resume_drafting import structure_source_text, validate_against_source

def test_structure_source_text_preserves_content_without_rewriting():
    source = "John Doe\nSUMMARY\nPython developer with 2 years experience.\nEDUCATION\nBCA, 2024\nSKILLS\nPython, SQL"
    sections = structure_source_text(source)
    assert sections["Professional Summary"] == "Python developer with 2 years experience."
    assert sections["Education"] == "BCA, 2024"
    assert sections["Skills"] == "Python, SQL"

def test_unknown_headings_remain_source_text():
    source = "Some custom heading\nA factual line."
    assert structure_source_text(source) == {"Uncategorized": source}

def test_claim_check_marks_exact_source_statement():
    result = validate_against_source("Built a Python API for college project.", "Built a Python API for college project.")
    assert result["statements"][0]["status"] == "source_match"
    assert result["is_factuality_proof"] is False

def test_claim_check_flags_unmatched_claim_for_human_review():
    result = validate_against_source("Used Python and SQL in coursework.", "Led a team of 12 engineers and increased revenue by 45%.")
    assert result["unsupported_count"] == 1
    assert result["statements"][0]["status"] == "unsupported"

def test_claim_check_does_not_treat_partial_overlap_as_proof():
    result = validate_against_source("Python and SQL coursework.", "Expert Python architect with 15 years of leadership experience.")
    assert result["is_factuality_proof"] is False
    assert result["statements"][0]["status"] in {"review", "unsupported"}
