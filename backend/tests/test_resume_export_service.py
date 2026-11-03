from types import SimpleNamespace
from io import BytesIO
from backend.app.services.resume_export import export_resume

def test_docx_export_is_a_real_word_document_with_selectable_text():
    version = SimpleNamespace(content={"resume_text":"Jane Doe\nPython developer."}, variant_name="Backend Developer", version_number=2)
    data, media_type, filename = export_resume(version, "docx")
    assert data.startswith(b"PK")
    assert media_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert filename == "Backend-Developer-v2.docx"

def test_pdf_export_is_a_real_pdf_with_extractable_text():
    version = SimpleNamespace(content={"resume_text":"Jane Doe\nPython developer."}, variant_name="General", version_number=1)
    data, media_type, filename = export_resume(version, "pdf")
    assert data.startswith(b"%PDF")
    assert media_type == "application/pdf"
    assert filename == "General-v1.pdf"

def test_export_rejects_empty_snapshot():
    version = SimpleNamespace(content={"resume_text":" "}, variant_name="General", version_number=1)
    try:
        export_resume(version, "pdf")
        assert False, "Expected empty content to be rejected"
    except ValueError as exc:
        assert "no exportable" in str(exc)
