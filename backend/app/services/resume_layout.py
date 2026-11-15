"""Reference single-page A4 resume renderer.

Implements the approved specification in ``docs/resume-template-reference.md``:

* A4 page (595.276 x 841.890 pt), reference proportions, black text;
* embedded Caladea (SIL OFL 1.1) with a ToUnicode map so text stays extractable;
* fixed section order, including the mandatory PROFESSIONAL SUMMARY;
* uppercase bold headings with a 0.48 pt rule 3.35 pt below the baseline;
* left-aligned entry lines with right-aligned dates, Symbol-style bullets;
* a deterministic fit ladder (condense -> compress -> omit -> refuse) with a
  per-item adjustment report; the full content is never destroyed;
* the produced PDF is re-opened and its page count asserted to be exactly 1.

The renderer is pure and deterministic: the same input produces byte-identical
output, which is what lets the preview and the download share one artefact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import re

try:  # PyMuPDF is an existing runtime dependency (requirements.txt).
    import pymupdf
except ImportError:  # pragma: no cover - defensive: requirements pin PyMuPDF
    pymupdf = None

# --- Geometry (docs/resume-template-reference.md §3) -----------------------
PAGE_WIDTH_PT = 595.276
PAGE_HEIGHT_PT = 841.890
SIDE_MARGIN_PT = 68.62
CONTENT_WIDTH_PT = PAGE_WIDTH_PT - 2 * SIDE_MARGIN_PT
TOP_MARGIN_PT = 58.46
BOTTOM_MARGIN_PT = 59.42
BOTTOM_LIMIT_PT = PAGE_HEIGHT_PT - BOTTOM_MARGIN_PT

# --- Type scale (§1.1) -----------------------------------------------------
NAME_SIZE = 24.0
#: A name that does not fit the column at 24 pt is scaled down progressively to
#: this floor, and refused (typed error) if it still does not fit there.
NAME_MIN_SIZE = 18.0
NAME_SIZE_STEP = 0.5
#: Contact fields supplied per resume (contract shared with the API layer).
MAX_CONTACT_SOURCE_LINES = 3
#: Rendered contact lines, after wrapping, that the header can carry.
MAX_CONTACT_LINES = 6
CONTACT_SIZE = 11.05
HEADING_SIZE = 10.45
BODY_SIZE = 10.45
BODY_LEADING = 12.9
COMPRESSED_LEADING_FLOOR = 12.0
RULE_THICKNESS_PT = 0.48

# --- Vertical rhythm (§1.1) ------------------------------------------------
NAME_TOP_TO_BASELINE = 25.1
NAME_TO_CONTACT_BASELINE = 17.5
CONTACT_LINE_GAP = 13.2
HEADING_RULE_OFFSET = 3.35
RULE_TO_ENTRY = 10.35
ENTRY_SECONDARY_GAP = 12.3
ENTRY_GAP = 24.6
SECTION_GAP = 24.9
FIRST_SECTION_GAP = 36.9
BULLET_X_PT = SIDE_MARGIN_PT + 18.0
BULLET_TEXT_X_PT = SIDE_MARGIN_PT + 36.0
DATE_GUTTER_PT = 18.0

# --- Content model ---------------------------------------------------------
#: Canonical section order and labels (§2). ``PROFESSIONAL SUMMARY`` is
#: mandatory; the others are rendered only when they carry verified content.
CANONICAL_SECTIONS: tuple[tuple[str, str], ...] = (
    ("education", "EDUCATION"),
    ("summary", "PROFESSIONAL SUMMARY"),
    ("experience", "WORK EXPERIENCE"),
    ("leadership", "LEADERSHIP"),
    ("skills", "SKILLS & INTERESTS"),
    ("certifications", "CERTIFICATIONS"),
    ("projects", "PROJECTS"),
)

MANDATORY_SECTIONS = frozenset({"summary"})

_HEADING_ALIASES: dict[str, str] = {
    "education": "education",
    "academics": "education",
    "academic background": "education",
    "qualifications": "education",
    "summary": "summary",
    "professional summary": "summary",
    "profile": "summary",
    "professional profile": "summary",
    "objective": "summary",
    "career objective": "summary",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment": "experience",
    "employment history": "experience",
    "internship": "experience",
    "internships": "experience",
    "leadership": "leadership",
    "positions of responsibility": "leadership",
    "responsibilities": "leadership",
    "extracurricular": "leadership",
    "activities": "leadership",
    "skills": "skills",
    "skills & interests": "skills",
    "skills and interests": "skills",
    "technical skills": "skills",
    "core skills": "skills",
    "certifications": "certifications",
    "certificates": "certifications",
    "courses": "certifications",
    "licenses": "certifications",
    "projects": "projects",
    "academic projects": "projects",
    "personal projects": "projects",
}

@lru_cache(maxsize=4)
def _font_coverage(style: str = "regular") -> frozenset[int]:
    """Code points the embedded font can actually draw."""

    if pymupdf is None:  # pragma: no cover
        return frozenset()
    font = pymupdf.Font(fontfile=str(FONT_FILES[style]))
    coverage: set[int] = set()
    for code in range(0x20, 0x3000):
        try:
            if font.has_glyph(code):
                coverage.add(code)
        except Exception:  # noqa: BLE001 - font backend quirks
            continue
    return frozenset(coverage)


def unsupported_characters(values) -> list[str]:
    """Characters the reference font cannot render (they would become tofu)."""

    coverage = _font_coverage()
    missing: list[str] = []
    for value in values:
        for char in str(value or ""):
            if char in "\n\r\t":
                continue
            if ord(char) not in coverage and char not in missing:
                missing.append(char)
    return missing


def document_text_values(document: dict) -> list[str]:
    values = [document.get("name", "")]
    values.extend(document.get("contact_lines") or [])
    for section in document.get("sections", []):
        for item in section.get("items", []):
            values.append(item.get("text", ""))
            values.append(item.get("date", ""))
    return values


def canonical_key(heading: str) -> str | None:
    """Return the canonical section key for a heading, or ``None``."""

    key = " ".join(str(heading or "").replace("&", " and ").split()).casefold().rstrip(":")
    key = re.sub(r"[^a-z0-9 ]+", " ", key)
    key = " ".join(key.split())
    if key in _HEADING_ALIASES:
        return _HEADING_ALIASES[key]
    if key.replace(" and ", " & ") in _HEADING_ALIASES:
        return _HEADING_ALIASES[key.replace(" and ", " & ")]
    return _HEADING_ALIASES.get(" ".join(key.split()))


#: Sections whose content is condensed/omitted only after project and
#: experience bullets, and certifications last (§4.3 step 4).
_OMISSION_ORDER = ("projects", "experience", "leadership", "certifications")

_DATE_RE = re.compile(
    r"(?:\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*\d{4}"
    r"|\b(?:19|20)\d{2}\b|\bexpected\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*\d{4}"
    r"|\bpresent\b|\bcurrent\b)",
    re.IGNORECASE,
)
_SEPARATORS = re.compile(r"\s*(?:[–—-]|to)\s*", re.IGNORECASE)


class ResumeLayoutError(ValueError):
    """The document cannot be rendered as one page without losing protected content."""

    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.details = details or {}


@dataclass(frozen=True)
class Adjustment:
    section: str
    index: int
    original: str
    rendered: str
    reason: str  # "condensed" | "omitted_low_relevance" | "trimmed_to_three_lines"

    def as_dict(self) -> dict:
        return {
            "section": self.section,
            "index": self.index,
            "original": self.original,
            "rendered": self.rendered,
            "reason": self.reason,
        }


@dataclass
class RenderResult:
    pdf: bytes
    page_count: int
    adjustments: list[Adjustment]
    sha256: str
    leading_pt: float
    tier: int = 1
    metadata: dict = field(default_factory=dict)
    #: Final name size in points (24 pt, scaled down to no less than 18 pt).
    name_size_pt: float = NAME_SIZE

    @property
    def adjustments_payload(self) -> list[dict]:
        return [item.as_dict() for item in self.adjustments]


# --- Fonts -----------------------------------------------------------------
FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FONT_FILES = {
    "regular": FONT_DIR / "Caladea-Regular.ttf",
    "bold": FONT_DIR / "Caladea-Bold.ttf",
    "italic": FONT_DIR / "Caladea-Italic.ttf",
    "bolditalic": FONT_DIR / "Caladea-BoldItalic.ttf",
}
_FONT_NAMES = {
    "regular": "caladea",
    "bold": "caladea-bold",
    "italic": "caladea-italic",
    "bolditalic": "caladea-bolditalic",
}
_FONT_CACHE: dict[str, "pymupdf.Font"] = {}


class MissingFontError(RuntimeError):
    """A required font file is unavailable; the renderer must not fall back."""


def _font(style: str) -> "pymupdf.Font":
    if pymupdf is None:  # pragma: no cover
        raise MissingFontError("PyMuPDF is required to render resumes.")
    if style not in _FONT_CACHE:
        path = FONT_FILES[style]
        if not path.is_file():
            raise MissingFontError(f"Required font file is missing: {path.name}")
        _FONT_CACHE[style] = pymupdf.Font(fontfile=str(path))
    return _FONT_CACHE[style]


def _width(text: str, style: str, size: float) -> float:
    return float(_font(style).text_length(text, fontsize=size))


def text_width(text: str, style: str = "regular", size: float = BODY_SIZE) -> float:
    """Width in points of ``text`` rendered in the embedded Caladea face."""

    return _width(text, style, size)


# --- Wrapping --------------------------------------------------------------
_TOKEN_RE = re.compile(r"\S+\s*")


def _wrap_runs(
    runs: list[tuple[str, str]], max_width: float, size: float
) -> list[list[tuple[str, str]]]:
    """Greedy wrap of styled runs into lines that fit ``max_width``."""

    tokens: list[tuple[str, str, bool]] = []  # (word, style, trailing_space)
    for text, style in runs:
        for match in _TOKEN_RE.finditer(text):
            token = match.group(0)
            stripped = token.strip()
            if not stripped:
                continue
            tokens.append((stripped, style, token != stripped))
    if not tokens:
        return [[("", runs[0][1] if runs else "regular")]]

    lines: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] = []
    current_width = 0.0
    for word, style, trailing_space in tokens:
        piece = word + (" " if trailing_space else "")
        piece_width = _width(piece, style, size)
        if current and current_width + piece_width > max_width:
            lines.append(current)
            current = []
            current_width = 0.0
            piece = word
            piece_width = _width(word, style, size)
        if piece_width > max_width:  # single very long token: hard split
            while piece:
                take = len(piece)
                while take > 1 and _width(piece[:take], style, size) > max_width:
                    take -= 1
                chunk, piece = piece[:take], piece[take:]
                if current:
                    lines.append(current)
                    current, current_width = [], 0.0
                if _width(chunk, style, size) > max_width or not piece:
                    lines.append([(chunk, style)])
                else:
                    current = [(chunk, style)]
                    current_width = _width(chunk, style, size)
            continue
        if current:
            # keep the separating space on the previous run
            last_text, last_style = current[-1]
            current[-1] = (last_text + " ", last_style)
        current.append((word, style))
        current_width += piece_width
    if current:
        lines.append(current)
    return lines


def _plain(lines: list[list[tuple[str, str]]]) -> list[str]:
    return ["".join(text for text, _style in line).rstrip() for line in lines]


# --- Contact wrapping ------------------------------------------------------
_CONTACT_SEPARATOR = re.compile(r"\s*\|\s*")


def _contact_segments(line: str) -> list[str]:
    """Split a contact line into field segments, keeping ``|`` on the field."""

    parts = [part.strip() for part in _CONTACT_SEPARATOR.split(line) if part.strip()]
    if not parts:
        return []
    if len(parts) == 1:
        return [parts[0]]
    return [f"{part} |" for part in parts[:-1]] + [parts[-1]]


def _wrap_contact_line(
    line: str, width: float = CONTENT_WIDTH_PT, size: float = CONTACT_SIZE
) -> list[str]:
    """Wrap one contact line into centred lines, preferring field boundaries.

    Fields are packed whole so a phone number, email or URL is never split;
    only a single field wider than the column falls back to word wrapping.
    No character is ever dropped.
    """

    segments = _contact_segments(line)
    if not segments:
        return [""]

    lines: list[str] = []
    current = ""
    for segment in segments:
        candidate = f"{current} {segment}".strip()
        if current and text_width(candidate, "regular", size) > width:
            lines.append(current)
            current = segment
        else:
            current = candidate
        if text_width(current, "regular", size) > width:
            # e.g. a single very long URL: break it on spaces / hard-split.
            pieces = _plain(_wrap_runs([(current, "regular")], width, size))
            lines.extend(pieces[:-1])
            current = pieces[-1]
    if current:
        lines.append(current)
    return lines


def _wrap_contact_lines(
    lines: list[str],
) -> tuple[list[str], list["Adjustment"]]:
    """Wrap every contact line and report what wrapping did.

    Raises :class:`ResumeLayoutError` when the header cannot carry the result.
    """

    wrapped: list[str] = []
    adjustments: list[Adjustment] = []
    for position, line in enumerate(lines):
        pieces = _wrap_contact_line(line)
        wrapped.extend(pieces)
        if len(pieces) > 1:
            adjustments.append(Adjustment(
                section="Header",
                index=position,
                original=line,
                rendered="\n".join(pieces),
                reason="contact_wrapped",
            ))

    if len(wrapped) > MAX_CONTACT_LINES:
        raise ResumeLayoutError(
            "Contact information does not fit in the header.",
            details={
                "status": "contact_overflow",
                "lines": len(wrapped),
                "limit": MAX_CONTACT_LINES,
                "message": (
                    "The contact information is too long for the resume header: it "
                    f"wraps to {len(wrapped)} lines and at most {MAX_CONTACT_LINES} fit. "
                    "Shorten your contact details (for example, keep one profile link "
                    "and drop the city) and try again."
                ),
            },
        )
    return wrapped, adjustments


# --- Name fitting ----------------------------------------------------------
def fit_name_size(name: str) -> float:
    """Largest size between :data:`NAME_MIN_SIZE` and :data:`NAME_SIZE` that fits.

    The name is set in bold capitals, so it is measured exactly as drawn. Raises
    :class:`ResumeLayoutError` when it still overflows the printable column at
    the floor size, rather than drawing outside the margins.
    """

    upper = name.upper()
    size = NAME_SIZE
    while size > NAME_MIN_SIZE:
        if text_width(upper, "bold", size) <= CONTENT_WIDTH_PT:
            return size
        size = max(NAME_MIN_SIZE, round(size - NAME_SIZE_STEP, 2))

    if text_width(upper, "bold", size) > CONTENT_WIDTH_PT:
        raise ResumeLayoutError(
            "The candidate name is too long for the header.",
            details={
                "status": "name_overflow",
                "size_pt": size,
                "message": (
                    "The candidate name is too long to fit across the resume header, "
                    f"even at {size:g} pt. Use the name as it should appear on the CV "
                    "(initials are acceptable) and try again."
                ),
            },
        )
    return size


def fit_header(document: dict) -> tuple[list[str], float, list[Adjustment]]:
    """Fit the resume header, shared by the PDF and DOCX renderers.

    Returns ``(contact_lines, name_size, adjustments)`` where ``contact_lines``
    are already wrapped to the printable column and ``name_size`` is the size the
    name must be drawn at. Raises :class:`ResumeLayoutError` when either cannot
    be fitted, so neither renderer can emit an incomplete document.
    """

    name = document.get("name") or ""
    name_size = fit_name_size(name) if name else NAME_SIZE

    adjustments: list[Adjustment] = []
    if name and name_size < NAME_SIZE:
        adjustments.append(Adjustment(
            section="Header", index=0, original=name,
            rendered=f"{name_size:g} pt", reason="name_scaled",
        ))

    wrapped, contact_adjustments = _wrap_contact_lines(
        list(document.get("contact_lines") or [])[:MAX_CONTACT_SOURCE_LINES]
    )
    adjustments.extend(contact_adjustments)
    return wrapped, name_size, adjustments


# --- Content normalisation -------------------------------------------------


def split_date(text: str) -> tuple[str, str]:
    """Split a trailing date range from an entry line.

    ``"Android Developer, Acme   May 2024 - Jun 2024"`` ->
    ``("Android Developer, Acme", "May 2024 - Jun 2024")``.
    Only a date at the end of the line is split, so mid-sentence years in a
    bullet are never mistaken for a date column.
    """

    value = " ".join(str(text or "").split())
    if not value:
        return "", ""
    match = _DATE_RE.search(value)
    if not match:
        return value, ""
    # Look for the last run of date-like tokens at the end of the line.
    tail = value[match.start():]
    if _DATE_RE.fullmatch(tail.strip()):
        primary = value[: match.start()].strip(" ,;|-")
        return primary, tail.strip()
    pieces = _SEPARATORS.split(tail)
    if len(pieces) == 2 and all(_DATE_RE.search(piece.strip()) for piece in pieces):
        primary = value[: match.start()].strip(" ,;|-")
        return primary, tail.strip()
    return value, ""


def _normalise_items(items: list) -> list[dict]:
    normalised: list[dict] = []
    for item in items or []:
        if isinstance(item, str):
            item = {"text": item}
        if not isinstance(item, dict):
            continue
        text = " ".join(str(item.get("text") or "").split())
        if not text:
            continue
        entry = {"text": text}
        for key in ("kind", "date", "label"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                entry[key] = value if key != "date" else " ".join(value.split())
        normalised.append(entry)
    return normalised


def normalise_content(content: dict) -> dict:
    """Map draft/profile content onto the canonical A4 document model."""

    header = content.get("header") if isinstance(content, dict) else None
    name = ""
    contact_lines: list[str] = []
    if isinstance(header, dict):
        name = " ".join(str(header.get("name") or "").split())
        contact_lines = [
            " ".join(str(line).split())
            for line in header.get("contact_lines") or []
            if str(line).strip()
        ]
    else:  # fallback: top-level keys used by the draft response
        name = " ".join(str((content or {}).get("name") or "").split())
        contact_lines = [
            " ".join(str(line).split())
            for line in (content or {}).get("contact_lines") or []
            if str(line).strip()
        ]

    by_key: dict[str, dict] = {}
    for section in (content or {}).get("sections") or []:
        if not isinstance(section, dict):
            continue
        key = canonical_key(section.get("heading") or section.get("key") or "")
        if key is None:
            continue
        items = _normalise_items(section.get("items"))
        if not items:
            continue
        existing = by_key.get(key)
        if existing:
            existing["items"].extend(items)
        else:
            by_key[key] = {"key": key, "items": items}

    ordered: list[dict] = []
    for key, label in CANONICAL_SECTIONS:
        section = by_key.get(key)
        if section is None:
            if key in MANDATORY_SECTIONS:
                continue  # reported as needs_input before rendering
            continue
        if key == "education":
            section["items"] = _structure_education(section["items"])
        elif key in {"experience", "leadership", "projects"}:
            section["items"] = _structure_entries(section["items"])
        elif key == "skills":
            section["items"] = _structure_skill_lines(section["items"])
        elif key == "certifications":
            section["items"] = _structure_certifications(section["items"])
        section["heading"] = label
        ordered.append(section)
    return {"name": name, "contact_lines": contact_lines, "sections": ordered}


_INSTITUTION_RE = re.compile(
    r"\b(university|institute|college|school|academy|polytechnic|iit|nit|iiit|bits)\b",
    re.IGNORECASE,
)
_DEGREE_RE = re.compile(
    r"\b(bachelor|master|b\.?tech|m\.?tech|b\.?e\b|m\.?e\b|b\.?sc|m\.?sc|b\.?c\.?a|m\.?c\.?a|"
    r"b\.?com|m\.?com|mba|ph\.?d|diploma|intermediate|high school|senior secondary|"
    r"class (?:10|12)|12th|10th|cbse|icse|graduation|post[- ]graduation)\b",
    re.IGNORECASE,
)


def _structure_education(items: list[dict]) -> list[dict]:
    """Split education lines into bold institution lines and italic degree lines.

    A line without a date is a qualification line when it looks like a degree or
    when it follows an institution line and does not itself name an institution.
    """

    structured: list[dict] = []
    for item in items:
        text = " ".join(item["text"].split())
        if item.get("kind"):
            structured.append(dict(item))
            continue
        primary, date = split_date(text)
        if item.get("date") and not date:
            date = item["date"]
        body = primary or text
        is_degree = bool(_DEGREE_RE.search(body)) and not _INSTITUTION_RE.search(body)
        is_institution = bool(_INSTITUTION_RE.search(body))
        if date and is_degree and structured and structured[-1].get("kind") == "primary":
            # "Bachelor of ... Jun 2025" directly under its institution
            structured.append({"text": body, "kind": "secondary"})
            structured[-2]["date"] = date
            continue
        if not date and not is_institution and (is_degree or (structured and structured[-1].get("kind") == "primary")):
            structured.append({"text": body, "kind": "secondary"})
            continue
        structured.append({
            "text": body,
            "kind": "primary",
            **({"date": date} if date else {}),
        })
    return structured


def _structure_entries(items: list[dict]) -> list[dict]:
    structured: list[dict] = []
    header_pending = True
    for item in items:
        if item.get("kind"):
            structured.append(dict(item))
            header_pending = False
            continue
        primary, date = split_date(item["text"])
        if header_pending or date:
            structured.append({
                "text": item["text"],
                "kind": "primary",
                **({"date": date} if date else {}),
            })
            header_pending = False
        else:
            structured.append({"text": item["text"], "kind": "bullet"})
    return structured


_LABELLED_RE = re.compile(r"^([^:]{2,40}):\s*(.+)$")


def _structure_skill_lines(items: list[dict]) -> list[dict]:
    structured: list[dict] = []
    for item in items:
        text = item["text"]
        match = _LABELLED_RE.match(text)
        if match:
            structured.append({
                "text": text,
                "kind": "label",
                "label": match.group(1).strip(),
            })
        else:
            structured.append({"text": text, "kind": "plain"})
    return structured


def _structure_certifications(items: list[dict]) -> list[dict]:
    return [
        {"text": item["text"], "kind": item.get("kind", "cert")}
        for item in items
    ]


# --- Layout ----------------------------------------------------------------
@dataclass
class _Block:
    """One drawable block: a heading (with rule) or a wrapped line group.

    ``role`` drives the vertical rhythm in :func:`_positions`; ``kind`` drives
    the drawing pass in :func:`_draw`.
    """

    role: str                      # name | contact | heading | entry | secondary | bullet | label | cert | paragraph
    lines: list[list[tuple[str, str]]]
    kind: str = "line"             # name | contact | heading | line
    style: str = "regular"
    size: float = BODY_SIZE
    date: str = ""
    date_style: str = "regular"
    section: str = ""
    index: int = 0

    @property
    def bullet(self) -> bool:
        return self.role in {"bullet", "cert"}


def _paragraph_lines(text: str, width: float = CONTENT_WIDTH_PT) -> list[str]:
    return _plain(_wrap_runs([(text, "regular")], width, BODY_SIZE))


def _entry_primary(text: str, date: str) -> _Block:
    """Bold entry line; the wrap width leaves room for the right-aligned date."""

    date_width = text_width(date, "regular", BODY_SIZE) if date else 0.0
    available = CONTENT_WIDTH_PT - (date_width + DATE_GUTTER_PT if date else 0.0)
    runs = _wrap_runs([(text, "bold")], available, BODY_SIZE)
    if date and len(runs) > 1:  # a second line may use the full width
        rest = _wrap_runs([(text, "bold")], CONTENT_WIDTH_PT, BODY_SIZE)
        if len(rest) == len(runs):  # identical line count: keep the narrower wrap
            runs = runs
    return _Block(role="entry", kind="line", style="bold", lines=runs,
                  date=date, date_style="regular")


def _entry_blocks(section_key: str, section_label: str, items: list[dict]) -> list[_Block]:
    blocks: list[_Block] = []
    for index, item in enumerate(items):
        kind = item.get("kind") or ("bullet" if section_key in {"experience", "leadership", "projects"} else "text")
        text = item["text"]
        if section_key in {"experience", "leadership", "projects"}:
            if kind == "primary":
                primary, date = split_date(text)
                date = item.get("date") or date
                block = _entry_primary(primary or text, date)
            else:
                block = _Block(
                    role="bullet", kind="line", style="regular",
                    lines=_wrap_runs([(text, "regular")], CONTENT_WIDTH_PT - 36.0, BODY_SIZE),
                )
        elif section_key == "education":
            if kind == "secondary":
                block = _Block(
                    role="secondary", kind="line", style="italic",
                    lines=_wrap_runs([(text, "italic")], CONTENT_WIDTH_PT, BODY_SIZE),
                )
            else:
                primary, date = split_date(text)
                date = item.get("date") or date
                block = _entry_primary(primary or text, date)
        elif section_key == "skills":
            label = item.get("label")
            if label and text.startswith(f"{label}:"):
                rest = text[len(label) + 1:].strip()
                runs = [(f"{label}:", "italic"), (f" {rest}" if rest else "", "regular")]
            else:
                runs = [(text, "regular")]
            block = _Block(role="label", kind="line", lines=_wrap_runs(runs, CONTENT_WIDTH_PT, BODY_SIZE))
        elif section_key == "certifications":
            match = _LABELLED_RE.match(text)
            if match:
                runs = [(f"{match.group(1).strip()}:", "bold"),
                        (" " + match.group(2).strip(), "regular")]
            else:
                runs = [(text, "regular")]
            block = _Block(
                role="cert", kind="line",
                lines=_wrap_runs(runs, CONTENT_WIDTH_PT - 36.0, BODY_SIZE),
            )
        else:
            block = _Block(
                role="paragraph", kind="line",
                lines=_wrap_runs([(text, "regular")], CONTENT_WIDTH_PT, BODY_SIZE),
            )
        block.section = section_label
        block.index = index
        blocks.append(block)
    return blocks


def _document_blocks(
    document: dict, *, summary_text: str, name_size: float = NAME_SIZE
) -> list[_Block]:
    blocks: list[_Block] = []
    if document["name"]:
        blocks.append(_Block(
            role="name", kind="name", style="bold", size=name_size,
            lines=[[(document["name"].upper(), "bold")]],
        ))
    for index, line in enumerate(document["contact_lines"]):
        blocks.append(_Block(
            role="contact", kind="contact", size=CONTACT_SIZE,
            lines=_wrap_runs([(line, "regular")], CONTENT_WIDTH_PT, CONTACT_SIZE),
            index=index,
        ))
    sections = [dict(section) for section in document["sections"]]
    has_summary = any(section["key"] == "summary" for section in sections)
    if not has_summary and summary_text:
        sections.append({
            "key": "summary",
            "heading": "PROFESSIONAL SUMMARY",
            "items": [{"text": summary_text, "kind": "paragraph"}],
        })
    order = {key: position for position, (key, _label) in enumerate(CANONICAL_SECTIONS)}
    sections.sort(key=lambda section: order.get(section.get("key"), 99))
    for section in sections:
        label = dict(CANONICAL_SECTIONS).get(section["key"], section["heading"])
        blocks.append(_Block(role="heading", kind="heading", style="bold",
                             lines=[[(label, "bold")]], section=label))
        if section["key"] == "summary":
            text = " ".join(item["text"] for item in section["items"])
            for line_index, line in enumerate(_paragraph_lines(text)):
                blocks.append(_Block(role="paragraph", kind="line",
                                     lines=[[(line, "regular")]],
                                     section=label, index=line_index))
        else:
            blocks.extend(_entry_blocks(section["key"], label, section["items"]))
    return blocks


#: Gap model (docs/resume-template-reference.md §1.1), in points.
_GAP_AFTER_HEADING = RULE_TO_ENTRY            # rule sits at +3.35, then 10.35 to body
_GAP_ENTRY = ENTRY_GAP                        # 24.6 between entries
_GAP_SECONDARY = ENTRY_SECONDARY_GAP          # 12.3 entry -> its qualification line
_GAP_LINE = BODY_LEADING                      # 12.9 between bullets / skills / certs
_GAP_SECTION = SECTION_GAP                    # 24.9 heading -> heading
_GAP_FIRST_SECTION = FIRST_SECTION_GAP        # 36.9 contact -> first heading


def _positions(blocks: list[_Block], *, leading: float, gap_scale: float) -> list[dict]:
    """Return per-line absolute baselines in page coordinates (top-origin)."""

    placed: list[dict] = []
    cursor = TOP_MARGIN_PT + NAME_TOP_TO_BASELINE
    previous_role = ""
    seen_section = False

    def scaled(gap: float) -> float:
        return gap * gap_scale

    for block in blocks:
        role = block.role
        if role in {"name", "contact"}:
            # Header blocks may wrap over several lines; every line is placed so
            # no contact field can be silently dropped.
            for line_index, line in enumerate(block.lines):
                if line_index == 0:
                    if role == "contact":
                        cursor += (
                            NAME_TO_CONTACT_BASELINE
                            if previous_role == "name"
                            else CONTACT_LINE_GAP
                        )
                else:
                    cursor += CONTACT_LINE_GAP
                placed.append({"block": block, "baseline": cursor, "line": line,
                               "line_index": line_index})
            previous_role = role
            continue
        if role == "heading":
            cursor += scaled(_GAP_FIRST_SECTION if not seen_section else _GAP_SECTION)
            seen_section = True
            placed.append({"block": block, "baseline": cursor, "line": block.lines[0],
                           "line_index": 0})
            cursor += HEADING_RULE_OFFSET
            previous_role = role
            continue

        gap = _line_gap(role, previous_role)
        cursor += scaled(gap)
        for line_index, line in enumerate(block.lines):
            if line_index:
                cursor += leading
            placed.append({"block": block, "baseline": cursor, "line": line,
                           "line_index": line_index})
        previous_role = role
    return placed


def _line_gap(role: str, previous_role: str, *, first_line: bool = True) -> float:
    """Vertical space before the first line of a block, from the gap model."""

    if previous_role == "":
        return 0.0
    if previous_role == "heading":
        return _GAP_AFTER_HEADING
    if role == "entry":
        return _GAP_ENTRY
    if role == "secondary":
        return _GAP_SECONDARY
    if role in {"bullet", "cert"}:
        return _GAP_LINE
    if role == "label":
        return _GAP_LINE
    if role == "paragraph":
        return _GAP_LINE if previous_role == "paragraph" else 0.0
    return 0.0


def _document_height(placed: list[dict], *, leading: float) -> float:
    if not placed:
        return 0.0
    last = placed[-1]["baseline"]
    block = placed[-1]["block"]
    if block.kind == "heading":
        last += HEADING_RULE_OFFSET
    return last


def _fits(placed: list[dict], *, leading: float) -> bool:
    return _document_height(placed, leading=leading) <= BOTTOM_LIMIT_PT


def _condense(text: str, limit: int = 220) -> tuple[str, str]:
    """Deterministic, meaning-preserving shortening.

    Returns ``(text, reason)`` where reason is empty when unchanged.
    """

    collapsed = " ".join(text.split())
    cleaned = re.sub(r"\s+([,.;:])", r"\1", collapsed)
    cleaned = re.sub(r"\.{2,}", ".", cleaned)
    prefixes = ("Additionally, ", "Moreover, ", "Furthermore, ", "Also, ")
    changed = False
    for prefix in prefixes:
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):]
            cleaned = cleaned[:1].upper() + cleaned[1:]
            changed = True
    if len(cleaned) > limit:
        cut = cleaned.rfind(". ", 0, limit)
        if cut == -1:
            cut = cleaned.rfind("; ", 0, limit)
        if cut == -1:
            cut = cleaned.rfind(", ", 0, limit)
        if cut == -1:
            cut = cleaned.rfind(" ", 0, limit)
        if cut > 0:
            cleaned = cleaned[: cut + 1].rstrip(" ,;")
            if not cleaned.endswith("."):
                cleaned += "."
            changed = True
    return cleaned, ("condensed" if changed else "")


def _relevance(text: str, target: str) -> int:
    if not target:
        return 0
    tokens = {token.casefold() for token in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", target)}
    return len(tokens & {token.casefold() for token in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", text)})


def _apply_condensation(document: dict, adjustments: list[Adjustment]) -> dict:
    updated = {
        "name": document["name"],
        "contact_lines": list(document["contact_lines"]),
        "sections": [],
    }
    for section in document["sections"]:
        if section["key"] == "summary":
            updated["sections"].append(section)
            continue
        items = []
        for index, item in enumerate(section["items"]):
            if item.get("kind") == "bullet" and len(item["text"]) > 220:
                condensed, reason = _condense(item["text"])
                if reason:
                    adjustments.append(Adjustment(
                        section=section["heading"], index=index,
                        original=item["text"], rendered=condensed, reason="condensed",
                    ))
                items.append({**item, "text": condensed})
            else:
                items.append(item)
        updated["sections"].append({**section, "items": items})
    return updated


def _omit_one(document: dict, target: str, omissions: list[Adjustment]) -> tuple[dict, bool]:
    """Remove the single lowest-relevance eligible item. Returns (doc, removed)."""

    candidates: list[tuple[int, int, str, int, str]] = []
    for order_index, key in enumerate(_OMISSION_ORDER):
        for section in document["sections"]:
            if section["key"] != key:
                continue
            for index, item in enumerate(section["items"]):
                if item.get("kind") in {"bullet", "cert"}:
                    candidates.append((
                        order_index, _relevance(item["text"], target),
                        section["heading"], index, item["text"],
                    ))
    if not candidates:
        return document, False
    candidates.sort(key=lambda entry: (entry[0], entry[1], -entry[3]))
    order_index, _score, heading, index, original = candidates[0]
    updated = {"name": document["name"], "contact_lines": list(document["contact_lines"]),
               "sections": []}
    removed = False
    for section in document["sections"]:
        if section["heading"] != heading:
            updated["sections"].append(section)
            continue
        items = []
        for position, item in enumerate(section["items"]):
            if position == index and item.get("kind") in {"bullet", "cert"} and not removed:
                removed = True
                omissions.append(Adjustment(
                    section=heading, index=index, original=original, rendered="",
                    reason="omitted_low_relevance",
                ))
                continue
            items.append(item)
        if items:
            updated["sections"].append({**section, "items": items})
    return updated, removed


SUMMARY_LINE_LIMIT = 3


def limit_summary(text: str, limit: int = SUMMARY_LINE_LIMIT) -> tuple[str, str]:
    """Cap the summary at ``limit`` measured lines (§2.1).

    Trims at a sentence boundary first, then at a word boundary; returns
    ``(text, reason)`` with an empty reason when nothing was removed.
    """

    cleaned = " ".join(text.split())
    if not cleaned:
        return "", ""
    lines = _wrap_runs([(cleaned, "regular")], CONTENT_WIDTH_PT, BODY_SIZE)
    if len(lines) <= limit:
        return cleaned, ""

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    kept: list[str] = []
    for sentence in sentences:
        candidate = " ".join([*kept, sentence])
        if len(_wrap_runs([(candidate, "regular")], CONTENT_WIDTH_PT, BODY_SIZE)) > limit:
            break
        kept.append(sentence)
    if kept:
        return " ".join(kept), "summary_trimmed_to_line_limit"

    words = cleaned.split()
    while words and len(_wrap_runs([(" ".join(words), "regular")], CONTENT_WIDTH_PT, BODY_SIZE)) > limit:
        words.pop()
    return " ".join(words).rstrip(",;:"), "summary_trimmed_to_line_limit"


def build_layout(
    document: dict,
    *,
    summary_text: str = "",
    target: str = "",
    summary_line_limit: int = SUMMARY_LINE_LIMIT,
) -> tuple[list[dict], dict, list[Adjustment], float, int]:
    """Run the approved fit ladder. Returns placed lines, document, adjustments, leading, tier."""

    adjustments: list[Adjustment] = []
    working = {
        "name": document["name"],
        "contact_lines": list(document["contact_lines"]),
        "sections": [dict(section) for section in document["sections"]],
    }

    # Header fitting runs before the vertical ladder: contact lines are wrapped at
    # field boundaries and the name is scaled down only as far as needed, so that
    # every supplied fact is either rendered or refused — never clipped.
    working["contact_lines"], name_size, header_adjustments = fit_header(working)
    adjustments.extend(header_adjustments)

    if summary_text:
        summary_text, reason = limit_summary(summary_text, summary_line_limit)
        if reason:
            adjustments.append(Adjustment(
                section="PROFESSIONAL SUMMARY", index=0, original=summary_text,
                rendered=summary_text, reason=reason,
            ))

    for section in working["sections"]:
        if section.get("key") != "summary":
            continue
        joined = " ".join(item["text"] for item in section["items"])
        limited, reason = limit_summary(joined, summary_line_limit)
        if reason:
            section["items"] = [{"text": limited, "kind": "paragraph"}]
            adjustments.append(Adjustment(
                section="PROFESSIONAL SUMMARY", index=0, original=joined,
                rendered=limited, reason=reason,
            ))

    ladder = (
        (1, BODY_LEADING, 1.0, False),
        (2, 12.6, 0.9, False),
        (3, COMPRESSED_LEADING_FLOOR, 0.8, True),
    )
    placed: list[dict] = []
    for tier, leading, gap_scale, condense in ladder:
        candidate = _apply_condensation(working, adjustments) if condense else working
        blocks = _document_blocks(candidate, summary_text=summary_text, name_size=name_size)
        placed = _positions(blocks, leading=leading, gap_scale=gap_scale)
        if _fits(placed, leading=leading):
            return placed, candidate, adjustments, leading, tier

    # Step 4: priority-based omission of the lowest-relevance bullets.
    for attempt in range(60):
        working, removed = _omit_one(working, target, adjustments)
        if not removed:
            break
        blocks = _document_blocks(working, summary_text=summary_text, name_size=name_size)
        placed = _positions(blocks, leading=COMPRESSED_LEADING_FLOOR, gap_scale=0.8)
        if _fits(placed, leading=COMPRESSED_LEADING_FLOOR):
            return placed, working, adjustments, COMPRESSED_LEADING_FLOOR, 4

    protected = [
        f"{section['heading']}: {len(section['items'])} item(s)"
        for section in document["sections"]
    ]
    raise ResumeLayoutError(
        "Protected content does not fit on one A4 page.",
        details={
            "status": "overflow",
            "protected_sections": protected,
            "message": (
                "The protected sections of this resume cannot fit on a single A4 page "
                "without cutting essential information. Shorten your source resume or "
                "remove optional items, then try again."
            ),
        },
    )


def _draw(
    placed: list[dict],
    *,
    title: str,
    leading: float,
    summary_line_limit: int | None = None,
) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH_PT, height=PAGE_HEIGHT_PT)
    fonts = {
        _FONT_NAMES[style]: str(FONT_FILES[style]) for style in ("regular", "bold", "italic")
    }

    def draw_runs(baseline: float, runs: list[tuple[str, str]], size: float, x0: float) -> None:
        cursor = x0
        for text, style in runs:
            if not text:
                continue
            page.insert_text(
                (cursor, baseline), text,
                fontname=_FONT_NAMES[style],
                fontfile=fonts[_FONT_NAMES[style]],
                fontsize=size,
                color=(0, 0, 0),
            )
            cursor += _width(text, style, size)

    for entry in placed:
        block = entry["block"]
        baseline = entry["baseline"]
        line = entry["line"]
        if block.kind == "name":
            runs = [(text, style) for text, style in line]
            size = block.size
            width = sum(_width(text, style, size) for text, style in runs)
            draw_runs(baseline, runs, size, (PAGE_WIDTH_PT - width) / 2)
        elif block.kind == "contact":
            runs = [(text, style) for text, style in line]
            size = block.size
            width = sum(_width(text, style, size) for text, style in runs)
            draw_runs(baseline, runs, size, (PAGE_WIDTH_PT - width) / 2)
        elif block.kind == "heading":
            draw_runs(baseline, [(text, "bold") for text, _style in line], HEADING_SIZE, SIDE_MARGIN_PT)
            rule_y = baseline + HEADING_RULE_OFFSET
            page.draw_rect(
                pymupdf.Rect(SIDE_MARGIN_PT, rule_y, SIDE_MARGIN_PT + CONTENT_WIDTH_PT,
                             rule_y + RULE_THICKNESS_PT),
                color=None, fill=(0, 0, 0), width=0,
            )
        else:
            x0 = BULLET_TEXT_X_PT if block.bullet else SIDE_MARGIN_PT
            if block.bullet and entry["line_index"] == 0:
                page.insert_text(
                    (BULLET_X_PT, baseline), "\u2022",
                    fontname=_FONT_NAMES["regular"],
                    fontfile=fonts[_FONT_NAMES["regular"]],
                    fontsize=BODY_SIZE, color=(0, 0, 0),
                )
            draw_runs(baseline, line, BODY_SIZE, x0)
            if block.date and entry["line_index"] == 0:
                width = _width(block.date, block.date_style, BODY_SIZE)
                draw_runs(
                    baseline,
                    [(block.date, block.date_style)],
                    BODY_SIZE,
                    SIDE_MARGIN_PT + CONTENT_WIDTH_PT - width,
                )

    doc.set_metadata({
        "title": title,
        "author": "CareerMatch AI",
        "producer": "CareerMatch AI",
        "creator": "CareerMatch AI",
        "creationDate": "D:20000101000000Z",
        "modDate": "D:20000101000000Z",
    })
    return doc.tobytes(garbage=4, deflate=True, no_new_id=True)


def render_reference_resume(
    content: dict,
    *,
    title: str = "Resume",
    summary_text: str = "",
    target: str = "",
    summary_line_limit: int = SUMMARY_LINE_LIMIT,
) -> RenderResult:
    """Render the reference one-page A4 document.

    Raises :class:`ResumeLayoutError` when protected content cannot fit.
    """

    document = normalise_content(content)
    missing_characters = unsupported_characters(document_text_values(document))
    if missing_characters:
        raise ResumeLayoutError(
            "The reference font cannot render every character in this resume.",
            details={
                "status": "unsupported_characters",
                "characters": missing_characters[:20],
                "message": (
                    "The embedded reference font (Caladea) has no glyphs for: "
                    + " ".join(missing_characters[:20])
                    + ". Export the DOCX version for this resume, or replace those "
                    "characters with Latin script."
                ),
            },
        )
    placed, working, adjustments, leading, tier = build_layout(
        document, summary_text=summary_text, target=target,
        summary_line_limit=summary_line_limit,
    )
    pdf = _draw(placed, title=title, leading=leading,
                summary_line_limit=summary_line_limit)
    check = pymupdf.open(stream=pdf, filetype="pdf")
    page_count = check.page_count
    check.close()
    if page_count != 1:
        raise ResumeLayoutError(
            "Rendered document is not exactly one page.",
            details={"status": "overflow", "page_count": page_count},
        )
    return RenderResult(
        pdf=pdf,
        page_count=page_count,
        adjustments=adjustments,
        sha256=sha256(pdf).hexdigest(),
        leading_pt=leading,
        tier=tier,
        metadata={"title": title},
        name_size_pt=placed[0]["block"].size if placed else NAME_SIZE,
    )
