"""Measured-metrics, wrapping and header-geometry tests for the reference template.

The single-page A4 renderer replaced the old character-count writer. Its
end-to-end behaviour (one page, embedded Caladea, section order, fit ladder,
determinism) is covered by ``test_resume_layout.py`` and ``test_resume_docx.py``.

This module restores the primitive-level guarantees that the retired
``test_resume_pdf_layout.py`` used to assert against the old PDF writer, so that
regressions in the measurement and wrapping layer cannot slip through while the
high-level tests stay green:

* width is measured from real glyph advances, not from character counts;
* wrapped lines fit the printable column and never drop or split ordinary words;
* a pathological token wider than the column is hard-split without losing a
  single character (the untested branch of ``_wrap_runs``);
* every rendered span stays inside the printable area, and body text actually
  uses most of the available width;
* the header follows AC-5 of ``docs/resume-template-reference.md``: the name and
  every contact line are centred by measured width (±1 pt);
* condensation shortens long prose at a natural boundary instead of mid-word.
"""

import pymupdf
import pytest

from backend.app.services import resume_layout as rl

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _document():
    """A complete, renderable reference document (all seven canonical sections)."""

    return {
        "name": "Aarav Sharma",
        "contact_lines": [
            "+91-90000-00000 | aarav@example.com | Hisar, India",
            "LinkedIn: linkedin.com/in/aarav-example",
        ],
        "sections": [
            {
                "heading": "Education",
                "items": [
                    {
                        "text": "Example Institute of Technology, Pune",
                        "kind": "primary",
                        "date": "Expected Jun 2027",
                    },
                    {
                        "text": "Master of Computer Applications (Artificial Intelligence)",
                        "kind": "secondary",
                    },
                ],
            },
            {
                "heading": "Professional Summary",
                "items": [
                    {
                        "text": (
                            "Backend-focused engineer with verified experience in Python, "
                            "FastAPI and SQL, targeting data platform roles. Builds "
                            "documented, tested services."
                        )
                    }
                ],
            },
            {
                "heading": "Work Experience",
                "items": [
                    {
                        "text": "Backend Engineering Intern, Example Analytics",
                        "kind": "primary",
                        "date": "May 2024 - Jun 2024",
                    },
                    {
                        "text": (
                            "Built and tested FastAPI endpoints for an internal reporting "
                            "service, covering request validation and error handling."
                        ),
                        "kind": "bullet",
                    },
                ],
            },
            {
                "heading": "Leadership",
                "items": [
                    {
                        "text": "Technical & Co-Curricular Activities",
                        "kind": "primary",
                        "date": "2023 - 2026",
                    },
                    {"text": "Coordinated a campus coding event.", "kind": "bullet"},
                ],
            },
            {
                "heading": "Skills & Interests",
                "items": [
                    {
                        "text": "Computer: Python, SQL, Git, FastAPI",
                        "kind": "label",
                        "label": "Computer",
                    }
                ],
            },
            {
                "heading": "Certifications",
                "items": [
                    {"text": "NPTEL: Introduction to Machine Learning (Elite)", "kind": "cert"}
                ],
            },
            {
                "heading": "Projects",
                "items": [
                    {"text": "Reporting Service | Python, FastAPI, SQLite", "kind": "primary"}
                ],
            },
        ],
    }


LONG_SENTENCE = (
    "Owned the design, delivery and operational stability of the settlement "
    "platform across three product lines while mentoring four engineers and "
    "running the quarterly reliability review."
)


def _render(document=None):
    return rl.render_reference_resume(document or _document(), title="Metrics resume")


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


def _line_texts(lines):
    return ["".join(text for text, _style in line).rstrip() for line in lines]


LEFT_EDGE = rl.SIDE_MARGIN_PT
RIGHT_EDGE = rl.PAGE_WIDTH_PT - rl.SIDE_MARGIN_PT


# ---------------------------------------------------------------------------
# Measurement
# ---------------------------------------------------------------------------


def test_measured_widths_reflect_glyph_advances_not_character_counts():
    wide = rl.text_width("MMMMMMMMMM")
    narrow = rl.text_width("iiiiiiiiii")

    # Character counting would call these identical; real advances do not.
    assert len("MMMMMMMMMM") == len("iiiiiiiiii")
    assert wide > narrow * 2
    assert rl.text_width("") == 0.0


def test_measured_width_scales_with_type_size_and_style():
    base = rl.text_width("abcdef", "regular", 10)
    assert rl.text_width("abcdef", "regular", 20) == pytest.approx(base * 2)
    assert rl.text_width("Backend Engineering Intern", "bold") > rl.text_width(
        "Backend Engineering Intern", "regular"
    )


# ---------------------------------------------------------------------------
# Wrapping
# ---------------------------------------------------------------------------


def test_wrapping_fits_the_printable_width_and_preserves_words():
    text = " ".join([LONG_SENTENCE] * 3)
    lines = rl._wrap_runs([(text, "regular")], rl.CONTENT_WIDTH_PT, rl.BODY_SIZE)

    assert len(lines) > 1
    for line in lines:
        rendered = "".join(piece for piece, _style in line)
        assert rl.text_width(rendered, "regular", rl.BODY_SIZE) <= rl.CONTENT_WIDTH_PT + 0.01
    # Joining the wrapped lines reproduces the source words exactly.
    assert " ".join(_line_texts(lines)).split() == text.split()


def test_wrapping_does_not_split_ordinary_words():
    words = [f"token{index:02d}" for index in range(40)]
    source = " ".join(words)
    lines = rl._wrap_runs([(source, "regular")], rl.CONTENT_WIDTH_PT, rl.BODY_SIZE)

    produced = " ".join(_line_texts(lines)).split()
    assert produced == words
    for line in _line_texts(lines):
        for word in line.split():
            assert word in words, f"word {word!r} was split across lines"


