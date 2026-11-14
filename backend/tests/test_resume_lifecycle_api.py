import uuid
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.ats import router as ats_router
from app.api.applications import candidate_router as applications_router
from app.api.applications import recruiter_router as recruiter_applications_router
from app.api.resume_versions import router as versions_router
from app.api.resume_evidence import router as evidence_router
from app.database.connection import SessionLocal
from app.models.matched_job import MatchedJob
from app.models.profile import CandidateProfile, ProfileEducation, ProfileExperience, ProfileSkill
from app.models.recruiter import JobPosting
from app.models.resume import Resume
from app.models.user import User
from app.services.security import create_access_token


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(ats_router)
    app.include_router(versions_router)
    app.include_router(evidence_router)
    app.include_router(applications_router)
    app.include_router(recruiter_applications_router)
    return TestClient(app)


def _make_user(role="candidate"):
    db = SessionLocal()
    try:
        user = User(
            name="ATS Test Candidate",
            email=f"{uuid.uuid4().hex}@example.test",
            password_hash="not-a-real-hash",
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        db.expunge(user)
        return user
    finally:
        db.close()


def _headers(user):
    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return {"Authorization": f"Bearer {token}"}


def _review_resume_evidence(client, resume_id, headers):
    review = client.get(f"/resumes/{resume_id}/facts", headers=headers)
    assert review.status_code == 200, review.text
    for fact in review.json()["facts"]:
        action = "uncertain" if fact["extraction_status"] == "evidence_missing" else "confirm"
        response = client.patch(
            f"/resumes/facts/{fact['id']}", headers=headers,
            json={"action": action, "expected_revision": fact["revision"]},
        )
        assert response.status_code == 200, response.text
    for conflict in review.json()["conflicts"]:
        response = client.post(
            f"/resumes/{resume_id}/conflicts/{conflict['id']}/resolve",
            headers=headers,
            json={"action": "leave_unresolved", "expected_revision": conflict["revision"],
                  "note": "Reviewed in lifecycle regression test."},
        )
        assert response.status_code == 200, response.text


def _make_candidate_data(user):
    db = SessionLocal()
    try:
        profile = CandidateProfile(
            user_id=user.id,
            headline="Backend Engineer",
            professional_summary="Backend engineer with Python experience.",
            total_experience_years=3.0,
        )
        profile.skills.append(ProfileSkill(name="Python", category="programming"))
        profile.experience.append(
            ProfileExperience(
                employment_type="full_time",
                company="Example Corp",
                title="Software Engineer",
                start_date=date(2021, 1, 1),
                description="Built Python services and maintained PostgreSQL data.",
            )
        )
        profile.education.append(
            ProfileEducation(institution="Example University", degree="BSc", field_of_study="Computer Science")
        )
        resume = Resume(
            user_id=user.id,
            filename="original.pdf",
            file_path="/not-used/original.pdf",
            extracted_text=(
                "Professional Summary\nBackend engineer with Python experience.\n"
                "Skills\nPython, FastAPI, PostgreSQL\n"
                "Experience\nBuilt Python services and maintained PostgreSQL data.\n"
                "Education\nBSc Computer Science"
            ),
            skills=["Python", "FastAPI", "PostgreSQL"],
        )
        db.add_all([profile, resume])
        db.commit()
        db.refresh(resume)
        snapshot = MatchedJob(
            user_id=user.id,
            resume_id=resume.id,
            external_id="external-123",
            title="Backend Engineer",
            company="Example Hiring Co",
            location="Remote",
            url="https://jobs.example.test/123",
            description=(
                "Required Skills\nPython and PostgreSQL.\n"
                "Preferred Skills\nKubernetes.\n"
                "Responsibilities\nBuild Python APIs and maintain PostgreSQL systems.\n"
                "Bachelor's degree in Computer Science required."
            ),
            semantic_score=0.8,
            skill_match=0.6,
            hybrid_score=0.74,
            matched_skills=["Python"],
        )
        db.add(snapshot)
        db.commit()
        db.refresh(snapshot)
        return resume.id, snapshot.external_id, resume.extracted_text, snapshot.id
    finally:
        db.close()


def _version_sections(preview):
    return [
        {
            "heading": section["heading"],
            "items": [{"text": item["text"]} for item in section["items"]],
        }
        for section in preview["sections"]
    ]


def test_role_only_resume_target_persists_context_without_changing_source(client):
    candidate = _make_user()
    resume_id, _external_id, source_text, _snapshot_id = _make_candidate_data(candidate)
    headers = _headers(candidate)
    target = {
        "source_resume_id": resume_id,
        "target_mode": "role",
        "target_role": "  Data   Analyst  ",
    }

    preview = client.post("/resume-versions/preview", headers=headers, json=target)
    assert preview.status_code == 200, preview.text
    draft = preview.json()
    assert draft["target_mode"] == "role"
    assert draft["target_role"] == "Data Analyst"
    assert draft["manual_review_required"] is True
    assert draft["role_suggestions"]
    assert all(item["verified"] is False for item in draft["role_suggestions"])
    assert draft["generated_claims"] is False

    create_payload = {
        **target,
        "variant_name": "Data Analyst role draft",
        "sections": _version_sections(draft),
    }
    created = client.post("/resume-versions", headers=headers, json=create_payload)
    assert created.status_code == 201, created.text
    saved = created.json()
    assert saved["target_mode"] == "role"
    assert saved["target_role"] == "Data Analyst"
    assert saved["job_title"] == "Data Analyst"
    assert saved["job_description"] == ""
    assert saved["job_posting_id"] is None
    assert saved["external_job_id"] is None

    second = client.post(
        "/resume-versions",
        headers=headers,
        json={**create_payload, "variant_name": "Data Analyst role revision"},
    )
    assert second.status_code == 201, second.text
    assert second.json()["version_number"] == 2

    db = SessionLocal()
    try:
        source = db.get(Resume, resume_id)
        assert source.extracted_text == source_text
    finally:
        db.close()


def test_pasted_job_description_is_bounded_and_stored_with_each_version(client):
    candidate = _make_user()
    resume_id, _external_id, _source_text, _snapshot_id = _make_candidate_data(candidate)
    headers = _headers(candidate)
    description = (
        "Required Skills\nPython, PostgreSQL, and Kubernetes.\n"
        "Responsibilities\nBuild and maintain backend services."
    )
    target = {
        "source_resume_id": resume_id,
        "target_mode": "description",
        "target_role": "Backend Engineer",
        "job_description": description,
    }

    preview = client.post("/resume-versions/preview", headers=headers, json=target)
    assert preview.status_code == 200, preview.text
    draft = preview.json()
    assert draft["target_mode"] == "description"
    assert draft["target_role"] == "Backend Engineer"
    assert draft["manual_review_required"] is False
    assert {item["requirement"] for item in draft["gaps"]} >= {"kubernetes"}

    created = client.post(
        "/resume-versions",
        headers=headers,
        json={**target, "variant_name": "Pasted backend role", "sections": _version_sections(draft)},
    )
    assert created.status_code == 201, created.text
    saved = created.json()
    assert saved["target_mode"] == "description"
    assert saved["target_role"] == "Backend Engineer"
    assert saved["job_description"] == description
    assert saved["job_posting_id"] is None
    assert saved["external_job_id"] is None

    too_short = client.post(
        "/resume-versions/preview",
        headers=headers,
        json={**target, "job_description": "Short description"},
    )
    assert too_short.status_code == 422

    too_long = client.post(
        "/resume-versions/preview",
        headers=headers,
        json={**target, "job_description": "x" * 20_001},
    )
    assert too_long.status_code == 422


def test_ats_analysis_uses_only_owned_resume_and_job_snapshot(client):
    owner = _make_user()
    stranger = _make_user()
    resume_id, external_id, _source, _snapshot_id = _make_candidate_data(owner)

    payload = {"source_resume_id": resume_id, "external_job_id": external_id}
    response = client.post("/ats/analyze", headers=_headers(owner), json=payload)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["analysis"]["overall_score"] is not None
    assert body["analysis"]["methodology"]["proprietary_ats_replica"] is False
    assert body["analysis"]["dimensions"]["required_skills"]["matched"] == ["python", "postgresql"]
    assert client.post("/ats/analyze", headers=_headers(stranger), json=payload).status_code == 404


def test_ats_analysis_supports_pasted_description_and_role_only_targets(client):
    """Schema-valid custom targets must be analysed, not reported as a missing job."""
    owner = _make_user()
    stranger = _make_user()
    resume_id, _external_id, _source, _snapshot_id = _make_candidate_data(owner)
    headers = _headers(owner)
    description = (
        "Required: Python and PostgreSQL experience building REST APIs. "
        "Preferred: Kubernetes exposure."
    )
    payload = {
        "source_resume_id": resume_id,
        "target_mode": "description",
        "target_role": "Backend Engineer",
        "job_description": description,
    }

    response = client.post("/ats/analyze", headers=headers, json=payload)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["job"]["title"] == "Backend Engineer"
    assert body["job"]["target_mode"] == "description"
    assert body["job"]["job_posting_id"] is None
    assert body["job"]["external_job_id"] is None
    assert body["analysis"]["overall_score"] is not None
    assert "python" in body["analysis"]["dimensions"]["required_skills"]["matched"]

    role_only = client.post(
        "/ats/analyze",
        headers=headers,
        json={"source_resume_id": resume_id, "target_mode": "role", "target_role": "Backend Engineer"},
    )
    assert role_only.status_code == 200, role_only.text
    assert role_only.json()["job"]["target_mode"] == "role"
    # No job text was supplied, so no job requirement may be invented.
    required = role_only.json()["analysis"]["dimensions"].get("required_skills") or {}
    assert not required.get("matched") and not required.get("missing")

    # Ownership still applies to custom targets.
    assert client.post("/ats/analyze", headers=_headers(stranger), json=payload).status_code == 404


def test_candidate_can_preview_save_version_approve_and_export(client):
    owner = _make_user()
    stranger = _make_user()
    resume_id, external_id, original_text, _snapshot_id = _make_candidate_data(owner)
    headers = _headers(owner)
    target = {"source_resume_id": resume_id, "external_job_id": external_id}

    preview = client.post("/resume-versions/preview", headers=headers, json=target)
    assert preview.status_code == 200
    assert preview.json()["generated_claims"] is False
    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in preview.json()["sections"]
    ]
    created = client.post(
        "/resume-versions",
        headers=headers,
        json={**target, "variant_name": "Backend Engineer", "sections": sections},
    )
    assert created.status_code == 201, created.text
    version = created.json()
    assert version["version_number"] == 1
    assert version["approval_status"] == "draft"
    assert version["analysis"]["original"]["overall_score"] is not None
    assert version["analysis"]["optimized"]["overall_score"] is not None
    unapproved_export = client.get(
        f"/resume-versions/{version['id']}/export/pdf",
        headers=headers,
    )
    assert unapproved_export.status_code == 409

    _review_resume_evidence(client, resume_id, headers)
    approval = client.post(
        f"/resume-versions/{version['id']}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    assert approval.status_code == 200
    assert approval.json()["approval_status"] == "approved"
    assert approval.json()["approved_at"]

    docx = client.get(f"/resume-versions/{version['id']}/export/docx", headers=headers)
    assert docx.status_code == 200
    assert docx.content.startswith(b"PK")
    assert docx.headers["cache-control"] == "no-store"

    # A different candidate must not download either format by guessing the
    # owner's version ID; the endpoint returns the same not-found response.
    stranger_headers = _headers(stranger)
    assert client.get(
        f"/resume-versions/{version['id']}/export/pdf",
        headers=stranger_headers,
    ).status_code == 404
    assert client.get(
        f"/resume-versions/{version['id']}/export/docx",
        headers=stranger_headers,
    ).status_code == 404

    db = SessionLocal()
    try:
        saved_source = db.get(Resume, resume_id)
        assert saved_source.extracted_text == original_text
    finally:
        db.close()


def test_unapproved_and_unsupported_resume_versions_cannot_be_approved(client):
    owner = _make_user()
    resume_id, external_id, _source, _snapshot_id = _make_candidate_data(owner)
    headers = _headers(owner)
    target = {"source_resume_id": resume_id, "external_job_id": external_id}
    preview = client.post("/resume-versions/preview", headers=headers, json=target).json()
    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in preview["sections"]
    ]
    sections[0]["items"].append({"text": "Managed a team of 25 engineers and increased revenue by 200%."})

    created = client.post(
        "/resume-versions",
        headers=headers,
        json={**target, "variant_name": "Edited Draft", "sections": sections},
    )
    assert created.status_code == 201
    assert created.json()["content"]["unsupported_count"] == 1
    rejected = client.post(
        f"/resume-versions/{created.json()['id']}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    assert rejected.status_code == 422


def test_resume_evidence_must_be_reviewed_before_approval(client):
    owner = _make_user()
    resume_id, external_id, _source, _snapshot_id = _make_candidate_data(owner)
    headers = _headers(owner)
    target = {"source_resume_id": resume_id, "external_job_id": external_id}
    preview = client.post("/resume-versions/preview", headers=headers, json=target).json()
    created = client.post("/resume-versions", headers=headers, json={
        **target, "variant_name": "Evidence gated", "sections": _version_sections(preview),
    })
    assert created.status_code == 201, created.text
    blocked = client.post(
        f"/resume-versions/{created.json()['id']}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    assert blocked.status_code == 409
    assert "Review every extracted resume fact" in blocked.json()["detail"]


def test_sparse_resume_extraction_requires_explicit_approval_acknowledgement(client):
    owner = _make_user()
    resume_id, external_id, _source, _snapshot_id = _make_candidate_data(owner)
    db = SessionLocal()
    try:
        resume = db.get(Resume, resume_id)
        resume.extracted_text = ""
        resume.skills = []
        db.commit()
    finally:
        db.close()
    headers = _headers(owner)
    target = {"source_resume_id": resume_id, "external_job_id": external_id}
    preview = client.post("/resume-versions/preview", headers=headers, json=target).json()
    created = client.post("/resume-versions", headers=headers, json={
        **target, "variant_name": "Sparse source", "sections": _version_sections(preview),
    })
    assert created.status_code == 201, created.text
    blocked = client.post(
        f"/resume-versions/{created.json()['id']}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": False},
    )
    assert blocked.status_code == 409
    assert "No resume facts could be extracted" in blocked.json()["detail"]
    approved = client.post(
        f"/resume-versions/{created.json()['id']}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200, approved.text


def test_partial_statement_requires_manual_review_attestation(client):
    owner = _make_user()
    resume_id, external_id, _source, _snapshot_id = _make_candidate_data(owner)
    headers = _headers(owner)
    target = {"source_resume_id": resume_id, "external_job_id": external_id}
    preview = client.post("/resume-versions/preview", headers=headers, json=target).json()
    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in preview["sections"]
    ]
    sections[0]["items"].append({"text": "Backend engineer with Python service experience."})
    created = client.post(
        "/resume-versions",
        headers=headers,
        json={**target, "variant_name": "Reviewed Draft", "sections": sections},
    )
    assert created.status_code == 201
    assert created.json()["content"]["review_count"] == 1
    version_id = created.json()["id"]
    _review_resume_evidence(client, resume_id, headers)

    without_attestation = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": False},
    )
    assert without_attestation.status_code == 422
    approved = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200
    assert approved.json()["review_confirmed"] is True


