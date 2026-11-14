"""Small synthetic PDF fixtures for measurable extraction regressions.

These fixtures evaluate deterministic text extraction after PyMuPDF layout
reading. They do not measure semantic correctness on real applicant resumes.
"""

import pymupdf

from app.services.resume_evidence import extract_resume_facts


def _pdf(pages: list[list[tuple[float, float, str]]]) -> bytes:
    document = pymupdf.open()
    for blocks in pages:
        page = document.new_page(width=612, height=792)
        for x, y, text in blocks:
            page.insert_text((x, y), text, fontsize=10)
    result = document.tobytes()
    document.close()
    return result


def _facts(pdf_bytes: bytes):
    document = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    pages = [(number, page.get_text("text")) for number, page in enumerate(document, start=1)]
    document.close()
    return extract_resume_facts(pages, ["Python"])


def test_representative_pdf_fixtures_meet_measured_exact_fact_threshold():
    fixtures = [
        (
            _pdf([[(50, 50, "Experience"), (50, 75, "Senior Engineer at Acme | Jan 2020 - Dec 2022"),
                   (50, 100, "Education"), (50, 125, "BSc Computer Science")]]),
            {(1, "job_title", "Senior Engineer"), (1, "employer_name", "Acme"),
             (1, "employment_dates", "Jan 2020 - Dec 2022"), (1, "education", "BSc Computer Science")},
        ),
        (
            _pdf([[(50, 50, "1. PROFESSIONAL EXPERIENCE"), (50, 75, "Data Analyst, Northwind Inc"),
                   (50, 100, "Feb 2019 to Nov 2022"), (50, 125, "Education:"),
                   (50, 150, "MSc Data Science")]]),
            {(1, "job_title", "Data Analyst"), (1, "employer_name", "Northwind Inc"),
             (1, "employment_dates", "Feb 2019 to Nov 2022"), (1, "education", "MSc Data Science")},
        ),
        (
            _pdf([[(50, 50, "EXPERIENCE"), (50, 75, "Product Engineer at Contoso"),
                   (50, 100, "Mar 2021 - Present"), (350, 50, "EDUCATION"), (350, 75, "BA Economics")],
                 ]),
            {(1, "job_title", "Product Engineer"), (1, "employer_name", "Contoso"),
             (1, "employment_dates", "Mar 2021 - Present"), (1, "education", "BA Economics")},
        ),
    ]
    expected: set[tuple[int, str, str]] = set()
    predicted: set[tuple[int, str, str]] = set()
    for pdf_bytes, gold in fixtures:
        facts = _facts(pdf_bytes)
        expected.update(gold)
        predicted.update(
            (fact["page_number"], fact["field_name"], fact["extracted_value"])
            for fact in facts
            if fact["field_name"] in {"job_title", "employer_name", "employment_dates", "education"}
        )

    true_positive = len(expected & predicted)
    precision = true_positive / len(predicted)
    recall = true_positive / len(expected)
    f1 = 2 * precision * recall / (precision + recall)
    print(f"synthetic_pdf_exact_facts: TP={true_positive}, predicted={len(predicted)}, gold={len(expected)}, precision={precision:.3f}, recall={recall:.3f}, F1={f1:.3f}")
    assert (precision, recall, f1) >= (0.75, 0.75, 0.75)


def test_split_experience_header_and_summary_keep_page_provenance():
    facts = extract_resume_facts(
        [(1, "Professional Summary\nBuilds reliable systems."),
         (2, "EXPERIENCE\nData Analyst, Northwind Inc"),
         (3, "Feb 2019 to Nov 2022\nLed reporting modernization.")],
        [],
    )

    assert any(f["field_name"] == "professional_summary" and f["page_number"] == 1 for f in facts)
    assert any(f["field_name"] == "job_title" and f["extracted_value"] == "Data Analyst" and f["page_number"] == 2 for f in facts)
    assert any(f["field_name"] == "employer_name" and f["extracted_value"] == "Northwind Inc" and f["page_number"] == 2 for f in facts)
    assert any(f["field_name"] == "employment_dates" and f["page_number"] == 3 for f in facts)
    entries = [f for f in facts if f["field_name"] == "experience_entry"]
    assert {f["page_number"] for f in entries} == {2, 3}
    assert all(f["evidence_excerpt"] for f in entries)
