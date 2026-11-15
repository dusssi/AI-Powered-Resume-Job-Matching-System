"""Header fitting for the reference template: contact wrapping and name scaling.

Two silent failure modes are covered here, both of which used to produce a PDF
that looked plausible while dropping or overflowing content:

* **Contact information** was wrapped into ``_Block.lines`` but only the first
  line was ever placed, so anything past the column edge was discarded. Contact
  lines must now wrap at field (``|``) boundaries onto multiple centred lines,
  preserving every field value, and a header that cannot carry them must be
  refused with a typed error instead of rendering partially.
* **The name** was always set at 24 pt with no width cap, so a long name was
  drawn outside the side margins. It must now scale progressively from 24 pt
  down to no less than 18 pt, stay bold and centred inside the printable
  column, report the final size, and refuse (typed error) below 18 pt.

Nothing here changes the one-page A4 requirement, the reference template, the
mandatory Professional Summary, Caladea typography or the fit ladder.
"""

import pymupdf
import pytest

from backend.app.services import resume_layout as rl

A4_WIDTH = rl.PAGE_WIDTH_PT
LEFT_EDGE = rl.SIDE_MARGIN_PT
RIGHT_EDGE = rl.PAGE_WIDTH_PT - rl.SIDE_MARGIN_PT
TOLERANCE = 0.5


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _document(name="Aarav Sharma", contact_lines=None):
    return {
        "name": name,
        "contact_lines": contact_lines
        if contact_lines is not None
        else ["+91-90000-00000 | aarav@example.com | Hisar, India"],
        "sections": [
            {"heading": "Education", "items": [
                {"text": "Example Institute of Technology, Pune", "kind": "primary",
                 "date": "Expected Jun 2027"},
            ]},
            {"heading": "Professional Summary", "items": [
                {"text": "Backend-focused engineer with verified experience in Python and SQL."},
            ]},
            {"heading": "Work Experience", "items": [
                {"text": "Backend Engineering Intern, Example Analytics", "kind": "primary",
                 "date": "May 2024 - Jun 2024"},
                {"text": "Built and tested FastAPI endpoints for an internal service.",
                 "kind": "bullet"},
            ]},
            {"heading": "Skills & Interests", "items": [
                {"text": "Computer: Python, SQL, Git", "kind": "label", "label": "Computer"},
            ]},
            {"heading": "Certifications", "items": [
                {"text": "NPTEL: Introduction to Machine Learning (Elite)", "kind": "cert"},
            ]},
            {"heading": "Projects", "items": [
                {"text": "Reporting Service | Python, FastAPI, SQLite", "kind": "primary"},
            ]},
        ],
    }


def _render(name="Aarav Sharma", contact_lines=None):
    return rl.render_reference_resume(
        _document(name, contact_lines), title="Header fit"
    )


def _text(result):
    document = pymupdf.open(stream=result.pdf, filetype="pdf")
    try:
        return document[0].get_text("text")
    finally:
        document.close()


def _spans(result):
    document = pymupdf.open(stream=result.pdf, filetype="pdf")
    try:
        page = document[0]
        return [
            span
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
        ]
    finally:
        document.close()


def _contact_spans(result):
    """Header spans: everything drawn above the first section heading."""

    spans = _spans(result)
    for index, span in enumerate(spans):
        if span["text"].strip().isupper() and span["text"].strip() in {
            "EDUCATION", "PROFESSIONAL SUMMARY", "WORK EXPERIENCE",
            "SKILLS & INTERESTS", "CERTIFICATIONS", "PROJECTS",
        }:
            return span, spans[:index]
    raise AssertionError("no section heading found")


def _normalise(text):
    return " ".join(text.split())


def _assert_centred(span):
    left_gap = span["bbox"][0] - LEFT_EDGE
    right_gap = RIGHT_EDGE - span["bbox"][2]
    assert abs(left_gap - right_gap) <= 1.0, (
        f"{span['text']!r} is not centred: left {left_gap:.2f}, right {right_gap:.2f}"
    )


def _assert_inside_column(span):
    assert span["bbox"][0] >= LEFT_EDGE - TOLERANCE, span["text"]
    assert span["bbox"][2] <= RIGHT_EDGE + TOLERANCE, span["text"]


# ---------------------------------------------------------------------------
# Fix 1 — contact information
# ---------------------------------------------------------------------------


def test_normal_contact_lines_render_whole_and_are_not_adjusted():
    result = _render(contact_lines=[
        "+91-90000-00000 | aarav@example.com | Hisar, India",
        "LinkedIn: linkedin.com/in/aarav-example",
    ])
    text = _text(result)

    assert result.page_count == 1
    assert "+91-90000-00000" in text
    assert "aarav@example.com" in text
    assert "Hisar, India" in text
    assert "LinkedIn: linkedin.com/in/aarav-example" in text
    assert not [a for a in result.adjustments if a.reason == "contact_wrapped"]


