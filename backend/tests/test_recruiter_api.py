"""API tests for the recruiter surface.

Only the recruiter router is mounted on a throwaway app.
The heavyweight ML stack is stubbed (same technique as
``test_app_integration.py``) and the embedding function is
monkeypatched with a deterministic fake, so ranking is
tested without downloading a model or touching Adzuna.

Covers: recruiter-only authorization (401/403), job-posting
CRUD and ownership, candidate ranking with the locked
formula, blind-hiring masking, candidate search/filters,
candidate detail, and shortlist persistence.
"""

import sys
import types
import uuid
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select


def _ensure_module(name, **attrs):
    if name in sys.modules:
        return sys.modules[name]
    try:
        __import__(name)
        return sys.modules[name]
    except Exception:
        module = types.ModuleType(name)
        for key, value in attrs.items():
            setattr(module, key, value)
        sys.modules[name] = module
        return module


class _FakeDoc:
    def __init__(self, text):
        self.text = text


class _FakeNLP:
    def __call__(self, text):
        return _FakeDoc(text)


_ensure_module("spacy", load=lambda *a, **k: _FakeNLP())

_st_util = types.ModuleType("sentence_transformers.util")
_st_util.cos_sim = lambda a, b: [[1.0]]


class _FakeEncoder:
    def encode(self, text, normalize_embeddings=True):
        return [0.0] * 384


_ensure_module(
    "sentence_transformers",
    SentenceTransformer=lambda *a, **k: _FakeEncoder(),
    util=_st_util,
)
sys.modules.setdefault("sentence_transformers.util", _st_util)

import backend.app.api.recruiter as recruiter_api  # noqa: E402
from backend.app.api.applications import candidate_router as applications_router  # noqa: E402
from backend.app.api.applications import recruiter_router as recruiter_applications_router  # noqa: E402
from backend.app.database.connection import SessionLocal  # noqa: E402
from backend.app.models import (  # noqa: E402
    Application,
    ApplicationProfileConsentEvent,
    CandidateProfile,
    ProfileSkill,
    Resume,
    ResumeVersion,
    User,
)
from backend.app.services.security import create_access_token  # noqa: E402
from backend.app.models.recruiter import Shortlist  # noqa: E402


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(recruiter_api.router)
    app.include_router(applications_router)
    app.include_router(recruiter_applications_router)
    return TestClient(app)


# A deterministic embedder: text containing "python" points
# one way, everything else the other way, so rankings are
# predictable without a real model.
def _fake_embed(text):
    return [1.0, 0.0] if "python" in text.casefold() else [0.0, 1.0]


