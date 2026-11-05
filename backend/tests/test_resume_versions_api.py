"""Tests for explicit, owner-scoped immutable resume snapshots."""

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


def _user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="Version Test",
            email=f"{uuid.uuid4().hex}@example.test",
            password_hash="not-a-real-hash",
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
    token = create_access_token(
        user_id=user.id, email=user.email, role=user.role
    )
    return {"Authorization": f"Bearer {token}"}


def _source(user):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="original.pdf",
            file_path="/not-used/original.pdf",
            extracted_text="Original factual source.",
            skills=["Python"],
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        return resume.id
    finally:
        session.close()


def test_candidate_can_explicitly_save_a_version(client):
    user = _user()
    source_id = _source(user)
    response = client.post(
        f"/resume-versions?source_resume_id={source_id}",
        headers=_headers(user),
        json={
            "variant_name": "Backend Engineer",
            "content": {"summary": "Candidate-approved summary", "skills": "Python"},
        },
    )
    assert response.status_code == 201, response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["user_id"] == user.id
    assert body["source_resume_id"] == source_id
    assert body["version_number"] == 1
    assert body["variant_name"] == "Backend Engineer"
    assert body["content"]["summary"] == "Candidate-approved summary"


def test_versions_increment_and_preserve_previous_snapshots(client):
    user = _user()
    source_id = _source(user)
    headers = _headers(user)
    url = f"/resume-versions?source_resume_id={source_id}"
    payload = {"variant_name": "General", "content": {"summary": "First"}}

    first = client.post(url, headers=headers, json=payload)
    second = client.post(
        url,
        headers=headers,
        json={"variant_name": "Data", "content": {"summary": "Second"}},
    )

    assert first.status_code == second.status_code == 201
    assert first.json()["version_number"] == 1
    assert second.json()["version_number"] == 2

    listed = client.get(url, headers=headers)
    assert listed.status_code == 200
    assert listed.headers["cache-control"] == "no-store"
    assert [item["version_number"] for item in listed.json()] == [2, 1]
    assert listed.json()[1]["content"]["summary"] == "First"


def test_user_cannot_save_or_list_another_users_source(client):
    owner = _user()
    stranger = _user()
    source_id = _source(owner)
    headers = _headers(stranger)
    url = f"/resume-versions?source_resume_id={source_id}"

    created = client.post(
        url,
        headers=headers,
        json={"variant_name": "General", "content": {"summary": "Private"}},
    )
    listed = client.get(url, headers=headers)

    assert created.status_code == 404
    assert listed.status_code == 404


def test_recruiter_cannot_use_candidate_version_api(client):
    recruiter = _user(role="recruiter")
    response = client.get(
        "/resume-versions?source_resume_id=1",
        headers=_headers(recruiter),
    )
    assert response.status_code == 403


def test_invalid_or_extra_fields_are_rejected(client):
    user = _user()
    source_id = _source(user)
    response = client.post(
        f"/resume-versions?source_resume_id={source_id}",
        headers=_headers(user),
        json={
            "variant_name": "   ",
            "content": {},
            "is_approved": True,
        },
    )
    assert response.status_code == 422


def test_versions_require_authentication(client):
    assert client.get(
        "/resume-versions?source_resume_id=1"
    ).status_code == 401
    assert client.post(
        "/resume-versions?source_resume_id=1",
        json={"variant_name": "General", "content": {"summary": "x"}},
    ).status_code == 401


def test_version_snapshots_are_not_mutable_through_http(client):
    user = _user()
    source_id = _source(user)
    created = client.post(
        f"/resume-versions?source_resume_id={source_id}",
        headers=_headers(user),
        json={"variant_name": "General", "content": {"summary": "Keep me"}},
    )
    version_id = created.json()["id"]
    response = client.patch(
        f"/resume-versions/{version_id}",
        headers=_headers(user),
        json={"content": {"summary": "Changed"}},
    )
    assert response.status_code == 405

    session = SessionLocal()
    try:
        saved = session.get(ResumeVersion, version_id)
        assert saved.content["summary"] == "Keep me"
    finally:
        session.close()
