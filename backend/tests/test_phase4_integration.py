"""Phase 4 integration tests against the REAL FastAPI application.

Same technique as ``test_app_integration.py``: import the genuine
``backend.app.main`` application (with the optional heavyweight ML /
external dependencies conditionally stubbed *only when not
importable*), then assert on the routes that are actually registered
and exercise the new Phase 4 endpoints end-to-end -- real HTTP routing,
real JWT dependency, real database session, real skill extraction.
Only the Adzuna provider call (``fetch_jobs``) is monkeypatched.

These tests verify:
* the real application registers the two new Phase 4 routes;
* both routes enforce authentication;
* the full skill-gap flow works through the genuine app (ownership,
  profile skills, provider grounding, stable contract);
* the learning-recommendations flow consumes the gap's missing skills;
* the pre-existing MVP / profile routes are still registered.
"""

import sys
import types
import uuid

import pytest
from fastapi.testclient import TestClient


# --- Conditional stubs for optional heavyweight / external deps ----------
# (Mirrors the stub block in test_app_integration.py; the real
# libraries are used unchanged when already importable.)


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

_st_util = types.ModuleType("sentence_transformers.util")
_st_util.cos_sim = lambda a, b: [[1.0]]


class _FakeEncoder:
    def encode(self, text, normalize_embeddings=True):
        return [0.0] * 384


_ensure_module(
    "sentence_transformers",
    SentenceTransformer=lambda *args, **kwargs: _FakeEncoder(),
    util=_st_util,
)
sys.modules.setdefault("sentence_transformers.util", _st_util)


class _FakeFAISSIndex:
    ntotal = 0

    def add(self, vectors):
        pass

    def search(self, query, top_k):
        return ([], [[]])


_ensure_module("faiss", IndexFlatIP=lambda *args, **kwargs: _FakeFAISSIndex())

_ensure_module(
    "numpy",
    array=lambda obj, dtype=None: obj,
    asarray=lambda obj, dtype=None: obj,
    float32="float32",
)

_ensure_module(
    "pymupdf",
    open=lambda *args, **kwargs: (_ for _ in ()).throw(
        RuntimeError("PyMuPDF is stubbed in tests")
    ),
)


class _FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"results": []}


_ensure_module("requests", get=lambda *args, **kwargs: _FakeResponse())


# Import the genuine application *after* optional dependencies are ready.
import backend.app.api.skill_gap as skill_gap_api  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.database.connection import SessionLocal  # noqa: E402
from backend.app.models import (  # noqa: E402
    CandidateProfile,
    ProfileSkill,
    Resume,
    User,
)
from backend.app.services.security import create_access_token  # noqa: E402

client = TestClient(app)


def _registered_operations():
    spec = app.openapi()
    operations = set()
    for path, methods in spec["paths"].items():
        for method in methods:
            operations.add((method.lower(), path))
    return operations


def _seed_candidate(skills):
    """Create a committed user with a profile, skills and one resume."""

    session = SessionLocal()
    try:
        user = User(
            name="Phase4 User",
            email=f"user-{uuid.uuid4().hex}@example.test",
            password_hash="not-a-real-hash",
        )
        session.add(user)
        session.flush()

        profile = CandidateProfile(user_id=user.id)
        session.add(profile)
        session.flush()

        for name in skills:
            session.add(
                ProfileSkill(
                    profile_id=profile.id,
                    name=name,
                    category="technical",
                    source="candidate",
                )
            )

        resume = Resume(
            user_id=user.id,
            filename="candidate.pdf",
            file_path=f"/tmp/{uuid.uuid4().hex}.pdf",
            extracted_text="Python developer resume",
            skills=["python"],
        )
        session.add(resume)
        session.commit()
        session.refresh(user)
        session.refresh(resume)
        return user, resume
    finally:
        session.close()


def _auth(user: User) -> dict:
    token = create_access_token(user_id=user.id, email=user.email)
    return {"Authorization": f"Bearer {token}"}


PYTHON_JOB = {
    "id": "IN-PY-1",
    "title": "Senior Python Developer",
    "description": (
        "We are looking for a Python developer experienced with Docker, "
        "Kubernetes and SQL databases."
    ),
    "company": {"display_name": "TestCo"},
    "location": {"display_name": "Delhi"},
    "redirect_url": "https://jobs.example.test/IN-PY-1",
    "created": "2026-10-01T00:00:00",
    "contract_time": "full_time",
    "category": {"label": "Engineering"},
}


