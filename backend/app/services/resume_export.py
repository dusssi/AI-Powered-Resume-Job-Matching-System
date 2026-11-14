"""Selectable-text PDF/DOCX export with round-trip source validation."""

from collections import Counter
from io import BytesIO
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile


MAX_EXPORT_TEXT_CHARACTERS = 200_000
MAX_EXPORT_BYTES = 10 * 1024 * 1024


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", value or "resume").strip("-_")
    return cleaned[:60] or "resume"


def resume_content_text(content: dict) -> str:
    """Render approved section/item data as plain text in display order."""

    legacy_text = content.get("resume_text")
    if isinstance(legacy_text, str):
        return legacy_text
    sections = content.get("sections")
    if isinstance(sections, list):
        rendered = []
        for section in sections:
            if not isinstance(section, dict):
                continue
            heading = section.get("heading")
            items = section.get("items")
            lines = [
                item.get("text", "")
                for item in items or ()
                if isinstance(item, dict) and isinstance(item.get("text"), str)
            ]
            if lines:
                rendered.append("\n".join(([heading] if isinstance(heading, str) else []) + lines))
        return "\n\n".join(rendered)
    # Compatibility with the simple heading -> text snapshots used by the
    # reviewed resume-version prototype branch.
    return "\n\n".join(
        f"{heading}\n{value}"
        for heading, value in content.items()
        if isinstance(heading, str) and isinstance(value, str)
    )


