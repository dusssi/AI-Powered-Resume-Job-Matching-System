"""Owner-scoped preview, approval, persistence, and export of resume drafts."""
from datetime import datetime, timezone
from collections import Counter
from io import BytesIO
import re
import textwrap
import zipfile
import xml.etree.ElementTree as ET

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
_PAGE_CONTENT_HEIGHT_MM = 263
_BODY_LINE_HEIGHT_MM = 4.8
_HEADING_LINE_HEIGHT_MM = 6
_PAGE_UNIT_GAP_MM = 3
_BODY_LINE_WIDTH = 40
_HEADING_LINE_WIDTH = 32
_MAX_ENTRY_LINES_PER_UNIT = 36
_TECH_CATEGORY_LABEL = re.compile(
    r"^(programming languages?|languages?|frameworks?|databases?|libraries|"
    r"tools?|platforms?|ai/ml(?: technologies)?|machine learning|"
    r"technologies|tech(?:nology)? stack):\s*",
    re.IGNORECASE,
)


def _pdf_wrap_text(value: str, width: int) -> list[str]:
    paragraphs = value.splitlines() or [""]
    return [
        line
        for paragraph in paragraphs
        for line in textwrap.wrap(
            paragraph,
            width=width,
            break_long_words=True,
            break_on_hyphens=False,
        ) or [""]
    ]


def _pdf_layout_units(content: dict, template_id: str) -> list[dict]:
    units = []
    for section in content.get("sections", []):
        heading_lines = _pdf_wrap_text(section["heading"], _HEADING_LINE_WIDTH)
        contact_section = bool(re.search(
            r"contact|personal details|personal information",
            section["heading"],
            re.IGNORECASE,
        )) or (
            section["heading"] == "Original Content"
            and any(re.search(
                r"@|https?://|linkedin\.com|\+?\d[\d\s().-]{8,}\d",
                item["text"],
                re.IGNORECASE,
            ) for item in section["items"])
        )
        item_groups = []
        for item in section["items"]:
            lines = _pdf_wrap_text(item["text"], _BODY_LINE_WIDTH)
            item_groups.extend(
                lines[index:index + _MAX_ENTRY_LINES_PER_UNIT]
                for index in range(0, len(lines), _MAX_ENTRY_LINES_PER_UNIT)
            )
        first_item = item_groups.pop(0) if item_groups else []
        units.append({
            "type": "section",
            "heading": section["heading"],
            "heading_lines": heading_lines,
            "body_lines": first_item,
            "center": contact_section,
            "height_mm": (
                len(heading_lines) * _HEADING_LINE_HEIGHT_MM
                + 1
                + len(first_item) * _BODY_LINE_HEIGHT_MM
                + _PAGE_UNIT_GAP_MM
            ),
        })
        units.extend({
            "type": "entry",
            "heading": section["heading"],
            "body_lines": lines,
            "center": contact_section,
            "height_mm": (
                len(lines) * _BODY_LINE_HEIGHT_MM + _PAGE_UNIT_GAP_MM
            ),
        } for lines in item_groups)
    return units


def _pdf_paginate(units: list[dict]) -> list[list[dict]]:
    pages = [[]]
    page_height = 0
    for unit in units:
        if pages[-1] and page_height + unit["height_mm"] > _PAGE_CONTENT_HEIGHT_MM:
            pages.append([])
            page_height = 0
        pages[-1].append(unit)
        page_height += unit["height_mm"]
    return pages


def _pdf_color(color: str) -> tuple[float, float, float]:
    return tuple(
        int(color[offset:offset + 2], 16) / 255
        for offset in (0, 2, 4)
    )


