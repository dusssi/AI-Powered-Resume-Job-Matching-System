"""Tests for the Resume AI Lab completion work (2026-11-15).

Covers the Phase A–G additions:

* structured JD analysis (title/company/location/experience/skills,
  required/preferred/contextual classification) — Phase B;
* three-category evidence-based skill-gap analysis — Phase E;
* unified candidate evidence model with provenance, conflicts and
  required-missing detection — Phase A;
* leadership experience + languages profile collections — Phases A/F;
* draft annotation ("why"/"priority"), canonical section order,
  controlled de-duplication — Phase C;
* version restore as a new immutable-derivative draft — Phase G;
* server-enforced explicit approval confirmation — Phase G.

Fixture style mirrors ``test_resume_versions_api.py``: a throwaway FastAPI
app mounting only the router under test, JWT minted directly, and a shared
temporary SQLite database.
"""
from datetime import date
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.profile import router as profile_router
from backend.app.api.resume_versions import router as resume_versions_router
from backend.app.database.connection import SessionLocal
from backend.app.models.matched_job import MatchedJob
from backend.app.models.profile import (
    CandidateProfile,
    ProfileCertification,
    ProfileEducation,
    ProfileExperience,
    ProfileLanguage,
    ProfileLeadership,
    ProfileProject,
    ProfileSkill,
)
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.candidate_evidence import build_candidate_evidence
from backend.app.services.jd_analysis import analyze_job_description
from backend.app.services.jd_skill_gap import build_jd_skill_gap
from backend.app.services.resume_content import document_from_profile
from backend.app.services.security import create_access_token

app = FastAPI()
app.include_router(profile_router)
app.include_router(resume_versions_router)
client = TestClient(app)

JOB_DESCRIPTION = (
    "Senior Backend Engineer\n"
    "Company: Acme Analytics\n"
    "Location: Bengaluru, India\n\n"
    "Responsibilities\n"
    "- Build REST APIs in Python using FastAPI\n"
    "- Maintain PostgreSQL schemas\n\n"
    "Requirements\n"
    "- 4+ years of experience with Python\n"
    "- Strong SQL and PostgreSQL knowledge\n"
    "- Experience with Docker\n\n"
    "Preferred\n"
    "- Experience with AWS and Terraform\n"
    "- Machine learning exposure\n"
)


def _user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="Lab Completion User",
            email=f"lab-completion-{uuid.uuid4().hex}@example.test",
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


def _resume(user, text="EDUCATION\nExample Institute\nEXPERIENCE\nBuilt Python APIs.\nSKILLS\nPython, SQL\n"):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="candidate.pdf",
            file_path="/tmp/private.pdf",
            extracted_text=text,
            skills=["Python", "SQL"],
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        session.expunge(resume)
        return resume
    finally:
        session.close()


def _matched_job(user, resume_id, description=JOB_DESCRIPTION, external_id=None):
    session = SessionLocal()
    try:
        job = MatchedJob(
            user_id=user.id,
            resume_id=resume_id,
            external_id=external_id or f"ext-{uuid.uuid4().hex}",
            title="Senior Backend Engineer",
            company="Acme Analytics",
            location="Bengaluru, India",
            url="https://example.test/jobs/1",
            description=description,
            semantic_score=0.5,
            skill_match=0.5,
            hybrid_score=0.5,
            matched_skills=["Python"],
        )
        session.add(job)
        session.commit()
        session.refresh(job)
        session.expunge(job)
        return job
    finally:
        session.close()


