"""API tests for the skill-gap endpoint (Phase 4).

Like the profile tests, only the skill-gap router is mounted on a
throwaway FastAPI app so the suite never imports the ML stack. The
spaCy module is conditionally stubbed (same technique as
``test_app_integration.py``) because ``backend.app.ai.skill_extractor``
loads a model at import time; the stub returns the input text
unchanged, so the *real* controlled-vocabulary regex matching inside
``extract_skills`` still runs. ``fetch_jobs`` is monkeypatched per
test, so no Adzuna network access happens.

Covered behaviour: authentication, resume ownership, profile-skill preference
and resume-skill fallback when profile skills are absent, the three result
statuses (ok / no_requirements / job_unavailable),
provider failure separation (503 vs valid empty), malformed provider
payloads, case/Unicode-insensitive skill comparison, and the stable
response schema.
"""

import sys
import types
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select


# --- Conditional spacy stub (mirrors test_app_integration.py) ----------
# Must run *before* any ``backend.app`` import because
# ``skill_extractor`` loads a model at import time.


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


_ensure_module("spacy", load=lambda *args, **kwargs: _FakeNLP())


# Import the application modules *after* optional dependencies are ready.
import backend.app.api.skill_gap as skill_gap_api  # noqa: E402
from backend.app.database.connection import (  # noqa: E402
    SessionLocal,
)
from backend.app.models import (  # noqa: E402
    CandidateProfile,
    ProfileSkill,
    Resume,
    User,
)
from backend.app.services.security import (  # noqa: E402
    create_access_token,
)


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(skill_gap_api.router)
    return TestClient(app)


# ---------------------------------------------------------------------
# Seed helpers
# ---------------------------------------------------------------------