def test_long_email_and_portfolio_urls_wrap_without_losing_any_field():
    contact = (
        "aarav.sharma.career.inbox@example-portfolio-domain.com | "
        "portfolio.example-portfolio-domain.com/candidates/aarav-sharma/backend-projects"
    )
    result = _render(contact_lines=[contact])
    normalised = _normalise(_text(result))

    assert result.page_count == 1
    # Every field survives, character for character.
    for field in contact.split(" | "):
        assert field in normalised
    assert _normalise(contact) in normalised

    wrapped = [a for a in result.adjustments if a.reason == "contact_wrapped"]
    assert len(wrapped) == 1
    assert wrapped[0].section == "Header"
    assert wrapped[0].original == contact
    assert "\n" in wrapped[0].rendered
    # Nothing was dropped by the adjustment either.
    assert _normalise(wrapped[0].rendered.replace("\n", " ")) == _normalise(contact)


def test_multiple_contact_fields_wrap_at_pipe_boundaries():
    fields = [
        "+91 98765 43210",
        "aarav.sharma@example.com",
        "portfolio.example.com/aarav",
        "github.com/aarav-sharma",
        "linkedin.com/in/aarav-sharma-example",
        "Hisar, Haryana, India",
    ]
    contact = " | ".join(fields)
    result = _render(contact_lines=[contact])
    _, header = _contact_spans(result)
    contact_spans = [span["text"].strip() for span in header[1:]]

    assert len(contact_spans) > 1, "the line should wrap"
    # Preferred break point: every wrapped line but the last ends on a field.
    for line in contact_spans[:-1]:
        assert line.endswith("|"), line
    # No field is ever split across lines.
    joined = " ".join(contact_spans)
    for field in fields:
        assert field in joined
    assert _normalise(contact) in _normalise(_text(result))


def test_167_character_contact_line_preserves_every_character():
    contact = (
        "+91 98765 43210 | aarav.sharma@example.com | portfolio.example.com/aarav | "
        "github.com/aarav-sharma | linkedin.com/in/aarav-sharma-example | "
        "Bengaluru, Karnataka, India"
    )
    assert len(contact) == 167

    result = _render(contact_lines=[contact])
    extracted = _normalise(_text(result))
    heading, header = _contact_spans(result)
    header_text = _normalise(" ".join(span["text"] for span in header))

    assert result.page_count == 1
    assert _normalise(contact) in extracted
    # Character-level proof scoped to the header: no separator is missing.
    assert "AARAV SHARMA" in header_text
    assert header_text.count("|") == contact.count("|")
    for field in contact.split(" | "):
        assert field in extracted
    assert [a for a in result.adjustments if a.reason == "contact_wrapped"]


def test_unicode_contact_information_is_preserved():
    contact_lines = [
        "José Núñez | +91 98765 43210 | München, Deutschland",
        "Portfolio: ejemplo.es/café-naïve",
    ]
    result = _render(contact_lines=contact_lines)
    normalised = _normalise(_text(result))

    assert result.page_count == 1
    for value in ("José Núñez", "München, Deutschland", "café-naïve"):
        assert value in normalised
    for line in contact_lines:
        assert _normalise(line) in normalised


def test_every_wrapped_contact_line_is_centred_and_inside_the_column():
    contact = (
        "+91 98765 43210 | aarav.sharma@example.com | portfolio.example.com/aarav | "
        "github.com/aarav-sharma | Bengaluru, Karnataka, India"
    )
    result = _render(contact_lines=[contact])
    _, header = _contact_spans(result)

    contact_spans = header[1:]
    assert len(contact_spans) > 1
    for span in contact_spans:
        _assert_centred(span)
        _assert_inside_column(span)


def test_single_field_longer_than_the_column_is_split_without_losing_characters():
    url = (
        "https://portfolio.example-portfolio-domain.com/candidates/aarav-sharma/"
        "backend-platform-projects/reporting-service"
    )
    assert rl.text_width(url, "regular", rl.CONTACT_SIZE) > rl.CONTENT_WIDTH_PT
    assert len(rl._wrap_contact_line(url)) > 1

    result = _render(contact_lines=[url])
    stripped = "".join(_normalise(_text(result)).split())

    assert result.page_count == 1
    # With all whitespace removed the URL is intact: no character was lost.
    assert url in stripped
    assert [a for a in result.adjustments if a.reason == "contact_wrapped"]


def test_blank_contact_line_is_ignored_without_crashing():
    assert rl._wrap_contact_line("   ") == [""]

    result = _render(contact_lines=["   |  "])
    assert result.page_count == 1
    assert "AARAV SHARMA" in _text(result)


def test_contact_overflow_returns_a_typed_error_instead_of_a_partial_pdf():
    huge = " | ".join(
        f"https://example.com/candidates/aarav-sharma/portfolio-segment-{index:02d}"
        for index in range(3)
    )
    with pytest.raises(rl.ResumeLayoutError) as excinfo:
        rl.render_reference_resume(
            _document(contact_lines=[huge, huge, huge]), title="Overflow"
        )

    details = excinfo.value.details
    assert details["status"] == "contact_overflow"
    assert details["lines"] > details["limit"]
    assert "too long for the resume header" in details["message"]
    assert "Shorten your contact details" in details["message"]