# --- Route registration --------------------------------------------------


def test_phase4_skill_gap_route_is_registered_on_real_app():
    operations = _registered_operations()
    assert ("get", "/jobs/skill-gap/{resume_id}") in operations


def test_phase4_learning_route_is_registered_on_real_app():
    operations = _registered_operations()
    assert ("post", "/learning/recommendations") in operations


def test_pre_existing_routes_still_registered_after_phase4():
    operations = _registered_operations()
    expected = {
        ("get", "/"),
        ("post", "/auth/register"),
        ("post", "/auth/login"),
        ("post", "/resumes/upload"),
        ("get", "/resumes/my"),
        ("get", "/resumes/{resume_id}"),
        ("get", "/jobs/match/{resume_id}"),
        ("get", "/profile/me"),
        ("get", "/profile/me/skills"),
        ("post", "/profile/me/skills"),
    }
    missing = expected - operations
    assert not missing, f"Pre-existing routes missing: {sorted(missing)}"


# --- Authentication on the real app --------------------------------------


def test_phase4_routes_require_authentication_on_real_app():
    assert client.get("/jobs/skill-gap/1?job_external_id=IN-X").status_code == 401
    assert (
        client.post("/learning/recommendations", json={"skills": []}).status_code
        == 401
    )


# --- End-to-end flows through the genuine application ---------------------


def test_skill_gap_end_to_end_on_real_app(monkeypatch):
    user, resume = _seed_candidate(["Python", "SQL", "Git"])
    headers = _auth(user)
    monkeypatch.setattr(
        skill_gap_api, "fetch_jobs", lambda *a, **k: [PYTHON_JOB]
    )

    gap = client.get(
        f"/jobs/skill-gap/{resume.id}?job_external_id=IN-PY-1", headers=headers
    )

    assert gap.status_code == 200, gap.text
    body = gap.json()
    assert body["status"] == "ok"
    assert body["job"]["external_id"] == "IN-PY-1"
    assert body["matched_skills"] == ["python", "sql"]
    assert body["missing_skills"] == ["docker", "kubernetes"]
    assert body["candidate_skill_count"] == 3
    assert body["job_skill_count"] == 4

    # The gap's missing skills feed the recommendations endpoint.
    recs = client.post(
        "/learning/recommendations",
        headers=headers,
        json={"skills": body["missing_skills"]},
    )

    # The gap response lists the caller's profile skills: never cached.
    assert gap.headers["cache-control"] == "no-store"

    assert recs.status_code == 200, recs.text
    recs_body = recs.json()
    assert recs_body["skill_count"] == 2
    by_skill = {entry["normalized_skill"]: entry for entry in recs_body["recommendations"]}
    assert by_skill["docker"]["resource"]["url"] == "https://docs.docker.com/"
    assert by_skill["kubernetes"]["resource"]["url"] == "https://kubernetes.io/docs/"


def test_skill_gap_foreign_resume_still_404_on_real_app(monkeypatch):
    owner, _resume = _seed_candidate(["Python"])
    other, _other_resume = _seed_candidate([])
    monkeypatch.setattr(
        skill_gap_api, "fetch_jobs", lambda *a, **k: [PYTHON_JOB]
    )

    # owner's resume, other user's token.
    response = client.get(
        f"/jobs/skill-gap/{_resume.id}?job_external_id=IN-PY-1",
        headers=_auth(other),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found for this user."


def test_recommendations_unknown_skill_falls_back_without_link(monkeypatch):
    user, _resume = _seed_candidate([])
    headers = _auth(user)

    response = client.post(
        "/learning/recommendations",
        headers=headers,
        json={"skills": ["Docker", "Quantum Flux"]},
    )

    assert response.status_code == 200
    body = response.json()
    by_skill = {entry["normalized_skill"]: entry for entry in body["recommendations"]}
    assert by_skill["docker"]["resource"] is not None
    assert by_skill["quantum flux"]["resource"] is None
    assert by_skill["quantum flux"]["suggestion"] is not None
    assert "http" not in by_skill["quantum flux"]["suggestion"]
