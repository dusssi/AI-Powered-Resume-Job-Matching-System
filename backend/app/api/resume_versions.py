"""Owner-scoped preview, approval, persistence, and export of resume drafts."""
from datetime import datetime, timezone
from collections import Counter
from functools import lru_cache
from io import BytesIO
import re
import zipfile
import xml.etree.ElementTree as ET

try:  # PyMuPDF supplies the Standard 14 advance-width tables.
    import pymupdf
except ImportError:  # pragma: no cover - requirements.txt pins PyMuPDF
    pymupdf = None

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import Response as BinaryResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.matched_job import MatchedJob
from ..models.resume import Resume
from ..models.resume_version import ResumeVersion
from ..models.user import User
from ..schemas.resume_version import (
    ResumeDraftRequest,
    ResumeVersionApprovalIn,
    ResumeVersionCreate,
    ResumeVersionOut,
)
from ..services.auth import require_candidate
from ..services.resume_templates import (
    TEMPLATES,
    template_id_from_content,
    template_metadata,
)
from ..services.resume_tailoring import preview_resume_draft, validate_draft_sections

router = APIRouter(prefix="/resume-versions", tags=["Resume Versions"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _preview_inputs(db: Session, user_id: int, payload: ResumeDraftRequest):
    resume = db.scalar(select(Resume).where(
        Resume.id == payload.source_resume_id,
        Resume.user_id == user_id,
    ))
    if resume is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")
    if payload.external_job_id:
        job = db.scalar(select(MatchedJob).where(
            MatchedJob.user_id == user_id,
            MatchedJob.resume_id == resume.id,
            MatchedJob.external_id == payload.external_job_id,
        ))
        if job is None:
            raise HTTPException(status_code=404, detail="Matched job not found.")
        title, description = job.title, job.description
    else:
        title = "Pasted job description"
        description = payload.job_description or ""
    try:
        draft = preview_resume_draft(
            source_resume_id=resume.id,
            filename=resume.filename,
            source_text=resume.extracted_text or "",
            job_title=title,
            job_description=description,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return resume, title, description, draft


@router.post("/preview")
def preview_resume(
    payload: ResumeDraftRequest,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    draft = _preview_inputs(db, user.id, payload)[3]
    return draft


@router.get("", response_model=list[ResumeVersionOut])
def list_versions(
    response: Response,
    source_resume_id: int,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    owned = db.scalar(select(Resume.id).where(
        Resume.id == source_resume_id,
        Resume.user_id == user.id,
    ))
    if owned is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")
    return list(db.scalars(
        select(ResumeVersion)
        .where(
            ResumeVersion.user_id == user.id,
            ResumeVersion.source_resume_id == source_resume_id,
        )
        .order_by(ResumeVersion.version_number.desc())
    ))


@router.post(
    "",
    response_model=ResumeVersionOut,
    status_code=status.HTTP_201_CREATED,
)
def save_version(
    payload: ResumeVersionCreate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    resume, title, description, generated = _preview_inputs(db, user.id, payload)
    submitted = [section.model_dump() for section in payload.sections]
    try:
        content = validate_draft_sections(submitted, generated["sections"])[0]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.scalar(select(Resume.id).where(
        Resume.id == resume.id,
        Resume.user_id == user.id,
    ).with_for_update())
    latest = db.scalar(select(func.max(ResumeVersion.version_number)).where(
        ResumeVersion.user_id == user.id,
        ResumeVersion.source_resume_id == resume.id,
    ))
    version = ResumeVersion(
        user_id=user.id,
        source_resume_id=resume.id,
        version_number=(latest or 0) + 1,
        variant_name=" ".join(payload.variant_name.split()) or "Tailored draft",
        job_title=title,
        job_description=description,
        content={
            **content,
            "template_metadata": template_metadata(payload.template_id),
        },
        approval_status="draft",
        created_at=_utcnow(),
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


@router.post("/{version_id}/approve", response_model=ResumeVersionOut)
def approve_version(
    version_id: int,
    payload: ResumeVersionApprovalIn,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    version = db.scalar(select(ResumeVersion).where(
        ResumeVersion.id == version_id,
        ResumeVersion.user_id == user.id,
    ).with_for_update())
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status == "approved":
        raise HTTPException(status_code=409, detail="This version is already approved.")
    if version.content.get("unsupported_count", 0):
        raise HTTPException(
            status_code=422,
            detail="Remove unsupported statements before approval.",
        )
    version.approval_status = "approved"
    version.review_confirmed = payload.confirm_reviewed_statements
    version.approved_at = _utcnow()
    db.commit()
    db.refresh(version)
    return version


def _plain_text(content: dict) -> str:
    return "\n\n".join(
        section["heading"] + "\n" + "\n".join(
            item["text"] for item in section["items"]
        )
        for section in content.get("sections", [])
    )


def _docx_bytes(title: str, content: dict, template_id: str) -> bytes:
    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    ET.register_namespace("w", namespace)
    template = TEMPLATES[template_id]
    document = ET.Element(f"{{{namespace}}}document")
    body = ET.SubElement(document, f"{{{namespace}}}body")

    def add_paragraph(text: str, kind: str) -> None:
        paragraph = ET.SubElement(body, f"{{{namespace}}}p")
        properties = ET.SubElement(paragraph, f"{{{namespace}}}pPr")
        spacing = ET.SubElement(properties, f"{{{namespace}}}spacing")
        spacing.set(f"{{{namespace}}}after", "180" if kind != "body" else "100")
        if kind == "heading":
            ET.SubElement(properties, f"{{{namespace}}}keepNext")
        run = ET.SubElement(paragraph, f"{{{namespace}}}r")
        run_properties = ET.SubElement(run, f"{{{namespace}}}rPr")
        ET.SubElement(run_properties, f"{{{namespace}}}rFonts", {
            f"{{{namespace}}}ascii": (
                template["heading_font"] if kind == "heading" else template["font"]
            ),
            f"{{{namespace}}}hAnsi": (
                template["heading_font"] if kind == "heading" else template["font"]
            ),
        })
        if kind in {"title", "heading"}:
            ET.SubElement(run_properties, f"{{{namespace}}}b")
            ET.SubElement(run_properties, f"{{{namespace}}}color", {
                f"{{{namespace}}}val": template["color"],
            })
        else:
            ET.SubElement(run_properties, f"{{{namespace}}}color", {
                f"{{{namespace}}}val": template["body_color"],
            })
        ET.SubElement(run_properties, f"{{{namespace}}}sz", {
            f"{{{namespace}}}val": "32" if kind == "title" else (
                "24" if kind == "heading" else "20"
            ),
        })
        node = ET.SubElement(
            run,
            f"{{{namespace}}}t",
            {"{http://www.w3.org/XML/1998/namespace}space": "preserve"},
        )
        node.text = text

    add_paragraph(title, "title")
    for section in content.get("sections", []):
        add_paragraph(section["heading"], "heading")
        for item in section["items"]:
            for line in item["text"].splitlines() or [""]:
                add_paragraph(line, "body")
    ET.SubElement(body, f"{{{namespace}}}sectPr")
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        archive.writestr(
            "_rels/.rels",
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        archive.writestr(
            "word/document.xml",
            ET.tostring(document, encoding="utf-8", xml_declaration=True),
        )
    return output.getvalue()


_MM_TO_PT = 72 / 25.4
_A4_WIDTH_PT = 595.28
_A4_HEIGHT_PT = 841.89
_PAGE_TOP_MARGIN_MM = 16
_PAGE_SIDE_MARGIN_MM = 18
_PAGE_BOTTOM_MARGIN_PT = 44.0
_PAGE_SIDE_MARGIN_PT = _PAGE_SIDE_MARGIN_MM * _MM_TO_PT
_PAGE_CONTENT_WIDTH_PT = _A4_WIDTH_PT - 2 * _PAGE_SIDE_MARGIN_PT
_PAGE_CONTENT_HEIGHT_PT = (
    _A4_HEIGHT_PT - _PAGE_TOP_MARGIN_MM * _MM_TO_PT - _PAGE_BOTTOM_MARGIN_PT
)
_HEADING_FONT_SIZE = 12.0
_BODY_FONT_SIZE = 10.0
_HEADING_LEADING_PT = 15.5
_BODY_LEADING_PT = 13.6
_HEADING_RULE_GAP_PT = 3.5
_SECTION_GAP_PT = 9.0
_ITEM_GAP_PT = 5.0
_FOOTER_FONT_SIZE = 8.0
_FOOTER_Y_PT = 9.5 * _MM_TO_PT
_BASELINE_RATIO = 0.78
_MIN_HORIZONTAL_SCALE = 55.0
_TECH_CATEGORY_LABEL = re.compile(
    r"^(programming languages?|languages?|frameworks?|databases?|libraries|"
    r"tools?|platforms?|ai/ml(?: technologies)?|machine learning|"
    r"technologies|tech(?:nology)? stack):\s*",
    re.IGNORECASE,
)

# The writer emits the PDF Standard 14 fonts by name (no embedding), so the
# matching metrics must come from those same built-in fonts. PyMuPDF already
# ships their advance-width tables and is an existing runtime dependency.
_PDF_FONT_ALIASES = {
    "Times-Roman": "tiro",
    "Times-Bold": "tibo",
    "Times-Italic": "tiit",
    "Times-BoldItalic": "tibi",
    "Helvetica": "helv",
    "Helvetica-Bold": "hebo",
    "Helvetica-Oblique": "heit",
    "Helvetica-BoldOblique": "hebi",
    "Courier": "cour",
    "Courier-Bold": "cobo",
    "Courier-Oblique": "coit",
    "Courier-BoldOblique": "cobi",
}
_PDF_FALLBACK_AVERAGE_WIDTH = 0.5


def _pdf_font(font_name: str):
    """Return measured metrics for a Standard 14 font, or ``None``."""
    alias = _PDF_FONT_ALIASES.get(font_name)
    if alias is None or pymupdf is None:
        return None
    try:
        return pymupdf.Font(alias)
    except Exception:  # pragma: no cover - only on a broken PyMuPDF build
        return None


@lru_cache(maxsize=16)
def _pdf_measure(text: str, font_name: str, font_size: float) -> float:
    """Width of ``text`` in points using the font that will render it."""
    if not text:
        return 0.0
    font = _pdf_font(font_name)
    if font is None:  # pragma: no cover - defensive fallback
        return len(text) * font_size * _PDF_FALLBACK_AVERAGE_WIDTH
    try:
        return float(font.text_length(text, fontsize=font_size))
    except Exception:  # pragma: no cover - defensive fallback
        return len(text) * font_size * _PDF_FALLBACK_AVERAGE_WIDTH


def _pdf_wrap_text(
    value: str,
    font_name: str,
    font_size: float,
    max_width: float = _PAGE_CONTENT_WIDTH_PT,
) -> list[str]:
    """Wrap text greedily against measured glyph widths.

    Words are never split: the renderer condenses an over-long word instead,
    so the extracted text keeps every original token intact for export
    validation. Blank paragraphs are preserved as empty lines so the source
    structure survives.
    """
    lines: list[str] = []
    for paragraph in value.splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if _pdf_measure(candidate, font_name, font_size) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines or [""]


def _pdf_section_is_centered(section: dict) -> bool:
    """Contact-style sections read better centered than as a text block."""
    heading = section["heading"]
    if re.search(
        r"contact|personal details|personal information",
        heading,
        re.IGNORECASE,
    ):
        return True
    return heading == "Original Content" and any(
        re.search(
            r"@|https?://|linkedin\.com|\+?\d[\d\s().-]{8,}\d",
            item["text"],
            re.IGNORECASE,
        )
        for item in section["items"]
    )


def _pdf_layout_units(content: dict, template_id: str) -> list[dict]:
    """Flatten sections into measured, page-agnostic layout blocks."""
    template = TEMPLATES[template_id]
    heading_font = template["pdf_fonts"][1]
    body_font = template["pdf_fonts"][2]
    units: list[dict] = []

    for section in content.get("sections", []):
        heading = section["heading"]
        centered = _pdf_section_is_centered(section)
        display_heading = (
            heading.upper() if template_id == "classic_professional" else heading
        )
        heading_lines = _pdf_wrap_text(
            display_heading,
            heading_font,
            _HEADING_FONT_SIZE,
        )
        units.append({
            "type": "heading",
            "heading": heading,
            "lines": heading_lines,
            "center": centered,
            # Section spacing sits above the heading and keeps the rule with it.
            "height": (
                _SECTION_GAP_PT
                + len(heading_lines) * _HEADING_LEADING_PT
                + _HEADING_RULE_GAP_PT
            ),
        })
        items = section.get("items", [])
        for position, item in enumerate(items):
            lines = _pdf_wrap_text(item["text"], body_font, _BODY_FONT_SIZE)
            units.append({
                "type": "paragraph",
                "heading": heading,
                "lines": lines,
                "center": centered,
                "first_in_section": position == 0,
                "height": len(lines) * _BODY_LEADING_PT + _ITEM_GAP_PT,
            })
    return units


def _pdf_paginate(units: list[dict]) -> list[list[dict]]:
    """Distribute measured blocks across pages without orphan headings.

    A heading is moved with its first paragraph, paragraphs taller than the
    remaining space are split at a line boundary, and a trailing empty page is
    dropped so the document never ends in a blank page.
    """
    pages: list[list[dict]] = [[]]
    used = 0.0
    pending = list(units)

    while pending:
        unit = pending.pop(0)
        available = _PAGE_CONTENT_HEIGHT_PT - used

        if pages[-1] and unit["type"] == "heading":
            keeps_with_next = unit["height"] + (
                pending[0]["height"]
                if pending and pending[0]["type"] == "paragraph"
                else 0.0
            )
            if keeps_with_next > available:
                pages.append([])
                used = 0.0
                available = _PAGE_CONTENT_HEIGHT_PT

        if unit["height"] > available and unit["type"] == "paragraph":
            capacity = int((available - _ITEM_GAP_PT) // _BODY_LEADING_PT)
            if 1 <= capacity < len(unit["lines"]):
                pages[-1].append({
                    **unit,
                    "lines": unit["lines"][:capacity],
                    "height": capacity * _BODY_LEADING_PT,
                })
                pending.insert(0, {
                    **unit,
                    "lines": unit["lines"][capacity:],
                    "first_in_section": False,
                    "height": (
                        (len(unit["lines"]) - capacity) * _BODY_LEADING_PT
                        + _ITEM_GAP_PT
                    ),
                })
                pages.append([])
                used = 0.0
                continue

        if unit["height"] > available and pages[-1]:
            pages.append([])
            used = 0.0
            pending.insert(0, unit)
            continue

        pages[-1].append(unit)
        used += unit["height"]

    populated = [page for page in pages if page]
    return populated or [[]]


def _pdf_color(color: str) -> tuple[float, float, float]:
    return tuple(
        int(color[offset:offset + 2], 16) / 255
        for offset in (0, 2, 4)
    )


# WinAnsiEncoding already carries the typographic punctuation resumes use
# (curly quotes, en/em dashes, ellipsis, bullets). Only invisible spacing
# characters need normalizing before encoding; wording is never altered, so
# export validation still compares the candidate's exact text.
_PDF_TEXT_SUBSTITUTIONS = {
    "\u00a0": " ",
    "\u2007": " ",
    "\u2009": " ",
    "\u202f": " ",
    "\u200b": "",
    "\u200c": "",
    "\u200d": "",
    "\ufeff": "",
    "\u00ad": "",
}
_PDF_TEXT_TRANSLATIONS = str.maketrans(_PDF_TEXT_SUBSTITUTIONS)


def _pdf_safe_text(value: str) -> str:
    return value.translate(_PDF_TEXT_TRANSLATIONS)


def _pdf_text_hex(value: str) -> str:
    try:
        return _pdf_safe_text(value).encode("cp1252").hex().upper()
    except UnicodeEncodeError as exc:
        raise ValueError(
            "PDF export cannot preserve these characters; use DOCX."
        ) from exc


def _pdf_line_operation(
    text: str,
    font_key: str,
    font_size: float,
    color: tuple[float, float, float],
    x: float,
    baseline: float,
    scale: float = 100.0,
) -> str:
    red, green, blue = color
    return (
        f"BT /{font_key} {font_size:.2f} Tf {scale:.2f} Tz "
        f"{red:.3f} {green:.3f} {blue:.3f} rg "
        f"{x:.2f} {baseline:.2f} Td <{_pdf_text_hex(text)}> Tj ET"
    )


def _pdf_line_placement(
    text: str,
    font_name: str,
    font_size: float,
    centered: bool,
) -> tuple[float, float]:
    """Return ``(x, horizontal_scale)`` so the line fits the text column.

    Lines wider than the column are condensed horizontally (``Tz``) rather
    than clipped or broken, which keeps every word intact for validation.
    """
    width = _pdf_measure(text, font_name, font_size)
    scale = 100.0
    if width > _PAGE_CONTENT_WIDTH_PT and width > 0:
        scale = max(_MIN_HORIZONTAL_SCALE, _PAGE_CONTENT_WIDTH_PT / width * 100)
    rendered_width = width * scale / 100
    x = _PAGE_SIDE_MARGIN_PT
    if centered:
        x += max(0.0, (_PAGE_CONTENT_WIDTH_PT - rendered_width) / 2)
    return x, scale


def _pdf_bytes(_title: str, content: dict, template_id: str) -> bytes:
    template = TEMPLATES[template_id]
    pages = _pdf_paginate(_pdf_layout_units(content, template_id)) or [[]]
    first_font_id = 3 + 2 * len(pages)
    font_ids = (first_font_id, first_font_id + 1, first_font_id + 2)
    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [" + b" ".join(
            f"{3 + 2 * index} 0 R".encode() for index in range(len(pages))
        ) + f"] /Count {len(pages)} >>".encode(),
    }
    for font_id, font_name in zip(font_ids, template["pdf_fonts"]):
        objects[font_id] = (
            f"<< /Type /Font /Subtype /Type1 /BaseFont /{font_name} "
            "/Encoding /WinAnsiEncoding >>"
        ).encode()

    heading_font = template["pdf_fonts"][1]
    body_font = template["pdf_fonts"][2]
    heading_color = _pdf_color(template["color"])
    body_color = _pdf_color(template["body_color"])

    for index, page_units in enumerate(pages):
        page_id = 3 + 2 * index
        content_id = page_id + 1
        stream_lines = []
        cursor = _A4_HEIGHT_PT - _PAGE_TOP_MARGIN_MM * _MM_TO_PT

        for position, unit in enumerate(page_units):
            if unit["type"] == "heading":
                # Section spacing is skipped at the top of a page so the first
                # heading sits flush with the margin.
                if position:
                    cursor -= _SECTION_GAP_PT
                for line in unit["lines"]:
                    x, scale = _pdf_line_placement(
                        line,
                        heading_font,
                        _HEADING_FONT_SIZE,
                        unit["center"],
                    )
                    stream_lines.append(_pdf_line_operation(
                        line,
                        "F2",
                        _HEADING_FONT_SIZE,
                        heading_color,
                        x,
                        cursor - _HEADING_FONT_SIZE * _BASELINE_RATIO,
                        scale,
                    ))
                    cursor -= _HEADING_LEADING_PT
                red, green, blue = heading_color
                rule_y = cursor + _HEADING_LEADING_PT * 0.30
                stream_lines.append(
                    f"q {red:.3f} {green:.3f} {blue:.3f} RG 0.35 w "
                    f"{_PAGE_SIDE_MARGIN_PT:.2f} {rule_y:.2f} m "
                    f"{_A4_WIDTH_PT - _PAGE_SIDE_MARGIN_PT:.2f} "
                    f"{rule_y:.2f} l S Q"
                )
                cursor -= _HEADING_RULE_GAP_PT
                continue

            for line_index, line in enumerate(unit["lines"]):
                if not line.strip():
                    cursor -= _BODY_LEADING_PT
                    continue
                baseline = cursor - _BODY_FONT_SIZE * _BASELINE_RATIO
                category = (
                    _TECH_CATEGORY_LABEL.match(line)
                    if template_id == "tech_developer"
                    and line_index == 0
                    and unit.get("first_in_section")
                    and re.search(
                        r"skills|projects",
                        unit["heading"],
                        re.IGNORECASE,
                    )
                    else None
                )
                if category is None:
                    x, scale = _pdf_line_placement(
                        line,
                        body_font,
                        _BODY_FONT_SIZE,
                        unit["center"],
                    )
                    stream_lines.append(_pdf_line_operation(
                        line,
                        "F3",
                        _BODY_FONT_SIZE,
                        body_color,
                        x,
                        baseline,
                        scale,
                    ))
                else:
                    prefix = category.group(0)
                    # The label is drawn in the heading font, so it must be
                    # measured with that font's metrics or the run after it
                    # overlaps the label.
                    prefix_width = _pdf_measure(
                        prefix,
                        heading_font,
                        _BODY_FONT_SIZE,
                    )
                    stream_lines.append(_pdf_line_operation(
                        prefix,
                        "F2",
                        _BODY_FONT_SIZE,
                        heading_color,
                        _PAGE_SIDE_MARGIN_PT,
                        baseline,
                    ))
                    remainder = line[len(prefix):]
                    remainder_x = _PAGE_SIDE_MARGIN_PT + prefix_width
                    available = max(
                        1.0,
                        _PAGE_CONTENT_WIDTH_PT - prefix_width,
                    )
                    remainder_width = _pdf_measure(
                        remainder,
                        body_font,
                        _BODY_FONT_SIZE,
                    )
                    scale = 100.0
                    if remainder_width > available:
                        scale = max(
                            _MIN_HORIZONTAL_SCALE,
                            available / remainder_width * 100,
                        )
                    stream_lines.append(_pdf_line_operation(
                        remainder,
                        "F3",
                        _BODY_FONT_SIZE,
                        body_color,
                        remainder_x,
                        baseline,
                        scale,
                    ))
                cursor -= _BODY_LEADING_PT
            cursor -= _ITEM_GAP_PT

        footer_color = (
            "62676D" if template_id == "classic_professional"
            else template["color"]
        )
        footer = f"Page {index + 1} of {len(pages)}"
        footer_width = _pdf_measure(footer, body_font, _FOOTER_FONT_SIZE)
        stream_lines.append(_pdf_line_operation(
            footer,
            "F3",
            _FOOTER_FONT_SIZE,
            _pdf_color(footer_color),
            (_A4_WIDTH_PT - footer_width) / 2,
            _FOOTER_Y_PT,
        ))
        stream = "\n".join(stream_lines).encode("ascii")
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox "
            f"[0 0 {_A4_WIDTH_PT} {_A4_HEIGHT_PT}] "
            f"/Resources << /Font << /F1 {font_ids[0]} 0 R "
            f"/F2 {font_ids[1]} 0 R /F3 {font_ids[2]} 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        objects[content_id] = (
            f"<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"\nendstream"
        )
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index in range(1, max(objects) + 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode() + objects[index] + b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(output)


def _validate_export(payload: bytes, export_format: str, expected_text: str) -> None:
    if export_format == "docx":
        try:
            with zipfile.ZipFile(BytesIO(payload)) as archive:
                root = ET.fromstring(archive.read("word/document.xml"))
            namespace = {
                "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            }
            extracted = "\n".join(
                "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
                for paragraph in root.findall(".//w:p", namespace)
            )
        except (KeyError, OSError, ET.ParseError, zipfile.BadZipFile) as exc:
            raise HTTPException(status_code=422, detail="DOCX export validation failed.") from exc
    else:
        values = re.findall(rb"<([0-9A-F]+)> Tj", payload)
        try:
            extracted = "\n".join(
                bytes.fromhex(value.decode("ascii")).decode("cp1252")
                for value in values
            )
        except (UnicodeDecodeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="PDF export validation failed.") from exc
    expected = Counter(token.casefold() for token in re.findall(r"\w+", expected_text))
    actual = Counter(token.casefold() for token in re.findall(r"\w+", extracted))
    if not expected or expected - actual:
        raise HTTPException(
            status_code=422,
            detail=f"{export_format.upper()} export failed text preservation validation.",
        )


@router.get("/{version_id}/export/{export_format}")
def export_version(
    version_id: int,
    export_format: str,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    version = db.scalar(select(ResumeVersion).where(
        ResumeVersion.id == version_id,
        ResumeVersion.user_id == user.id,
    ))
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status != "approved":
        raise HTTPException(status_code=409, detail="Approve this version before exporting.")
    text = _plain_text(version.content)
    try:
        template_id = template_id_from_content(version.content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not text.strip():
        raise HTTPException(status_code=422, detail="Saved version has no exportable text.")
    if export_format == "docx":
        payload = _docx_bytes(version.variant_name, version.content, template_id)
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif export_format == "pdf":
        try:
            payload = _pdf_bytes(version.variant_name, version.content, template_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        media_type = "application/pdf"
    else:
        raise HTTPException(status_code=404, detail="Export format not found.")
    _validate_export(payload, export_format, text)
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", version.variant_name).strip("-_") or "resume"
    return BinaryResponse(
        content=payload,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{name}-v{version.version_number}.{export_format}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