def _profile(user, *, with_full_sections=True):
    session = SessionLocal()
    try:
        profile = CandidateProfile(
            user_id=user.id,
            headline="Backend engineer focused on Python",
            current_city="Hisar",
            current_country="India",
            phone="+91-90000-00000",
            experience_level="mid",
            total_experience_years=4,
        )
        session.add(profile)
        session.flush()
        session.add(ProfileEducation(
            profile_id=profile.id,
            institution="Example Institute of Technology",
            degree="Master of Computer Applications",
            field_of_study="Artificial Intelligence",
            end_date=date(2027, 6, 1),
        ))
        session.add(ProfileExperience(
            profile_id=profile.id,
            employment_type="internship",
            company="Example Analytics",
            title="Backend Engineering Intern",
            start_date=date(2024, 5, 1),
            end_date=date(2024, 6, 1),
            description="Built Python APIs.\nAdded deterministic tests with pytest.",
        ))
        session.add(ProfileSkill(
            profile_id=profile.id, name="Python", normalized_name="python",
            category="computer", proficiency="advanced",
        ))
        session.add(ProfileSkill(
            profile_id=profile.id, name="SQL", normalized_name="sql", category="computer",
        ))
        session.add(ProfileProject(
            profile_id=profile.id,
            name="Reporting Service",
            description="Documented API with FastAPI and SQL.",
            skills=["Python", "SQL", "FastAPI"],
        ))
        session.add(ProfileCertification(
            profile_id=profile.id,
            name="NPTEL: Machine Learning",
            issuing_organization="NPTEL",
        ))
        if with_full_sections:
            session.add(ProfileLeadership(
                profile_id=profile.id,
                title="Tech Lead, Coding Club",
                organization="Example Institute",
                description="Led a team of volunteers organizing workshops.",
            ))
            session.add(ProfileLanguage(
                profile_id=profile.id,
                language="English",
                normalized_name="english",
                proficiency="fluent",
            ))
            session.add(ProfileLanguage(
                profile_id=profile.id,
                language="Hindi",
                normalized_name="hindi",
                proficiency="native",
            ))
        session.commit()
        return profile.id
    finally:
        session.close()


def _get_profile_row(profile_id):
    session = SessionLocal()
    try:
        profile = session.get(CandidateProfile, profile_id)
        session.expunge_all()
        return profile
    finally:
        session.close()


# ---------------------------------------------------------------------
# Phase B — JD analysis
# ---------------------------------------------------------------------

def test_analyze_job_description_extracts_structured_fields():
    analysis = analyze_job_description(JOB_DESCRIPTION)
    assert analysis["status"] == "ok"
    assert analysis["title"] == "Senior Backend Engineer"
    assert analysis["company"] == "Acme Analytics"
    assert "Bengaluru" in analysis["location"]
    assert analysis["min_experience_years"] == pytest.approx(4.0)
    assert analysis["experience_level"] == "senior"
    assert "python" in analysis["required_skills"]
    assert "postgresql" in analysis["required_skills"]
    assert "sql" in analysis["required_skills"]
    assert "docker" in analysis["required_skills"]
    assert "aws" in analysis["preferred_skills"]
    assert "terraform" in analysis["preferred_skills"]
    assert analysis["requirement_classification"]["preferred"] == [
        "aws",
        "terraform",
        "machine learning",
    ]
    assert any("REST APIs" in line for line in analysis["responsibilities"])
    assert any("python" in line.casefold() for line in analysis["responsibilities"])
    assert analysis["education_requirements"] == [] or isinstance(
        analysis["education_requirements"], list
    )
    assert "python" in analysis["technical_keywords"]
    assert analysis["requirement_source"] == "job_description"
    assert analysis["confidence_notes"] == []


def test_analyze_job_description_without_markers_marks_skills_required_with_note():
    analysis = analyze_job_description(
        "Backend developer wanted. We need Python, Django and PostgreSQL skills. "
        "You will build and maintain APIs for a fintech platform serving customers daily."
    )
    assert "python" in analysis["required_skills"]
    assert analysis["preferred_skills"] == []
    assert any("treated as required" in note for note in analysis["confidence_notes"])


def test_analyze_job_description_rejects_short_input():
    with pytest.raises(ValueError):
        analyze_job_description("too short")


