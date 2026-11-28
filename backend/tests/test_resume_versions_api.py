"""API tests for the Resume AI Lab: preview, save, approve, export.

The PDF engine is now the reference one-page renderer, so these tests assert
single-page A4 output, embedded Caladea, SHA-256 preview/export parity and the
needs-input / overflow gates.
"""
from io import BytesIO
import json
import uuid
import zipfile

import pymupdf
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.resume_versions import router
from backend.app.database.connection import SessionLocal
from backend.app.models.profile import CandidateProfile, ProfileEducation, ProfileSkill
from backend.app.models.resume import Resume
from backend.app.models.resume_version import ResumeVersion
from backend.app.models.user import User
from backend.app.services.security import create_access_token

app = FastAPI()
app.include_router(router)
client = TestClient(app)
JOB_DESCRIPTION = (
    "Required skills: Python, FastAPI, and SQL. Build reliable backend systems."
)

RESUME_TEXT = (
    "EDUCATION\n"
    "Example Institute of Technology, Pune\n"
    "Master of Computer Applications (Artificial Intelligence)\n"
    "Expected Jun 2027\n"
    "EXPERIENCE\n"
    "Backend Engineering Intern, Example Analytics\n"
    "May 2024 - Jun 2024\n"
    "Built Python APIs.\n"
    "SKILLS\n"
    "Python, FastAPI, SQL\n"
)


def _user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="Resume Lab User",
            email=f"resume-lab-{uuid.uuid4().hex}@example.test",
            password_hash="test-hash",
            role=role,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
    finally:
        session.close()


def _headers(user):
    return {
        "Authorization": "Bearer "
        + create_access_token(user_id=user.id, email=user.email)
    }


def _resume(user, text=RESUME_TEXT):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="candidate.pdf",
            file_path="/tmp/private.pdf",
            extracted_text=text,
            skills=["Python", "FastAPI"],
        )
        session.add(resume)
        session.commit()
        resume_id = resume.id
        session.close()
        return resume_id
    except Exception:
        session.rollback()
        session.close()
        raise


def _profile(user, *, headline="Backend engineer focused on Python and FastAPI"):
    session = SessionLocal()
    try:
        profile = CandidateProfile(
            user_id=user.id,
            headline=headline,
            phone="+91-90000-00000",
            current_city="Hisar",
            current_country="India",
        )
        session.add(profile)
        session.flush()
        session.add(ProfileEducation(
            profile_id=profile.id,
            institution="Example Institute of Technology",
            degree="Master of Computer Applications",
            field_of_study="Artificial Intelligence",
        ))
        session.add(ProfileSkill(
            profile_id=profile.id, name="Python", normalized_name="python",
            category="computer",
        ))
        session.add(ProfileSkill(
            profile_id=profile.id, name="SQL", normalized_name="sql",
            category="computer",
        ))
        session.commit()
    finally:
        session.close()


def _editable_sections(sections):
    return [
        {
            "heading": section["heading"],
            "items": [{"text": item["text"]} for item in section["items"]],
        }
        for section in sections
    ]


def _preview(user, resume_id, **overrides):
    payload = {"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION}
    payload.update(overrides)
    return client.post("/resume-versions/preview", headers=_headers(user), json=payload)


def _save(user, resume_id, preview, *, header=None):
    payload = {
        "source_resume_id": resume_id,
        "job_description": JOB_DESCRIPTION,
        "variant_name": "Backend role",
        "sections": _editable_sections(preview["sections"]),
    }
    if header is not None:
        payload["header"] = header
    return client.post(
        "/resume-versions",
        headers=_headers(user),
        json=payload,
    )


def test_preview_injects_a_grounded_summary_and_is_owner_scoped():
    owner = _user()
    other = _user()
    _profile(owner)
    resume_id = _resume(owner)

    response = _preview(owner, resume_id)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["generated_claims"] is False
    assert body["needs_input"] == []
    summary = body["summary"]
    assert summary["status"] == "grounded"
    assert summary["source"] == "deterministic"
    assert "not by AI" in summary["disclosure"]
    assert summary["text"].strip()

    summary_section = next(
        section for section in body["sections"]
        if section["heading"].casefold() == "professional summary"
    )
    item = summary_section["items"][0]
    assert item["support_status"] == "profile_match"
    assert item["evidence"]
    assert item["disclosure"]

    assert client.post(
        "/resume-versions/preview",
        headers=_headers(other),
        json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION},
    ).status_code == 404


