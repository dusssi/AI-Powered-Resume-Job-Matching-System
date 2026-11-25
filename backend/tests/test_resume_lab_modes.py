"""Phase 2 tests: Lab input modes, target persistence, draft lifecycle."""
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.resume_versions import router
from backend.app.database.connection import SessionLocal
from backend.app.models.profile import CandidateProfile, ProfileEducation, ProfileSkill
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.security import create_access_token

app = FastAPI()
app.include_router(router)
client = TestClient(app)

RESUME_TEXT = (
    "EDUCATION\nExample Institute of Technology\n"
    "EXPERIENCE\nBackend Engineering Intern, Example Analytics\nBuilt Python APIs.\n"
    "SKILLS\nPython, SQL\n"
)


def _user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="Lab Mode User",
            email=f"lab-modes-{uuid.uuid4().hex}@example.test",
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
    return {"Authorization": "Bearer " + create_access_token(user_id=user.id, email=user.email)}


def _resume(user):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="candidate.pdf",
            file_path="/tmp/private.pdf",
            extracted_text=RESUME_TEXT,
            skills=["Python"],
        )
        session.add(resume)
        session.commit()
        return resume.id
    finally:
        session.close()


def _profile(user):
    session = SessionLocal()
    try:
        profile = CandidateProfile(
            user_id=user.id,
            headline="Backend engineer focused on Python",
            career_goals="Grow into data platform engineering",
            phone="+91-90000-00001",
            current_city="Pune",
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
            profile_id=profile.id, name="Python", normalized_name="python", category="computer",
        ))
        session.add(ProfileSkill(
            profile_id=profile.id, name="SQL", normalized_name="sql", category="computer",
        ))
        session.commit()
    finally:
        session.close()


def _preview(user, resume_id, **overrides):
    payload = {"source_resume_id": resume_id, "input_mode": "profile"}
    payload.update(overrides)
    return client.post("/resume-versions/preview", headers=_headers(user), json=payload)