def test_over_long_token_is_hard_split_without_losing_characters():
    token = "Supercalifragilisticexpialidocious" * 8
    assert rl.text_width(token, "regular", rl.BODY_SIZE) > rl.CONTENT_WIDTH_PT

    lines = rl._wrap_runs(
        [(f"prefix {token} suffix", "regular")], rl.CONTENT_WIDTH_PT, rl.BODY_SIZE
    )
    chunks = [text for text in _line_texts(lines)]

    # The token cannot fit on one line, so it is broken across several, but no
    # character may be dropped and no chunk may exceed the printable column.
    assert len(chunks) > 1
    assert "".join(chunks).replace(" ", "") == f"prefix{token}suffix"
    assert chunks == ["prefix"] + chunks[1:]
    assert chunks[-1] == "suffix"
    for chunk in chunks:
        assert rl.text_width(chunk, "regular", rl.BODY_SIZE) <= rl.CONTENT_WIDTH_PT + 0.01


# ---------------------------------------------------------------------------
# Rendered geometry
# ---------------------------------------------------------------------------


def test_every_rendered_span_stays_inside_the_printable_column():
    result = _render()
    assert result.page_count == 1

    spans = _spans(result)
    assert spans
    for span in spans:
        left, top, right, bottom = span["bbox"]
        assert left >= LEFT_EDGE - 0.5, span["text"]
        assert right <= RIGHT_EDGE + 0.5, span["text"]
        assert top >= rl.TOP_MARGIN_PT - 1.0, span["text"]
        assert bottom <= rl.BOTTOM_LIMIT_PT + 1.0, span["text"]


def test_body_text_uses_most_of_the_printable_width():
    spans = _spans(_render())
    widest = max(span["bbox"][2] - span["bbox"][0] for span in spans)

    # A character-count writer left ~30% of the column empty; measured layout
    # must fill it.
    assert widest / rl.CONTENT_WIDTH_PT >= 0.90


def test_header_name_and_contact_lines_are_centred_ac5():
    spans = _spans(_render())
    header = [span for span in spans if span["text"].strip()][:3]

    name, *contact_lines = header
    assert "AARAV SHARMA" in name["text"].upper()
    for span in [name, *contact_lines]:
        left_gap = span["bbox"][0] - LEFT_EDGE
        right_gap = RIGHT_EDGE - span["bbox"][2]
        assert abs(left_gap - right_gap) <= 1.0, (
            f"{span['text']!r} is not centred: left gap {left_gap:.2f}, "
            f"right gap {right_gap:.2f}"
        )


# ---------------------------------------------------------------------------
# Condensation
# ---------------------------------------------------------------------------


def test_condensation_shortens_at_a_boundary_and_keeps_a_sentence():
    text = (
        "Built and tested FastAPI endpoints for an internal reporting service, covering "
        "request validation, error handling, pagination and idempotency while pairing with "
        "two engineers and documenting every deployment step in the team runbook"
    )
    condensed, reason = rl._condense(text)

    assert reason == "condensed"
    assert len(condensed) < len(text)
    assert condensed.endswith(".")
    # Cut at a word boundary: every word survives intact, with any punctuation
    # left dangling at the cut point trimmed off the final word only.
    kept = condensed.rstrip(".").split()
    source_words = text.split()
    assert kept[:-1] == source_words[: len(kept) - 1]
    assert kept[-1] == source_words[len(kept) - 1].rstrip(".,;:")


def test_condensation_strips_filler_prefixes_and_leaves_short_text_alone():
    shortened, reason = rl._condense("Additionally, we built the reporting API.")
    assert reason == "condensed"
    assert shortened == "We built the reporting API."

    unchanged, empty_reason = rl._condense("Built the reporting API.")
    assert unchanged == "Built the reporting API."
    assert empty_reason == ""


# ---------------------------------------------------------------------------
# Known defects (tracked, not accepted)
#
# Both of these are open-blocking for the current delivery: neither the
# renderer nor the API validates the width of the header, so the failure is
# silent. They are marked strict xfail so CI stays green while the defect is
# outstanding, and trips as soon as the behaviour is fixed.
# ---------------------------------------------------------------------------

LONG_CONTACT = (
    "+91 98765 43210 | aarav.sharma@example.com | portfolio.example.com/aarav | "
    "github.com/aarav-sharma | linkedin.com/in/aarav-sharma-example | "
    "Bengaluru, Karnataka, India"
)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "known defect: contact lines are drawn unwrapped and their width is never "
        "validated, so PyMuPDF clips everything past the page edge and the tail of a "
        "long contact line is lost with no error and no adjustment record"
    ),
)
def test_contact_line_wider_than_the_column_keeps_every_character():
    assert rl.text_width(LONG_CONTACT, "regular", rl.CONTACT_SIZE) > rl.CONTENT_WIDTH_PT

    result = _render({**_document(), "contact_lines": [LONG_CONTACT]})

    # Every fact the source supplied must survive into the rendered PDF.
    assert LONG_CONTACT in _text(result)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "known defect: an over-long name is centred with no width cap, so it is drawn "
        "outside the side margins instead of being scaled or refused"
    ),
)
def test_long_name_stays_inside_the_side_margins():
    result = _render(
        {**_document(), "name": "Aarav Krishnamurthy Venkataraman Sharma"}
    )
    name = _spans(result)[0]

    assert "AARAV KRISHNAMURTHY" in name["text"].upper()
    assert name["bbox"][0] >= LEFT_EDGE - 0.5
    assert name["bbox"][2] <= RIGHT_EDGE + 0.5

