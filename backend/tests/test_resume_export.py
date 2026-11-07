from types import SimpleNamespace

import pytest

from app.services.resume_export import (
    export_resume,
    extract_export_text,
    validate_export,
)


def _version(text: str):
    return SimpleNamespace(
        variant_name="Backend Engineer",
        version_number=2,
        content={
            "sections": [
                {
                    "heading": "PROFESSIONAL SUMMARY",
                    "items": [{"text": text, "evidence": [{"excerpt": "not exported"}]}],
                }
            ]
        },
    )


@pytest.mark.parametrize("export_format", ["pdf", "docx"])
def test_export_round_trip_preserves_source_text(export_format):
    source = "Jane Doe\nPython developer with FastAPI and PostgreSQL experience."
    payload, media_type, filename, validation = export_resume(_version(source), export_format)

    assert payload.startswith(b"%PDF" if export_format == "pdf" else b"PK")
    assert filename.endswith(f"-v2.{export_format}")
    assert media_type
    assert validation["valid"] is True
    assert validation["word_coverage"] == 1.0
    assert "Jane Doe" in extract_export_text(payload, export_format)
    assert "not exported" not in extract_export_text(payload, export_format)


def test_docx_round_trip_preserves_unicode():
    source = "Résumé: Développeur Python — 東京\nCafé systems engineer."
    payload, _media_type, _filename, validation = export_resume(_version(source), "docx")

    extracted = extract_export_text(payload, "docx")
    assert "Résumé" in extracted
    assert "東京" in extracted
    assert validation["valid"] is True


def test_pdf_export_wraps_long_content_across_pages():
    source = "\n".join(
        f"Project {index}: built reliable Python services and tested APIs."
        for index in range(180)
    )
    payload, _media_type, _filename, validation = export_resume(_version(source), "pdf")
    import re

    page_count = int(re.search(rb"/Count (\d+)", payload).group(1))
    assert page_count > 1
    assert validation["valid"] is True


def test_export_rejects_empty_content_and_unsupported_format():
    with pytest.raises(ValueError, match="no exportable"):
        export_resume(SimpleNamespace(variant_name="Empty", version_number=1, content={"resume_text": " "}), "pdf")
    with pytest.raises(ValueError, match="Unsupported export format"):
        export_resume(_version("Python developer."), "html")


def test_export_rejects_pdf_text_that_cannot_round_trip():
    with pytest.raises(ValueError, match="cannot preserve all characters"):
        export_resume(_version("Résumé 東京 developer."), "pdf")
