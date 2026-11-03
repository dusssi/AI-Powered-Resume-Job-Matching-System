from types import SimpleNamespace

import pytest

from backend.app.services.resume_export import (
    export_resume,
    extract_export_text,
    inspect_export_layout,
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


def test_pdf_layout_inspection_reports_pages_and_text_geometry():
    source = "\\n".join(
        f"Experience {index}: delivered reliable software systems."
        for index in range(160)
    )
    data, _, _ = export_resume(version_with(source), "pdf")
    layout = inspect_export_layout(data, "pdf")
    assert layout["layout_check"] == "pdf_text_geometry"
    assert layout["page_count"] > 1
    assert layout["blank_pages"] == []
    assert layout["overflow_pages"] == []


def test_docx_layout_inspection_reports_sections_and_margins():
    data, _, _ = export_resume(version_with("Python developer\\nBuilt APIs."), "docx")
    layout = inspect_export_layout(data, "docx")
    assert layout["layout_check"] == "docx_structure_only"
    assert layout["paragraph_count"] >= 2
    assert layout["section_count"] >= 1
    assert layout["sections"][0]["top_margin_inches"] > 0
    assert layout["sections"][0]["left_margin_inches"] > 0


def test_layout_inspection_rejects_malformed_documents():
    with pytest.raises(Exception):
        inspect_export_layout(b"not a document", "pdf")
