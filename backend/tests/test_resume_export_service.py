from types import SimpleNamespace

import pytest

from backend.app.services.resume_export import (
    export_resume,
    extract_export_text,
    validate_export,
)


def version_with(text, variant="Backend Developer", number=2):
    return SimpleNamespace(
        content={"resume_text": text},
        variant_name=variant,
        version_number=number,
    )


@pytest.mark.parametrize("export_format", ["pdf", "docx"])
def test_export_round_trip_preserves_all_source_words(export_format):
    source = "Jane Doe\nPython developer with FastAPI and PostgreSQL experience."
    data, media_type, filename = export_resume(version_with(source), export_format)

    assert data.startswith(b"%PDF" if export_format == "pdf" else b"PK")
    assert filename.endswith(f".{export_format}")
    assert validate_export(data, source, export_format)["word_coverage"] == 1.0
    assert "Jane Doe" in extract_export_text(data, export_format)


def test_docx_round_trip_preserves_unicode_and_punctuation():
    source = "Résumé: Développeur Python — 東京\nCafé systems engineer."
    data, _, _ = export_resume(version_with(source), "docx")
    extracted = extract_export_text(data, "docx")
    assert "Résumé" in extracted
    assert "東京" in extracted
    assert validate_export(data, source, "docx")["valid"] is True


def test_pdf_export_wraps_long_content_across_multiple_pages():
    source = "\n".join(
        f"Project {index}: built reliable Python services and tested APIs."
        for index in range(180)
    )
    data, _, _ = export_resume(version_with(source), "pdf")
    import fitz

    with fitz.open(stream=data, filetype="pdf") as document:
        assert document.page_count > 1
    result = validate_export(data, source, "pdf")
    assert result["valid"] is True
    assert result["missing_token_count"] == 0


def test_validation_rejects_truncated_or_missing_export_text():
    with pytest.raises(ValueError, match="Could not re-open"):
        validate_export(b"not a document", "Python developer", "pdf")


def test_export_rejects_empty_snapshot():
    with pytest.raises(ValueError, match="no exportable"):
        export_resume(version_with(" "), "pdf")


def test_export_rejects_unknown_format():
    with pytest.raises(ValueError, match="Unsupported export format"):
        export_resume(version_with("A resume."), "html")
