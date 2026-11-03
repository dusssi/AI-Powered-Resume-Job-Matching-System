"""Tests for the owner-scoped resume version API."""
import uuid
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.app.api.resume_versions import router
from backend.app.database.connection import SessionLocal
from backend.app.models.resume import Resume
from backend.app.models.resume_version import ResumeVersion
from backend.app.models.user import User
from backend.app.services.security import create_access_token

@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)

def make_user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(name="Version User", email=f"{uuid.uuid4().hex}@example.test", password_hash="not-a-real-hash", role=role)
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
    finally:
        session.close()

def headers(user):
    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return {"Authorization": f"Bearer {token}"}

def make_source(user):
    session = SessionLocal()
    try:
        resume = Resume(user_id=user.id, filename="source.pdf", file_path="/not-used/source.pdf", extracted_text="Original source.", skills=["Python"])
        session.add(resume)
        session.commit()
        session.refresh(resume)
        return resume.id
    finally:
        session.close()

def test_save_and_list_versions_with_incrementing_numbers(client):
    user = make_user()
    source_id = make_source(user)
    url = f"/resume-versions?source_resume_id={source_id}"
    first = client.post(url, headers=headers(user), json={"variant_name":"General","content":{"resume_text":"First snapshot"}})
    second = client.post(url, headers=headers(user), json={"variant_name":"Backend","content":{"resume_text":"Second snapshot"}})
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["version_number"] == 1
    assert second.json()["version_number"] == 2
    listed = client.get(url, headers=headers(user))
    assert listed.status_code == 200
    assert listed.headers["cache-control"] == "no-store"
    assert [item["version_number"] for item in listed.json()] == [2, 1]

def test_foreign_source_is_not_visible_or_writable(client):
    owner = make_user()
    stranger = make_user()
    source_id = make_source(owner)
    url = f"/resume-versions?source_resume_id={source_id}"
    assert client.get(url, headers=headers(stranger)).status_code == 404
    assert client.post(url, headers=headers(stranger), json={"variant_name":"Private","content":{"resume_text":"No access"}}).status_code == 404

def test_recruiters_and_anonymous_users_are_rejected(client):
    recruiter = make_user("recruiter")
    assert client.get("/resume-versions?source_resume_id=1", headers=headers(recruiter)).status_code == 403
    assert client.get("/resume-versions?source_resume_id=1").status_code == 401

def test_invalid_payload_is_rejected(client):
    user = make_user()
    source_id = make_source(user)
    response = client.post(f"/resume-versions?source_resume_id={source_id}", headers=headers(user), json={"variant_name":"  ","content":{},"approved":True})
    assert response.status_code == 422

def test_snapshot_has_no_http_update_endpoint(client):
    user = make_user()
    source_id = make_source(user)
    created = client.post(f"/resume-versions?source_resume_id={source_id}", headers=headers(user), json={"variant_name":"General","content":{"resume_text":"Keep unchanged"}})
    version_id = created.json()["id"]
    assert client.patch(f"/resume-versions/{version_id}", headers=headers(user), json={"content":{"resume_text":"Overwrite"}}).status_code == 405
    session = SessionLocal()
    try:
        saved = session.get(ResumeVersion, version_id)
        assert saved.content["resume_text"] == "Keep unchanged"
    finally:
        session.close()