@pytest.mark.parametrize("payload", [{}, {"confirm_reviewed_statements": False},
    {"confirm_reviewed_statements": "true"}, {"confirm_reviewed_statements": 1},
    {"confirm_reviewed_statements": None}])
def test_approval_requires_explicit_boolean_confirmation(payload):
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    saved = _save(user, resume_id, _preview(user, resume_id).json()).json()
    response = client.post(f"/resume-versions/{saved['id']}/approve",
        headers=_headers(user), json=payload)
    assert response.status_code == 422, response.text
    with SessionLocal() as session:
        version = session.get(ResumeVersion, saved["id"])
        assert version.approval_status == "draft"
        assert version.review_confirmed is False
        assert version.approved_at is None


def test_other_candidate_cannot_approve_even_with_confirmation():
    owner, other = _user(), _user()
    _profile(owner)
    resume_id = _resume(owner)
    saved = _save(owner, resume_id, _preview(owner, resume_id).json()).json()
    response = client.post(f"/resume-versions/{saved['id']}/approve",
        headers=_headers(other), json={"confirm_reviewed_statements": True})
    assert response.status_code == 404
    with SessionLocal() as session:
        assert session.get(ResumeVersion, saved["id"]).approval_status == "draft"


def test_save_approve_export_produces_one_page_a4_with_parity():
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    preview = _preview(user, resume_id).json()

    saved = _save(user, resume_id, preview)
    assert saved.status_code == 201, saved.text
    content = saved.json()["content"]
    assert content["template_metadata"] == {
        "id": "classic_professional",
        "name": "Classic Professional",
        "revision": 1,
    }
    assert content["header"]["name"] == "Resume Lab User"
    assert content["summary"]["status"] == "grounded"
    summary_items = [
        item
        for section in content["sections"]
        if section["heading"].casefold() == "professional summary"
        for item in section["items"]
    ]
    assert summary_items and summary_items[0]["support_status"] == "profile_match"

    version_id = saved.json()["id"]
    approved = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200, approved.text

    exported = client.get(
        f"/resume-versions/{version_id}/export/pdf", headers=_headers(user),
    )
    assert exported.status_code == 200, exported.text
    assert exported.headers["content-type"] == "application/pdf"
    assert exported.headers["cache-control"] == "no-store"
    sha = exported.headers["x-resume-sha256"]
    assert len(sha) == 64
    assert exported.headers["x-resume-pages"] == "1"
    adjustments = json.loads(exported.headers["x-resume-adjustments"])
    assert isinstance(adjustments, list)

    document = pymupdf.open(stream=exported.content, filetype="pdf")
    try:
        assert document.page_count == 1
        page = document[0]
        assert page.rect.width == pytest.approx(595.276, abs=0.01)
        assert page.rect.height == pytest.approx(841.890, abs=0.01)
        fonts = {entry[3] for entry in page.get_fonts(full=True)}
        assert any("Caladea" in name for name in fonts)
        text = page.get_text("text")
    finally:
        document.close()
    assert "Resume Lab User".upper() in text
    assert "PROFESSIONAL SUMMARY" in text
    assert "EDUCATION" in text

    preview_pdf = client.get(
        f"/resume-versions/{version_id}/preview.pdf", headers=_headers(user),
    )
    assert preview_pdf.status_code == 200
    assert preview_pdf.headers["content-disposition"].startswith("inline")
    assert preview_pdf.headers["x-resume-sha256"] == sha
    assert preview_pdf.content == exported.content

    docx = client.get(
        f"/resume-versions/{version_id}/export/docx", headers=_headers(user),
    )
    assert docx.status_code == 200, docx.text
    assert docx.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    with zipfile.ZipFile(BytesIO(docx.content)) as archive:
        assert "word/document.xml" in archive.namelist()


