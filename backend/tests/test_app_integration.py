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
from pathlib import Path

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
    # Leadership and languages collections (2026-11-15).
    ("post", "/profile/me/leadership"),
    ("patch", "/profile/me/leadership/{item_id}"),
    ("delete", "/profile/me/leadership/{item_id}"),
    ("post", "/profile/me/languages"),
    ("patch", "/profile/me/languages/{item_id}"),
    ("delete", "/profile/me/languages/{item_id}"),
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

COPILOT_OPERATIONS = {
    ("post", "/copilot/conversations"),
    ("get", "/copilot/conversations"),
    ("get", "/copilot/conversations/{conversation_id}"),
    ("delete", "/copilot/conversations/{conversation_id}"),
    ("post", "/copilot/tools/execute"),
    ("post", "/copilot/chat"),
}
ATS_OPERATIONS = {("post", "/ats/analyze")}
RESUME_VERSION_OPERATIONS = {
    ("post", "/resume-versions/preview"),
    ("get", "/resume-versions"),
    ("post", "/resume-versions"),
    ("put", "/resume-versions/{version_id}"),
    ("delete", "/resume-versions/{version_id}"),
    ("post", "/resume-versions/{version_id}/approve"),
    ("get", "/resume-versions/{version_id}/export/{export_format}"),
    ("get", "/resume-versions/{version_id}/preview.pdf"),
    ("post", "/resume-versions/preview.pdf"),
    ("post", "/resume-versions/analyze-jd"),
    ("post", "/resume-versions/skill-gap"),
    ("get", "/resume-versions/evidence"),
    ("post", "/resume-versions/{version_id}/restore"),
}
APPLICATION_OPERATIONS = {
    ("get", "/applications/available-jobs"),
    ("get", "/applications"),
    ("post", "/applications"),
    ("patch", "/applications/{application_id}"),
    ("get", "/recruiter/applications"),
    ("patch", "/recruiter/applications/{application_id}"),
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


def _seed_user(name="Integration User", role="candidate"):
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
            role=role,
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


def test_repository_root_package_imports_resolve():
    """Exercise modules previously using incompatible absolute imports."""
    from backend.app.jobs import job_embeddings, live_job_index, live_job_search, query_builder

    assert callable(job_embeddings.generate_job_embedding)
    assert callable(live_job_index.build_live_job_index)
    assert callable(live_job_search.rank_live_jobs)
    assert callable(query_builder.build_job_query)


def test_hybrid_score_preserves_weights_for_signed_semantic_similarity():
    from backend.app.ai.matching_service import calculate_hybrid_score

    assert abs(calculate_hybrid_score(-0.4, 0.5) - (-0.13)) < 1e-12
    assert calculate_hybrid_score(1.0, 1.0) == 1.0


def test_sentence_transformer_is_loaded_lazily_and_cached(monkeypatch):
    from backend.app.ai import embedding_service

    calls = []

    class Encoder:
        def encode(self, text, normalize_embeddings=True):
            return _Vector([0.25, 0.5])

    class _Vector(list):
        def tolist(self):
            return list(self)

    def load_model(model_name):
        calls.append(model_name)
        return Encoder()

    monkeypatch.setattr(embedding_service, "SentenceTransformer", load_model)
    monkeypatch.setattr(embedding_service, "_model", None)
    assert calls == []
    assert embedding_service.generate_embedding("first") == [0.25, 0.5]
    assert embedding_service.generate_embedding("second") == [0.25, 0.5]
    assert calls == [embedding_service.MODEL_NAME]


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


def test_career_copilot_routes_are_registered_on_the_real_app():
    operations = _registered_operations()
    missing = COPILOT_OPERATIONS - operations

    assert not missing, f"Career Copilot routes missing: {sorted(missing)}"


def test_ats_route_is_registered_on_the_real_app():
    assert ATS_OPERATIONS <= _registered_operations()


def test_resume_version_workflow_routes_are_registered_on_the_real_app():
    assert RESUME_VERSION_OPERATIONS <= _registered_operations()


def test_candidate_and_recruiter_application_routes_are_registered():
    assert APPLICATION_OPERATIONS <= _registered_operations()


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

    # 17 PR 2A operations + 6 leadership/language operations + 7 PR 2B skill operations.
    assert profile_operations == (
        EXPECTED_PROFILE_OPERATIONS | PR_2B_SKILL_OPERATIONS
    )
    assert len(profile_operations) == 30
    assert len(profile_paths) == 19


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


def test_candidate_endpoints_reject_recruiters():
    recruiter = _seed_user(role="recruiter")
    headers = _auth_headers(recruiter)

    assert client.get("/profile/options", headers=headers).status_code == 403
    assert client.get("/resumes/my", headers=headers).status_code == 403
    assert client.get("/jobs/match/1", headers=headers).status_code == 403
    assert client.post(
        "/learning/recommendations",
        headers=headers,
        json={"skills": ["Python"]},
    ).status_code == 403


def test_resume_review_is_private_and_not_cacheable():
    from backend.app.models import Resume

    owner = _seed_user()
    other_user = _seed_user()
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=owner.id,
            filename="candidate.docx",
            file_path="/tmp/not-a-real-file.docx",
            extracted_text="Source text that belongs to the candidate.",
            skills=["Python", "SQL"],
        )
        session.add(resume)
        session.commit()
        resume_id = resume.id
    finally:
        session.close()

    response = client.get(
        f"/resumes/{resume_id}/review",
        headers=_auth_headers(owner),
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["extracted_text"] == (
        "Source text that belongs to the candidate."
    )
    assert response.json()["is_generated"] is False

    forbidden = client.get(
        f"/resumes/{resume_id}/review",
        headers=_auth_headers(other_user),
    )
    assert forbidden.status_code == 404


def test_upload_docx_extracts_text_and_saves_owned_resume(
    monkeypatch, tmp_path
):
    import io
    import zipfile

    from backend.app.api import resume as resume_api
    from backend.app.models import Resume

    monkeypatch.setattr(resume_api, "UPLOAD_DIR", tmp_path)
    user = _seed_user()
    document_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
      <w:body>
        <w:p><w:r><w:t>Experienced in Python and SQL.</w:t></w:r></w:p>
      </w:body>
    </w:document>"""
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as docx:
        docx.writestr("word/document.xml", document_xml)

    response = client.post(
        "/resumes/upload",
        headers=_auth_headers(user),
        files={
            "file": (
                "candidate.docx",
                archive.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["filename"] == "candidate.docx"
    assert response.json()["skills"] == ["python", "sql"]
    session = SessionLocal()
    stored_path = None
    try:
        resume = session.get(Resume, response.json()["resume_id"])
        assert resume is not None
        stored_path = Path(resume.file_path)
        assert resume.extracted_text == "Experienced in Python and SQL."
        assert stored_path.suffix == ".docx"
        session.delete(resume)
        session.commit()
    finally:
        session.close()
        if stored_path is not None:
            stored_path.unlink(missing_ok=True)


def test_invalid_docx_upload_is_rejected_without_leaving_a_file(
    monkeypatch, tmp_path
):
    from backend.app.api import resume as resume_api

    monkeypatch.setattr(resume_api, "UPLOAD_DIR", tmp_path)
    user = _seed_user()
    response = client.post(
        "/resumes/upload",
        headers=_auth_headers(user),
        files={
            "file": (
                "broken.docx",
                b"not a zip file",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded DOCX is invalid or corrupt."
    assert list(tmp_path.iterdir()) == []


def test_pdf_upload_keeps_using_pdf_text_extraction(monkeypatch, tmp_path):
    from backend.app.api import resume as resume_api
    from backend.app.models import Resume

    class Page:
        def get_text(self):
            return "Experienced Python developer."

    class Document:
        def __iter__(self):
            return iter([Page()])

        def close(self):
            pass

    monkeypatch.setattr(resume_api, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(
        resume_api.pymupdf,
        "open",
        lambda **_kwargs: Document(),
    )
    user = _seed_user()
    response = client.post(
        "/resumes/upload",
        headers=_auth_headers(user),
        files={
            "file": (
                "candidate.pdf",
                b"%PDF-1.7 test content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["filename"] == "candidate.pdf"
    assert response.json()["skills"] == ["python"]
    session = SessionLocal()
    stored_path = None
    try:
        resume = session.get(Resume, response.json()["resume_id"])
        assert resume is not None
        stored_path = Path(resume.file_path)
        assert stored_path.is_file()
        assert resume.extracted_text == "Experienced Python developer."
        session.delete(resume)
        session.commit()
    finally:
        session.close()
        if stored_path is not None:
            stored_path.unlink(missing_ok=True)
    assert list(tmp_path.iterdir()) == []


# --- Phase 3 frontend-shaped requests against the genuine app ---------------


def test_phase3_basics_and_preferences_replacement_payloads_on_real_app():
    user = _seed_user()
    headers = _auth_headers(user)

    options = client.get("/profile/options", headers=headers)
    assert options.status_code == 200
    assert "technology" in options.json()["domains"]
    assert options.json()["limits"]["max_preferred_locations"] == 10
    assert client.get("/profile/me", headers=headers).json() == {
        "detail": "Profile not found."
    }

    # The frontend sends every PUT key. Omitted/empty fields must not be
    # filled by the browser from response-only data such as completeness.
    basics = {
        "headline": "Engineer",
        "professional_summary": "I build useful tools.",
        "current_city": "Panipat",
        "current_state": "Haryana",
        "current_country": "India",
        "phone": None,
        "linkedin_url": None,
        "portfolio_url": None,
        "github_url": None,
        "experience_level": "mid",
        "total_experience_years": 3.5,
    }
    created = client.put("/profile/me", headers=headers, json=basics)
    assert created.status_code == 200, created.text
    assert created.json()["headline"] == "Engineer"
    assert created.json()["completeness"]["percent"] <= 83

    preferences = {
        "preferred_domains": ["technology"],
        "preferred_roles": ["Software Engineer"],
        "preferred_locations": [
            {"city": "Panipat", "state": "Haryana", "country": "India"}
        ],
        "preferred_work_modes": ["remote"],
        "open_to_relocation": True,
        "career_goals": "Find a role building useful tools.",
    }
    saved = client.put("/profile/me/preferences", headers=headers, json=preferences)
    assert saved.status_code == 200, saved.text
    assert saved.json()["preferred_locations"] == preferences["preferred_locations"]
    assert saved.json()["preferred_roles"] == ["Software Engineer"]
    assert saved.json()["headline"] == "Engineer"
    assert saved.json()["completeness"] == client.get(
        "/profile/me", headers=headers
    ).json()["completeness"]

    cleared = client.put(
        "/profile/me/preferences", headers=headers,
        json={
            "preferred_domains": [], "preferred_roles": [],
            "preferred_locations": [], "preferred_work_modes": [],
            "open_to_relocation": False, "career_goals": None,
        },
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["preferred_roles"] == []
    assert cleared.json()["preferred_locations"] == []
    assert cleared.json()["headline"] == "Engineer"
    assert client.get("/profile/me/preferences", headers=headers).json() == (
        cleared.json()
    )


def test_phase3_collection_crud_payloads_on_real_app():
    user = _seed_user()
    headers = _auth_headers(user)
    cases = [
        (
            "education",
            {
                "institution": "North University", "degree": None,
                "field_of_study": None, "start_date": None, "end_date": None,
                "is_ongoing": False, "grade": None, "description": None,
                "sort_order": 0,
            },
            {"degree": "M.Tech"}, "degree", "M.Tech",
        ),
        (
            "experience",
            {
                "employment_type": "full_time", "company": "Acme",
                "title": "Engineer", "location": None, "work_mode": "remote",
                "start_date": "2023-01-01", "end_date": None,
                "is_current": True, "description": None, "sort_order": 0,
            },
            {"description": "Built reliable tools."},
            "description", "Built reliable tools.",
        ),
        (
            "projects",
            {
                "name": "Search Tool", "role": None, "description": None,
                "url": "https://example.test/search", "start_date": None,
                "end_date": None, "skills": ["Python", "SQL"],
                "sort_order": 0,
            },
            {"role": "Lead"}, "role", "Lead",
        ),
        (
            "certifications",
            {
                "name": "Cloud Certified", "issuing_organization": None,
                "issue_date": "2025-01-01", "expiry_date": None,
                "credential_id": None, "credential_url": None,
            },
            {"issuing_organization": "Acme"},
            "issuing_organization", "Acme",
        ),
    ]

    for collection, body, patch, edited_field, edited_value in cases:
        path = f"/profile/me/{collection}"
        created = client.post(path, headers=headers, json=body)
        assert created.status_code == 201, (collection, created.text)
        item_id = created.json()["id"]
        current = client.get("/profile/me", headers=headers)
        assert current.status_code == 200
        assert current.json()[collection][0]["id"] == item_id
        assert "completeness" in current.json()

        updated = client.patch(
            f"{path}/{item_id}", headers=headers, json=patch
        )
        assert updated.status_code == 200, (collection, updated.text)
        assert updated.json()[edited_field] == edited_value
        assert client.get("/profile/me", headers=headers).json()[
            collection
        ][0][edited_field] == edited_value

        deleted = client.delete(f"{path}/{item_id}", headers=headers)
        assert deleted.status_code == 204, (collection, deleted.text)
        assert client.get("/profile/me", headers=headers).json()[collection] == []


def test_phase3_resume_suggestions_are_read_only_until_explicit_confirmation():
    from backend.app.models import Resume

    user = _seed_user()
    headers = _auth_headers(user)
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="candidate.pdf",
            file_path="/tmp/not-a-real-file.pdf",
            extracted_text="Python SQL Docker",
            skills=["Python", "SQL", "Docker"],
        )
        session.add(resume)
        session.commit()
        resume_id = resume.id
    finally:
        session.close()

    history = client.get("/resumes/my", headers=headers)
    assert history.status_code == 200
    assert history.json()["resumes"][0]["resume_id"] == resume_id

    manual = client.post(
        "/profile/me/skills", headers=headers,
        json={"name": "Python", "category": "technical", "proficiency": None},
    )
    assert manual.status_code == 201, manual.text
    assert manual.json()["source"] == "candidate"
    assert manual.json()["source_resume_id"] is None
    duplicate = client.post(
        "/profile/me/skills", headers=headers, json={"name": " python "}
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "This skill already exists in your profile."

    before = client.get("/profile/me", headers=headers).json()
    suggestions = client.get(
        f"/profile/me/skill-suggestions?resume_id={resume_id}", headers=headers
    )
    assert suggestions.status_code == 200, suggestions.text
    assert suggestions.json() == [
        {"name": "SQL", "category": "technical", "source": "resume", "resume_id": resume_id},
        {"name": "Docker", "category": "technical", "source": "resume", "resume_id": resume_id},
    ]
    assert client.get("/profile/me", headers=headers).json() == before
    assert len(client.get("/profile/me/skills", headers=headers).json()) == 1

    confirmed = client.post(
        "/profile/me/skills/from-resume", headers=headers,
        json={"resume_id": resume_id, "skills": ["SQL", "Docker"], "category": "technical"},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert [row["name"] for row in confirmed.json()] == ["SQL", "Docker"]
    assert all(row["source"] == "resume_confirmed" for row in confirmed.json())
    assert all(row["source_resume_id"] == resume_id for row in confirmed.json())
    after = client.get("/profile/me", headers=headers).json()
    assert len(after["skills"]) == 3
    assert after["completeness"]["percent"] <= 83
    assert client.get(
        f"/profile/me/skill-suggestions?resume_id={resume_id}", headers=headers
    ).json() == []
    assert client.post(
        "/profile/me/skills", headers=headers,
        json={"name": "Invented", "source": "resume_confirmed"},
    ).status_code == 422


# --- Matching endpoint: provider-error logging (security regression) --------


def test_provider_request_error_does_not_log_provider_credentials(
    monkeypatch, caplog
):
    """Security regression for the matching endpoint.

    ``fetch_jobs`` calls ``response.raise_for_status()``, whose
    ``requests.HTTPError`` embeds the full provider URL -- and that
    URL's query string carries ``ADZUNA_APP_ID`` / ``ADZUNA_APP_KEY``.
    The endpoint must keep returning its generic 500 without letting
    the URL, the credentials, or any exception detail into the logs.
    Before the fix, ``logger.exception`` wrote the traceback (including
    the exception string with the credentialed URL) to the log.
    """

    import logging

    import requests

    from backend.app.models import Resume

    user = _seed_user()
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="candidate.pdf",
            file_path="/tmp/not-a-real-file.pdf",
            extracted_text="Python SQL Docker",
            skills=["Python", "SQL", "Docker"],
        )
        session.add(resume)
        session.commit()
        resume_id = resume.id
    finally:
        session.close()

    def _raise_http_error(*args, **kwargs):
        raise requests.HTTPError(
            "401 Client Error: Unauthorized for url: "
            "https://api.adzuna.com/v1/api/jobs/in/search/1"
            "?app_id=SUPERSECRET_ID&app_key=SUPERSECRET_KEY"
        )

    monkeypatch.setattr(
        "backend.app.api.matching.rank_live_jobs",
        _raise_http_error,
    )

    with caplog.at_level(logging.DEBUG, logger="backend.app.api.matching"):
        response = client.get(
            f"/jobs/match/{resume_id}",
            headers=_auth_headers(user),
        )

    # Existing behaviour preserved: generic 500, no internals in the body.
    assert response.status_code == 500
    assert (
        response.json()["detail"]
        == "Job matching failed. Please try again later."
    )
    assert "SUPERSECRET" not in response.text

    # The captured log output must contain none of the provider's
    # URL, query string, or credentials -- not even in a traceback.
    assert "SUPERSECRET" not in caplog.text
    assert "api.adzuna.com" not in caplog.text
    assert "app_id" not in caplog.text
    assert "app_key" not in caplog.text
    assert "for url" not in caplog.text