def test_analyze_jd_endpoint_pasted_description_owner_scoped():
    user = _user()
    other = _user()
    resume = _resume(user)

    response = client.post(
        "/resume-versions/analyze-jd",
        headers=_headers(user),
        json={"source_resume_id": resume.id, "job_description": JOB_DESCRIPTION},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["required_skills"]
    assert body["editable"] is True
    assert body["input_mode"] == "pasted_job_description"

    foreign = client.post(
        "/resume-versions/analyze-jd",
        headers=_headers(other),
        json={"source_resume_id": resume.id, "job_description": JOB_DESCRIPTION},
    )
    assert foreign.status_code == 404


def test_analyze_jd_endpoint_matched_job_requires_ownership():
    user = _user()
    other = _user()
    resume = _resume(user)
    job = _matched_job(user, resume.id)

    response = client.post(
        "/resume-versions/analyze-jd",
        headers=_headers(user),
        json={"source_resume_id": resume.id, "external_job_id": job.external_id},
    )
    assert response.status_code == 200, response.text
    assert response.json()["input_mode"] == "matched_job"
    assert response.json()["job"]["title"] == "Senior Backend Engineer"

    foreign = client.post(
        "/resume-versions/analyze-jd",
        headers=_headers(other),
        json={"source_resume_id": resume.id, "external_job_id": job.external_id},
    )
    assert foreign.status_code == 404


# ---------------------------------------------------------------------
# Phase E — three-category evidence-based skill gap
# ---------------------------------------------------------------------

def test_jd_skill_gap_splits_verified_missing_and_preferred():
    analysis = analyze_job_description(JOB_DESCRIPTION)
    result = build_jd_skill_gap(
        required_skills=analysis["required_skills"],
        preferred_skills=analysis["preferred_skills"],
        contextual_skills=analysis["contextual_skills"],
        profile=_FakeProfile(),
        resume_text="Built Python services for five years. Used SQL daily.",
    )
    assert result["status"] == "ok"
    verified_names = {item["name"] for item in result["verified_matching"]}
    missing_required = {item["name"] for item in result["missing_required"]}
    preferred_gap = {item["name"] for item in result["preferred_not_established"]}
    # Evidence: profile python/sql + resume text mentions python and sql
    assert "python" in verified_names
    assert "sql" in verified_names
    assert "docker" in missing_required
    assert "postgresql" in missing_required or "postgresql" in verified_names
    assert "aws" in preferred_gap
    assert "terraform" in preferred_gap
    for item in result["missing_required"] + result["preferred_not_established"]:
        assert item["verification_available"] is True
        assert item["candidate_evidence"] == []
        assert item["suggested_learning_action"]
    for item in result["verified_matching"]:
        assert item["match_status"] == "verified"
        assert item["candidate_evidence"]
        assert item["source"] in {
            "profile_skill", "source_resume", "profile_project", "profile_experience",
        }


def test_jd_skill_gap_reports_resume_only_evidence():
    result = build_jd_skill_gap(
        required_skills=["kubernetes"],
        preferred_skills=[],
        contextual_skills=[],
        profile=None,
        resume_text="Deployed services to kubernetes clusters in production.",
    )
    assert result["counts"]["verified_matching"] == 1
    evidence = result["verified_matching"][0]["candidate_evidence"]
    assert evidence[0]["source_type"] == "source_resume"


def test_jd_skill_gap_evidence_carries_stable_source_ids():
    result = build_jd_skill_gap(
        required_skills=["kubernetes"],
        preferred_skills=["python"],
        contextual_skills=[],
        profile=_FakeProfile(),  # duck-typed rows without ids must not crash
        resume_text="Deployed services to kubernetes clusters in production.",
        resume_id=99,
    )
    resume_entry = next(
        entry
        for entry in result["verified_matching"]
        if entry["name"] == "kubernetes"
    )["candidate_evidence"][0]
    assert resume_entry["source_type"] == "source_resume"
    assert resume_entry["source_id"] == 99

    profile_entry = next(
        entry
        for entry in result["verified_matching"]
        if entry["name"] == "python"
    )["candidate_evidence"]
    assert profile_entry, "expected the fake profile's python skill to verify"
    assert all("source_id" in entry for entry in profile_entry)


def test_jd_skill_gap_endpoint_evidence_ids_match_stored_rows():
    user = _user()
    resume = _resume(user)  # text mentions Python APIs
    _profile(user)

    response = client.post(
        "/resume-versions/skill-gap",
        headers=_headers(user),
        json={
            "source_resume_id": resume.id,
            "required_skills": ["python"],
            "preferred_skills": [],
        },
    )
    assert response.status_code == 200, response.text
    evidence = next(
        item for item in response.json()["verified_matching"] if item["name"] == "python"
    )["candidate_evidence"]
    by_type = {entry["source_type"]: entry for entry in evidence}
    assert by_type["source_resume"]["source_id"] == resume.id

    session = SessionLocal()
    try:
        skill_row = (
            session.query(ProfileSkill)
            .join(CandidateProfile, ProfileSkill.profile_id == CandidateProfile.id)
            .filter(CandidateProfile.user_id == user.id, ProfileSkill.name == "Python")
            .one()
        )
        assert by_type["profile_skill"]["source_id"] == skill_row.id
    finally:
        session.close()


class _FakeProfile:
    def __init__(self):
        self.skills = [
            type("S", (), {"name": "Python", "normalized_name": "python",
                           "category": "computer", "proficiency": "advanced"})(),
            type("S", (), {"name": "SQL", "normalized_name": "sql",
                           "category": "computer", "proficiency": None})(),
        ]
        self.projects = [
            type("P", (), {"name": "Reporting Service",
                           "skills": ["Python", "FastAPI"],
                           "description": "Documented API"})(),
        ]
        self.experience = []
        self.leadership = []
        self.certifications = []


def test_skill_gap_endpoint_uses_candidate_reviewed_lists():
    user = _user()
    resume = _resume(user)
    _profile(user)

    response = client.post(
        "/resume-versions/skill-gap",
        headers=_headers(user),
        json={
            "source_resume_id": resume.id,
            "required_skills": ["Python", "Rust"],
            "preferred_skills": ["AWS"],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["requirement_source"] == "candidate_reviewed"
    verified = {item["name"] for item in body["verified_matching"]}
    missing = {item["name"] for item in body["missing_required"]}
    assert "python" in verified
    assert "rust" in missing
    assert [item["name"] for item in body["preferred_not_established"]] == ["aws"]


def test_skill_gap_endpoint_analyzes_jd_and_enforces_ownership():
    user = _user()
    other = _user()
    resume = _resume(user)
    _profile(user)

    response = client.post(
        "/resume-versions/skill-gap",
        headers=_headers(user),
        json={"source_resume_id": resume.id, "job_description": JOB_DESCRIPTION},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["requirement_source"] == "job_description"
    names = {item["name"] for item in body["verified_matching"]}
    assert "python" in names
    assert body["missing_required"]
    assert body["verification_note"]

    foreign = client.post(
        "/resume-versions/skill-gap",
        headers=_headers(other),
        json={"source_resume_id": resume.id, "job_description": JOB_DESCRIPTION},
    )
    assert foreign.status_code == 404


def test_skill_gap_endpoint_rejects_missing_inputs():
    user = _user()
    resume = _resume(user)
    response = client.post(
        "/resume-versions/skill-gap",
        headers=_headers(user),
        json={"source_resume_id": resume.id},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------
# Phase A — unified evidence model
# ---------------------------------------------------------------------

def test_evidence_endpoint_aggregates_provenance_and_resume_library():
    user = _user()
    resume = _resume(user)
    other_resume = _resume(user, text="EDUCATION\nOther\n")
    _resume(_user())  # somebody else's resume must not appear
    _profile(user)

    response = client.get(
        f"/resume-versions/evidence?source_resume_id={resume.id}",
        headers=_headers(user),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source_resume"]["id"] == resume.id
    assert {entry["id"] for entry in body["resumes"]} == {resume.id, other_resume.id}

    provenance = {item["source_type"] for item in body["items"]}
    assert "profile" in provenance
    assert "source_resume" in provenance
    for item in body["items"]:
        assert item["ref"]
        assert item["provenance"]

    assert body["profile"]["present"] is True
    assert body["profile"]["completeness"] is not None
    assert body["counts"]["skills"] >= 3
    assert body["missing"] == []
    assert body["summary_ready"] is True


def test_evidence_endpoint_flags_required_missing_information():
    user = _user()
    resume = _resume(user, text="EXPERIENCE\nDid things.\n")

    response = client.get(
        f"/resume-versions/evidence?source_resume_id={resume.id}",
        headers=_headers(user),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    sections = {entry["section"] for entry in body["missing"]}
    assert "PROFILE" in sections
    assert "PROFESSIONAL SUMMARY" in sections
    assert body["summary_ready"] is False

    # A profile that exists but records no education flags EDUCATION instead.
    session = SessionLocal()
    try:
        profile = CandidateProfile(user_id=user.id, headline="Developer", phone="+91-1")
        session.add(profile)
        session.commit()
    finally:
        session.close()
    response = client.get(
        f"/resume-versions/evidence?source_resume_id={resume.id}",
        headers=_headers(user),
    )
    sections = {entry["section"] for entry in response.json()["missing"]}
    assert "EDUCATION" in sections


def test_evidence_endpoint_reports_conflicts_without_resolving():
    user = _user()
    _profile(user, with_full_sections=False)
    session = SessionLocal()
    try:
        profile = session.query(CandidateProfile).filter_by(user_id=user.id).one()
        session.add(ProfileEducation(
            profile_id=profile.id,
            institution="Example Institute of Technology",
            degree="Bachelor of Science",
            start_date=date(2020, 6, 1),
            end_date=date(2023, 5, 1),
        ))
        session.commit()
    finally:
        session.close()
    resume = _resume(user)

    response = client.get(
        f"/resume-versions/evidence?source_resume_id={resume.id}",
        headers=_headers(user),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    education_conflicts = [c for c in body["conflicts"] if c["category"] == "education"]
    assert education_conflicts, "expected the duplicated institution to be reported"
    assert "not choose for you" in education_conflicts[0]["detail"]


def test_evidence_endpoint_ingests_every_caller_owned_resume():
    user = _user()
    resume = _resume(user)  # skills: Python, SQL
    session = SessionLocal()
    try:
        library_resume = Resume(
            user_id=user.id,
            filename="library.pdf",
            file_path="/tmp/library.pdf",
            extracted_text="Led platform work on kubernetes clusters.",
            skills=["Kubernetes"],
        )
        session.add(library_resume)
        session.commit()
        session.refresh(library_resume)
        library_id = library_resume.id
    finally:
        session.close()
    _profile(user)

    foreign = _user()
    foreign_resume = _resume(foreign)

    response = client.get(
        f"/resume-versions/evidence?source_resume_id={resume.id}",
        headers=_headers(user),
    )
    assert response.status_code == 200, response.text
    body = response.json()

    library_items = [
        item
        for item in body["items"]
        if item["source_type"] == "source_resume" and item["source_id"] == library_id
    ]
    assert library_items, "expected evidence items sourced from the caller's other resume"
    assert any(item["label"] == "Detected: Kubernetes" for item in library_items)
    # The selected resume keeps its own items, plus the profile items are present.
    assert any(
        item["source_type"] == "source_resume" and item["source_id"] == resume.id
        for item in body["items"]
    )
    # Foreign users' resumes still contribute nothing.
    assert all(
        item["source_id"] != foreign_resume.id
        for item in body["items"]
        if item["source_type"] == "source_resume"
    )
    assert {entry["id"] for entry in body["resumes"]} == {resume.id, library_id}


def test_evidence_endpoint_rejects_foreign_resume():
    user = _user()
    other = _user()
    resume = _resume(user)
    response = client.get(
        f"/resume-versions/evidence?source_resume_id={resume.id}",
        headers=_headers(other),
    )
    assert response.status_code == 404


# ---------------------------------------------------------------------
# Phase A/F — leadership + languages collections and document mapping
# ---------------------------------------------------------------------

def test_leadership_and_languages_crud_and_profile_read():
    user = _user()

    created = client.post(
        "/profile/me/leadership",
        headers=_headers(user),
        json={
            "title": "Tech Lead",
            "organization": "Coding Club",
            "description": "Led workshops.",
            "is_current": True,
        },
    )
    assert created.status_code == 201, created.text
    leadership_id = created.json()["id"]

    created_language = client.post(
        "/profile/me/languages",
        headers=_headers(user),
        json={"language": "English", "proficiency": "fluent"},
    )
    assert created_language.status_code == 201, created_language.text

    duplicate = client.post(
        "/profile/me/languages",
        headers=_headers(user),
        json={"language": "english", "proficiency": "native"},
    )
    assert duplicate.status_code == 409

    profile = client.get("/profile/me", headers=_headers(user)).json()
    assert profile["leadership"][0]["title"] == "Tech Lead"
    assert profile["leadership"][0]["is_current"] is True
    assert profile["languages"][0]["language"] == "English"

    patched = client.patch(
        f"/profile/me/leadership/{leadership_id}",
        headers=_headers(user),
        json={"organization": "Institute Coding Club"},
    )
    assert patched.status_code == 200
    assert patched.json()["organization"] == "Institute Coding Club"

    deleted = client.delete(f"/profile/me/languages/{created_language.json()['id']}",
                            headers=_headers(user))
    assert deleted.status_code == 204


def test_leadership_and_languages_are_owner_scoped():
    user = _user()
    other = _user()
    created = client.post(
        "/profile/me/leadership",
        headers=_headers(user),
        json={"title": "Captain", "organization": "Sports Club"},
    )
    leadership_id = created.json()["id"]

    assert client.patch(
        f"/profile/me/leadership/{leadership_id}",
        headers=_headers(other),
        json={"title": "Hijacked"},
    ).status_code == 404
    assert client.delete(
        f"/profile/me/leadership/{leadership_id}",
        headers=_headers(other),
    ).status_code == 404


def test_profile_document_renders_leadership_and_languages():
    user = _user()
    _profile(user)
    session = SessionLocal()
    try:
        profile = session.query(CandidateProfile).filter_by(user_id=user.id).one()
        session.expunge(profile)
    finally:
        session.close()

    # document_from_profile works on loaded ORM objects
    session = SessionLocal()
    try:
        profile = session.query(CandidateProfile).filter_by(user_id=user.id).one()
        document = document_from_profile(profile, user=user, name="Lab User")
    finally:
        session.close()

    keys = [section["key"] for section in document["sections"]]
    assert keys == ["education", "experience", "leadership", "skills", "certifications", "projects"]
    skills_section = next(s for s in document["sections"] if s["key"] == "skills")
    language_line = next(i for i in skills_section["items"] if i["label"] == "Language")
    assert "English (Fluent)" in language_line["text"]
    assert "Hindi (Native)" in language_line["text"]


def test_target_terms_rank_relevant_skills_first():
    user = _user()
    _profile(user, with_full_sections=False)
    session = SessionLocal()
    try:
        profile = session.query(CandidateProfile).filter_by(user_id=user.id).one()
        document = document_from_profile(
            profile, user=user, name="Lab User", target_terms=["sql", "postgresql"],
        )
    finally:
        session.close()
    skills_section = next(s for s in document["sections"] if s["key"] == "skills")
    assert skills_section["items"][0]["text"].startswith("Computer: SQL")


# ---------------------------------------------------------------------
# Phase C — draft annotation, canonical order, controlled deduplication
# ---------------------------------------------------------------------

def _preview(user, resume_id, **overrides):
    payload = {
        "source_resume_id": resume_id,
        "input_mode": "profile",
        "job_description": JOB_DESCRIPTION,
    }
    payload.update(overrides)
    return client.post("/resume-versions/preview", headers=_headers(user), json=payload)


def test_profile_draft_items_carry_why_and_priority_and_canonical_order():
    user = _user()
    _profile(user)
    resume = _resume(user)

    response = _preview(user, resume.id)
    assert response.status_code == 200, response.text
    body = response.json()
    headings = [section["heading"] for section in body["sections"]]
    assert headings[0] == "EDUCATION"
    assert headings[1].upper() == "PROFESSIONAL SUMMARY"
    flat = [item for section in body["sections"] for item in section["items"]]
    assert all("why" in item and "priority" in item for item in flat)
    priorities = {item["priority"] for item in flat}
    assert priorities <= {"high", "normal", "low"}
    python_items = [
        item for item in flat
        if "python" in item["text"].casefold() and "why" in item
    ]
    assert any("target term" in item["why"] for item in python_items)


def test_profile_draft_deduplicates_exact_bullets_with_disclosure():
    user = _user()
    _profile(user, with_full_sections=False)
    session = SessionLocal()
    try:
        profile = session.query(CandidateProfile).filter_by(user_id=user.id).one()
        session.add(ProfileExperience(
            profile_id=profile.id,
            employment_type="full_time",
            company="Duplicate Co",
            title="Engineer",
            start_date=date(2022, 1, 1),
            end_date=date(2023, 1, 1),
            description="Built Python APIs.\nBuilt Python APIs.",
        ))
        session.commit()
    finally:
        session.close()
    resume = _resume(user)

    response = _preview(user, resume.id)
    assert response.status_code == 200, response.text
    body = response.json()
    flat_texts = [item["text"] for section in body["sections"] for item in section["items"]]
    assert flat_texts.count("Built Python APIs.") == 1
    assert body.get("dedup_report")
    assert body["dedup_report"][0]["text"] == "Built Python APIs."


# ---------------------------------------------------------------------
# Phase G — restore + approval gate
# ---------------------------------------------------------------------

def _save_approved(user, resume_id):
    _profile(user)
    preview = client.post(
        "/resume-versions/preview",
        headers=_headers(user),
        json={
            "source_resume_id": resume_id,
            "input_mode": "profile",
            "job_description": JOB_DESCRIPTION,
        },
    ).json()
    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in preview["sections"]
    ]
    saved = client.post(
        "/resume-versions",
        headers=_headers(user),
        json={
            "source_resume_id": resume_id,
            "input_mode": "profile",
            "job_description": JOB_DESCRIPTION,
            "variant_name": "Restore me",
            "sections": sections,
        },
    )
    assert saved.status_code == 201, saved.text
    version_id = saved.json()["id"]
    approved = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200, approved.text
    return version_id


def test_restore_creates_new_draft_and_keeps_source_immutable():
    user = _user()
    resume = _resume(user)
    version_id = _save_approved(user, resume.id)

    restored = client.post(f"/resume-versions/{version_id}/restore", headers=_headers(user))
    assert restored.status_code == 201, restored.text
    body = restored.json()
    assert body["id"] != version_id
    assert body["approval_status"] == "draft"
    assert body["content"]["restored_from"]["version_id"] == version_id
    assert "Restored from v" in body["variant_name"]

    original = client.get(
        f"/resume-versions?source_resume_id={resume.id}", headers=_headers(user),
    ).json()
    by_id = {entry["id"]: entry for entry in original}
    assert by_id[version_id]["approval_status"] == "approved"

    # the restored draft is reviewable and approvable like any draft
    approved = client.post(
        f"/resume-versions/{body['id']}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200, approved.text


def test_restore_rejects_foreign_version():
    user = _user()
    other = _user()
    resume = _resume(user)
    version_id = _save_approved(user, resume.id)

    response = client.post(f"/resume-versions/{version_id}/restore", headers=_headers(other))
    assert response.status_code == 404


def test_approval_requires_explicit_confirmation():
    user = _user()
    resume = _resume(user)
    _profile(user)
    preview = client.post(
        "/resume-versions/preview",
        headers=_headers(user),
        json={
            "source_resume_id": resume.id,
            "input_mode": "profile",
            "job_description": JOB_DESCRIPTION,
        },
    ).json()
    sections = [
        {"heading": section["heading"], "items": [{"text": item["text"]} for item in section["items"]]}
        for section in preview["sections"]
    ]
    saved = client.post(
        "/resume-versions",
        headers=_headers(user),
        json={
            "source_resume_id": resume.id,
            "input_mode": "profile",
            "job_description": JOB_DESCRIPTION,
            "variant_name": "Needs confirmation",
            "sections": sections,
        },
    )
    version_id = saved.json()["id"]
    refused = client.post(
        f"/resume-versions/{version_id}/approve",
        headers=_headers(user),
        json={"confirm_reviewed_statements": False},
    )
    assert refused.status_code == 422
    assert refused.json()["detail"]["status"] == "needs_confirmation"
