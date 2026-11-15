"""Job advert detail endpoint: provenance, caching, fallbacks, authorization.

Adzuna documents its search description as truncated to 500 characters and
publishes no job-by-id details route, so the default behaviour must be an
honestly labelled excerpt rather than invented content.
"""
import uuid

import pytest
import requests
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.matching import router
from backend.app.database.connection import SessionLocal
from backend.app.models.matched_job import MatchedJob
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services import job_details
from backend.app.services.security import create_access_token

app = FastAPI()
app.include_router(router)
client = TestClient(app)

EXCERPT = (
    "We are hiring a backend engineer to own our settlement platform. "
    "You will design APIs, tune PostgreSQL queries and run production "
    "on-call. Experience with Python and FastAPI is required. Nice to "
    "have: payments domain knowledge and exposure to reconciliation \u2026"
)
FULL_TEXT = (
    "<p>We are hiring a backend engineer to own our settlement platform.</p>"
    "<p>Responsibilities:</p>"
    "<ul><li>Design and operate payment APIs in Python</li>"
    "<li>Own PostgreSQL schema migrations and query performance</li>"
    "<li>Run production on-call for a system handling twelve million calls a day</li>"
    "</ul><p>Requirements: six years of backend experience, FastAPI, SQL.</p>"
)
EXTERNAL_ID = "3987216053"


@pytest.fixture(autouse=True)
def _isolated_provider(monkeypatch):
    """No test may inherit a configured provider endpoint or sleep on calls."""
    monkeypatch.delenv("JOB_DETAILS_URL_TEMPLATE", raising=False)
    monkeypatch.setenv("JOB_DETAILS_MIN_INTERVAL_SECONDS", "0")
    job_details.clear_cache()
    yield
    job_details.clear_cache()


class _FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        if self._payload is None:
            raise ValueError("no json body")
        return self._payload


def _user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name=f"{role.title()} {uuid.uuid4().hex[:6]}",
            email=f"{uuid.uuid4().hex}@example.test",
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
    return {
        "Authorization": "Bearer "
        + create_access_token(user_id=user.id, email=user.email)
    }


def _matched_job(user, description=EXCERPT, external_id=EXTERNAL_ID):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename="candidate.pdf",
            file_path="/tmp/private.pdf",
            extracted_text="Backend engineer.",
            skills=["Python"],
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        job = MatchedJob(
            user_id=user.id,
            resume_id=resume.id,
            external_id=external_id,
            title="Backend Engineer",
            company="Example Payments",
            location="Bengaluru, India",
            url=f"https://www.adzuna.in/details/{external_id}",
            category="IT Jobs",
            contract_time="full_time",
            description=description,
            semantic_score=0.81,
            skill_match=0.64,
            hybrid_score=0.74,
            matched_skills=["Python"],
        )
        session.add(job)
        session.commit()
        return resume.id
    finally:
        session.close()


def _get(resume_id, user, external_id=EXTERNAL_ID, **kwargs):
    return client.get(
        f"/jobs/{external_id}/details",
        params={"resume_id": resume_id},
        headers=_headers(user),
        **kwargs,
    )


# --------------------------------------------------------------------------
# Default behaviour: an excerpt, clearly labelled
# --------------------------------------------------------------------------


def test_stored_excerpt_is_returned_and_labelled_as_an_excerpt():
    user = _user()
    resume_id = _matched_job(user)

    response = _get(resume_id, user)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["external_id"] == EXTERNAL_ID
    assert body["title"] == "Backend Engineer"
    assert body["company"] == "Example Payments"
    assert body["description"] == EXCERPT
    assert body["description_source"] == "provider_excerpt"
    assert body["description_complete"] is False
    assert body["excerpt_truncated"] is True
    assert body["provider_details_supported"] is False
    assert body["fallback_reason"] == "provider_details_not_supported"
    assert body["description_characters"] == len(EXCERPT)
    assert response.headers["cache-control"] in (None, "no-store")


def test_short_stored_description_is_not_described_as_truncated():
    user = _user()
    resume_id = _matched_job(user, description="Kotlin developer, 15 LPA, Gurgaon.")

    body = _get(resume_id, user).json()

    assert body["description"] == "Kotlin developer, 15 LPA, Gurgaon."
    assert body["excerpt_truncated"] is False
    assert body["description_complete"] is False


# --------------------------------------------------------------------------
# Configured provider details
# --------------------------------------------------------------------------


def test_configured_provider_description_replaces_the_excerpt_and_is_cached(
    monkeypatch,
):
    monkeypatch.setenv(
        "JOB_DETAILS_URL_TEMPLATE",
        "https://provider.test/v1/jobs/{external_id}",
    )
    calls = {"n": 0}

    def fake_get(url, params=None, timeout=None):
        calls["n"] += 1
        assert url == f"https://provider.test/v1/jobs/{EXTERNAL_ID}"
        return _FakeResponse(payload={"description": FULL_TEXT})

    monkeypatch.setattr(job_details.requests, "get", fake_get)

    user = _user()
    resume_id = _matched_job(user)

    first = _get(resume_id, user).json()
    assert first["description_source"] == "provider_details"
    assert first["description_complete"] is True
    assert first["provider_details_supported"] is True
    assert first["fallback_reason"] is None
    assert first["cached"] is False
    assert "Responsibilities:" in first["description"]
    assert "<p>" not in first["description"]
    assert "Design and operate payment APIs in Python" in first["description"]

    second = _get(resume_id, user).json()
    assert second["cached"] is True
    assert calls["n"] == 1, "a cached advert must not hit the provider twice"


