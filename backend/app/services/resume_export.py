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


def validate_export(payload: bytes, source_text: str, export_format: str) -> dict:
    """Check that every source word survives export; this is not semantic validation."""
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
        "missing_tokens": missing[:50],
        "missing_token_count": len(missing),
    }
    if not result["valid"]:
        raise ValueError(
            f"{export_format.upper()} export did not preserve all source text "
            f"({result['missing_token_count']} missing word occurrence(s); "
            f"{result['word_coverage']:.1%} coverage)."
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