def _tokens(value: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return re.findall(r"\w+", normalized, flags=re.UNICODE)


def extract_export_text(payload: bytes, export_format: str) -> str:
    """Re-open exported bytes and extract selectable text."""

    if export_format == "docx":
        with zipfile.ZipFile(BytesIO(payload)) as archive:
            root = ET.fromstring(archive.read("word/document.xml"))
        namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraphs = []
        for paragraph in root.findall(".//w:p", namespace):
            paragraphs.append("".join(node.text or "" for node in paragraph.findall(".//w:t", namespace)))
        return "\n".join(paragraphs)
    if export_format == "pdf":
        return _extract_generated_pdf_text(payload)
    raise ValueError("Unsupported export format. Choose pdf or docx.")


def validate_export(payload: bytes, source_text: str, export_format: str) -> dict:
    """Check that all source word occurrences survive document generation."""

    try:
        extracted = extract_export_text(payload, export_format)
    except Exception as exc:
        raise ValueError(f"Could not re-open the generated {export_format.upper()} export.") from exc

    expected = Counter(_tokens(source_text))
    actual = Counter(_tokens(extracted))
    missing = list((expected - actual).elements())
    expected_count = sum(expected.values())
    extracted_count = sum(actual.values())
    coverage = 1.0 if expected_count == 0 else (expected_count - len(missing)) / expected_count
    result = {
        "valid": bool(expected_count) and not missing,
        "format": export_format,
        "source_word_count": expected_count,
        "extracted_word_count": extracted_count,
        "matched_word_count": expected_count - len(missing),
        "word_coverage": round(coverage, 4),
        "missing_token_count": len(missing),
    }
    if not result["valid"]:
        raise ValueError(
            f"{export_format.upper()} export failed text preservation validation "
            f"({len(missing)} source word occurrence(s) missing; {coverage:.1%} coverage)."
        )
    return result


def _export_docx(text: str, title: str) -> bytes:
    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    ET.register_namespace("w", namespace)
    document = ET.Element(f"{{{namespace}}}document")
    body = ET.SubElement(document, f"{{{namespace}}}body")

    def paragraph(value: str, style: str | None = None):
        node = ET.SubElement(body, f"{{{namespace}}}p")
        if style:
            properties = ET.SubElement(node, f"{{{namespace}}}pPr")
            ET.SubElement(properties, f"{{{namespace}}}pStyle", {f"{{{namespace}}}val": style})
        run = ET.SubElement(node, f"{{{namespace}}}r")
        text_node = ET.SubElement(run, f"{{{namespace}}}t", {"{http://www.w3.org/XML/1998/namespace}space": "preserve"})
        text_node.text = value

    paragraph(title, "Title")
    for line in text.splitlines():
        cleaned = line.strip()
        style = "Heading1" if cleaned.isupper() and len(cleaned) <= 60 else None
        paragraph(cleaned, style)
    section = ET.SubElement(body, f"{{{namespace}}}sectPr")
    ET.SubElement(section, f"{{{namespace}}}pgSz", {f"{{{namespace}}}w": "12240", f"{{{namespace}}}h": "15840"})
    ET.SubElement(section, f"{{{namespace}}}pgMar", {
        f"{{{namespace}}}top": "792",
        f"{{{namespace}}}right": "1008",
        f"{{{namespace}}}bottom": "792",
        f"{{{namespace}}}left": "1008",
        f"{{{namespace}}}header": "360",
        f"{{{namespace}}}footer": "360",
        f"{{{namespace}}}gutter": "0",
    })
    document_xml = ET.tostring(document, encoding="utf-8", xml_declaration=True)
    content_types = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>'''
    relationships = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''
    document_relationships = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>'''
    styles = b'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:keepNext/><w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style>
</w:styles>'''
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr("word/document.xml", document_xml)
        archive.writestr("word/_rels/document.xml.rels", document_relationships)
        archive.writestr("word/styles.xml", styles)
    return output.getvalue()


def _export_pdf(text: str, title: str) -> bytes:
    # Standard PDF Helvetica uses WinAnsiEncoding. Refuse characters outside
    # that repertoire instead of silently replacing candidate text with '?'.
    all_text = title + "\n" + text
    try:
        all_text.encode("cp1252")
    except UnicodeEncodeError as exc:
        raise ValueError("PDF export cannot preserve all characters; use DOCX for this resume.") from exc

    page_lines: list[list[tuple[str, int, int]]] = [[]]
    current_page = 0
    y = 790

    def add_line(value: str, *, size: int, gap: int):
        nonlocal current_page, y
        words = value.split()
        wrapped: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if current and len(candidate) * size * 0.52 > 495:
                wrapped.append(current)
                current = word
            else:
                current = candidate
        if current:
            wrapped.append(current)
        for rendered in wrapped or [""]:
            if y < 52:
                page_lines.append([])
                current_page += 1
                y = 790
            page_lines[current_page].append((rendered, y, size))
            y -= gap

    add_line(title[:100], size=17, gap=26)
    y -= 4
    for line in text.splitlines():
        cleaned = line.strip()
        if not cleaned:
            y -= 8
            continue
        heading = cleaned.isupper() and len(cleaned) <= 60
        add_line(cleaned, size=11 if heading else 10, gap=15 if heading else 13)

    page_count = len(page_lines)
    font_id = 3 + 2 * page_count
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [" + b" ".join(f"{3 + 2 * index} 0 R".encode() for index in range(page_count)) + f"] /Count {page_count} >>".encode(),
        font_id: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    }
    for index, lines in enumerate(page_lines):
        page_id = 3 + 2 * index
        content_id = page_id + 1
        content = []
        for rendered, baseline, size in lines:
            encoded = rendered.encode("cp1252").hex().upper().encode("ascii")
            content.extend(
                (
                    b"BT",
                    f"/F1 {size} Tf".encode(),
                    f"1 0 0 1 54 {baseline} Tm".encode(),
                    b"<" + encoded + b"> Tj",
                    b"ET",
                )
            )
        stream = b"\n".join(content)
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        objects[content_id] = f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for object_id in range(1, max(objects) + 1):
        offsets.append(len(output))
        output.extend(f"{object_id} 0 obj\n".encode())
        output.extend(objects[object_id])
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(output)


def _extract_generated_pdf_text(payload: bytes) -> str:
    """Read text operators emitted by this module's minimal PDF writer."""
    if not payload.startswith(b"%PDF-1.4") or b"%%EOF" not in payload[-32:]:
        raise ValueError("Generated PDF is malformed.")
    rendered = []
    for stream in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", payload, flags=re.S):
        for value in re.findall(rb"<([0-9A-F]+)> Tj", stream):
            try:
                rendered.append(bytes.fromhex(value.decode("ascii")).decode("cp1252"))
            except (ValueError, UnicodeDecodeError) as exc:
                raise ValueError("Generated PDF text could not be decoded.") from exc
    if not rendered:
        raise ValueError("Generated PDF contains no selectable text.")
    return "\n".join(rendered)


def export_resume(version, export_format: str) -> tuple[bytes, str, str, dict]:
    """Create an export only if it reopens and retains every source word."""

    text = resume_content_text(version.content or {})
    if not text.strip():
        raise ValueError("This saved version contains no exportable resume text.")
    if len(text) > MAX_EXPORT_TEXT_CHARACTERS:
        raise ValueError("Resume text exceeds the export size limit.")
    if export_format == "docx":
        payload = _export_docx(text, version.variant_name)
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        extension = "docx"
    elif export_format == "pdf":
        payload = _export_pdf(text, version.variant_name)
        media_type = "application/pdf"
        extension = "pdf"
    else:
        raise ValueError("Unsupported export format. Choose pdf or docx.")
    if len(payload) > MAX_EXPORT_BYTES:
        raise ValueError("Generated resume exceeds the export size limit.")
    validation = validate_export(payload, text, export_format)
    filename = f"{_safe_filename(version.variant_name)}-v{version.version_number}.{extension}"
    return payload, media_type, filename, validation


def inspect_export_layout(payload: bytes, export_format: str) -> dict:
    """Report measurable PDF geometry or DOCX structure; not a visual verdict."""
    if export_format == "pdf":
        import pymupdf

        try:
            document = pymupdf.open(stream=payload, filetype="pdf")
        except Exception as exc:
            raise ValueError("Could not inspect the generated PDF layout.") from exc
        with document:
            if not document.page_count:
                raise ValueError("The generated PDF contains no pages.")
            pages = []
            for page_number, page in enumerate(document, start=1):
                rect = page.rect
                blocks = [
                    block for block in page.get_text("blocks")
                    if len(block) >= 5 and str(block[4]).strip()
                ]
                out_of_bounds = []
                for block in blocks:
                    x0, y0, x1, y1 = block[:4]
                    if x0 < -0.5 or y0 < -0.5 or x1 > rect.width + 0.5 or y1 > rect.height + 0.5:
                        out_of_bounds.append([
                            round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)
                        ])
                pages.append({
                    "page": page_number,
                    "width_points": round(rect.width, 2),
                    "height_points": round(rect.height, 2),
                    "text_block_count": len(blocks),
                    "blank": not bool(blocks),
                    "out_of_bounds_blocks": out_of_bounds,
                })
            return {
                "layout_check": "pdf_text_geometry",
                "page_count": len(pages),
                "blank_pages": [item["page"] for item in pages if item["blank"]],
                "overflow_pages": [item["page"] for item in pages if item["out_of_bounds_blocks"]],
                "pages": pages,
                "visual_review_required": True,
            }

    if export_format == "docx":
        try:
            with zipfile.ZipFile(BytesIO(payload)) as archive:
                document_xml = ET.fromstring(archive.read("word/document.xml"))
            namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            paragraphs = document_xml.findall(".//w:p", namespace)
            nonempty = [
                "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
                for paragraph in paragraphs
            ]
            section = document_xml.find(".//w:sectPr", namespace)
            page_size = section.find("w:pgSz", namespace) if section is not None else None
            margins = section.find("w:pgMar", namespace) if section is not None else None

            def inches(value):
                try:
                    return round(int(value) / 1440, 2)
                except (TypeError, ValueError):
                    return None

            return {
                "layout_check": "docx_structure_only",
                "paragraph_count": len(paragraphs),
                "nonempty_paragraph_count": sum(bool(value.strip()) for value in nonempty),
                "page_width_inches": inches(page_size.get(f"{{{namespace['w']}}}w")) if page_size is not None else None,
                "page_height_inches": inches(page_size.get(f"{{{namespace['w']}}}h")) if page_size is not None else None,
                "margins_inches": {
                    key: inches(margins.get(f"{{{namespace['w']}}}{key}"))
                    for key in ("top", "right", "bottom", "left")
                } if margins is not None else None,
                "visual_render_available": False,
                "visual_review_required": True,
            }
        except Exception as exc:
            raise ValueError("Could not inspect the generated DOCX structure.") from exc

    raise ValueError("Unsupported export format. Choose pdf or docx.")


def render_export_diagnostics(payload: bytes, export_format: str, dpi: int = 72) -> dict:
    """Raster-inspect PDF pages in memory; never persist preview images or documents."""
    if not isinstance(dpi, int) or dpi < 48 or dpi > 120:
        raise ValueError("DPI must be an integer between 48 and 120.")
    if export_format == "docx":
        return {
            "rendered": False,
            "renderer": None,
            "reason": "DOCX pagination depends on the user's office renderer; this service reports structure only.",
            "visual_review_required": True,
        }
    if export_format != "pdf":
        raise ValueError("Unsupported export format. Choose pdf or docx.")

    import pymupdf
    import numpy as np

    try:
        document = pymupdf.open(stream=payload, filetype="pdf")
    except Exception as exc:
        raise ValueError("Could not render the generated PDF for diagnostics.") from exc

    with document:
        if not document.page_count:
            raise ValueError("The generated PDF contains no pages.")
        pages = []
        max_rendered_pages = 10
        for index, page in enumerate(document):
            if index >= max_rendered_pages:
                break
            pixmap = page.get_pixmap(dpi=dpi, alpha=False)
            rows = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(
                pixmap.height, pixmap.stride
            )
            pixels = rows[:, : pixmap.width * pixmap.n].reshape(
                pixmap.height, pixmap.width, pixmap.n
            )
            rgb = pixels[:, :, :3]
            nonwhite_ratio = float(np.any(rgb < 245, axis=2).mean())
            pages.append({
                "page": index + 1,
                "render_width_px": pixmap.width,
                "render_height_px": pixmap.height,
                "nonwhite_pixel_ratio": round(nonwhite_ratio, 4),
            })
        return {
            "rendered": True,
            "renderer": "pymupdf",
            "dpi": dpi,
            "page_count": document.page_count,
            "rendered_page_count": len(pages),
            "truncated": document.page_count > len(pages),
            "pages": pages,
            "visual_review_required": True,
        }
