"""API access tests for source-grounded resume draft preview."""
import uuid
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.app.api.resume_versions import router
from backend.app.database.connection import SessionLocal
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.security import create_access_token

@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)

def user_and_source():
    session = SessionLocal()
    try:
        user = User(name="Draft User", email=f"{uuid.uuid4().hex}@example.test", password_hash="not-a-real-hash", role="candidate")
        session.add(user)
        session.commit()
        session.refresh(user)
        resume = Resume(user_id=user.id, filename="resume.pdf", file_path="/unused/resume.pdf", extracted_text="SUMMARY\nPython developer.\nEDUCATION\nBCA, 2024", skills=["Python"])
        session.add(resume)
        session.commit()
        session.refresh(resume)
        token = create_access_token(user_id=user.id, email=user.email, role=user.role)
        return resume.id, {"Authorization": f"Bearer {token}"}
    finally:
        session.close()

def test_preview_structures_owned_source_without_generating_claims(client):
    resume_id, auth = user_and_source()
    response = client.get(f"/resume-versions/preview/{resume_id}", headers=auth)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["generated_claims"] is False
    assert body["sections"]["Professional Summary"] == "Python developer."
    assert body["sections"]["Education"] == "BCA, 2024"
    assert response.headers["cache-control"] == "no-store"

def test_claim_check_requires_owned_source_and_auth(client):
    resume_id, auth = user_and_source()
    response = client.post(f"/resume-versions/claim-check/{resume_id}", headers=auth, json={"text":"Invented CEO with 10 years experience."})
    assert response.status_code == 200
    assert response.json()["unsupported_count"] == 1
    assert response.json()["is_factuality_proof"] is False
    assert client.post(f"/resume-versions/claim-check/{resume_id}", json={"text":"hello"}).status_code == 401


@pytest.mark.parametrize(
    ("export_format", "signature", "media_type"),
    [
        ("pdf", b"%PDF", "application/pdf"),
        ("docx", b"PK", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ],
)
def test_saved_resume_export_is_owner_scoped_and_downloadable(client, export_format, signature, media_type):
    resume_id, auth = user_and_source()
    saved = client.post(
        f"/resume-versions?source_resume_id={resume_id}",
        headers=auth,
        json={"variant_name":"Backend Developer", "content":{"resume_text":"Jane Doe\\nPython developer."}},
    )
    assert saved.status_code == 201, saved.text
    version_id = saved.json()["id"]

    exported = client.get(f"/resume-versions/{version_id}/export/{export_format}", headers=auth)
    assert exported.status_code == 200, exported.text
    assert exported.content.startswith(signature)
    assert exported.headers["content-type"].startswith(media_type)
    assert exported.headers["cache-control"] == "no-store"
    assert "attachment;" in exported.headers["content-disposition"]

    assert client.get(f"/resume-versions/{version_id}/export/{export_format}").status_code == 401


def test_export_rejects_unknown_format(client):
    resume_id, auth = user_and_source()
    saved = client.post(
        f"/resume-versions?source_resume_id={resume_id}",
        headers=auth,
        json={"variant_name":"General", "content":{"resume_text":"A resume."}},
    )
    assert saved.status_code == 201, saved.text
    response = client.get(f"/resume-versions/{saved.json()['id']}/export/html", headers=auth)
    assert response.status_code == 404
