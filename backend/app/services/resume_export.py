"""Generate and round-trip validate selectable-text resume exports."""
from collections import Counter
from io import BytesIO
import re
import unicodedata


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", value or "resume").strip("-_")
    return cleaned[:60] or "resume"


def _resume_text(content: dict) -> str:
    value = content.get("resume_text")
    if isinstance(value, str):
        return value
    return "\n\n".join(
        f"{heading.upper()}\n{section}"
        for heading, section in content.items()
        if isinstance(heading, str) and isinstance(section, str)
    )


def _tokens(value: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return re.findall(r"\w+", normalized, flags=re.UNICODE)


def extract_export_text(payload: bytes, export_format: str) -> str:
    """Re-open exported bytes and extract their actual text representation."""
    if export_format == "docx":
        from docx import Document

        document = Document(BytesIO(payload))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    if export_format == "pdf":
        import fitz

        with fitz.open(stream=payload, filetype="pdf") as document:
            if document.page_count < 1:
                raise ValueError("The generated PDF contains no pages.")
            return "\n".join(page.get_text("text") for page in document)
    raise ValueError("Unsupported export format. Choose pdf or docx.")


def inspect_export_layout(payload: bytes, export_format: str) -> dict:
    """Inspect measurable PDF geometry or DOCX structure; not a visual renderer."""
    if export_format == "pdf":
        import fitz

        with fitz.open(stream=payload, filetype="pdf") as document:
            if not document.page_count:
                raise ValueError("The generated PDF contains no pages.")
            page_reports = []
            for page_number, page in enumerate(document, start=1):
                rect = page.rect
                blocks = [block for block in page.get_text("blocks") if len(block) >= 5 and str(block[4]).strip()]
                out_of_bounds = []
                for block in blocks:
                    x0, y0, x1, y1 = block[:4]
                    if x0 < 0 or y0 < 0 or x1 > rect.width or y1 > rect.height:
                        out_of_bounds.append([round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)])
                page_reports.append({
                    "page": page_number,
                    "has_text": bool(blocks),
                    "text_block_count": len(blocks),
                    "out_of_bounds_blocks": out_of_bounds,
                })
            blank_pages = [item["page"] for item in page_reports if not item["has_text"]]
            overflow_pages = [item["page"] for item in page_reports if item["out_of_bounds_blocks"]]
            return {
                "page_count": document.page_count,
                "blank_pages": blank_pages,
                "overflow_pages": overflow_pages,
                "pages": page_reports,
                "layout_check": "pdf_text_geometry",
            }

    if export_format == "docx":
        from docx import Document

        document = Document(BytesIO(payload))
        paragraphs = [paragraph for paragraph in document.paragraphs if paragraph.text.strip()]
        sections = []
        for section in document.sections:
            sections.append({
                "page_width_inches": round(section.page_width.inches, 3),
                "page_height_inches": round(section.page_height.inches, 3),
                "top_margin_inches": round(section.top_margin.inches, 3),
                "bottom_margin_inches": round(section.bottom_margin.inches, 3),
                "left_margin_inches": round(section.left_margin.inches, 3),
                "right_margin_inches": round(section.right_margin.inches, 3),
            })
        return {
            "paragraph_count": len(paragraphs),
            "section_count": len(sections),
            "sections": sections,
            "layout_check": "docx_structure_only",
        }

    raise ValueError("Unsupported export format. Choose pdf or docx.")


def validate_export(payload: bytes, source_text: str, export_format: str) -> dict:
    """Check text preservation and measurable layout constraints, not semantic truth."""
    try:
        extracted = extract_export_text(payload, export_format)
        layout = inspect_export_layout(payload, export_format)
    except Exception as exc:
        raise ValueError(f"Could not re-open or inspect the generated {export_format.upper()} export.") from exc

    expected = Counter(_tokens(source_text))
    actual = Counter(_tokens(extracted))
    missing = list((expected - actual).elements())
    expected_count = sum(expected.values())
    extracted_count = sum(actual.values())
    coverage = 1.0 if expected_count == 0 else (expected_count - len(missing)) / expected_count
    visual = render_export_diagnostics(payload, export_format)
    result = {
        "valid": bool(expected_count) and not missing,
        "format": export_format,
        "source_word_count": expected_count,
        "extracted_word_count": extracted_count,
        "matched_word_count": expected_count - len(missing),
        "word_coverage": round(coverage, 4),
        "missing_tokens": missing[:50],
        "missing_token_count": len(missing),
        "layout": layout,
        "visual_render": visual,
    }
    layout_failed = bool(layout.get("blank_pages") or layout.get("overflow_pages"))
    result["valid"] = result["valid"] and not layout_failed
    if not result["valid"]:
        raise ValueError(
            f"{export_format.upper()} export did not preserve all source text "
            f"({result['missing_token_count']} missing word occurrence(s); "
            f"{result['word_coverage']:.1%} coverage; "
            f"blank pages={layout.get('blank_pages', [])}; "
            f"overflow pages={layout.get('overflow_pages', [])})."
        )
    return result


