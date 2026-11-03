"""Generate selectable-text exports from explicitly saved resume snapshots."""
from io import BytesIO
import re

def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", value or "resume").strip("-_")
    return (cleaned[:60] or "resume")

def _resume_text(content: dict) -> str:
    value = content.get("resume_text")
    if isinstance(value, str):
        return value
    # Support section-based snapshots while preserving insertion order.
    return "\n\n".join(
        f"{heading.upper()}\n{section}"
        for heading, section in content.items()
        if isinstance(heading, str) and isinstance(section, str)
    )

def export_resume(version, export_format: str) -> tuple[bytes, str, str]:
    """Return bytes, media type and safe filename for one immutable version."""
    text = _resume_text(version.content or {})
    if not text.strip():
        raise ValueError("This saved version contains no exportable resume text.")
    stem = _safe_filename(version.variant_name)
    if export_format == "docx":
        from docx import Document
        document = Document()
        document.add_heading(version.variant_name, level=0)
        for line in text.splitlines():
            if line.strip():
                document.add_paragraph(line)
            else:
                document.add_paragraph("")
        output = BytesIO()
        document.save(output)
        return output.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", f"{stem}-v{version.version_number}.docx"
    if export_format == "pdf":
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
            # Keep text selectable; wrap long lines to the printable width.
            for wrapped in simpleSplit(line, "ResumeSans", 10, width - left - right):
                if y < bottom:
                    pdf.showPage()
                    y = height - top
                    pdf.setFont("ResumeSans", 10)
                pdf.drawString(left, y, wrapped)
                y -= 5 * mm
        pdf.save()
        return output.getvalue(), "application/pdf", f"{stem}-v{version.version_number}.pdf"
    raise ValueError("Unsupported export format. Choose pdf or docx.")
