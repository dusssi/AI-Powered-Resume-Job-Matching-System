import sys
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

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
        [SimpleNamespace(get_text=lambda: "  Resume body  "), SimpleNamespace(get_text=lambda: "Skills")]
    )
    monkeypatch.setattr(resume.pymupdf, "open", lambda **_kwargs: document)
    monkeypatch.setattr(resume, "MAX_RESUME_PAGES", 2)
    monkeypatch.setattr(resume, "MAX_RESUME_EXTRACTED_CHARS", 100)

    assert resume._extract_resume_text(b"%PDF-data", "stored.pdf") == "Resume body  \nSkills"
    assert document.closed


def test_resume_parser_rejects_excessive_page_count(monkeypatch):
    document = FakeDocument([SimpleNamespace(get_text=lambda: "ignored") for _ in range(2)])
    monkeypatch.setattr(resume.pymupdf, "open", lambda **_kwargs: document)
    monkeypatch.setattr(resume, "MAX_RESUME_PAGES", 1)

    with pytest.raises(HTTPException) as error:
        resume._extract_resume_text(b"%PDF-data", "stored.pdf")

    assert error.value.status_code == 413
    assert document.closed


def test_resume_parser_rejects_excessive_extracted_text(monkeypatch):
    document = FakeDocument([SimpleNamespace(get_text=lambda: "x" * 11)])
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
