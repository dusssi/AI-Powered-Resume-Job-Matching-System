"""API tests for the learning-recommendations endpoint (Phase 4).

Only the learning router is mounted on a throwaway FastAPI app (the
module has no ML or provider imports, so no stubs are needed). JWT auth
is real; no database access occurs on this endpoint.

Covered behaviour: authentication, curated and uncurated skills, empty
input, duplicate normalized skills, request validation (extra fields,
non-strings, blank/oversize names, the 30-skill cap), and the stable
response schema.
"""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.learning import router as learning_router
from backend.app.database.connection import SessionLocal
from backend.app.models import User
from backend.app.services.security import create_access_token


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(learning_router)
    return TestClient(app)


def _seed_user() -> User:
    session = SessionLocal()
    try:
        user = User(
            name="Learning User",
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


def _auth(user: User) -> dict:
    token = create_access_token(user_id=user.id, email=user.email)
    return {"Authorization": f"Bearer {token}"}


def _post(client, user, body):
    return client.post("/learning/recommendations", headers=_auth(user), json=body)


def test_requires_authentication(client):
    response = client.post("/learning/recommendations", json={"skills": []})
    assert response.status_code == 401


def test_curated_and_uncurated_skills(client):
    user = _seed_user()
    response = _post(client, user, {"skills": ["Docker", "Quantum Flux"]})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["skill_count"] == 2
    assert len(body["recommendations"]) == 2

    docker, quantum = body["recommendations"]
    assert docker["skill"] == "Docker"
    assert docker["normalized_skill"] == "docker"
    assert docker["resource"] is not None
    assert docker["resource"]["url"] == "https://docs.docker.com/"
    assert docker["resource"]["type"] == "documentation"
    assert docker["resource"]["provider"]
    assert docker["resource"]["relevance"]
    assert docker["suggestion"] is None

    assert quantum["normalized_skill"] == "quantum flux"
    assert quantum["resource"] is None
    assert quantum["suggestion"] is not None
    assert "Quantum Flux" in quantum["suggestion"]
    assert "http" not in quantum["suggestion"]


def test_empty_skill_list_returns_empty_recommendations(client):
    user = _seed_user()
    response = _post(client, user, {"skills": []})

    assert response.status_code == 200
    body = response.json()
    assert body["skill_count"] == 0
    assert body["recommendations"] == []


def test_duplicate_normalized_skills_are_collapsed(client):
    user = _seed_user()
    response = _post(client, user, {"skills": ["Docker", "docker", " DOCKER "]})

    body = response.json()
    assert body["skill_count"] == 1
    assert body["recommendations"][0]["skill"] == "Docker"
    assert body["recommendations"][0]["normalized_skill"] == "docker"


def test_case_variants_resolve_to_one_resource(client):
    user = _seed_user()
    response = _post(client, user, {"skills": ["Python", "PYTHON", " python "]})

    body = response.json()
    assert body["skill_count"] == 1
    assert body["recommendations"][0]["resource"]["url"] == "https://docs.python.org/"


def test_extra_fields_are_rejected(client):
    user = _seed_user()
    response = _post(client, user, {"skills": ["Docker"], "source": "hacker"})
    assert response.status_code == 422


def test_non_string_skills_are_rejected(client):
    user = _seed_user()
    assert _post(client, user, {"skills": [123]}).status_code == 422
    assert _post(client, user, {"skills": [None]}).status_code == 422


def test_blank_skill_names_are_rejected(client):
    user = _seed_user()
    assert _post(client, user, {"skills": ["  "]}).status_code == 422
    assert _post(client, user, {"skills": ["", "Docker"]}).status_code == 422


def test_oversize_skill_names_are_rejected(client):
    user = _seed_user()
    assert _post(client, user, {"skills": ["x" * 81]}).status_code == 422


def test_skill_cap_is_enforced(client):
    user = _seed_user()
    assert _post(client, user, {"skills": [f"s{i}" for i in range(31)]}).status_code == 422
    assert _post(client, user, {"skills": [f"s{i}" for i in range(30)]}).status_code == 200


def test_response_schema_is_stable(client):
    user = _seed_user()
    response = _post(client, user, {"skills": ["Docker", "Quantum"]})

    body = response.json()
    assert set(body) == {"skill_count", "recommendations"}
    for entry in body["recommendations"]:
        assert set(entry) == {"skill", "normalized_skill", "resource", "suggestion"}
        if entry["resource"] is not None:
            assert set(entry["resource"]) == {
                "title",
                "provider",
                "url",
                "type",
                "relevance",
            }
