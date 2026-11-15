"""Regression tests for measured PDF layout (font metrics, pagination, text).

These cover the defects the character-count writer produced: text that used
only about 70% of the printable width, centering estimated from character
counts, awkward contact wrapping, and page breaks that could orphan a heading.
"""
import re

import pytest

from backend.app.api import resume_versions as rv

HEADING_FONTS = {"F2": None}
BODY_FONTS = {"F3": None}

LINE_PATTERN = re.compile(
    rb"BT /(F\d) ([\d.]+) Tf ([\d.]+) Tz "
    rb"([\d.]+) ([\d.]+) ([\d.]+) rg "
    rb"([\d.]+) ([\d.]+) Td <([0-9A-F]*)> Tj ET"
)


def _template(template_id="classic_professional"):
    return rv.TEMPLATES[template_id]


def _font_for(template_id, font_key):
    fonts = _template(template_id)["pdf_fonts"]
    return fonts[1] if font_key == "F2" else fonts[2]


def _pages(pdf):
    streams = re.findall(rb"stream\n(.*?)\nendstream", pdf, re.DOTALL)
    assert streams, "PDF has no content stream"
    return streams


def _lines(pdf, template_id="classic_professional"):
    """Parse rendered text lines out of the PDF content streams."""
    rendered = []
    for page_index, stream in enumerate(_pages(pdf)):
        for match in LINE_PATTERN.finditer(stream):
            font_key, size, scale, _r, _g, _b, x, y, hex_text = match.groups()
            rendered.append({
                "page": page_index,
                "font": _font_for(template_id, font_key.decode("ascii")),
                "size": float(size),
                "scale": float(scale),
                "x": float(x),
                "y": float(y),
                "text": bytes.fromhex(hex_text.decode("ascii")).decode("cp1252"),
            })
    return rendered


def _content(sections):
    return {"sections": sections}


LONG_SENTENCE = (
    "Owned the design, delivery and operational stability of the settlement "
    "platform across three product lines while mentoring four engineers and "
    "running the quarterly reliability review."
)


# --------------------------------------------------------------------------
# Font metrics
# --------------------------------------------------------------------------


def test_measured_widths_reflect_glyph_advances_not_character_counts():
    wide = rv._pdf_measure("MMMMMMMMMM", "Times-Roman", 10)
    narrow = rv._pdf_measure("iiiiiiiiii", "Times-Roman", 10)

    assert wide > narrow * 2
    # Courier is monospaced: every glyph advances 0.6em.
    assert rv._pdf_measure("abcdef", "Courier-Bold", 10) == pytest.approx(36.0)
    assert rv._pdf_measure("", "Times-Roman", 10) == 0.0
    assert rv._pdf_measure("MM", "Times-Roman", 20) == pytest.approx(
        rv._pdf_measure("MM", "Times-Roman", 10) * 2
    )


def test_wrapping_fits_the_printable_width_using_measurement():
    text = " ".join([LONG_SENTENCE] * 3)
    lines = rv._pdf_wrap_text(text, "Times-Roman", 10)

    assert len(lines) > 1
    for line in lines:
        assert rv._pdf_measure(line, "Times-Roman", 10) <= (
            rv._PAGE_CONTENT_WIDTH_PT + 0.01
        )
    # Joining the wrapped lines reproduces the source words exactly.
    assert " ".join(lines).split() == text.split()


def test_wrapping_never_splits_a_word():
    token = "supercalifragilisticexpialidocious" * 8
    assert rv._pdf_measure(token, "Times-Roman", 10) > rv._PAGE_CONTENT_WIDTH_PT

    lines = rv._pdf_wrap_text(f"prefix {token} suffix", "Times-Roman", 10)

    assert lines == ["prefix", token, "suffix"]