def export_resume(version, export_format: str) -> tuple[bytes, str, str]:
    """Return bytes only after the saved snapshot survives extraction validation."""
    text = _resume_text(version.content or {})
    if not text.strip():
        raise ValueError("This saved version contains no exportable resume text.")
    stem = _safe_filename(version.variant_name)

    if export_format == "docx":
        from docx import Document

        document = Document()
        document.add_heading(version.variant_name, level=0)
        for line in text.splitlines():
            document.add_paragraph(line)
        output = BytesIO()
        document.save(output)
        payload = output.getvalue()
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        extension = "docx"
    elif export_format == "pdf":
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import mm
        from reportlab.lib.utils import simpleSplit
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen import canvas
        from reportlab import rl_config
        import os

        output = BytesIO()
        font_path = os.path.join(os.path.dirname(rl_config.__file__), "fonts", "Vera.ttf")
        if "ResumeSans" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ResumeSans", font_path))
        pdf = canvas.Canvas(output, pagesize=A4, pageCompression=1)
        width, height = A4
        left, right, top, bottom = 20 * mm, 20 * mm, 20 * mm, 18 * mm
        y = height - top
        pdf.setTitle(f"{version.variant_name} - Resume")
        pdf.setFont("ResumeSans", 18)
        pdf.drawString(left, y, version.variant_name[:70])
        y -= 12 * mm
        pdf.setFont("ResumeSans", 10)
        for line in text.splitlines():
            if not line.strip():
                y -= 4 * mm
                continue
            for wrapped in simpleSplit(line, "ResumeSans", 10, width - left - right):
                if y < bottom:
                    pdf.showPage()
                    y = height - top
                    pdf.setFont("ResumeSans", 10)
                pdf.drawString(left, y, wrapped)
                y -= 5 * mm
        pdf.save()
        payload = output.getvalue()
        media_type = "application/pdf"
        extension = "pdf"
    else:
        raise ValueError("Unsupported export format. Choose pdf or docx.")

    validate_export(payload, text, export_format)
    return payload, media_type, f"{stem}-v{version.version_number}.{extension}"


def _render_pdf_diagnostics(pdf_bytes: bytes, dpi: int = 96) -> dict:
    """Rasterize every page in memory and report measurable visual occupancy."""
    import fitz

    pages = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
        for index, page in enumerate(document, start=1):
            pixmap = page.get_pixmap(dpi=dpi, alpha=False)
            # Rendered page pixels are deliberately kept in memory; no user files are persisted.
            samples = pixmap.samples
            stride = pixmap.stride
            channels = pixmap.n
            import numpy as np

            rows = np.frombuffer(samples, dtype=np.uint8).reshape(pixmap.height, stride)
            pixels = rows[:, : pixmap.width * channels].reshape(
                pixmap.height, pixmap.width, channels
            )
            nonwhite = int(np.any(pixels[:, :, :3] < 245, axis=2).sum())
            total = max(pixmap.width * pixmap.height, 1)
            pages.append({
                "page": index,
                "render_width_px": pixmap.width,
                "render_height_px": pixmap.height,
                "nonwhite_pixel_ratio": round(nonwhite / total, 4),
                "preview_png_bytes": len(pixmap.tobytes("png")),
            })
    return {
        "rendered": True,
        "renderer": "pymupdf",
        "dpi": dpi,
        "page_count": len(pages),
        "pages": pages,
    }


def _render_docx_diagnostics(docx_bytes: bytes, dpi: int = 96) -> dict:
    """Render DOCX through LibreOffice when installed; otherwise report unavailable."""
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path

    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not office:
        return {
            "rendered": False,
            "renderer": None,
            "reason": "LibreOffice is not installed; DOCX structural checks remain available.",
            "page_count": None,
            "pages": [],
        }

    with tempfile.TemporaryDirectory(prefix="resume-export-render-") as temp_dir:
        root = Path(temp_dir)
        input_path = root / "resume.docx"
        input_path.write_bytes(docx_bytes)
        command = [
            office,
            "--headless",
            "--convert-to", "pdf",
            "--outdir", str(root),
            str(input_path),
        ]
        try:
            completed = subprocess.run(
                command,
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("DOCX visual rendering timed out.") from exc
        pdf_path = root / "resume.pdf"
        if completed.returncode != 0 or not pdf_path.is_file():
            raise ValueError("DOCX visual rendering failed in LibreOffice.")
        return _render_pdf_diagnostics(pdf_path.read_bytes(), dpi=dpi) | {
            "renderer": "libreoffice+pymupdf",
        }


def render_export_diagnostics(payload: bytes, export_format: str, dpi: int = 96) -> dict:
    """Render PDF or DOCX pages to in-memory previews and report page diagnostics."""
    if dpi < 48 or dpi > 200:
        raise ValueError("Render DPI must be between 48 and 200.")
    if export_format == "pdf":
        return _render_pdf_diagnostics(payload, dpi=dpi)
    if export_format == "docx":
        return _render_docx_diagnostics(payload, dpi=dpi)
    raise ValueError("Unsupported export format. Choose pdf or docx.")
