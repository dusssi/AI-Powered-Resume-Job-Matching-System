import asyncio
import sys
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

try:
    import pymupdf  # noqa: F401
except ImportError:
    # The parser is mocked here; its large native runtime is not test logic.
    sys.modules["pymupdf"] = SimpleNamespace(open=None)

from backend.app.api import resume


class FakeDocument:
    def __init__(self, pages):
        self.pages = pages
        self.page_count = len(pages)
        self.closed = False

    def __iter__(self):
        return iter(self.pages)

    def close(self):
        self.closed = True


def test_resume_parser_accepts_text_within_page_and_character_limits(monkeypatch):
    document = FakeDocument(
        [SimpleNamespace(get_text=lambda *_args, **_kwargs: "  Resume body  ", get_images=lambda **_kwargs: []),
         SimpleNamespace(get_text=lambda *_args, **_kwargs: "Skills", get_images=lambda **_kwargs: [])]
    )
    monkeypatch.setattr(resume.pymupdf, "open", lambda **_kwargs: document)
    monkeypatch.setattr(resume, "MAX_RESUME_PAGES", 2)
    monkeypatch.setattr(resume, "MAX_RESUME_EXTRACTED_CHARS", 100)

    assert resume._extract_resume_text(b"%PDF-data", "stored.pdf") == "Resume body  \nSkills"
    assert document.closed


def test_resume_parser_rejects_excessive_page_count(monkeypatch):
    document = FakeDocument([SimpleNamespace(get_text=lambda *_args, **_kwargs: "ignored", get_images=lambda **_kwargs: []) for _ in range(2)])
    monkeypatch.setattr(resume.pymupdf, "open", lambda **_kwargs: document)
    monkeypatch.setattr(resume, "MAX_RESUME_PAGES", 1)

    with pytest.raises(HTTPException) as error:
        resume._extract_resume_text(b"%PDF-data", "stored.pdf")

    assert error.value.status_code == 413
    assert document.closed


def test_resume_parser_rejects_password_protected_pdfs(monkeypatch):
    document = FakeDocument([])
    document.needs_pass = True
    monkeypatch.setattr(resume.pymupdf, "open", lambda **_kwargs: document)

    with pytest.raises(HTTPException) as error:
        resume._extract_resume_pages(b"%PDF-data", "stored.pdf")

    assert error.value.status_code == 400
    assert error.value.detail == "Password-protected resume PDFs are not supported."
    assert document.closed


def test_resume_parser_rejects_excessive_extracted_text(monkeypatch):
    document = FakeDocument([SimpleNamespace(get_text=lambda *_args, **_kwargs: "x" * 11, get_images=lambda **_kwargs: [])])
    monkeypatch.setattr(resume.pymupdf, "open", lambda **_kwargs: document)
    monkeypatch.setattr(resume, "MAX_RESUME_PAGES", 1)
    monkeypatch.setattr(resume, "MAX_RESUME_EXTRACTED_CHARS", 10)

    with pytest.raises(HTTPException) as error:
        resume._extract_resume_text(b"%PDF-data", "stored.pdf")

    assert error.value.status_code == 413
    assert document.closed


def test_resume_parser_returns_a_safe_client_error_for_corrupt_pdfs(monkeypatch):
    monkeypatch.setattr(
        resume.pymupdf,
        "open",
        lambda **_kwargs: (_ for _ in ()).throw(ValueError("parser detail")),
    )

    with pytest.raises(HTTPException) as error:
        resume._extract_resume_text(b"%PDF-data", "stored.pdf")

    assert error.value.status_code == 400
    assert error.value.detail == "The uploaded PDF is invalid or corrupt."


def test_resume_parser_uses_bounded_ocr_for_scanned_image_pages(monkeypatch):
    page = SimpleNamespace(
        get_text=lambda *_args, **_kwargs: "",
        get_images=lambda **_kwargs: [(1,)],
        get_textpage_ocr=lambda **_kwargs: "ocr-page",
    )
    page.get_text = lambda *_args, **kwargs: "OCR extracted resume text" if kwargs.get("textpage") == "ocr-page" else ""
    document = FakeDocument([page])
    monkeypatch.setattr(resume.pymupdf, "open", lambda **_kwargs: document)
    monkeypatch.setattr(resume, "MAX_RESUME_PAGES", 1)
    monkeypatch.setattr(resume, "MAX_RESUME_OCR_PAGES", 1)
    monkeypatch.setattr(resume, "MAX_RESUME_EXTRACTED_CHARS", 100)

    assert resume._extract_resume_pages(b"%PDF-data", "stored.pdf") == [(1, "OCR extracted resume text")]
    assert document.closed