def test_rendered_lines_stay_inside_the_printable_column():
    content = _content([{
        "heading": "Experience",
        "items": [{"text": LONG_SENTENCE} for _ in range(4)],
    }])

    pdf = rv._pdf_bytes("Role", content, "modern_minimal")
    right_limit = rv._A4_WIDTH_PT - rv._PAGE_SIDE_MARGIN_PT

    for line in _lines(pdf, "modern_minimal"):
        width = rv._pdf_measure(line["text"], line["font"], line["size"])
        rendered_width = width * line["scale"] / 100
        assert line["x"] >= rv._PAGE_SIDE_MARGIN_PT - 0.01
        assert line["x"] + rendered_width <= right_limit + 0.5


def test_text_uses_most_of_the_printable_width():
    content = _content([{
        "heading": "Professional Summary",
        "items": [{"text": LONG_SENTENCE * 2}],
    }])

    pdf = rv._pdf_bytes("Role", content, "modern_minimal")
    right_limit = rv._A4_WIDTH_PT - rv._PAGE_SIDE_MARGIN_PT
    widest = max(
        line["x"]
        + rv._pdf_measure(line["text"], line["font"], line["size"])
        * line["scale"] / 100
        for line in _lines(pdf, "modern_minimal")
    )

    assert widest / right_limit > 0.95


# --------------------------------------------------------------------------
# Centering and contact blocks
# --------------------------------------------------------------------------


def test_contact_section_is_detected_and_centered_by_measured_width():
    section = {
        "heading": "Contact",
        "items": [{"text": "priya.raman@example.com | +91 98765 43210"}],
    }
    assert rv._pdf_section_is_centered(section) is True

    monthly = {"heading": "Experience", "items": [{"text": LONG_SENTENCE}]}
    assert rv._pdf_section_is_centered(monthly) is False

    pdf = rv._pdf_bytes("Role", _content([section]), "classic_professional")
    centered = [
        line for line in _lines(pdf)
        if line["text"].startswith("priya.raman@example.com")
    ]
    assert len(centered) == 1
    line = centered[0]
    width = rv._pdf_measure(line["text"], line["font"], line["size"])
    left_gap = line["x"] - rv._PAGE_SIDE_MARGIN_PT
    right_gap = (
        rv._A4_WIDTH_PT - rv._PAGE_SIDE_MARGIN_PT - (line["x"] + width)
    )
    assert abs(left_gap - right_gap) <= 1.0


def test_contact_line_is_not_broken_across_numbers():
    section = {
        "heading": "Contact",
        "items": [
            {"text": "priya.raman@example.com | +91 98765 43210 | Bengaluru, India"},
        ],
    }

    contact = "priya.raman@example.com | +91 98765 43210 | Bengaluru, India"
    pdf = rv._pdf_bytes("Role", _content([section]), "modern_minimal")
    rendered = [line["text"] for line in _lines(pdf, "modern_minimal")]

    # The whole contact line fits, so it must not be wrapped mid-number.
    assert contact in rendered
    assert not any(text.endswith("+91 98765") for text in rendered)


# --------------------------------------------------------------------------
# Pagination
# --------------------------------------------------------------------------


def _long_document(entries=30):
    return _content([
        {"heading": "Contact", "items": [{"text": "priya.raman@example.com"}]},
        {
            "heading": "Experience",
            "items": [
                {"text": f"Role {index}: {LONG_SENTENCE}"}
                for index in range(1, entries + 1)
            ],
        },
        {"heading": "Education", "items": [{"text": "B.E. Computer Science, 2019"}]},
    ])


def test_long_resume_paginates_and_numbers_every_page():
    content = _long_document()
    pdf = rv._pdf_bytes("Role", content, "classic_professional")
    page_count = len(re.findall(rb"/Type /Page\b", pdf))

    assert page_count >= 2
    lines = _lines(pdf)
    rendered = [line["text"] for line in lines]
    for page_number in range(1, page_count + 1):
        assert f"Page {page_number} of {page_count}" in rendered
    # No trailing blank page: the last page carries real body text, not just
    # its own footer.
    last_page_body = [
        line for line in lines
        if line["page"] == page_count - 1 and line["y"] > 60
    ]
    assert len(last_page_body) >= 2


