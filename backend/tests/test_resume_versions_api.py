from io import BytesIO
import re
import zipfile
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.resume_versions import _pdf_bytes, router
from backend.app.database.connection import SessionLocal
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


def _resume(user):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="candidate.pdf",
            file_path="/tmp/private.pdf",
            extracted_text=(
                "SUMMARY\nBackend engineer.\n"
                "EXPERIENCE\nBuilt Python APIs.\n"
                "SKILLS\nPython, FastAPI\n"
            ),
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


def _editable_sections(sections):
    return [
        {
            "heading": section["heading"],
            "items": [{"text": item["text"]} for item in section["items"]],
        }
        for section in sections
    ]


def test_preview_is_owner_scoped_source_grounded_and_disclosed():
    owner = _user()
    other = _user()
    resume_id = _resume(owner)
    payload = {
        "source_resume_id": resume_id,
        "job_description": JOB_DESCRIPTION,
    }
    response = client.post(
        "/resume-versions/preview",
        headers=_headers(owner),
        json=payload,
    )
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["generated_claims"] is False
    assert response.json()["sections"][0]["items"][0]["evidence"][0]["source_id"] == resume_id
    assert client.post(
        "/resume-versions/preview",
        headers=_headers(other),
        json=payload,
    ).status_code == 404


def test_candidate_can_save_approve_and_export_an_unchanged_version():
    user = _user()
    resume_id = _resume(user)
    headers = _headers(user)
    preview = client.post(
        "/resume-versions/preview",
        headers=headers,
        json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION},
    ).json()
    body = {
        "source_resume_id": resume_id,
        "job_description": JOB_DESCRIPTION,
        "variant_name": "Backend role",
        "sections": _editable_sections(preview["sections"]),
    }
    saved = client.post("/resume-versions", headers=headers, json=body)
    assert saved.status_code == 201, saved.text
    assert saved.json()["approval_status"] == "draft"
    assert saved.json()["content"]["template_metadata"] == {
        "id": "classic_professional",
        "name": "Classic Professional",
        "revision": 1,
    }
    version_id = saved.json()["id"]
    assert client.get(
        f"/resume-versions?source_resume_id={resume_id}",
        headers=headers,
    ).json()[0]["version_number"] == 1

    approved = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["approval_status"] == "approved"

    docx = client.get(
        f"/resume-versions/{version_id}/export/docx",
        headers=headers,
    )
    pdf = client.get(
        f"/resume-versions/{version_id}/export/pdf",
        headers=headers,
    )
    assert docx.status_code == 200, docx.text
    assert docx.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-1.4")
    assert b"/MediaBox [0 0 595.28 841.89]" in pdf.content
    assert docx.headers["cache-control"] == "no-store"


def test_pdf_export_uses_a4_pages_and_numbers_long_resumes():
    # 30 entries of 80 words wrap to roughly 180 measured lines, which must
    # span several A4 pages now that wrapping uses real font metrics.
    long_item = " ".join(["Python"] * 80)
    content = {
        "sections": [{
            "heading": "Experience",
            "items": [
                {"text": f"Project {index}: {long_item}"}
                for index in range(1, 31)
            ],
        }],
    }

    pdf = _pdf_bytes("Backend role", content, "modern_minimal")
    page_count = len(re.findall(rb"/Type /Page\b", pdf))
    extracted = "\n".join(
        bytes.fromhex(value.decode("ascii")).decode("cp1252")
        for value in re.findall(rb"<([0-9A-F]+)> Tj", pdf)
    )

    assert pdf.startswith(b"%PDF-1.4")
    assert b"/MediaBox [0 0 595.28 841.89]" in pdf
    assert page_count >= 3
    for page_number in range(1, page_count + 1):
        assert f"Page {page_number} of {page_count}" in extracted


def test_template_metadata_is_saved_and_legacy_versions_default_to_classic():
    user = _user()
    resume_id = _resume(user)
    headers = _headers(user)
    preview = client.post(
        "/resume-versions/preview",
        headers=headers,
        json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION},
    ).json()
    template_names = {
        "classic_professional": "Classic Professional",
        "modern_minimal": "Modern Minimal",
        "tech_developer": "Tech & Developer",
    }
    saved_versions = {}
    for template_id, name in template_names.items():
        response = client.post(
            "/resume-versions",
            headers=headers,
            json={
                "source_resume_id": resume_id,
                "job_description": JOB_DESCRIPTION,
                "variant_name": name,
                "sections": _editable_sections(preview["sections"]),
                "template_id": template_id,
            },
        )
        assert response.status_code == 201, response.text
        content = response.json()["content"]
        assert content["template_metadata"]["id"] == template_id
        assert content["template_metadata"]["name"] == name
        assert content["generated_claims"] is False
        assert content["source_preserved"] is True
        assert content["unsupported_count"] == 0
        assert all(
            item["support_status"] == "source_match" and item["evidence"]
            for section in content["sections"]
            for item in section["items"]
        )
        saved_versions[template_id] = response.json()

    tech = saved_versions["tech_developer"]
    approved = client.post(
        f"/resume-versions/{tech['id']}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200, approved.text
    docx = client.get(
        f"/resume-versions/{tech['id']}/export/docx",
        headers=headers,
    )
    assert docx.status_code == 200, docx.text
    with zipfile.ZipFile(BytesIO(docx.content)) as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8")
    assert "Consolas" in document_xml
    assert "3155A4" in document_xml
    pdf = client.get(
        f"/resume-versions/{tech['id']}/export/pdf",
        headers=headers,
    )
    assert pdf.status_code == 200, pdf.text
    assert b"/BaseFont /Courier-Bold" in pdf.content
    assert b"0.192 0.333 0.643 rg" in pdf.content

    session = SessionLocal()
    try:
        session.add(ResumeVersion(
            user_id=user.id,
            source_resume_id=resume_id,
            version_number=4,
            variant_name="Legacy version",
            job_title="Backend role",
            job_description=JOB_DESCRIPTION,
            content={
                "sections": preview["sections"],
                "generated_claims": False,
                "source_preserved": True,
                "unsupported_count": 0,
            },
        ))
        session.commit()
    finally:
        session.close()

    versions = client.get(
        f"/resume-versions?source_resume_id={resume_id}",
        headers=headers,
    )
    assert versions.status_code == 200, versions.text
    legacy = versions.json()[0]
    assert legacy["variant_name"] == "Legacy version"
    assert legacy["content"]["template_metadata"] == {
        "id": "classic_professional",
        "name": "Classic Professional",
        "revision": 1,
    }


def test_unsupported_claim_cannot_be_approved_and_recruiter_is_denied():
    user = _user()
    recruiter = _user(role="recruiter")
    resume_id = _resume(user)
    headers = _headers(user)
    preview = client.post(
        "/resume-versions/preview",
        headers=headers,
        json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION},
    ).json()
    preview["sections"][0]["items"][0]["text"] = "Invented award-winning executive."
    saved = client.post(
        "/resume-versions",
        headers=headers,
        json={
            "source_resume_id": resume_id,
            "job_description": JOB_DESCRIPTION,
            "variant_name": "Unsupported",
            "sections": _editable_sections(preview["sections"]),
        },
    )
    assert saved.status_code == 201, saved.text
    approved = client.post(
        f"/resume-versions/{saved.json()['id']}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 422
    assert client.post(
        "/resume-versions/preview",
        headers=_headers(recruiter),
        json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION},
    ).status_code == 403