def test_resume_parser_fails_safely_when_scanned_page_ocr_is_unavailable(monkeypatch):
    page = SimpleNamespace(get_text=lambda *_args, **_kwargs: "", get_images=lambda **_kwargs: [(1,)])
    document = FakeDocument([page])
    monkeypatch.setattr(resume.pymupdf, "open", lambda **_kwargs: document)
    monkeypatch.setattr(resume, "MAX_RESUME_PAGES", 1)
    monkeypatch.setattr(resume, "MAX_RESUME_OCR_PAGES", 1)

    with pytest.raises(HTTPException) as error:
        resume._extract_resume_pages(b"%PDF-data", "stored.pdf")

    assert error.value.status_code == 422
    assert "scanned pages" in error.value.detail
    assert document.closed


def test_real_image_only_pdf_is_detected_before_ocr(monkeypatch):
    source = resume.pymupdf.open()
    page = source.new_page()
    image = resume.pymupdf.Pixmap(resume.pymupdf.csRGB, resume.pymupdf.IRect(0, 0, 32, 32), 0)
    page.insert_image(page.rect, pixmap=image)
    data = source.tobytes()
    source.close()

    def unavailable_ocr(*_args, **_kwargs):
        raise RuntimeError("test simulates missing Tesseract")

    monkeypatch.setattr(resume.pymupdf.Page, "get_textpage_ocr", unavailable_ocr)
    monkeypatch.setattr(resume, "MAX_RESUME_PAGES", 1)
    monkeypatch.setattr(resume, "MAX_RESUME_OCR_PAGES", 1)

    with pytest.raises(HTTPException) as error:
        resume._extract_resume_pages(data, "scanned.pdf")

    assert error.value.status_code == 422
    assert "scanned pages" in error.value.detail


def test_failed_resume_upload_removes_saved_file_and_does_not_commit(monkeypatch, tmp_path):
    class FakeSession:
        committed = False

        def scalar(self, _query):
            return SimpleNamespace(id=7)

        def commit(self):
            self.committed = True

    session = FakeSession()
    monkeypatch.setattr(resume, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(
        resume,
        "_extract_resume_pages",
        lambda *_args: (_ for _ in ()).throw(HTTPException(status_code=422, detail="OCR failed safely")),
    )
    upload = UploadFile(
        filename="resume.pdf",
        file=BytesIO(b"%PDF-test"),
        headers=Headers({"content-type": "application/pdf"}),
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(resume.upload_resume(upload, user_id=7, db=session))

    assert error.value.status_code == 422
    assert list(tmp_path.iterdir()) == []
    assert session.committed is False


@pytest.mark.parametrize(
    ("content_type", "data", "maximum_size", "expected_status", "expected_detail"),
    [
        ("text/plain", b"%PDF-valid-header", None, 400, "Only PDF resume files are supported."),
        ("application/pdf", b"not a PDF", None, 400, "Only PDF resume files are supported."),
        ("application/pdf", b"%PDF-valid-header", 5, 400, "Resume file is too large. The maximum allowed size is 4.76837e-06 MB."),
    ],
)
def test_upload_rejects_mime_spoofing_and_non_pdf_signature(
    monkeypatch, tmp_path, content_type, data, maximum_size, expected_status, expected_detail
):
    class FakeSession:
        def scalar(self, _query):
            return SimpleNamespace(id=7)

    monkeypatch.setattr(resume, "UPLOAD_DIR", tmp_path)
    if maximum_size is not None:
        monkeypatch.setattr(resume, "MAX_UPLOAD_SIZE_BYTES", maximum_size)
    upload = UploadFile(
        filename="resume.pdf",
        file=BytesIO(data),
        headers=Headers({"content-type": content_type}),
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(resume.upload_resume(upload, user_id=7, db=FakeSession()))

    assert error.value.status_code == expected_status
    assert error.value.detail == expected_detail
    assert list(tmp_path.iterdir()) == []