def test_heading_is_not_orphaned_at_the_bottom_of_a_page():
    content = _content([
        {
            "heading": "Experience",
            "items": [{"text": LONG_SENTENCE} for _ in range(9)],
        },
        {"heading": "Certifications", "items": [{"text": "AWS Solutions Architect"}]},
        {"heading": "Education", "items": [{"text": "B.E. Computer Science, 2019"}]},
    ])

    pdf = rv._pdf_bytes("Role", content, "modern_minimal")
    lines = _lines(pdf, "modern_minimal")

    for page_index in {line["page"] for line in lines}:
        page_lines = [line for line in lines if line["page"] == page_index]
        # Drop the footer, which is the last drawn text on every page.
        body = [line for line in page_lines if line["y"] > 60]
        if not body:
            continue
        last = min(body, key=lambda line: line["y"])["text"]
        assert not last.isupper(), f"page {page_index + 1} ends on heading {last!r}"


def test_paragraph_taller_than_a_page_is_split_without_losing_words():
    giant = " ".join([LONG_SENTENCE] * 40)
    content = _content([
        {"heading": "Projects", "items": [{"text": giant}]},
    ])

    pdf = rv._pdf_bytes("Role", content, "modern_minimal")
    page_count = len(re.findall(rb"/Type /Page\b", pdf))

    assert page_count >= 2
    rv._validate_export(pdf, "pdf", rv._plain_text(content))


def test_every_template_preserves_all_source_tokens():
    content = _long_document(entries=6)
    expected = rv._plain_text(content)

    for template_id in ("classic_professional", "modern_minimal", "tech_developer"):
        pdf = rv._pdf_bytes("Role", content, template_id)
        assert pdf.startswith(b"%PDF-1.4")
        assert b"/MediaBox [0 0 595.28 841.89]" in pdf
        rv._validate_export(pdf, "pdf", expected)


# --------------------------------------------------------------------------
# Unicode handling
# --------------------------------------------------------------------------


def test_invisible_spacing_characters_are_normalized_for_cp1252():
    text = "priya\u00a0raman\u2009|\u202f2019"
    assert rv._pdf_safe_text(text) == "priya raman | 2019"
    assert rv._pdf_text_hex("\u00a0") == "20"
    assert rv._pdf_safe_text("a\u200bb\ufeffc\u00add") == "abcd"


def test_typographic_punctuation_encodes_through_winansi():
    assert rv._pdf_text_hex("\u2014") == "97"  # em dash
    assert rv._pdf_text_hex("\u2026") == "85"  # ellipsis
    assert rv._pdf_text_hex("\u2019") == "92"  # right single quote


def test_unsupported_scripts_still_defer_to_the_docx_export():
    with pytest.raises(ValueError, match="use DOCX"):
        rv._pdf_text_hex("\u0440\u0435\u0437\u044e\u043c\u0435")


def test_unicode_content_exports_and_validates():
    content = _content([
        {
            "heading": "Professional Summary",
            "items": [{
                "text": "Senior engineer \u2014 payments \u2022 cut failures by 94\u2026",
            }],
        },
    ])

    pdf = rv._pdf_bytes("Role", content, "tech_developer")
    rv._validate_export(pdf, "pdf", rv._plain_text(content))


# --------------------------------------------------------------------------
# Over-long tokens
# --------------------------------------------------------------------------


def test_over_long_word_is_condensed_instead_of_split():
    token = "Python" * 30
    content = _content([
        {"heading": "Skills", "items": [{"text": token}]},
    ])

    pdf = rv._pdf_bytes("Role", content, "modern_minimal")
    condensed = [
        line for line in _lines(pdf, "modern_minimal")
        if line["text"] == token
    ]

    assert len(condensed) == 1
    assert condensed[0]["scale"] < 100
    assert condensed[0]["scale"] >= rv._MIN_HORIZONTAL_SCALE
    rv._validate_export(pdf, "pdf", rv._plain_text(content))
