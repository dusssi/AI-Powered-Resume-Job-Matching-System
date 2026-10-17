"""Integration tests against the REAL FastAPI application.

``test_profile_api.py`` mounts only the profile router on a throwaway
FastAPI app so the scoped suite never imports the ML stack. That is the
right unit-level choice, but it cannot detect a wiring regression such
as a router that is imported yet never passed to ``app.include_router``.

These tests import the genuine ``backend.app.main`` application and
assert on the routes that are *actually registered*, then exercise
representative authenticated profile endpoints end-to-end (real HTTP
routing, real JWT dependency, real database session).

The real application imports the resume and matching routers at module
load, which in turn import spaCy / SentenceTransformers / FAISS /
PyMuPDF / numpy / requests. To keep this suite runnable without the
heavyweight ML stack -- consistent with the rest of the test suite --
those *optional* dependencies are stubbed **only when they are not
already importable**. In a full development environment the real
libraries are used unchanged. The stubs never fake the behaviour under
test here (routing, authentication, persistence), which is exactly what
this module verifies.
"""

import sys
import types
import uuid

from fastapi.testclient import TestClient


def _ensure_module(name, **attrs):
    """Return the real module if importable, else register a stub."""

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


# --- Conditional stubs for optional heavyweight / external deps ----------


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
from backend.app.main import app  # noqa: E402
from backend.app.database.connection import SessionLocal  # noqa: E402
from backend.app.models.user import User  # noqa: E402
from backend.app.services.security import create_access_token  # noqa: E402


client = TestClient(app)


# Expected route contracts ---------------------------------------------------

# The approved PR 2A contract: exactly 17 method+path operations.
EXPECTED_PROFILE_OPERATIONS = {
    ("get", "/profile/options"),
    ("get", "/profile/me"),
    ("put", "/profile/me"),
    ("get", "/profile/me/preferences"),
    ("put", "/profile/me/preferences"),
    ("post", "/profile/me/education"),
    ("patch", "/profile/me/education/{item_id}"),
    ("delete", "/profile/me/education/{item_id}"),
    ("post", "/profile/me/experience"),
    ("patch", "/profile/me/experience/{item_id}"),
    ("delete", "/profile/me/experience/{item_id}"),
    ("post", "/profile/me/projects"),
    ("patch", "/profile/me/projects/{item_id}"),
    ("delete", "/profile/me/projects/{item_id}"),
    ("post", "/profile/me/certifications"),
    ("patch", "/profile/me/certifications/{item_id}"),
    ("delete", "/profile/me/certifications/{item_id}"),
}

# The pre-existing MVP surface that must keep working after integration.
EXPECTED_MVP_OPERATIONS = {
    ("get", "/"),
    ("post", "/auth/register"),
    ("post", "/auth/login"),
    ("post", "/resumes/upload"),
    ("get", "/resumes/my"),
    ("get", "/resumes/{resume_id}"),
    ("get", "/jobs/match/{resume_id}"),
}

# The seven PR 2B skill operations added by the approved contract.
PR_2B_SKILL_OPERATIONS = {
    ("get", "/profile/me/skills"),
    ("post", "/profile/me/skills"),
    ("get", "/profile/me/skills/{item_id}"),
    ("patch", "/profile/me/skills/{item_id}"),
    ("delete", "/profile/me/skills/{item_id}"),
    ("get", "/profile/me/skill-suggestions"),
    ("post", "/profile/me/skills/from-resume"),
}


def _registered_operations():
    """Return the set of (method, path) pairs the real app exposes."""

    spec = app.openapi()
    operations = set()

    for path, methods in spec["paths"].items():
        for method in methods:
            operations.add((method.lower(), path))

    return operations


# --- Seed helpers -----------------------------------------------------------


def _seed_user(name="Integration User"):
    """Create a committed user in an isolated, promptly closed session.

    The session is closed before returning so no read transaction is
    held open against the file-based SQLite database while the
    TestClient's worker threads perform writes.
    """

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


def _auth_headers(user):
    token = create_access_token(user_id=user.id, email=user.email)
    return {"Authorization": f"Bearer {token}"}


# --- Router registration regressions ---------------------------------------


def test_all_seventeen_profile_routes_are_registered():
    operations = _registered_operations()
    missing = EXPECTED_PROFILE_OPERATIONS - operations

    assert not missing, (
        "Profile routes missing from the real application: "
        f"{sorted(missing)}"
    )


def test_existing_mvp_routes_are_still_registered():
    operations = _registered_operations()
    missing = EXPECTED_MVP_OPERATIONS - operations

    assert not missing, (
        "Pre-existing MVP routes missing from the real application: "
        f"{sorted(missing)}"
    )


def test_pr_2b_skill_routes_are_registered():
    operations = _registered_operations()
    missing = PR_2B_SKILL_OPERATIONS - operations

    assert not missing, (
        "PR 2B skill routes missing from the real application: "
        f"{sorted(missing)}"
    )


def test_profile_surface_matches_the_approved_contract_exactly():
    operations = _registered_operations()
    profile_operations = {
        operation
        for operation in operations
        if operation[1].startswith("/profile")
    }
    profile_paths = {path for _method, path in profile_operations}

    # 17 PR 2A operations + 7 PR 2B skill operations.
    assert profile_operations == (
        EXPECTED_PROFILE_OPERATIONS | PR_2B_SKILL_OPERATIONS
    )
    assert len(profile_operations) == 24
    assert len(profile_paths) == 15


# --- Representative authenticated profile behaviour ------------------------


def test_profile_endpoints_require_authentication():
    # A registered route runs its auth dependency and returns 401.
    # An unregistered route would instead return FastAPI's 404.
    assert client.get("/profile/me").status_code == 401
    assert client.get("/profile/me/preferences").status_code == 401
    assert client.get("/profile/options").status_code == 401


def test_get_profile_returns_profile_not_found_for_new_user():
    user = _seed_user()

    response = client.get("/profile/me", headers=_auth_headers(user))

    assert response.status_code == 404
    assert response.json()["detail"] == "Profile not found."


def test_put_then_get_profile_round_trip_with_completeness():
    user = _seed_user()
    headers = _auth_headers(user)

    created = client.put(
        "/profile/me",
        headers=headers,
        json={"headline": "Integration Test Engineer"},
    )

    assert created.status_code == 200, created.text
    assert created.json()["headline"] == "Integration Test Engineer"
    assert created.json()["user_id"] == user.id
    assert "completeness" in created.json()

    fetched = client.get("/profile/me", headers=headers)

    assert fetched.status_code == 200
    assert fetched.json()["headline"] == "Integration Test Engineer"


def test_create_education_via_real_app():
    user = _seed_user()
    headers = _auth_headers(user)

    client.put("/profile/me", headers=headers, json={"headline": "X"})

    response = client.post(
        "/profile/me/education",
        headers=headers,
        json={"institution": "Integration University", "degree": "B.Tech"},
    )

    assert response.status_code == 201, response.text
    assert response.json()["institution"] == "Integration University"


def test_profile_responses_are_not_cached():
    user = _seed_user()
    headers = _auth_headers(user)

    client.put("/profile/me", headers=headers, json={"headline": "X"})

    response = client.get("/profile/me", headers=headers)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