# ---------------------------------------------------------------------------
# Fix 2 — candidate name
# ---------------------------------------------------------------------------


def test_normal_name_stays_at_24_pt_and_reports_its_size():
    result = _render(name="Aarav Sharma")
    name_span = _spans(result)[0]

    assert result.name_size_pt == rl.NAME_SIZE == 24.0
    assert name_span["size"] == pytest.approx(24.0, abs=0.01)
    assert name_span["text"] == "AARAV SHARMA"
    assert not [a for a in result.adjustments if a.reason == "name_scaled"]
    _assert_centred(name_span)
    _assert_inside_column(name_span)


def test_long_name_scales_progressively_and_records_the_final_size():
    name = "Aarav Krishnamurthy Venkataraman Sharma"
    assert rl.text_width(name.upper(), "bold", rl.NAME_SIZE) > rl.CONTENT_WIDTH_PT

    result = _render(name=name)
    name_span = _spans(result)[0]

    assert result.page_count == 1
    assert rl.NAME_MIN_SIZE <= result.name_size_pt < rl.NAME_SIZE
    # The reported size is exactly what was drawn.
    assert name_span["size"] == pytest.approx(result.name_size_pt, abs=0.01)
    assert name_span["text"] == name.upper()
    _assert_centred(name_span)
    _assert_inside_column(name_span)

    scaled = [a for a in result.adjustments if a.reason == "name_scaled"]
    assert len(scaled) == 1
    assert scaled[0].section == "Header"
    assert scaled[0].original == name
    assert "pt" in scaled[0].rendered


def test_very_long_name_returns_a_typed_error():
    name = "W" * 200
    with pytest.raises(rl.ResumeLayoutError) as excinfo:
        _render(name=name)

    details = excinfo.value.details
    assert details["status"] == "name_overflow"
    assert details["size_pt"] == rl.NAME_MIN_SIZE
    assert "too long to fit across the resume header" in details["message"]
    assert "18" in details["message"]


def test_non_ascii_name_renders_and_stays_inside_the_margins():
    name = "José Núñez Álvarez Öztürk"
    result = _render(name=name)
    name_span = _spans(result)[0]

    assert result.page_count == 1
    assert name_span["text"] == name.upper()
    assert rl.NAME_MIN_SIZE <= result.name_size_pt <= rl.NAME_SIZE
    _assert_centred(name_span)
    _assert_inside_column(name_span)
    assert name.upper() in _normalise(_text(result))


def test_name_fits_exactly_at_the_printable_boundary():
    # Longest all-caps name that still fits at 24 pt, and the next one over.
    count = 1
    while rl.text_width("W" * (count + 1), "bold", rl.NAME_SIZE) <= rl.CONTENT_WIDTH_PT:
        count += 1
    fitting = "W" * count
    overflowing = "W" * (count + 1)
    assert rl.text_width(fitting, "bold", 24.0) <= rl.CONTENT_WIDTH_PT
    assert rl.text_width(overflowing, "bold", 24.0) > rl.CONTENT_WIDTH_PT

    result = _render(name=fitting)
    span = _spans(result)[0]
    assert result.name_size_pt == 24.0
    assert span["size"] == pytest.approx(24.0, abs=0.01)
    _assert_inside_column(span)
    _assert_centred(span)
    # The widest name that fits sits right on the printable edge: adding a single
    # glyph would overflow, so it is within one glyph width of the boundary.
    assert span["bbox"][2] <= RIGHT_EDGE + TOLERANCE
    one_glyph = rl.text_width("W", "bold", rl.NAME_SIZE)
    assert rl.text_width(fitting, "bold", rl.NAME_SIZE) > rl.CONTENT_WIDTH_PT - one_glyph

    scaled = _render(name=overflowing)
    scaled_span = _spans(scaled)[0]
    assert scaled.name_size_pt < 24.0
    assert scaled_span["size"] == pytest.approx(scaled.name_size_pt, abs=0.01)
    _assert_inside_column(scaled_span)
    _assert_centred(scaled_span)


def test_scaling_the_name_never_shrinks_the_rest_of_the_resume():
    normal = _render(name="Aarav Sharma")
    scaled = _render(name="Aarav Krishnamurthy Venkataraman Sharma")

    assert scaled.name_size_pt < normal.name_size_pt
    # Body typography, leading and tier are untouched.
    assert scaled.leading_pt == normal.leading_pt
    assert scaled.tier == normal.tier == 1
    assert scaled.page_count == normal.page_count == 1
    assert rl.BODY_SIZE == 10.45

    body_spans = [
        span for span in _spans(scaled)
        if span["text"].strip() and span["size"] < rl.BODY_SIZE + 0.01
        and span["text"].strip() not in {"•"}
    ]
    assert body_spans
    for span in body_spans:
        assert span["size"] == pytest.approx(rl.BODY_SIZE, abs=0.01), span["text"]