def _save(user, resume_id, preview, variant="Profile draft"):
    return client.post(
        "/resume-versions",
        headers=_headers(user),
        json={
            "source_resume_id": resume_id,
            "input_mode": preview.get("input_mode", "profile"),
            "target_role": (preview.get("target") or {}).get("role"),
            "target_domain": (preview.get("target") or {}).get("domain"),
            "variant_name": variant,
            "sections": [
                {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
                for section in preview["sections"]
            ],
        },
    )


def test_profile_mode_needs_no_job_description_and_grounds_in_records():
    user = _user()
    _profile(user)
    resume_id = _resume(user)

    response = _preview(user, resume_id, input_mode="profile")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["input_mode"] == "profile"
    headings = [section["heading"] for section in body["sections"]]
    assert headings[0] == "Education"
    assert "Professional Summary" in headings
    assert "Skills & Interests" in headings
    evidence = body["sections"][0]["items"][0]["evidence"][0]
    assert evidence["source_type"] == "profile"
    assert body["summary"]["status"] == "grounded"
    assert body["provenance"]["input_mode"] == "profile"
    assert body["provenance"]["source_preserved"] is True
    assert body["provenance"]["renderer"] == "reference-a4-v1"


def test_profile_mode_requires_a_profile():
    user = _user()
    resume_id = _resume(user)
    response = _preview(user, resume_id, input_mode="profile")
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["status"] == "needs_input"
    assert detail["needs_input"][0]["field"] == "profile"


def test_target_role_mode_persists_the_target_and_tailors_the_summary():
    user = _user()
    _profile(user)
    resume_id = _resume(user)

    preview = _preview(
        user, resume_id, input_mode="target_role", target_role="Data Platform Engineer",
    )
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["target"] == {"role": "Data Platform Engineer", "domain": None}
    assert "Data Platform Engineer" in body["summary"]["text"]

    saved = _save(user, resume_id, body)
    assert saved.status_code == 201, saved.text
    content = saved.json()["content"]
    assert content["target"]["role"] == "Data Platform Engineer"
    assert content["provenance"]["input_mode"] == "target_role"
    assert saved.json()["job_title"] == "Data Platform Engineer"

    assert _preview(user, resume_id, input_mode="target_role").status_code == 422


def test_draft_can_be_edited_and_the_approval_gate_still_applies():
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    body = _preview(user, resume_id, input_mode="profile").json()
    saved = _save(user, resume_id, body).json()
    version_id = saved["id"]

    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in saved["content"]["sections"]
    ]
    summary = next(section for section in sections if section["heading"] == "Professional Summary")
    # Manual edits must preserve complete supported statements, not merely
    # reuse a few words found somewhere in the candidate's profile.
    summary["items"][0]["text"] = summary["items"][0]["text"].rstrip(".") + "!"

    updated = client.put(
        f"/resume-versions/{version_id}",
        headers=_headers(user),
        json={"variant_name": "Renamed draft", "sections": sections},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["variant_name"] == "Renamed draft"
    assert updated.json()["content"]["unsupported_count"] == 0
    assert updated.json()["content"]["edited_at"]
    summary_item = next(
        item
        for section in updated.json()["content"]["sections"]
        if section["heading"] == "Professional Summary"
        for item in section["items"]
    )
    assert summary_item["support_status"] == "profile_match"

    approved = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200, approved.text

    frozen = client.put(
        f"/resume-versions/{version_id}",
        headers=_headers(user),
        json={"sections": sections},
    )
    assert frozen.status_code == 409
    assert "immutable" in frozen.json()["detail"]


def test_edit_rejects_unsupported_summary_and_tracks_unsupported_claims():
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    saved = _save(user, resume_id, _preview(user, resume_id, input_mode="profile").json()).json()
    version_id = saved["id"]
    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in saved["content"]["sections"]
    ]

    unsupported = client.put(
        f"/resume-versions/{version_id}",
        headers=_headers(user),
        json={"sections": sections, "summary_text": "Senior architect with 12 years in Go."},
    )
    assert unsupported.status_code == 422
    assert unsupported.json()["detail"]["status"] == "needs_input"

    invented = [dict(section) for section in sections]
    invented[0] = {
        "heading": invented[0]["heading"],
        "items": [{"text": "Invented award-winning executive."}],
    }
    flagged = client.put(
        f"/resume-versions/{version_id}",
        headers=_headers(user),
        json={"sections": invented},
    )
    assert flagged.status_code == 200, flagged.text
    assert flagged.json()["content"]["unsupported_count"] >= 1
    blocked = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )
    assert blocked.status_code == 422


def test_drafts_can_be_deleted_but_approved_versions_cannot():
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    draft = _save(user, resume_id, _preview(user, resume_id, input_mode="profile").json()).json()
    approved = _save(
        user, resume_id, _preview(user, resume_id, input_mode="profile").json(), variant="Keep me",
    ).json()
    client.post(
        f"/resume-versions/{approved['id']}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )

    deleted = client.delete(f"/resume-versions/{draft['id']}", headers=_headers(user))
    assert deleted.status_code == 204
    listed = client.get(
        f"/resume-versions?source_resume_id={resume_id}", headers=_headers(user),
    ).json()
    assert [version["id"] for version in listed] == [approved["id"]]

    refused = client.delete(f"/resume-versions/{approved['id']}", headers=_headers(user))
    assert refused.status_code == 409


def test_other_candidates_cannot_edit_delete_or_preview_a_version():
    owner = _user()
    other = _user()
    _profile(owner)
    resume_id = _resume(owner)
    saved = _save(owner, resume_id, _preview(owner, resume_id, input_mode="profile").json()).json()
    version_id = saved["id"]
    sections = [{"heading": "Education", "items": [{"text": "Example Institute"}]}]

    assert client.put(
        f"/resume-versions/{version_id}",
        headers=_headers(other),
        json={"sections": sections},
    ).status_code == 404
    assert client.delete(
        f"/resume-versions/{version_id}", headers=_headers(other),
    ).status_code == 404
    assert client.get(
        f"/resume-versions/{version_id}/preview.pdf", headers=_headers(other),
    ).status_code == 404


def test_source_resume_mode_still_requires_a_job_source():
    user = _user()
    resume_id = _resume(user)
    response = client.post(
        "/resume-versions/preview",
        headers=_headers(user),
        json={"source_resume_id": resume_id, "input_mode": "source_resume"},
    )
    assert response.status_code == 422
