"""Real Tesseract smoke test for the bounded scanned-PDF OCR path."""
import shutil

import pytest
import pymupdf

from backend.app.api.resume import _extract_resume_pages, _page_has_raster_content


pytestmark = pytest.mark.skipif(
    shutil.which("tesseract") is None,
    reason="Tesseract OCR executable is not installed in this environment.",
)


def _scanned_pdf(text: str) -> bytes:
    source = pymupdf.open()
    page = source.new_page(width=595, height=842)
    remaining_space = page.insert_textbox(
        pymupdf.Rect(60, 70, 530, 320),
        text,
        fontname="helv",
        fontsize=18,
        lineheight=1.2,
    )
    assert remaining_space >= 0, "Synthetic source text must fit before rasterization."
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
    scanned = pymupdf.open()
    scanned_page = scanned.new_page(width=595, height=842)
    scanned_page.insert_image(scanned_page.rect, stream=pixmap.tobytes("png"))
    data = scanned.tobytes()
    source.close()
    scanned.close()
    return data


def test_scanned_pdf_ocr_extracts_real_text_with_tesseract():
    pdf = _scanned_pdf(
        "Python Engineer\nBuilt REST APIs with FastAPI and PostgreSQL\n"
        "Experience: January 2022 to December 2025"
    )
    scanned_document = pymupdf.open(stream=pdf, filetype="pdf")
    try:
        assert _page_has_raster_content(scanned_document[0])
    finally:
        scanned_document.close()

    pages = _extract_resume_pages(pdf, "synthetic-scanned-resume.pdf")
    extracted = "\n".join(text for _page_number, text in pages)
    normalized = " ".join(extracted.lower().split())

    assert "python engineer" in normalized
    assert "fastapi" in normalized
    assert "postgresql" in normalized