def test_resume_version_history_is_owner_scoped_and_candidate_only(client):
    owner = _make_user()
    recruiter = _make_user(role="recruiter")
    stranger = _make_user()
    resume_id, external_id, _source, _snapshot_id = _make_candidate_data(owner)
    headers = _headers(owner)
    target = {"source_resume_id": resume_id, "external_job_id": external_id}
    preview = client.post("/resume-versions/preview", headers=headers, json=target).json()
    created = client.post(
        "/resume-versions",
        headers=headers,
        json={
            **target,
            "variant_name": "Version One",
            "sections": [
                {"heading": s["heading"], "items": [{"text": i["text"]} for i in s["items"]]}
                for s in preview["sections"]
            ],
        },
    )
    version_id = created.json()["id"]

    assert client.get(f"/resume-versions/{version_id}", headers=_headers(stranger)).status_code == 404
    assert client.get(f"/resume-versions/{version_id}", headers=_headers(recruiter)).status_code == 403
    listed = client.get(f"/resume-versions?source_resume_id={resume_id}", headers=headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [version_id]


def test_application_requires_approved_version_and_is_scoped_to_job_owner(client):
    candidate = _make_user()
    recruiter = _make_user(role="recruiter")
    other_recruiter = _make_user(role="recruiter")
    resume_id, _external_id, _source, _snapshot_id = _make_candidate_data(candidate)
    db = SessionLocal()
    try:
        posting = JobPosting(
            recruiter_id=recruiter.id,
            title="Backend Engineer",
            company="Hiring Co",
            description="Required Skills\nPython and PostgreSQL.",
            required_skills=["Python", "PostgreSQL"],
            is_active=True,
        )
        other_posting = JobPosting(
            recruiter_id=other_recruiter.id,
            title="Other Role",
            description="Python engineer.",
            required_skills=["Python"],
            is_active=True,
        )
        db.add_all([posting, other_posting])
        db.commit()
        db.refresh(posting)
        db.refresh(other_posting)
        posting_id = posting.id
        other_posting_id = other_posting.id
    finally:
        db.close()

    candidate_headers = _headers(candidate)
    recruiter_headers = _headers(recruiter)
    preview = client.post(
        "/resume-versions/preview",
        headers=candidate_headers,
        json={"source_resume_id": resume_id, "job_posting_id": posting_id},
    )
    assert preview.status_code == 200
    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in preview.json()["sections"]
    ]
    created = client.post(
        "/resume-versions",
        headers=candidate_headers,
        json={
            "source_resume_id": resume_id,
            "job_posting_id": posting_id,
            "variant_name": "Backend Engineer",
            "sections": sections,
        },
    )
    assert created.status_code == 201, created.text
    version_id = created.json()["id"]

    unapproved = client.post("/applications", headers=candidate_headers, json={"resume_version_id": version_id})
    assert unapproved.status_code == 409

    _review_resume_evidence(client, resume_id, candidate_headers)
    approved = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=candidate_headers,
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200
    submitted = client.post("/applications", headers=candidate_headers, json={"resume_version_id": version_id})
    assert submitted.status_code == 201, submitted.text
    application = submitted.json()
    assert application["status"] == "submitted"
    assert application["resume_version_id"] == version_id
    assert application["job_posting_id"] == posting_id
    assert len(client.get("/applications?status=applied", headers=candidate_headers).json()) == 1
    stranger = _make_user()
    stranger_headers = _headers(stranger)
    assert client.get(f"/applications/{application['id']}", headers=stranger_headers).status_code == 404
    assert client.patch(
        f"/applications/{application['id']}",
        headers=stranger_headers,
        json={"status": "withdrawn"},
    ).status_code == 404
    assert client.get("/applications", headers=stranger_headers).json() == []

    stranger_resume_id, stranger_external_id, _text, _snapshot = _make_candidate_data(stranger)
    stranger_preview = client.post(
        "/resume-versions/preview",
        headers=stranger_headers,
        json={"source_resume_id": stranger_resume_id, "external_job_id": stranger_external_id},
    ).json()
    stranger_version = client.post(
        "/resume-versions",
        headers=stranger_headers,
        json={
            "source_resume_id": stranger_resume_id,
            "external_job_id": stranger_external_id,
            "variant_name": "Other candidate",
            "sections": [
                {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
                for section in stranger_preview["sections"]
            ],
        },
    ).json()
    assert client.post(
        "/applications",
        headers=candidate_headers,
        json={"resume_version_id": stranger_version["id"]},
    ).status_code == 404
    assert client.post("/applications", headers=candidate_headers, json={"resume_version_id": version_id}).status_code == 409

    recruiter_list = client.get(
        f"/recruiter/applications?job_posting_id={posting_id}",
        headers=recruiter_headers,
    )
    assert recruiter_list.status_code == 200
    assert recruiter_list.json()[0]["approved_resume"]["version_number"] == 1
    assert recruiter_list.json()[0]["candidate_email"] is None
    assert client.get(
        f"/recruiter/applications?job_posting_id={other_posting_id}",
        headers=recruiter_headers,
    ).status_code == 404
    assert client.patch(
        f"/recruiter/applications/{application['id']}/status",
        headers=recruiter_headers,
        json={"status": "in_review", "notes": "not authorized here"},
    ).status_code == 422

    changed = client.patch(
        f"/recruiter/applications/{application['id']}/status",
        headers=recruiter_headers,
        json={"status": "in_review"},
    )
    assert changed.status_code == 200
    assert changed.json()["status"] == "in_review"
    assert changed.json()["user_id"] is None
    assert client.get("/applications", headers=candidate_headers).json()[0]["status"] == "in_review"
    assert len(client.get("/applications?status=assessment", headers=candidate_headers).json()) == 1
    assert client.patch(
        f"/recruiter/applications/{application['id']}/status",
        headers=_headers(other_recruiter),
        json={"status": "interview"},
    ).status_code == 404


def test_candidate_can_save_opportunity_and_update_status_notes(client):
    candidate = _make_user()
    resume_id, _external_id, _source, _snapshot_id = _make_candidate_data(candidate)
    db = SessionLocal()
    try:
        posting = JobPosting(
            recruiter_id=_make_user(role="recruiter").id,
            title="Senior Python Engineer",
            company="Northstar Labs",
            description="Python and PostgreSQL.",
            required_skills=["Python", "PostgreSQL"],
            is_active=True,
        )
        db.add(posting)
        db.commit()
        db.refresh(posting)
        posting_id = posting.id
    finally:
        db.close()

    headers = _headers(candidate)
    preview = client.post(
        "/resume-versions/preview",
        headers=headers,
        json={"source_resume_id": resume_id, "job_posting_id": posting_id},
    )
    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in preview.json()["sections"]
    ]
    created = client.post(
        "/resume-versions",
        headers=headers,
        json={
            "source_resume_id": resume_id,
            "job_posting_id": posting_id,
            "variant_name": "Northstar Draft",
            "sections": sections,
        },
    )
    version_id = created.json()["id"]
    _review_resume_evidence(client, resume_id, headers)
    client.post(
        f"/resume-versions/{version_id}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )

    saved = client.post(
        "/applications",
        headers=headers,
        json={"resume_version_id": version_id, "status": "saved"},
    )
    assert saved.status_code == 201, saved.text
    assert saved.json()["status"] == "saved"

    applied = client.patch(
        f"/applications/{saved.json()['id']}",
        headers=headers,
        json={"status": "applied"},
    )
    assert applied.status_code == 200
    assert applied.json()["id"] == saved.json()["id"]
    assert len(client.get("/applications", headers=headers).json()) == 1

    updated = client.patch(
        f"/applications/{saved.json()['id']}",
        headers=headers,
        json={"status": "assessment", "notes": "Follow up with recruiter next week.", "follow_up_at": "2026-11-14T10:30:00Z"},
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["status"] == "assessment"
    assert body["notes"] == "Follow up with recruiter next week."
    assert body["follow_up_at"]
    assert [entry["status"] for entry in body["status_history"]] == ["saved", "applied", "assessment"]

    filtered = client.get("/applications?status=assessment&q=Northstar", headers=headers)
    assert filtered.status_code == 200
    assert [item["id"] for item in filtered.json()] == [saved.json()["id"]]
    assert filtered.json()[0]["notes"] == "Follow up with recruiter next week."
    assert filtered.json()[0]["follow_up_at"]
    invalid = client.patch(
        f"/applications/{saved.json()['id']}",
        headers=headers,
        json={"status": "offer"},
    )
    assert invalid.status_code == 200
    rejected_transition = client.patch(
        f"/applications/{saved.json()['id']}",
        headers=headers,
        json={"status": "interview"},
    )
    assert rejected_transition.status_code == 409
    withdrawn = client.post(f"/applications/{saved.json()['id']}/withdraw", headers=headers)
    assert withdrawn.status_code == 200
    assert withdrawn.json()["status"] == "withdrawn"
    assert len(withdrawn.json()["status_history"]) == 5
    assert client.get(f"/applications/{saved.json()['id']}", headers=headers).status_code == 200
    archived = client.post(f"/applications/{saved.json()['id']}/archive", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["archived_at"]
    assert client.get("/applications", headers=headers).json() == []
    assert len(client.get("/applications?include_archived=true", headers=headers).json()) == 1


def test_blind_recruiter_application_view_withholds_identity_and_resume(client):
    candidate = _make_user()
    recruiter = _make_user(role="recruiter")
    resume_id, _external_id, _source, _snapshot_id = _make_candidate_data(candidate)
    db = SessionLocal()
    try:
        posting = JobPosting(
            recruiter_id=recruiter.id,
            title="Blind Review Role",
            description="Python developer.",
            required_skills=["Python"],
            is_blind=True,
            is_active=True,
        )
        db.add(posting)
        db.commit()
        db.refresh(posting)
        posting_id = posting.id
    finally:
        db.close()
    headers = _headers(candidate)
    preview = client.post(
        "/resume-versions/preview",
        headers=headers,
        json={"source_resume_id": resume_id, "job_posting_id": posting_id},
    ).json()
    saved = client.post(
        "/resume-versions",
        headers=headers,
        json={
            "source_resume_id": resume_id,
            "job_posting_id": posting_id,
            "variant_name": "Blind Role",
            "sections": [
                {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
                for section in preview["sections"]
            ],
        },
    ).json()
    _review_resume_evidence(client, resume_id, headers)
    client.post(
        f"/resume-versions/{saved['id']}/approve",
        headers=headers,
        json={"confirm_reviewed_statements": True},
    )
    client.post("/applications", headers=headers, json={"resume_version_id": saved["id"]})

    response = client.get(
        f"/recruiter/applications?job_posting_id={posting_id}",
        headers=_headers(recruiter),
    )
    assert response.status_code == 200
    item = response.json()[0]
    assert item["candidate_name"] == "Anonymous Candidate"
    assert item["candidate_email"] is None
    assert item["user_id"] is None
    assert item["approved_resume"]["content"]["redacted"] is True



def test_save_opportunity_without_resume_then_apply_with_approved_version(client):
    candidate = _make_user()
    stranger = _make_user()
    recruiter = _make_user(role="recruiter")
    resume_id, _external_id, _source, _snapshot_id = _make_candidate_data(candidate)
    db = SessionLocal()
    try:
        posting = JobPosting(recruiter_id=recruiter.id, title="Saved First Engineer", company="Northstar Labs", description="Required Skills\\nPython and PostgreSQL.", required_skills=["Python", "PostgreSQL"], is_active=True)
        db.add(posting)
        db.commit()
        db.refresh(posting)
        posting_id = posting.id
    finally:
        db.close()
    headers = _headers(candidate)
    saved = client.post("/applications/save", headers=headers, json={"job_posting_id": posting_id, "notes": "Review this role later."})
    assert saved.status_code == 201, saved.text
    original = saved.json()
    assert original["status"] == "saved" and original["resume_version_id"] is None and original["saved_at"]
    assert original["notes"] == "Review this role later."
    assert client.get(f"/applications/{original['id']}", headers=_headers(stranger)).status_code == 404
    duplicate = client.post("/applications/save", headers=headers, json={"job_posting_id": posting_id})
    assert duplicate.status_code == 201 and duplicate.json()["id"] == original["id"]
    preview = client.post("/resume-versions/preview", headers=headers, json={"source_resume_id": resume_id, "job_posting_id": posting_id}).json()
    created = client.post("/resume-versions", headers=headers, json={"source_resume_id": resume_id, "job_posting_id": posting_id, "variant_name": "Northstar Approved", "sections": [{"heading": x["heading"], "items": [{"text": y["text"]} for y in x["items"]]} for x in preview["sections"]]})
    assert created.status_code == 201, created.text
    version_id = created.json()["id"]
    _review_resume_evidence(client, resume_id, headers)
    assert client.post(f"/applications/{original['id']}/apply", headers=headers, json={"resume_version_id": version_id}).status_code == 409
    assert client.get(f"/applications/{original['id']}", headers=headers).json()["status"] == "saved"
    approved = client.post(f"/resume-versions/{version_id}/approve", headers=headers, json={"confirm_reviewed_statements": True})
    assert approved.status_code == 200
    applied = client.post(f"/applications/{original['id']}/apply", headers=headers, json={"resume_version_id": version_id})
    assert applied.status_code == 200, applied.text
    body = applied.json()
    assert body["id"] == original["id"] and body["status"] == "applied" and body["resume_version_id"] == version_id
    assert body["saved_at"] == original["saved_at"] and body["notes"] == original["notes"]
    assert [x["status"] for x in body["status_history"]] == ["saved", "applied"]
    assert len(client.get("/applications", headers=headers).json()) == 1


def test_unsave_archives_saved_record_without_deleting_it(client):
    candidate = _make_user()
    stranger = _make_user()
    recruiter = _make_user(role="recruiter")
    db = SessionLocal()
    try:
        posting = JobPosting(recruiter_id=recruiter.id, title="Unsave Test Role", company="Example Co", description="Python engineer.", required_skills=["Python"], is_active=True)
        db.add(posting)
        db.commit()
        db.refresh(posting)
        posting_id = posting.id
    finally:
        db.close()
    headers = _headers(candidate)
    saved = client.post("/applications/save", headers=headers, json={"job_posting_id": posting_id})
    assert saved.status_code == 201, saved.text
    app_id = saved.json()["id"]
    assert client.post(f"/applications/{app_id}/unsave", headers=_headers(stranger)).status_code == 404
    unsaved = client.post(f"/applications/{app_id}/unsave", headers=headers)
    assert unsaved.status_code == 200 and unsaved.json()["archived_at"]
    assert client.get("/applications", headers=headers).json() == []
    archived = client.get("/applications?include_archived=true", headers=headers).json()
    assert len(archived) == 1 and archived[0]["id"] == app_id


def test_saved_without_resume_cannot_bypass_approved_apply_action(client):
    candidate = _make_user()
    _resume_id, external_job_id, _source, _snapshot_id = _make_candidate_data(candidate)
    headers = _headers(candidate)

    saved = client.post(
        "/applications/save",
        headers=headers,
        json={"external_job_id": external_job_id, "notes": "Review this role first."},
    )
    assert saved.status_code == 201, saved.text
    application_id = saved.json()["id"]
    assert saved.json()["resume_version_id"] is None
    assert saved.json()["status"] == "saved"

    for next_status in ("applied", "assessment", "interview", "rejected", "offer", "withdrawn"):
        response = client.patch(
            f"/applications/{application_id}",
            headers=headers,
            json={"status": next_status},
        )
        assert response.status_code == 409, (next_status, response.text)

    unchanged = client.get(f"/applications/{application_id}", headers=headers)
    assert unchanged.status_code == 200
    assert unchanged.json()["status"] == "saved"
    assert unchanged.json()["resume_version_id"] is None
    assert unchanged.json()["notes"] == "Review this role first."



def test_resume_export_quality_is_owner_scoped_and_requires_candidate_role(client):
    owner = _make_user()
    stranger = _make_user()
    recruiter = _make_user("recruiter")
    resume_id, external_id, _source, _snapshot_id = _make_candidate_data(owner)
    headers = _headers(owner)
    target = {"source_resume_id": resume_id, "external_job_id": external_id}

    preview = client.post("/resume-versions/preview", headers=headers, json=target)
    assert preview.status_code == 200, preview.text
    sections = [
        {
            "heading": section["heading"],
            "items": [{"text": item["text"]} for item in section["items"]],
        }
        for section in preview.json()["sections"]
    ]
    saved = client.post(
        "/resume-versions",
        headers=headers,
        json={
            **target,
            "variant_name": "Quality review test",
            "sections": sections,
        },
    )
    assert saved.status_code == 201, saved.text
    version_id = saved.json()["id"]

    quality = client.get(
        f"/resume-versions/{version_id}/quality?export_format=pdf",
        headers=headers,
    )
    assert quality.status_code == 200, quality.text
    assert quality.headers["cache-control"] == "no-store"
    report = quality.json()
    assert report["version_id"] == version_id
    assert report["validation"]["valid"] is True
    assert report["layout"]["layout_check"] == "pdf_text_geometry"
    assert report["human_review_required"] is True

    assert client.get(
        f"/resume-versions/{version_id}/quality?export_format=pdf",
        headers=_headers(stranger),
    ).status_code == 404
    assert client.get(
        f"/resume-versions/{version_id}/quality?export_format=pdf",
        headers=_headers(recruiter),
    ).status_code == 403