def _seed_user(role, name):
    session = SessionLocal()
    try:
        user = User(
            name=name,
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


def _seed_candidate(
    name,
    skills,
    resume_text="",
    city=None,
    resume_filename="resume.pdf",
):
    user = _seed_user("candidate", name)
    session = SessionLocal()
    try:
        profile = CandidateProfile(
            user_id=user.id,
            current_city=city,
            headline="Backend Engineer",
            professional_summary="Builds Python services.",
            phone="+1 555 0100",
            linkedin_url="https://linkedin.example.test/candidate",
        )
        session.add(profile)
        session.flush()
        for skill in skills:
            session.add(
                ProfileSkill(
                    profile_id=profile.id,
                    name=skill,
                    category="technical",
                    source="candidate",
                )
            )
        session.add(
            Resume(
                user_id=user.id,
                filename=resume_filename,
                file_path="/tmp/not-a-real-file.pdf",
                extracted_text=resume_text,
                skills=skills,
            )
        )
        session.commit()
    finally:
        session.close()
    return user


def _seed_posting(recruiter_id, **overrides):
    session = SessionLocal()
    try:
        from backend.app.models.recruiter import JobPosting

        values = dict(
            recruiter_id=recruiter_id,
            title="Python Developer",
            description="Build Python APIs with FastAPI.",
            required_skills=["Python", "FastAPI", "Docker"],
            company="Acme",
            location="Bengaluru",
            is_blind=False,
            is_active=True,
        )
        values.update(overrides)
        posting = JobPosting(**values)
        session.add(posting)
        session.commit()
        session.refresh(posting)
        session.expunge(posting)
        return posting
    finally:
        session.close()


def _seed_application(
    candidate, posting, status="applied", approval_status="approved"
):
    session = SessionLocal()
    try:
        resume = session.scalar(
            select(Resume)
            .where(Resume.user_id == candidate.id)
            .order_by(Resume.id)
        )
        assert resume is not None
        texts = list(resume.skills or [])
        if resume.extracted_text:
            texts.append(resume.extracted_text)
        content = {
            "sections": [
                {
                    "heading": "Submitted resume",
                    "items": [{"text": text} for text in texts],
                }
            ]
            if texts
            else []
        }
        now = datetime.utcnow()
        version = ResumeVersion(
            user_id=candidate.id,
            source_resume_id=resume.id,
            job_posting_id=posting.id,
            job_target_key=f"posting:{posting.id}",
            job_title=posting.title,
            job_company=posting.company,
            job_url=None,
            job_description=posting.description,
            version_number=1,
            variant_name="Submitted resume",
            content=content,
            analysis={},
            approval_status=approval_status,
            review_confirmed=True,
            approved_at=now if approval_status == "approved" else None,
        )
        session.add(version)
        session.flush()
        application = Application(
            user_id=candidate.id,
            resume_version_id=version.id,
            job_posting_id=posting.id,
            external_job_id=None,
            job_target_key=version.job_target_key,
            job_title=posting.title,
            job_company=posting.company,
            job_url=None,
            status=status,
            status_history=[],
            submitted_at=now,
        )
        session.add(application)
        session.commit()
        return application.id
    finally:
        session.close()


def _seed_saved_opportunity(candidate, posting):
    session = SessionLocal()
    try:
        application = Application(
                user_id=candidate.id,
                resume_version_id=None,
                job_posting_id=posting.id,
                external_job_id=None,
                job_target_key=f"posting:{posting.id}",
                job_title=posting.title,
                job_company=posting.company,
                job_url=None,
                status="saved",
                status_history=[],
            )
        session.add(application)
        session.commit()
        return application.id
    finally:
        session.close()


def _auth(user):
    token = create_access_token(
        user_id=user.id, email=user.email, role=user.role
    )
    return {"Authorization": f"Bearer {token}"}


def _blind_reference(client, recruiter, posting):
    response = client.get(
        "/recruiter/candidates",
        headers=_auth(recruiter),
        params={"job_id": posting.id},
    )
    assert response.status_code == 200, response.text
    [candidate] = response.json()
    return candidate["candidate_ref"]


@pytest.fixture(autouse=True)
def _patch_embeddings(monkeypatch):
    monkeypatch.setattr(
        recruiter_api, "generate_embedding", _fake_embed
    )


# ---------------------------------------------------------------------
# Authorization
# ---------------------------------------------------------------------

def test_recruiter_routes_require_authentication(client):
    assert client.get("/recruiter/jobs").status_code == 401
    assert client.get("/recruiter/candidates").status_code == 401
    assert client.get("/recruiter/candidates?job_id=1").status_code == 401


def test_candidate_is_forbidden_from_recruiter_routes(client):
    candidate = _seed_candidate("Candidate", ["Python"])
    response = client.get(
        "/recruiter/jobs", headers=_auth(candidate)
    )
    assert response.status_code == 403

    directory = client.get(
        "/recruiter/candidates?job_id=1",
        headers=_auth(candidate),
    )
    assert directory.status_code == 403


def test_wrong_role_cannot_create_posting(client):
    candidate = _seed_candidate("Candidate", ["Python"])
    response = client.post(
        "/recruiter/jobs",
        headers=_auth(candidate),
        json={"title": "X", "description": "Y"},
    )
    assert response.status_code == 403


# ---------------------------------------------------------------------
# Job posting CRUD + ownership
# ---------------------------------------------------------------------

def test_recruiter_creates_and_lists_posting(client):
    recruiter = _seed_user("recruiter", "Riley Recruiter")
    headers = _auth(recruiter)

    created = client.post(
        "/recruiter/jobs",
        headers=headers,
        json={
            "title": "Backend Engineer",
            "description": "Build APIs.",
            "required_skills": ["Python", "FastAPI"],
            "preferred_skills": ["Kubernetes"],
            "company": "Acme",
            "location": "Bengaluru",
        },
    )

    assert created.status_code == 201, created.text
    body = created.json()
    assert body["title"] == "Backend Engineer"
    assert body["recruiter_id"] == recruiter.id
    assert body["is_blind"] is False
    assert body["required_skills"] == ["Python", "FastAPI"]
    assert body["preferred_skills"] == ["Kubernetes"]
    assert "id" in body

    listed = client.get("/recruiter/jobs", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_recruiter_only_sees_own_postings(client):
    owner = _seed_user("recruiter", "Owner")
    other = _seed_user("recruiter", "Other")
    posting = _seed_posting(owner.id)
    _seed_posting(other.id)

    listed = client.get(
        "/recruiter/jobs", headers=_auth(owner)
    ).json()

    assert len(listed) == 1
    assert listed[0]["id"] == posting.id


def test_recruiter_updates_and_deletes_posting(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id)
    headers = _auth(recruiter)

    patched = client.patch(
        f"/recruiter/jobs/{posting.id}",
        headers=headers,
        json={"title": "Senior Python Developer"},
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Senior Python Developer"

    deleted = client.delete(
        f"/recruiter/jobs/{posting.id}", headers=headers
    )
    assert deleted.status_code == 204

    assert client.get(
        f"/recruiter/jobs/{posting.id}", headers=headers
    ).status_code == 404


def test_recruiter_cannot_modify_foreign_posting(client):
    owner = _seed_user("recruiter", "Owner")
    stranger = _seed_user("recruiter", "Stranger")
    posting = _seed_posting(owner.id)

    response = client.patch(
        f"/recruiter/jobs/{posting.id}",
        headers=_auth(stranger),
        json={"title": "Hijacked"},
    )

    assert response.status_code == 404


def test_posting_validation_rejects_empty_title(client):
    recruiter = _seed_user("recruiter", "Riley")
    response = client.post(
        "/recruiter/jobs",
        headers=_auth(recruiter),
        json={"title": "", "description": "Desc"},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------
# Candidate ranking
# ---------------------------------------------------------------------

def test_ranking_orders_candidates_and_explains(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(
        recruiter.id,
        required_skills=["Python", "FastAPI", "Docker"],
        preferred_skills=["Kubernetes"],
    )

    strong = _seed_candidate(
        "Strong Candidate",
        ["Python", "FastAPI", "Docker"],
        resume_text="I build Python APIs with FastAPI and Docker.",
    )
    weak = _seed_candidate(
        "Weak Candidate",
        ["Java"],
        resume_text="I work with Java.",
    )
    _seed_application(strong, posting)
    _seed_application(weak, posting)

    response = client.get(
        f"/recruiter/jobs/{posting.id}/candidates",
        headers=_auth(recruiter),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["job_id"] == posting.id
    assert body["candidate_count"] == 2

    candidates = body["candidates"]
    assert candidates[0]["user_id"] == strong.id
    assert candidates[0]["match_score"] >= candidates[1]["match_score"]

    top = candidates[0]
    assert set(top["matched_skills"]) == {
        "python", "fastapi", "docker"
    }
    assert top["missing_skills"] == []
    assert top["matched_preferred_skills"] == []
    assert top["missing_preferred_skills"] == ["kubernetes"]
    assert "preferred skills not detected" in top["explanation"].casefold()
    assert "optional" in top["explanation"]
    assert "explanation" in top and top["explanation"]
    # The locked weighting is reflected: perfect semantic (1.0)
    # and perfect skill (1.0) give a perfect hybrid.
    assert top["match_score"] == 1.0


def test_ranking_is_empty_when_no_candidates_exist(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id)

    response = client.get(
        f"/recruiter/jobs/{posting.id}/candidates",
        headers=_auth(recruiter),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["candidate_count"] == 0
    assert body["candidates"] == []


def test_candidate_discovery_requires_a_submitted_application_for_exact_job(client):
    recruiter = _seed_user("recruiter", "Riley")
    other_recruiter = _seed_user("recruiter", "Other Recruiter")
    posting = _seed_posting(recruiter.id)
    same_recruiter_other_job = _seed_posting(recruiter.id, title="Other role")
    foreign_posting = _seed_posting(other_recruiter.id)

    unrelated = _seed_candidate("Unrelated Candidate", ["Python"])
    saved = _seed_candidate("Saved Candidate", ["Python"])
    withdrawn = _seed_candidate("Withdrawn Candidate", ["Python"])
    draft = _seed_candidate("Draft Candidate", ["Python"])
    other_job_applicant = _seed_candidate("Other Job Applicant", ["Python"])
    foreign_job_applicant = _seed_candidate("Foreign Applicant", ["Python"])
    _seed_saved_opportunity(saved, posting)
    _seed_application(withdrawn, posting, status="withdrawn")
    _seed_application(draft, posting, approval_status="draft")
    _seed_application(other_job_applicant, same_recruiter_other_job)
    _seed_application(foreign_job_applicant, foreign_posting)

    headers = _auth(recruiter)
    directory = client.get(
        "/recruiter/candidates",
        headers=headers,
        params={"job_id": posting.id},
    )
    ranked = client.get(
        f"/recruiter/jobs/{posting.id}/candidates",
        headers=headers,
    )

    assert directory.status_code == 200
    assert directory.json() == []
    assert ranked.status_code == 200
    assert ranked.json()["candidates"] == []
    for candidate in (
        unrelated,
        saved,
        withdrawn,
        draft,
        other_job_applicant,
        foreign_job_applicant,
    ):
        detail = client.get(
            f"/recruiter/candidates/{candidate.id}?job_id={posting.id}",
            headers=headers,
        )
        assert detail.status_code == 404

    shortlist = client.post(
        f"/recruiter/jobs/{posting.id}/shortlist/{unrelated.id}",
        headers=headers,
        json={"status": "shortlisted"},
    )
    assert shortlist.status_code == 404


def test_candidate_profile_consent_is_job_scoped_audited_and_revocable(client):
    recruiter = _seed_user("recruiter", "Riley")
    other_recruiter = _seed_user("recruiter", "Other Recruiter")
    posting = _seed_posting(recruiter.id)
    foreign_posting = _seed_posting(other_recruiter.id)
    candidate = _seed_candidate("Consenting Candidate", ["Python"])
    application_id = _seed_application(candidate, posting)
    other_candidate = _seed_candidate("Other Candidate", ["Python"])
    other_application_id = _seed_application(other_candidate, foreign_posting)

    recruiter_headers = _auth(recruiter)
    candidate_headers = _auth(candidate)
    detail_url = f"/recruiter/candidates/{candidate.id}?job_id={posting.id}"
    before = client.get(detail_url, headers=recruiter_headers)
    assert before.status_code == 200
    assert before.json()["profile_sharing_enabled"] is False
    assert before.json()["phone"] is None
    assert before.json()["professional_summary"] is None

    stranger = _seed_user("candidate", "Stranger")
    denied = client.put(
        f"/applications/{application_id}/profile-consent",
        headers=_auth(stranger),
        json={"enabled": True},
    )
    assert denied.status_code == 404

    granted = client.put(
        f"/applications/{application_id}/profile-consent",
        headers=candidate_headers,
        json={"enabled": True},
    )
    assert granted.status_code == 200
    assert granted.json()["enabled"] is True
    assert client.put(
        f"/applications/{application_id}/profile-consent",
        headers=candidate_headers,
        json={"enabled": True},
    ).status_code == 200

    shared = client.get(detail_url, headers=recruiter_headers)
    assert shared.status_code == 200
    assert shared.json()["profile_sharing_enabled"] is True
    assert shared.json()["phone"] == "+1 555 0100"
    assert shared.json()["professional_summary"] == "Builds Python services."
    assert shared.json()["linkedin_url"] == "https://linkedin.example.test/candidate"
    assert client.get(
        f"/recruiter/candidates/{other_candidate.id}?job_id={posting.id}",
        headers=recruiter_headers,
    ).status_code == 404
    assert client.get(
        f"/recruiter/candidates/{candidate.id}?job_id={foreign_posting.id}",
        headers=_auth(other_recruiter),
    ).status_code == 404

    db = SessionLocal()
    try:
        events = db.scalars(
            select(ApplicationProfileConsentEvent).where(
                ApplicationProfileConsentEvent.application_id == application_id
            )
        ).all()
        assert [(event.enabled, event.candidate_user_id, event.job_posting_id) for event in events] == [
            (True, candidate.id, posting.id)
        ]
    finally:
        db.close()

    revoked = client.put(
        f"/applications/{application_id}/profile-consent",
        headers=candidate_headers,
        json={"enabled": False},
    )
    assert revoked.status_code == 200
    assert revoked.json()["enabled"] is False
    after = client.get(detail_url, headers=recruiter_headers)
    assert after.json()["profile_sharing_enabled"] is False
    assert after.json()["phone"] is None
    assert after.json()["professional_summary"] is None

    db = SessionLocal()
    try:
        events = db.scalars(
            select(ApplicationProfileConsentEvent).where(
                ApplicationProfileConsentEvent.application_id == application_id
            ).order_by(ApplicationProfileConsentEvent.id)
        ).all()
        assert [event.enabled for event in events] == [True, False]
    finally:
        db.close()

    assert client.put(
        f"/applications/{application_id}/profile-consent",
        headers=candidate_headers,
        json={"enabled": True},
    ).status_code == 200
    closed = client.patch(
        f"/recruiter/applications/{application_id}/status",
        headers=recruiter_headers,
        json={"status": "rejected"},
    )
    assert closed.status_code == 200
    assert closed.json()["profile_sharing_enabled"] is False
    assert client.get(detail_url, headers=recruiter_headers).json()["phone"] is None
    assert client.put(
        f"/applications/{application_id}/profile-consent",
        headers=candidate_headers,
        json={"enabled": True},
    ).status_code == 409

    db = SessionLocal()
    try:
        events = db.scalars(
            select(ApplicationProfileConsentEvent).where(
                ApplicationProfileConsentEvent.application_id == application_id
            ).order_by(ApplicationProfileConsentEvent.id)
        ).all()
        assert [event.enabled for event in events] == [True, False, True, False]
    finally:
        db.close()

    assert client.put(
        f"/applications/{other_application_id}/profile-consent",
        headers=candidate_headers,
        json={"enabled": True},
    ).status_code == 404


def test_recruiter_application_responses_exclude_candidate_private_fields(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)
    candidate = _seed_candidate("Private Notes Candidate", ["Python"])
    application_id = _seed_application(candidate, posting)

    private_note = "PRIVATE: looking for a confidential career change"
    db = SessionLocal()
    try:
        application = db.get(Application, application_id)
        application.notes = private_note
        application.follow_up_at = datetime(2026, 12, 1)
        application.status_history = [
            {"status": "applied", "changed_at": "2026-11-09T10:00:00", "changed_by": candidate.id}
        ]
        db.commit()
    finally:
        db.close()

    headers = _auth(recruiter)
    listed = client.get(
        "/recruiter/applications",
        headers=headers,
        params={"job_posting_id": posting.id},
    )
    assert listed.status_code == 200, listed.text
    [entry] = listed.json()
    assert entry["candidate_name"] == "Anonymous Candidate"
    assert entry["user_id"] is None
    assert entry["resume_version_id"] is None
    assert entry["approved_resume"]["content"]["redacted"] is True

    for private_field in (
        "notes", "follow_up_at", "archived_at", "status_history",
        "saved_at", "job_url", "external_job_id",
    ):
        assert private_field not in entry
    assert private_note not in listed.text

    updated = client.patch(
        f"/recruiter/applications/{application_id}/status",
        headers=headers,
        json={"status": "assessment"},
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["status"] == "assessment"
    for private_field in ("notes", "follow_up_at", "archived_at", "status_history", "saved_at"):
        assert private_field not in body
    assert private_note not in updated.text

    db = SessionLocal()
    try:
        persisted = db.get(Application, application_id)
        assert persisted.notes == private_note
        assert persisted.follow_up_at == datetime(2026, 12, 1)
    finally:
        db.close()


def test_saved_and_external_applications_cannot_grant_profile_consent(client):
    recruiter = _seed_user("recruiter", "Riley")
    candidate = _seed_candidate("Saved Candidate", ["Python"])
    posting = _seed_posting(recruiter.id)
    saved_id = _seed_saved_opportunity(candidate, posting)

    response = client.put(
        f"/applications/{saved_id}/profile-consent",
        headers=_auth(candidate),
        json={"enabled": True},
    )
    assert response.status_code == 409

    db = SessionLocal()
    try:
        external = Application(
            user_id=candidate.id,
            resume_version_id=None,
            job_posting_id=None,
            external_job_id="external-saved-application",
            job_target_key="external:external-saved-application",
            job_title="External opportunity",
            status="saved",
            status_history=[],
        )
        db.add(external)
        db.commit()
        external_id = external.id
    finally:
        db.close()

    external_response = client.put(
        f"/applications/{external_id}/profile-consent",
        headers=_auth(candidate),
        json={"enabled": True},
    )
    assert external_response.status_code == 409


def test_recruiter_cannot_enumerate_candidates_without_job_context(client):
    recruiter = _seed_user("recruiter", "Riley")
    response = client.get("/recruiter/candidates", headers=_auth(recruiter))
    assert response.status_code == 422


# ---------------------------------------------------------------------
# Blind hiring
# ---------------------------------------------------------------------

def test_blind_posting_masks_candidate_identifiers(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)

    candidate = _seed_candidate(
        "Jane Doe",
        ["Python"],
        resume_text="Jane Doe python developer",
        city="Pune",
    )
    _seed_application(candidate, posting)

    response = client.get(
        f"/recruiter/jobs/{posting.id}/candidates",
        headers=_auth(recruiter),
    )

    entry = response.json()["candidates"][0]

    # Direct identifiers are masked, including the flattened location...
    assert entry["name"] == "Hidden candidate"
    assert entry["current_location"] is None
    assert "Jane Doe" not in response.text
    assert "Pune" not in response.text
    # ...but job-relevant qualifications remain visible.
    assert "python" in entry["skills"]
    assert entry["explanation"]


def test_blind_review_redacts_candidate_authored_resume_labels(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)
    candidate = _seed_candidate(
        "Jane Doe",
        ["Python"],
        resume_text="Jane Doe python developer",
        resume_filename="jane-doe-resume.pdf",
    )
    application_id = _seed_application(candidate, posting)

    identifying_label = "Jane Doe - Senior Engineer CV"
    db = SessionLocal()
    try:
        application = db.get(Application, application_id)
        version = db.get(ResumeVersion, application.resume_version_id)
        version.variant_name = identifying_label
        db.commit()
        version_id = version.id
    finally:
        db.close()

    headers = _auth(recruiter)
    candidate_ref = _blind_reference(client, recruiter, posting)

    detail = client.get(
        f"/recruiter/candidates/{candidate_ref}?job_id={posting.id}",
        headers=headers,
    )
    assert detail.status_code == 200, detail.text
    detail_body = detail.json()
    assert detail_body["submitted_resume"]["variant_name"] == "Blind review resume"
    assert detail_body["resumes"][0]["variant_name"] == "Blind review resume"
    assert identifying_label not in detail.text
    assert "Jane Doe" not in detail.text

    applications = client.get(
        "/recruiter/applications",
        headers=headers,
        params={"job_posting_id": posting.id},
    )
    assert applications.status_code == 200, applications.text
    [entry] = applications.json()
    assert entry["approved_resume"]["variant_name"] == "Blind review resume"
    assert entry["resume_version_id"] is None
    assert identifying_label not in applications.text
    assert "Jane Doe" not in applications.text

    db = SessionLocal()
    try:
        persisted = db.get(ResumeVersion, version_id)
        assert persisted.variant_name == identifying_label
    finally:
        db.close()


def test_blind_detail_withholds_raw_resume_text(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)
    candidate = _seed_candidate(
        "Jane Doe",
        ["Python"],
        resume_text="Jane Doe python",
        city="Pune",
        resume_filename="jane-doe-resume.pdf",
    )
    application_id = _seed_application(candidate, posting)
    consent = client.put(
        f"/applications/{application_id}/profile-consent",
        headers=_auth(candidate),
        json={"enabled": True},
    )
    assert consent.status_code == 200
    candidate_ref = _blind_reference(client, recruiter, posting)

    detail = client.get(
        f"/recruiter/candidates/{candidate_ref}?job_id={posting.id}",
        headers=_auth(recruiter),
    )

    assert detail.status_code == 200
    body = detail.json()
    assert body["name"] == "Hidden candidate"
    assert body["profile_sharing_enabled"] is False
    assert body["candidate_ref"] == candidate_ref
    assert body["phone"] is None
    assert body["current_city"] is None
    assert body["current_state"] is None
    assert body["current_country"] is None
    assert body["linkedin_url"] is None
    assert body["github_url"] is None
    assert "email" not in body
    assert "resume_text" not in body
    assert "resumes" in body
    assert body["submitted_resume"]["content"]["redacted"] is True

    # Resume metadata stays available for review, but the filename
    # (often "jane-doe-resume.pdf") is withheld along with the raw text.
    resume = body["resumes"][0]
    assert resume["filename"] is None
    assert resume["resume_id"] is None
    assert body["candidate_ref"] == candidate_ref

    for token in ("Jane Doe", "Pune", "jane-doe-resume.pdf"):
        assert token not in detail.text


def test_blind_candidate_directory_with_owned_posting_masks_identifiers(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)
    candidate = _seed_candidate(
        "Jane Doe",
        ["Python"],
        resume_text="Jane Doe python",
        city="Pune",
        resume_filename="jane-doe-resume.pdf",
    )
    _seed_application(candidate, posting)

    response = client.get(
        f"/recruiter/candidates?job_id={posting.id}",
        headers=_auth(recruiter),
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    [entry] = response.json()

    # Direct identifiers are masked...
    assert entry["name"] == "Hidden candidate"
    assert entry["current_city"] is None
    assert entry["current_state"] is None
    assert entry["current_country"] is None
    assert "email" not in entry
    # ...while a posting-specific opaque reference and job-relevant facts remain usable.
    assert entry["user_id"] is None
    assert entry["candidate_ref"]
    assert entry["skills"] == ["python"]
    assert entry["resume_count"] == 1
    assert entry["latest_resume_id"] is None

    for token in ("Jane Doe", "Pune", "jane-doe-resume.pdf"):
        assert token not in response.text


def test_blind_name_and_location_filters_cannot_map_masked_candidates(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)
    candidate = _seed_candidate(
        "Jane Doe", ["Python"], resume_text="Jane Doe python", city="Pune"
    )
    _seed_application(candidate, posting)

    for params in (
        {"job_id": posting.id, "q": "Jane Doe"},
        {"job_id": posting.id, "location": "Pune"},
    ):
        response = client.get(
            "/recruiter/candidates",
            headers=_auth(recruiter),
            params=params,
        )
        assert response.status_code == 422
        assert "Jane Doe" not in response.text
        assert "Pune" not in response.text


def test_blind_candidate_directory_rejects_foreign_posting(client):
    recruiter = _seed_user("recruiter", "Riley")
    owner = _seed_user("recruiter", "Other Recruiter")
    foreign = _seed_posting(owner.id, is_blind=True)
    _seed_candidate("Jane Doe", ["Python"], city="Pune")

    response = client.get(
        f"/recruiter/candidates?job_id={foreign.id}",
        headers=_auth(recruiter),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Job posting not found."
    # Ownership failure never falls back to an unmasked directory.
    assert "Jane Doe" not in response.text


def test_non_blind_candidate_directory_with_owned_posting_reveals_identifiers(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=False)
    candidate = _seed_candidate("Jane Doe", ["Python"], city="Pune")
    _seed_application(candidate, posting)

    response = client.get(
        f"/recruiter/candidates?job_id={posting.id}",
        headers=_auth(recruiter),
    )

    assert response.status_code == 200
    [entry] = response.json()
    assert entry["name"] == "Jane Doe"
    assert entry["current_city"] is None


def test_blind_shortlist_masks_candidate_name(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)
    candidate = _seed_candidate("Jane Doe", ["Python"])
    _seed_application(candidate, posting)
    headers = _auth(recruiter)
    candidate_ref = _blind_reference(client, recruiter, posting)

    created = client.post(
        f"/recruiter/jobs/{posting.id}/shortlist/{candidate_ref}",
        headers=headers,
        json={"status": "shortlisted", "note": "Strong fit"},
    )

    assert created.status_code == 201, created.text
    assert created.json()["candidate_name"] == "Hidden candidate"
    assert created.json()["candidate_user_id"] is None
    assert created.json()["candidate_ref"] == candidate_ref
    assert created.json()["note"] == "Strong fit"
    assert "Jane Doe" not in created.text

    listed = client.get(
        f"/recruiter/jobs/{posting.id}/shortlist", headers=headers
    )
    assert listed.status_code == 200
    assert listed.json()[0]["candidate_name"] == "Hidden candidate"
    assert listed.json()[0]["candidate_user_id"] is None
    assert listed.json()[0]["candidate_ref"] == candidate_ref
    assert "Jane Doe" not in listed.text


def test_blind_references_do_not_correlate_or_resolve_across_postings(client):
    recruiter = _seed_user("recruiter", "Riley")
    first = _seed_posting(recruiter.id, is_blind=True)
    second = _seed_posting(recruiter.id, is_blind=True, title="Data Engineer")
    candidate = _seed_candidate("Jane Doe", ["Python"], resume_text="Jane Doe python")
    _seed_application(candidate, first)
    _seed_application(candidate, second)
    headers = _auth(recruiter)

    first_ref = _blind_reference(client, recruiter, first)
    second_ref = _blind_reference(client, recruiter, second)
    assert first_ref != second_ref

    first_detail = client.get(
        f"/recruiter/candidates/{first_ref}",
        headers=headers,
        params={"job_id": first.id},
    )
    assert first_detail.status_code == 200
    assert first_detail.json()["candidate_ref"] == first_ref

    cross_posting_detail = client.get(
        f"/recruiter/candidates/{first_ref}",
        headers=headers,
        params={"job_id": second.id},
    )
    assert cross_posting_detail.status_code == 404

    ranking = client.get(
        f"/recruiter/jobs/{first.id}/candidates",
        headers=headers,
    ).json()["candidates"][0]
    assert ranking["user_id"] is None
    assert ranking["resume_id"] is None
    assert ranking["candidate_ref"] == first_ref

    assert client.post(
        f"/recruiter/jobs/{second.id}/shortlist/{first_ref}",
        headers=headers,
        json={"status": "shortlisted"},
    ).status_code == 404


def test_non_blind_posting_reveals_identifiers(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=False)
    candidate = _seed_candidate("Jane Doe", ["Python"])
    _seed_application(candidate, posting)

    detail = client.get(
        f"/recruiter/candidates/{candidate.id}?job_id={posting.id}",
        headers=_auth(recruiter),
    )

    body = detail.json()
    assert body["name"] == "Jane Doe"
    assert body["phone"] is None
    assert body["linkedin_url"] is None
    assert body["submitted_resume"]["variant_name"] == "Submitted resume"
    assert body["resumes"][0]["resume_id"] > 0


def test_toggling_blind_off_reveals_identifiers(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)
    candidate = _seed_candidate("Jane Doe", ["Python"])
    _seed_application(candidate, posting)

    # Reveal by turning blind mode off (the auditable action).
    client.patch(
        f"/recruiter/jobs/{posting.id}",
        headers=_auth(recruiter),
        json={"is_blind": False},
    )
    detail = client.get(
        f"/recruiter/candidates/{candidate.id}?job_id={posting.id}",
        headers=_auth(recruiter),
    )

    assert detail.json()["name"] == "Jane Doe"


# ---------------------------------------------------------------------
# Candidate directory: search + filters
# ---------------------------------------------------------------------

def test_candidate_directory_search_and_filter(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id)
    aarav = _seed_candidate(
        "Aarav Sharma", ["Python"], resume_text="python dev"
    )
    diya = _seed_candidate(
        "Diya Patel", ["SQL"], resume_text="sql analyst"
    )
    _seed_application(aarav, posting)
    _seed_application(diya, posting)

    headers = _auth(recruiter)

    all_candidates = client.get(
        "/recruiter/candidates",
        headers=headers,
        params={"job_id": posting.id},
    ).json()
    assert len(all_candidates) == 2

    by_name = client.get(
        "/recruiter/candidates",
        headers=headers,
        params={"q": "aarav", "job_id": posting.id},
    ).json()
    assert [c["user_id"] for c in by_name] == [aarav.id]

    by_skill = client.get(
        "/recruiter/candidates",
        headers=headers,
        params={"skill": "sql", "job_id": posting.id},
    ).json()
    assert [c["user_id"] for c in by_skill] == [diya.id]


def test_directory_rejects_filters_requiring_private_account_profile(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id)
    candidate = _seed_candidate("Jane Doe", ["Python"])
    _seed_application(candidate, posting)

    for params in (
        {"location": "Pune"},
        {"experience_level": "senior"},
        {"domain": "technology"},
    ):
        response = client.get(
            "/recruiter/candidates",
            headers=_auth(recruiter),
            params={"job_id": posting.id, **params},
        )
        assert response.status_code == 422
        assert "profile sharing" in response.json()["detail"]


# ---------------------------------------------------------------------
# Shortlisting (FR-13)
# ---------------------------------------------------------------------

def test_shortlist_persists_and_updates_status(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id)
    candidate = _seed_candidate("Jane Doe", ["Python"])
    _seed_application(candidate, posting)
    headers = _auth(recruiter)

    created = client.post(
        f"/recruiter/jobs/{posting.id}/shortlist/{candidate.id}",
        headers=headers,
        json={"status": "shortlisted", "note": "Strong fit"},
    )

    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "shortlisted"
    assert body["candidate_name"] == "Jane Doe"
    assert body["note"] == "Strong fit"

    listed = client.get(
        f"/recruiter/jobs/{posting.id}/shortlist", headers=headers
    ).json()
    assert len(listed) == 1
    assert listed[0]["candidate_user_id"] == candidate.id

    updated = client.post(
        f"/recruiter/jobs/{posting.id}/shortlist/{candidate.id}",
        headers=headers,
        json={"status": "rejected"},
    )
    assert updated.status_code == 201
    assert updated.json()["status"] == "rejected"

    deleted = client.delete(
        f"/recruiter/jobs/{posting.id}/shortlist/{candidate.id}",
        headers=headers,
    )
    assert deleted.status_code == 204

    assert client.get(
        f"/recruiter/jobs/{posting.id}/shortlist", headers=headers
    ).json() == []


def test_blind_shortlist_removal_requires_current_eligible_application(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id, is_blind=True)
    candidate = _seed_candidate("Jane Doe", ["Python"])
    _seed_application(candidate, posting)
    headers = _auth(recruiter)
    candidate_ref = _blind_reference(client, recruiter, posting)

    created = client.post(
        f"/recruiter/jobs/{posting.id}/shortlist/{candidate_ref}",
        headers=headers,
        json={"status": "shortlisted", "note": "Reviewed"},
    )
    assert created.status_code == 201, created.text

    # The candidate withdraws after being shortlisted. The stale blind
    # reference must no longer authorize a shortlist mutation.
    db = SessionLocal()
    try:
        application = db.scalar(
            select(Application).where(
                Application.user_id == candidate.id,
                Application.job_posting_id == posting.id,
            )
        )
        application.status = "withdrawn"
        db.commit()
    finally:
        db.close()

    deleted = client.delete(
        f"/recruiter/jobs/{posting.id}/shortlist/{candidate_ref}",
        headers=headers,
    )
    assert deleted.status_code == 204

    db = SessionLocal()
    try:
        shortlist = db.scalar(
            select(Shortlist).where(
                Shortlist.job_posting_id == posting.id,
                Shortlist.candidate_user_id == candidate.id,
            )
        )
        assert shortlist is not None
        assert shortlist.status == "shortlisted"
    finally:
        db.close()


def test_shortlist_rejects_invalid_status(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id)
    candidate = _seed_candidate("Jane Doe", ["Python"])

    response = client.post(
        f"/recruiter/jobs/{posting.id}/shortlist/{candidate.id}",
        headers=_auth(recruiter),
        json={"status": "hired"},
    )

    assert response.status_code == 422


def test_shortlist_rejects_unknown_candidate(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id)

    response = client.post(
        f"/recruiter/jobs/{posting.id}/shortlist/999999",
        headers=_auth(recruiter),
        json={"status": "shortlisted"},
    )

    assert response.status_code == 404


def test_shortlist_status_shown_in_ranking(client):
    recruiter = _seed_user("recruiter", "Riley")
    posting = _seed_posting(recruiter.id)
    candidate = _seed_candidate("Jane Doe", ["Python"])
    _seed_application(candidate, posting)
    headers = _auth(recruiter)

    client.post(
        f"/recruiter/jobs/{posting.id}/shortlist/{candidate.id}",
        headers=headers,
        json={"status": "shortlisted"},
    )

    ranked = client.get(
        f"/recruiter/jobs/{posting.id}/candidates", headers=headers
    ).json()["candidates"]

    entry = next(c for c in ranked if c["user_id"] == candidate.id)
    assert entry["shortlist_status"] == "shortlisted"



# ---------------------------------------------------------------------
# Recruiter operational analytics
# ---------------------------------------------------------------------

def test_recruiter_analytics_counts_only_owned_persisted_records(client):
    owner = _seed_user("recruiter", "Analytics Owner")
    other_recruiter = _seed_user("recruiter", "Other Recruiter")
    own_posting = _seed_posting(owner.id)
    other_posting = _seed_posting(other_recruiter.id)

    applied_candidate = _seed_candidate("Applied Candidate", ["Python"], "Python APIs")
    saved_candidate = _seed_candidate("Saved Candidate", ["SQL"], "SQL reporting")
    other_candidate = _seed_candidate("Other Candidate", ["Python"], "Python APIs")

    _seed_application(applied_candidate, own_posting, status="applied")
    _seed_saved_opportunity(saved_candidate, own_posting)
    _seed_application(other_candidate, other_posting, status="applied")

    session = SessionLocal()
    try:
        session.add(
            Shortlist(
                job_posting_id=own_posting.id,
                candidate_user_id=applied_candidate.id,
                status="shortlisted",
                note="Reviewed by recruiter.",
            )
        )
        session.add(
            Shortlist(
                job_posting_id=other_posting.id,
                candidate_user_id=other_candidate.id,
                status="shortlisted",
            )
        )
        session.commit()
    finally:
        session.close()

    response = client.get("/recruiter/analytics", headers=_auth(owner))
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["jobs"] == {"total": 1, "active": 1}
    assert body["applications"]["total"] == 1
    assert body["applications"]["by_status"] == {"applied": 1}
    assert body["shortlist"]["total"] == 1
    assert body["shortlist"]["by_status"] == {"shortlisted": 1}
    assert "candidate_user_id" not in str(body)
    assert applied_candidate.id not in body
    assert response.headers["cache-control"] == "no-store"


def test_recruiter_analytics_requires_recruiter_role(client):
    candidate = _seed_candidate("Candidate", ["Python"])
    response = client.get("/recruiter/analytics", headers=_auth(candidate))
    assert response.status_code == 403


def test_recruiter_activity_is_owned_and_contains_no_candidate_private_fields(client):
    owner = _seed_user("recruiter", "Activity Owner")
    other_recruiter = _seed_user("recruiter", "Other Activity Owner")
    own_posting = _seed_posting(owner.id)
    other_posting = _seed_posting(other_recruiter.id)
    own_candidate = _seed_candidate("Private Activity Candidate", ["Python"], "Python APIs")
    other_candidate = _seed_candidate("Other Private Candidate", ["SQL"], "SQL reporting")

    own_application_id = _seed_application(own_candidate, own_posting, status="interview")
    _seed_application(other_candidate, other_posting, status="applied")
    _seed_saved_opportunity(_seed_candidate("Saved Only Candidate", ["Go"], "Go services"), own_posting)

    response = client.get("/recruiter/activity", headers=_auth(owner), params={"limit": 10})
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body) == 1
    assert body[0]["application_id"] == own_application_id
    assert body[0]["job_posting_id"] == own_posting.id
    assert body[0]["status"] == "interview"
    assert body[0]["candidate_reference"]
    assert "Private Activity Candidate" not in str(body)
    assert "Other Private Candidate" not in str(body)
    assert "user_id" not in str(body)
    assert "candidate_email" not in str(body)
    assert response.headers["cache-control"] == "no-store"


def test_candidate_cannot_access_recruiter_activity(client):
    candidate = _seed_candidate("Candidate", ["Python"])
    response = client.get("/recruiter/activity", headers=_auth(candidate))
    assert response.status_code == 403
