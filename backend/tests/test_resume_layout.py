"""Reference-template rendering tests (Phase 1).

Every assertion here is about the approved single-page A4 template from
``docs/resume-template-reference.md``: geometry, embedded Caladea, section
order, the fit ladder, determinism and ATS extraction.
"""
from hashlib import sha256

import pymupdf
import pytest

from backend.app.services import resume_layout as rl

A4 = (595.276, 841.890)


def _content(**overrides):
    sections = [
        {
            "heading": "Education",
            "items": [
                {"text": "Example Institute of Technology, Pune", "kind": "primary", "date": "Expected Jun 2027"},
                {"text": "Master of Computer Applications (Artificial Intelligence)", "kind": "secondary"},
                {"text": "Example University, Chandigarh", "kind": "primary", "date": "Jun 2025"},
                {"text": "Bachelor of Computer Applications", "kind": "secondary"},
            ],
        },
        {
            "heading": "Professional Summary",
            "items": [{"text": (
                "Backend-focused engineer with verified experience in Python, FastAPI and SQL, "
                "targeting data platform roles. Builds documented, tested services."
            )}],
        },
        {
            "heading": "Work Experience",
            "items": [
                {"text": "Backend Engineering Intern, Example Analytics", "kind": "primary", "date": "May 2024 - Jun 2024"},
                {"text": "Built and tested FastAPI endpoints for an internal reporting service, covering validation.", "kind": "bullet"},
                {"text": "Wrote SQL migration checks and documented the deployment steps.", "kind": "bullet"},
            ],
        },
        {
            "heading": "Leadership",
            "items": [
                {"text": "Technical & Co-Curricular Activities", "kind": "primary", "date": "2023 - 2026"},
                {"text": "Coordinated a campus coding event and mentored first-year students.", "kind": "bullet"},
            ],
        },
        {
            "heading": "Skills & Interests",
            "items": [
                {"text": "Computer: Python, SQL, Git, FastAPI", "kind": "label", "label": "Computer"},
                {"text": "Language: English (Professional), Hindi (Native)", "kind": "label", "label": "Language"},
            ],
        },
        {
            "heading": "Certifications",
            "items": [{"text": "NPTEL: Introduction to Machine Learning (Elite)", "kind": "cert"}],
        },
        {
            "heading": "Projects",
            "items": [
                {"text": "Reporting Service | Python, FastAPI, SQLite", "kind": "primary"},
                {"text": "Built a documented reporting API with deterministic tests and seed data.", "kind": "bullet"},
            ],
        },
    ]
    document = {
        "name": "Aarav Sharma",
        "contact_lines": [
            "+91-90000-00000 | aarav@example.com | Hisar, India",
            "LinkedIn: linkedin.com/in/aarav-example",
        ],
        "sections": sections,
    }
    document.update(overrides)
    return document


def _render(**overrides):
    return rl.render_reference_resume(_content(**overrides), title="Reference resume")


def _open(pdf: bytes):
    return pymupdf.open(stream=pdf, filetype="pdf")


def test_render_is_exactly_one_a4_page():
    result = _render()

    assert result.page_count == 1
    document = _open(result.pdf)
    try:
        page = document[0]
        assert page.rect.width == pytest.approx(A4[0], abs=0.01)
        assert page.rect.height == pytest.approx(A4[1], abs=0.01)
        assert document.page_count == 1
    finally:
        document.close()
    assert len(result.pdf) < 400_000


def test_caladea_is_embedded_and_text_stays_extractable():
    result = _render()
    document = _open(result.pdf)
    try:
        page = document[0]
        font_names = {entry[3] for entry in page.get_fonts(full=True)}
        assert any("Caladea" in name for name in font_names)
        assert any(name.endswith("Bold") for name in font_names)
        assert any(name.endswith("Italic") for name in font_names)
        text = page.get_text("text")
    finally:
        document.close()

    assert "AARAV SHARMA" in text
    assert "EDUCATION" in text
    assert "PROFESSIONAL SUMMARY" in text
    assert "WORK EXPERIENCE" in text
    assert "SKILLS & INTERESTS" in text
    assert "CERTIFICATIONS" in text
    assert "PROJECTS" in text
    assert "Example Institute of Technology" in text
    assert "Master of Computer Applications" in text


def test_sections_appear_in_the_canonical_order():
    result = _render()
    document = _open(result.pdf)
    try:
        text = document[0].get_text("text")
    finally:
        document.close()
    order = [
        "AARAV SHARMA",
        "EDUCATION",
        "PROFESSIONAL SUMMARY",
        "WORK EXPERIENCE",
        "LEADERSHIP",
        "SKILLS & INTERESTS",
        "CERTIFICATIONS",
        "PROJECTS",
    ]
    positions = [text.index(entry) for entry in order]
    assert positions == sorted(positions)


def test_rerenders_are_byte_identical():
    first = _render()
    second = _render()
    assert first.pdf == second.pdf
    assert first.sha256 == second.sha256 == sha256(first.pdf).hexdigest()