def _seed_user(name: str = "Test User") -> User:
    session = SessionLocal()
    try:
        user = User(
            name=name,
            email=f"user-{uuid.uuid4().hex}@example.test",
            password_hash="not-a-real-hash",
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
    finally:
        session.close()


def _seed_profile_with_skills(user: User, names) -> None:
    session = SessionLocal()
    try:
        profile = session.scalar(
            select(CandidateProfile).where(CandidateProfile.user_id == user.id)
        )
        if profile is None:
            profile = CandidateProfile(user_id=user.id)
            session.add(profile)
            session.flush()
        for name in names:
            session.add(
                ProfileSkill(
                    profile_id=profile.id,
                    name=name,
                    category="technical",
                    source="candidate",
                )
            )
        session.commit()
    finally:
        session.close()


def _seed_resume(user: User, extracted_text="Python developer resume", skills=None) -> Resume:
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="resume.pdf",
            file_path=f"/tmp/{uuid.uuid4().hex}.pdf",
            extracted_text=extracted_text,
            skills=skills if skills is not None else ["python"],
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        session.expunge(resume)
        return resume
    finally:
        session.close()


def _auth(user: User) -> dict:
    token = create_access_token(user_id=user.id, email=user.email)
    return {"Authorization": f"Bearer {token}"}


def _raw_job(job_id: str, title: str, description: str) -> dict:
    return {
        "id": job_id,
        "title": title,
        "description": description,
        "company": {"display_name": "TestCo"},
        "location": {"display_name": "Delhi"},
        "redirect_url": f"https://jobs.example.test/{job_id}",
        "created": "2026-10-01T00:00:00",
        "contract_time": "full_time",
        "category": {"label": "Engineering"},
    }


# A job whose text yields {python, docker, kubernetes, sql} from the
# real vocabulary extractor.
PYTHON_JOB = _raw_job(
    "IN-PY-1",
    "Senior Python Developer",
    "We are looking for a Python developer experienced with Docker, "
    "Kubernetes and SQL databases.",
)

# A job whose text yields no vocabulary skills at all.
PLAIN_JOB = _raw_job(
    "IN-GEN-1",
    "Team Member",
    "We need a motivated person who communicates well with the team.",
)


def _patch_jobs(monkeypatch, raw_jobs):
    monkeypatch.setattr(skill_gap_api, "fetch_jobs", lambda *a, **k: raw_jobs)


def _gap_path(resume_id: int, job_id: str = "IN-PY-1") -> str:
    return f"/jobs/skill-gap/{resume_id}?job_external_id={job_id}"


def _persist_gap(client, resume_id: int, user: User, job_id: str = "IN-PY-1"):
    return client.post(
        f"/jobs/skill-gap/{resume_id}",
        json={"job_external_id": job_id},
        headers=_auth(user),
    )


# ---------------------------------------------------------------------
# Comparison behaviour
# ---------------------------------------------------------------------


def test_partial_match(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python", "SQL", "Git"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    response = client.get(_gap_path(resume.id), headers=_auth(user))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ok"
    assert body["resume_id"] == resume.id
    assert body["user_id"] == user.id
    assert body["requested_external_id"] == "IN-PY-1"
    assert body["job"] == {
        "external_id": "IN-PY-1",
        "title": "Senior Python Developer",
        "company": "TestCo",
        "location": "Delhi",
        "url": "https://jobs.example.test/IN-PY-1",
    }
    assert body["requirement_source"] == "job_description_skills"
    assert body["methodology"] is not None
    assert body["matched_skills"] == ["python", "sql"]
    assert body["missing_skills"] == ["docker", "kubernetes"]
    assert body["candidate_skills"] == ["Python", "SQL", "Git"]
    assert body["candidate_skill_count"] == 3
    assert body["job_skill_count"] == 4
    assert "3" in body["summary"] and "4" in body["summary"]
    assert body["analysis_id"] is None
    assert body["analyzed_at"] is None
    assert len(body["skill_assessments"]) == 4
    assert body["priority_methodology"]


def test_all_skills_present(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(
        user, ["Python", "Docker", "Kubernetes", "SQL"]
    )
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    body = client.get(_gap_path(resume.id), headers=_auth(user)).json()

    assert body["status"] == "ok"
    assert body["matched_skills"] == sorted(
        ["python", "docker", "kubernetes", "sql"]
    )
    assert body["missing_skills"] == []
    assert "0 are new" in body["summary"]


def test_case_and_spacing_variants_match(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["  PYTHON ", "C#"])
    resume = _seed_resume(
        user, extracted_text="Python and C# developer resume"
    )
    _patch_jobs(
        monkeypatch,
        [
            _raw_job(
                "IN-CS-1",
                "Engineer",
                "You must know C# and work in Python teams.",
            )
        ],
    )

    body = client.get(
        _gap_path(resume.id, "IN-CS-1"), headers=_auth(user)
    ).json()

    assert body["status"] == "ok"
    assert "python" in body["matched_skills"]
    assert "c#" in body["matched_skills"]
    # The stored display name keeps the candidate's spelling.
    assert "  PYTHON " in body["candidate_skills"] or "PYTHON" in (
        name.strip() for name in body["candidate_skills"]
    )


def test_empty_candidate_skill_list(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, [])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    body = client.get(_gap_path(resume.id), headers=_auth(user)).json()

    assert body["status"] == "ok"
    # An empty profile skill list falls back to skills stored on the
    # selected resume rather than discarding that evidence.
    assert body["candidate_skills"] == ["python"]
    assert body["candidate_skill_count"] == 1
    assert body["matched_skills"] == ["python"]
    assert body["missing_skills"] == sorted(
        ["docker", "kubernetes", "sql"]
    )
    assert "Compared 1 skills" in body["summary"]


def test_job_with_no_recognized_skills_is_no_requirements(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PLAIN_JOB])

    body = client.get(_gap_path(resume.id, "IN-GEN-1"), headers=_auth(user)).json()

    assert body["status"] == "no_requirements"
    assert body["job"] is not None
    assert body["job"]["external_id"] == "IN-GEN-1"
    assert body["requirement_source"] == "job_description_skills"
    assert body["methodology"] is not None
    assert body["matched_skills"] == []
    assert body["missing_skills"] == []
    assert body["job_skill_count"] == 0
    assert "no recognized skills" in body["summary"]


def test_job_not_in_current_provider_results_is_unavailable(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    body = client.get(
        _gap_path(resume.id, "IN-GONE"), headers=_auth(user)
    ).json()

    assert body["status"] == "job_unavailable"
    assert body["job"] is None
    assert body["requested_external_id"] == "IN-GONE"
    assert body["requirement_source"] is None
    assert body["methodology"] is None
    assert body["matched_skills"] == []
    assert body["missing_skills"] == []
    assert "could not be verified" in body["summary"]


def test_provider_returns_no_jobs_is_unavailable_not_error(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [])

    body = client.get(_gap_path(resume.id), headers=_auth(user)).json()

    assert body["status"] == "job_unavailable"
    assert body["job"] is None


# ---------------------------------------------------------------------
# Errors: auth, ownership, validation, provider failures
# ---------------------------------------------------------------------


def test_requires_authentication(client, monkeypatch):
    user = _seed_user()
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    response = client.get(_gap_path(resume.id))

    assert response.status_code == 401


def test_foreign_resume_is_404_like_missing(client, monkeypatch):
    owner = _seed_user("Owner")
    other = _seed_user("Other")
    _seed_profile_with_skills(owner, ["Python"])
    resume = _seed_resume(owner)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    response = client.get(_gap_path(resume.id), headers=_auth(other))

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found for this user."


def test_missing_resume_is_404(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    response = client.get(_gap_path(999999), headers=_auth(user))

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found for this user."


def test_resume_without_extracted_text_is_400(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user, extracted_text=None)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    response = client.get(_gap_path(resume.id), headers=_auth(user))

    assert response.status_code == 400
    assert response.json()["detail"] == "Resume does not contain extracted text."


def test_missing_profile_falls_back_to_resume_skills(client, monkeypatch):
    user = _seed_user()
    resume = _seed_resume(user, skills=["python", "sql"])
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    response = client.get(_gap_path(resume.id), headers=_auth(user))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ok"
    assert body["candidate_skills"] == ["python", "sql"]
    assert body["candidate_skill_count"] == 2
    assert body["matched_skills"] == ["python", "sql"]
    assert body["missing_skills"] == ["docker", "kubernetes"]


def test_missing_job_external_id_is_422(client, monkeypatch):
    user = _seed_user()
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    response = client.get(f"/jobs/skill-gap/{resume.id}", headers=_auth(user))

    assert response.status_code == 422


def test_provider_http_error_is_503(client, monkeypatch):
    import requests

    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)

    def _fail(*args, **kwargs):
        raise requests.HTTPError("503 Server Error from Adzuna")

    monkeypatch.setattr(skill_gap_api, "fetch_jobs", _fail)

    response = client.get(_gap_path(resume.id), headers=_auth(user))

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Job provider is unavailable. Please try again later."
    )


def test_provider_connection_error_is_503(client, monkeypatch):
    import requests

    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)

    def _fail(*args, **kwargs):
        raise requests.ConnectionError("adzuna unreachable")

    monkeypatch.setattr(skill_gap_api, "fetch_jobs", _fail)

    response = client.get(_gap_path(resume.id), headers=_auth(user))

    assert response.status_code == 503


def test_missing_provider_credentials_is_503(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)

    def _fail(*args, **kwargs):
        raise ValueError("Adzuna API credentials are missing")

    monkeypatch.setattr(skill_gap_api, "fetch_jobs", _fail)

    response = client.get(_gap_path(resume.id), headers=_auth(user))

    assert response.status_code == 503


# ---------------------------------------------------------------------
# Malformed provider payloads
# ---------------------------------------------------------------------


def test_malformed_provider_entries_are_ignored(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(
        monkeypatch,
        ["garbage-string", 42, None, {"title": "no id field"}, PYTHON_JOB],
    )

    body = client.get(_gap_path(resume.id), headers=_auth(user)).json()

    assert body["status"] == "ok"
    assert body["job"]["external_id"] == "IN-PY-1"


def test_malformed_non_list_provider_payload_is_unavailable(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, {"results": "not-a-list"})

    body = client.get(_gap_path(resume.id), headers=_auth(user)).json()

    assert body["status"] == "job_unavailable"


def test_provider_job_with_null_fields_returns_a_valid_response(client, monkeypatch):
    """Review regression: null (not just missing) string fields on a
    matched job entry must not break the response model with a 500."""

    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(
        monkeypatch,
        [
            {
                "id": "IN-NULL",
                "title": None,
                "description": None,
                "company": None,
                "location": None,
                "redirect_url": None,
                "created": None,
                "contract_time": None,
                "category": None,
            }
        ],
    )

    response = client.get(_gap_path(resume.id, "IN-NULL"), headers=_auth(user))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "no_requirements"
    assert body["job"] == {
        "external_id": "IN-NULL",
        "title": "",
        "company": "",
        "location": "",
        "url": "",
    }
    assert body["matched_skills"] == []
    assert body["missing_skills"] == []


def test_null_redirect_url_keeps_the_analysis_valid(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    job = _raw_job(
        "IN-NOURLE",
        "Senior Python Developer",
        "Experienced with Python, Docker and SQL.",
    )
    job["redirect_url"] = None
    _patch_jobs(monkeypatch, [job])

    body = client.get(
        _gap_path(resume.id, "IN-NOURLE"), headers=_auth(user)
    ).json()

    assert body["status"] == "ok"
    assert body["job"]["url"] == ""
    assert body["job"]["external_id"] == "IN-NOURLE"
    assert body["matched_skills"] == ["python"]
    assert body["missing_skills"] == ["docker", "sql"]


def test_duplicate_external_ids_use_first_entry_deterministically(client, monkeypatch):
    """Review regression: when the provider repeats an id, the first
    entry wins and the result is stable across repeated calls."""

    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(
        monkeypatch,
        [
            _raw_job(
                "IN-DUP",
                "First Copy",
                "Python developer with Docker experience.",
            ),
            _raw_job(
                "IN-DUP",
                "Second Copy",
                "A different posting focused on Java.",
            ),
        ],
    )

    first = client.get(_gap_path(resume.id, "IN-DUP"), headers=_auth(user)).json()
    second = client.get(_gap_path(resume.id, "IN-DUP"), headers=_auth(user)).json()

    assert first["status"] == "ok"
    assert first["job"]["title"] == "First Copy"
    assert first["matched_skills"] == ["python"]
    assert first["missing_skills"] == ["docker"]
    # The second copy's vocabulary skill must never leak into the result.
    assert "java" not in first["matched_skills"]
    assert "java" not in first["missing_skills"]
    assert first == second


# ---------------------------------------------------------------------
# Schema stability
# ---------------------------------------------------------------------


def test_responses_are_not_cached(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    response = client.get(_gap_path(resume.id), headers=_auth(user))

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"


def test_response_has_exactly_the_documented_keys(client, monkeypatch):
    user = _seed_user()
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    body = client.get(_gap_path(resume.id), headers=_auth(user)).json()

    assert set(body) == {
        "status",
        "resume_id",
        "user_id",
        "requested_external_id",
        "job",
        "requirement_source",
        "methodology",
        "matched_skills",
        "missing_skills",
        "underrepresented_skills",
        "skill_assessments",
        "priority_methodology",
        "candidate_skills",
        "candidate_skill_count",
        "job_skill_count",
        "summary",
        "analysis_id",
        "analyzed_at",
    }
    assert set(body["job"]) == {
        "external_id",
        "title",
        "company",
        "location",
        "url",
    }


def test_analysis_is_persisted_upserted_and_history_is_owner_scoped(client, monkeypatch):
    user = _seed_user("History owner")
    other = _seed_user("Other owner")
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])

    first = _persist_gap(client, resume.id, user).json()
    second = _persist_gap(client, resume.id, user).json()
    assert first["analysis_id"] == second["analysis_id"]

    history = client.get(
        f"/jobs/skill-gap/{resume.id}/history", headers=_auth(user)
    )
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["analysis_id"] == first["analysis_id"]
    assert history.headers["cache-control"] == "no-store"

    foreign = client.get(
        f"/jobs/skill-gap/{resume.id}/history", headers=_auth(other)
    )
    assert foreign.status_code == 404


def test_unavailable_provider_result_does_not_replace_saved_analysis(client, monkeypatch):
    user = _seed_user("Stable history")
    _seed_profile_with_skills(user, ["Python"])
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])
    saved = _persist_gap(client, resume.id, user).json()

    _patch_jobs(monkeypatch, [])
    unavailable = _persist_gap(client, resume.id, user).json()
    history = client.get(
        f"/jobs/skill-gap/{resume.id}/history", headers=_auth(user)
    ).json()
    assert unavailable["status"] == "job_unavailable"
    assert unavailable["analysis_id"] is None
    assert len(history) == 1
    assert history[0]["analysis_id"] == saved["analysis_id"]


def test_analysis_post_requires_authentication(client):
    response = client.post(
        "/jobs/skill-gap/1", json={"job_external_id": "IN-PY-1"}
    )
    assert response.status_code == 401


def test_analysis_post_rejects_unknown_client_owned_fields(client, monkeypatch):
    user = _seed_user()
    resume = _seed_resume(user)
    _patch_jobs(monkeypatch, [PYTHON_JOB])
    response = client.post(
        f"/jobs/skill-gap/{resume.id}",
        json={"job_external_id": "IN-PY-1", "user_id": user.id},
        headers=_auth(user),
    )
    assert response.status_code == 422