def test_structured_header_is_rendered_saved_and_editable():
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    preview = _preview(user, resume_id).json()
    header = {
        "name": "Maya Synthetic Candidate",
        "contact_lines": ["maya@example.test", "https://example.test/maya"],
    }

    saved = _save(user, resume_id, preview, header=header)
    assert saved.status_code == 201, saved.text
    version_id = saved.json()["id"]
    assert saved.json()["content"]["header"] == header

    rendered = client.post(
        "/resume-versions/preview.pdf",
        headers=_headers(user),
        json={
            "source_resume_id": resume_id,
            "job_description": JOB_DESCRIPTION,
            "sections": _editable_sections(preview["sections"]),
            "header": header,
        },
    )
    assert rendered.status_code == 200, rendered.text
    document = pymupdf.open(stream=rendered.content, filetype="pdf")
    try:
        text = document[0].get_text("text")
    finally:
        document.close()
    assert "Maya Synthetic Candidate" in text
    assert "maya@example.test" in text

    revised_header = {"name": "Maya Updated Candidate", "contact_lines": ["updated@example.test"]}
    updated = client.put(
        f"/resume-versions/{version_id}",
        headers=_headers(user),
        json={
            "sections": _editable_sections(preview["sections"]),
            "header": revised_header,
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["content"]["header"] == revised_header


def test_draft_preview_pdf_matches_the_saved_export_pipeline():
    user = _user()
    _profile(user)
    resume_id = _resume(user)

    draft = client.post(
        "/resume-versions/preview.pdf",
        headers=_headers(user),
        json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION},
    )
    assert draft.status_code == 200, draft.text
    assert draft.headers["content-type"] == "application/pdf"
    assert draft.headers["x-resume-pages"] == "1"
    assert draft.content.startswith(b"%PDF-")
    assert draft.headers["x-resume-sha256"]


def test_export_requires_approval():
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    preview = _preview(user, resume_id).json()
    saved = _save(user, resume_id, preview)
    version_id = saved.json()["id"]

    blocked = client.get(
        f"/resume-versions/{version_id}/export/pdf", headers=_headers(user),
    )
    assert blocked.status_code == 409
    assert "Approve" in blocked.json()["detail"]


def test_pdf_preview_renders_edited_sections_and_rejects_invented_claims():
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    generated = _preview(user, resume_id).json()
    sections = _editable_sections(generated["sections"])
    for section in sections:
        if section["heading"].casefold() == "experience":
            section["items"] = [{"text": "Built Python APIs."}]
    payload = {"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION, "sections": sections}
    response = client.post("/resume-versions/preview.pdf", headers=_headers(user), json=payload)
    assert response.status_code == 200, response.text
    with pymupdf.open(stream=response.content, filetype="pdf") as document:
        text = "".join(page.get_text() for page in document)
        assert "Built Python APIs." in text
        assert "Backend Engineering Intern" not in text
    sections.append({"heading": "Experience", "items": [{"text": "Invented award-winning executive."}]})
    assert client.post("/resume-versions/preview.pdf", headers=_headers(user), json=payload).status_code == 422


def test_unsupported_claim_cannot_be_approved_and_recruiter_is_denied():
    user = _user()
    recruiter = _user(role="recruiter")
    _profile(user)
    resume_id = _resume(user)
    preview = _preview(user, resume_id).json()
    sections = _editable_sections(preview["sections"])
    for section in sections:
        if section["heading"].casefold() == "experience":
            section["items"][0]["text"] = "Invented award-winning executive."
    saved = client.post(
        "/resume-versions",
        headers=_headers(user),
        json={
            "source_resume_id": resume_id,
            "job_description": JOB_DESCRIPTION,
            "variant_name": "Unsupported",
            "sections": sections,
        },
    )
    assert saved.status_code == 201, saved.text
    version_id = saved.json()["id"]
    assert saved.json()["content"]["unsupported_count"] >= 1

    blocked = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )
    assert blocked.status_code == 422

    assert client.get(
        f"/resume-versions/{version_id}/export/pdf",
        headers=_headers(recruiter),
    ).status_code in {403, 404}


def test_missing_summary_evidence_blocks_export_with_needs_input():
    user = _user()  # no profile: no headline, degree or verified skills
    resume_id = _resume(user, text="EXPERIENCE\nSome work happened in 2024.\n")

    preview = _preview(user, resume_id)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["summary"]["status"] == "needs_input"
    assert body["needs_input"]

    saved = _save(user, resume_id, body)
    assert saved.status_code == 201, saved.text
    version_id = saved.json()["id"]
    approved = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 422
    assert approved.json()["detail"]["status"] == "needs_input"

    exported = client.get(
        f"/resume-versions/{version_id}/export/pdf", headers=_headers(user),
    )
    assert exported.status_code in {409, 422}


def test_protected_overflow_is_rejected_with_422_not_a_second_page():
    user = _user()
    resume_id = _resume(user)
    entries = []
    for index in range(40):
        entries.append({
            "text": f"Software Engineering Intern, Example Company {index}",
            "kind": "primary",
            "date": "Jan 2024 - Jun 2024",
            "support_status": "source_match",
            "evidence": [{"source_type": "source_resume", "excerpt": "EXPERIENCE"}],
            "editable": True,
        })
    content = {
        "sections": [
            {
                "heading": "EDUCATION",
                "items": [{
                    "text": "Example Institute of Technology",
                    "support_status": "source_match",
                    "evidence": [{"source_type": "source_resume", "excerpt": "EDUCATION"}],
                    "editable": True,
                }],
            },
            {
                "heading": "PROFESSIONAL SUMMARY",
                "items": [{
                    "text": "Backend engineer focused on Python and SQL.",
                    "support_status": "profile_match",
                    "evidence": [],
                    "editable": True,
                }],
            },
            {"heading": "WORK EXPERIENCE", "items": entries},
        ],
        "header": {"name": "Resume Lab User", "contact_lines": ["resume@example.test"]},
        "summary": {"status": "grounded", "text": "Backend engineer focused on Python and SQL."},
    }
    session = SessionLocal()
    try:
        version = ResumeVersion(
            user_id=user.id,
            source_resume_id=resume_id,
            version_number=1,
            variant_name="Overflow",
            job_title="Backend role",
            job_description=JOB_DESCRIPTION,
            content=content,
            approval_status="approved",
        )
        session.add(version)
        session.commit()
        version_id = version.id
    finally:
        session.close()

    exported = client.get(
        f"/resume-versions/{version_id}/export/pdf", headers=_headers(user),
    )
    assert exported.status_code == 422, exported.text
    detail = exported.json()["detail"]
    assert detail["status"] == "overflow"
    assert detail["protected_sections"]


def test_legacy_versions_default_to_the_classic_template_metadata():
    user = _user()
    resume_id = _resume(user)
    session = SessionLocal()
    try:
        session.add(ResumeVersion(
            user_id=user.id,
            source_resume_id=resume_id,
            version_number=1,
            variant_name="Legacy version",
            job_title="Backend role",
            job_description=JOB_DESCRIPTION,
            content={"sections": [{"heading": "Experience", "items": [{"text": "Built APIs."}]}]},
        ))
        session.commit()
    finally:
        session.close()

    versions = client.get(
        f"/resume-versions?source_resume_id={resume_id}", headers=_headers(user),
    )
    assert versions.status_code == 200, versions.text
    legacy = versions.json()[0]
    assert legacy["variant_name"] == "Legacy version"
    assert legacy["content"]["template_metadata"] == {
        "id": "classic_professional",
        "name": "Classic Professional",
        "revision": 1,
    }


def _approved_version_with_header(user, resume_id, header, *, variant_name="Header fit"):
    """Persist an approved version whose stored header drives the renderer."""

    content = {
        "sections": [
            {
                "heading": "EDUCATION",
                "items": [{
                    "text": "Example Institute of Technology",
                    "support_status": "source_match",
                    "evidence": [{"source_type": "source_resume", "excerpt": "EDUCATION"}],
                    "editable": True,
                }],
            },
            {
                "heading": "PROFESSIONAL SUMMARY",
                "items": [{
                    "text": "Backend engineer focused on Python and SQL.",
                    "support_status": "profile_match",
                    "evidence": [],
                    "editable": True,
                }],
            },
        ],
        "header": header,
        "summary": {"status": "grounded", "text": "Backend engineer focused on Python and SQL."},
    }
    session = SessionLocal()
    try:
        version = ResumeVersion(
            user_id=user.id,
            source_resume_id=resume_id,
            version_number=1,
            variant_name=variant_name,
            job_title="Backend role",
            job_description=JOB_DESCRIPTION,
            content=content,
            approval_status="approved",
        )
        session.add(version)
        session.commit()
        return version.id
    finally:
        session.close()


def test_over_long_name_is_rejected_with_a_typed_422():
    user = _user()
    resume_id = _resume(user)
    version_id = _approved_version_with_header(
        user, resume_id, {"name": "W" * 200, "contact_lines": ["resume@example.test"]},
    )

    for fmt in ("pdf", "docx"):
        exported = client.get(
            f"/resume-versions/{version_id}/export/{fmt}", headers=_headers(user),
        )
        assert exported.status_code == 422, exported.text
        detail = exported.json()["detail"]
        assert detail["status"] == "name_overflow"
        assert detail["size_pt"] == 18.0
        assert "too long to fit across the resume header" in detail["message"]


def test_over_long_contact_block_is_rejected_with_a_typed_422():
    user = _user()
    resume_id = _resume(user)
    long_line = " | ".join(
        f"https://example.com/candidates/aarav-sharma/portfolio-segment-{index:02d}"
        for index in range(3)
    )
    version_id = _approved_version_with_header(
        user, resume_id,
        {"name": "Resume Lab User", "contact_lines": [long_line, long_line, long_line]},
    )

    for fmt in ("pdf", "docx"):
        exported = client.get(
            f"/resume-versions/{version_id}/export/{fmt}", headers=_headers(user),
        )
        assert exported.status_code == 422, exported.text
        detail = exported.json()["detail"]
        assert detail["status"] == "contact_overflow"
        assert detail["lines"] > detail["limit"]
        assert "Shorten your contact details" in detail["message"]


def test_wrapped_contact_inside_the_limit_still_exports_and_keeps_every_field():
    user = _user()
    resume_id = _resume(user)
    contact = (
        "aarav.sharma.career@example-portfolio-domain.com | "
        "portfolio.example-portfolio-domain.com/candidates/aarav-sharma"
    )
    version_id = _approved_version_with_header(
        user, resume_id, {"name": "Aarav Sharma", "contact_lines": [contact]},
    )

    exported = client.get(
        f"/resume-versions/{version_id}/export/pdf", headers=_headers(user),
    )
    assert exported.status_code == 200, exported.text
    assert exported.headers["x-resume-pages"] == "1"
    adjustments = json.loads(exported.headers["x-resume-adjustments"])
    assert any(item["reason"] == "contact_wrapped" for item in adjustments)

    document = pymupdf.open(stream=exported.content, filetype="pdf")
    try:
        text = " ".join(document[0].get_text("text").split())
    finally:
        document.close()
    for field in contact.split(" | "):
        assert field in text