def test_provider_details_shorter_than_the_excerpt_are_rejected(monkeypatch):
    monkeypatch.setenv(
        "JOB_DETAILS_URL_TEMPLATE",
        "https://provider.test/v1/jobs/{external_id}",
    )
    monkeypatch.setattr(
        job_details.requests,
        "get",
        lambda *a, **k: _FakeResponse(payload={"description": "Backend engineer."}),
    )

    user = _user()
    resume_id = _matched_job(user)
    body = _get(resume_id, user).json()

    assert body["description_source"] == "provider_excerpt"
    assert body["description"] == EXCERPT
    assert body["fallback_reason"] == "provider_details_unavailable"


def test_provider_failure_falls_back_to_the_excerpt_without_leaking_details(
    monkeypatch,
):
    monkeypatch.setenv(
        "JOB_DETAILS_URL_TEMPLATE",
        "https://provider.test/ad/{external_id}?app_key=secret-value",
    )

    def boom(*args, **kwargs):
        raise requests.ConnectionError(
            "https://provider.test/ad/x?app_key=secret-value timed out"
        )

    monkeypatch.setattr(job_details.requests, "get", boom)

    user = _user()
    resume_id = _matched_job(user)
    response = _get(resume_id, user)

    assert response.status_code == 200
    body = response.json()
    assert body["description"] == EXCERPT
    assert body["fallback_reason"] == "provider_details_failed"
    assert "secret-value" not in response.text


def test_missing_advert_at_the_provider_is_reported_as_unavailable(monkeypatch):
    monkeypatch.setenv(
        "JOB_DETAILS_URL_TEMPLATE",
        "https://provider.test/v1/jobs/{external_id}",
    )
    monkeypatch.setattr(
        job_details.requests,
        "get",
        lambda *a, **k: _FakeResponse(status_code=404),
    )

    user = _user()
    resume_id = _matched_job(user)
    body = _get(resume_id, user).json()

    assert body["description"] == EXCERPT
    assert body["fallback_reason"] == "provider_details_unavailable"
    assert body["description_complete"] is False


# --------------------------------------------------------------------------
# Authorization and validation
# --------------------------------------------------------------------------


def test_details_require_the_owning_candidate_and_the_matching_context():
    owner = _user()
    resume_id = _matched_job(owner)

    other = _user()
    assert _get(resume_id, other).status_code == 404

    session = SessionLocal()
    try:
        other_resume = Resume(
            user_id=other.id,
            filename="other.pdf",
            file_path="/tmp/other.pdf",
            extracted_text="Other candidate.",
            skills=[],
        )
        session.add(other_resume)
        session.commit()
        other_resume_id = other_resume.id
    finally:
        session.close()

    # Same external id, but not part of this resume's matches.
    assert _get(other_resume_id, owner).status_code == 404

    recruiter = _user(role="recruiter")
    assert _get(resume_id, recruiter).status_code == 403

    anonymous = client.get(
        f"/jobs/{EXTERNAL_ID}/details",
        params={"resume_id": resume_id},
    )
    assert anonymous.status_code == 401


def test_invalid_job_identifiers_are_rejected():
    user = _user()
    resume_id = _matched_job(user)

    assert _get(resume_id, user, external_id="bad id!").status_code == 422
    assert _get(resume_id, user, external_id="a" * 101).status_code == 422
    assert client.get(
        f"/jobs/{EXTERNAL_ID}/details",
        params={"resume_id": 0},
        headers=_headers(user),
    ).status_code == 422


# --------------------------------------------------------------------------
# Service-level helpers
# --------------------------------------------------------------------------


def test_html_is_normalized_into_readable_paragraphs():
    text = job_details.normalize_description_text(FULL_TEXT)

    assert "<" not in text
    assert "Responsibilities:" in text
    assert "Design and operate payment APIs in Python" in text
    assert "\n\n" in text


def test_provider_payload_shapes_are_handled_defensively():
    assert job_details._extract_description({"description": "Direct"}) == "Direct"
    assert job_details._extract_description(
        {"ad": {"description": "Nested"}}
    ) == "Nested"
    assert job_details._extract_description(
        {"results": [{"description": "Listed"}]}
    ) == "Listed"
    assert job_details._extract_description({"unknown": 1}) == ""


def test_truncation_detection_matches_provider_limits():
    assert job_details.looks_truncated("x" * 500) is True
    assert job_details.looks_truncated("An advert that just stops \u2026") is True
    assert job_details.looks_truncated("An advert that stops...") is True
    assert job_details.looks_truncated("A short advert.") is False
    assert job_details.looks_truncated("") is False