def test_summary_is_capped_at_three_measured_lines():
    long_summary = " ".join([
        "Backend engineer with verified experience in Python, FastAPI, SQL and testing.",
        "Built documented services with deterministic tests and clear error handling.",
        "Currently completing a master's degree in artificial intelligence at a large university.",
        "Also comfortable with Docker, CI pipelines, code review and release automation.",
        "Interested in data platform reliability and developer tooling.",
        "Open to backend and platform roles in product teams.",
    ])
    result = _render(sections=[
        section for section in _content()["sections"] if section["heading"] != "Professional Summary"
    ] + [{"heading": "Professional Summary", "items": [{"text": long_summary}]}])

    document = _open(result.pdf)
    try:
        text = document[0].get_text("text")
    finally:
        document.close()
    start = text.index("PROFESSIONAL SUMMARY")
    end = text.index("WORK EXPERIENCE")
    summary_lines = [line for line in text[start + len("PROFESSIONAL SUMMARY"):end].splitlines() if line.strip()]
    assert 1 <= len(summary_lines) <= 3
    assert any(
        adjustment.reason == "summary_trimmed_to_line_limit"
        for adjustment in result.adjustments
    )


def test_dates_are_right_aligned_and_do_not_collide_with_entries():
    result = _render()
    document = _open(result.pdf)
    try:
        page = document[0]
        spans = [
            span for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
        ]
    finally:
        document.close()
    date_span = next(span for span in spans if "Expected Jun 2027" in span["text"])
    assert date_span["bbox"][2] == pytest.approx(A4[0] - 68.62, abs=1.5)
    institute = next(span for span in spans if "Example Institute of Technology" in span["text"])
    assert institute["bbox"][2] < date_span["bbox"][0]


def test_fit_ladder_reports_omissions_instead_of_shrinking_type():
    bullets = [
        {"text": (
            "Built and tested FastAPI endpoints for an internal reporting service, covering "
            f"request validation and error handling for module {index}."
        ), "kind": "bullet"}
        for index in range(30)
    ]
    sections = _content()["sections"]
    sections = [
        {**section, "items": [sections[2]["items"][0], *bullets]}
        if section["heading"] == "Work Experience" else section
        for section in sections
    ]
    result = rl.render_reference_resume(_content(sections=sections), title="Long resume")

    assert result.page_count == 1
    assert result.tier >= 2
    assert result.leading_pt >= rl.COMPRESSED_LEADING_FLOOR
    assert result.adjustments
    assert all(item.reason in {
        "condensed", "omitted_low_relevance", "summary_trimmed_to_line_limit",
    } for item in result.adjustments)
    document = _open(result.pdf)
    try:
        text = document[0].get_text("text")
    finally:
        document.close()
    assert "PROFESSIONAL SUMMARY" in text
    assert "EDUCATION" in text
    assert "Work Experience" in text or "WORK EXPERIENCE" in text


def test_protected_overflow_raises_a_422_payload():
    entries = []
    for index in range(40):
        entries.append({
            "text": f"Software Engineering Intern, Example Company {index}",
            "kind": "primary",
            "date": "Jan 2024 - Jun 2024",
        })
        entries.append({"text": f"Built documented services for module {index}.", "kind": "bullet"})
    sections = [
        _content()["sections"][0],
        {"heading": "Professional Summary", "items": [{"text": "Backend engineer focused on Python and SQL."}]},
        {"heading": "Work Experience", "items": entries},
        _content()["sections"][4],
    ]
    with pytest.raises(rl.ResumeLayoutError) as excinfo:
        rl.render_reference_resume(_content(sections=sections), title="Overflow")

    details = excinfo.value.details
    assert details["status"] == "overflow"
    assert details["protected_sections"]
    assert "A4 page" in details["message"]


def test_latin_extended_content_renders_and_extracts():
    sections = [dict(section) for section in _content()["sections"]]
    sections[0]["items"] = [
        {"text": "Universität Muster, München", "kind": "primary", "date": "Jun 2025"},
        {"text": "Master of Computer Applications (café, naïve, Žižek)", "kind": "secondary"},
    ]
    result = rl.render_reference_resume(_content(sections=sections), title="Unicode resume")

    assert result.page_count == 1
    document = _open(result.pdf)
    try:
        text = document[0].get_text("text")
    finally:
        document.close()
    assert "Universität Muster" in text
    assert "café, naïve, Žižek" in text


def test_characters_outside_the_reference_font_are_refused_not_dropped():
    sections = [dict(section) for section in _content()["sections"]]
    sections[0]["items"] = [
        {"text": "Master of Computer Applications (कृत्रिम बुद्धिमत्ता)", "kind": "secondary"},
    ]
    with pytest.raises(rl.ResumeLayoutError) as excinfo:
        rl.render_reference_resume(_content(sections=sections), title="Devanagari resume")
    details = excinfo.value.details
    assert details["status"] == "unsupported_characters"
    assert details["characters"]
    assert "DOCX" in details["message"]


def test_unknown_sections_are_dropped_from_the_fixed_template():
    sections = _content()["sections"] + [{
        "heading": "Publications",
        "items": [{"text": "A paper about testing."}],
    }]
    result = rl.render_reference_resume(_content(sections=sections), title="Extra sections")
    document = _open(result.pdf)
    try:
        text = document[0].get_text("text")
    finally:
        document.close()
    assert result.page_count == 1
    assert "PUBLICATIONS" not in text
    assert "A paper about testing." not in text


def test_canonical_key_tolerates_punctuation_and_ampersands():
    assert rl.canonical_key("SKILLS AND INTERESTS:") == "skills"
    assert rl.canonical_key("Professional Summary") == "summary"
    assert rl.canonical_key("Original Content") is None