def _pdf_text_hex(value: str) -> str:
    try:
        return value.encode("cp1252").hex().upper()
    except UnicodeEncodeError as exc:
        raise ValueError(
            "PDF export cannot preserve these characters; use DOCX."
        ) from exc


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

    for index, page_units in enumerate(pages):
        page_id = 3 + 2 * index
        content_id = page_id + 1
        stream_lines = []
        top_mm = _PAGE_TOP_MARGIN_MM
        for unit in page_units:
            if unit["type"] == "section":
                for line_number, line in enumerate(unit["heading_lines"]):
                    display_line = (
                        line.upper()
                        if template_id == "classic_professional"
                        else line
                    )
                    baseline = _A4_HEIGHT_PT - (top_mm + 4.5) * _MM_TO_PT
                    red, green, blue = _pdf_color(template["color"])
                    x = _PAGE_SIDE_MARGIN_MM * _MM_TO_PT
                    if unit["center"]:
                        x = max(
                            x,
                            (_A4_WIDTH_PT - len(display_line) * 7) / 2,
                        )
                    encoded = _pdf_text_hex(display_line)
                    stream_lines.append(
                        f"BT /F2 12 Tf {red:.3f} {green:.3f} {blue:.3f} rg "
                        f"{x:.2f} {baseline:.2f} Td <{encoded}> Tj ET"
                    )
                    top_mm += _HEADING_LINE_HEIGHT_MM
                    if line_number == len(unit["heading_lines"]) - 1:
                        rule_y = _A4_HEIGHT_PT - top_mm * _MM_TO_PT
                        stream_lines.append(
                            f"q {red:.3f} {green:.3f} {blue:.3f} RG "
                            f"0.35 w {_PAGE_SIDE_MARGIN_MM * _MM_TO_PT:.2f} "
                            f"{rule_y:.2f} m "
                            f"{_A4_WIDTH_PT - _PAGE_SIDE_MARGIN_MM * _MM_TO_PT:.2f} "
                            f"{rule_y:.2f} l S Q"
                        )
                top_mm += 1

            for line_index, line in enumerate(unit["body_lines"]):
                baseline = _A4_HEIGHT_PT - (top_mm + 3.6) * _MM_TO_PT
                red, green, blue = _pdf_color(template["body_color"])
                x = _PAGE_SIDE_MARGIN_MM * _MM_TO_PT
                if unit["center"]:
                    x = max(x, (_A4_WIDTH_PT - len(line) * 5) / 2)
                category = (
                    _TECH_CATEGORY_LABEL.match(line)
                    if template_id == "tech_developer"
                    and line_index == 0
                    and re.search(r"skills|projects", unit["heading"], re.IGNORECASE)
                    else None
                )
                if category:
                    prefix = category.group(0)
                    prefix_red, prefix_green, prefix_blue = _pdf_color(template["color"])
                    stream_lines.append(
                        f"BT /F2 10 Tf "
                        f"{prefix_red:.3f} {prefix_green:.3f} {prefix_blue:.3f} rg "
                        f"{x:.2f} {baseline:.2f} Td "
                        f"<{_pdf_text_hex(prefix)}> Tj ET"
                    )
                    x += len(prefix) * 5.5
                    line = line[len(prefix):]
                stream_lines.append(
                    f"BT /F3 10 Tf {red:.3f} {green:.3f} {blue:.3f} rg "
                    f"{x:.2f} {baseline:.2f} Td <{_pdf_text_hex(line)}> Tj ET"
                )
                top_mm += _BODY_LINE_HEIGHT_MM
            top_mm += _PAGE_UNIT_GAP_MM

        footer_color = (
            "62676D" if template_id == "classic_professional"
            else template["color"]
        )
        red, green, blue = _pdf_color(footer_color)
        footer = f"Page {index + 1} of {len(pages)}"
        footer_x = (_A4_WIDTH_PT - len(footer) * 4) / 2
        footer_y = 9.5 * _MM_TO_PT
        stream_lines.append(
            f"BT /F3 8 Tf {red:.3f} {green:.3f} {blue:.3f} rg "
            f"{footer_x:.2f} {footer_y:.2f} Td "
            f"<{_pdf_text_hex(footer)}> Tj ET"
        )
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
