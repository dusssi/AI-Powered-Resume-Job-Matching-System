"""API tests for candidate learning-progress persistence (FR-11).

Only the learning-progress router is mounted. It has no ML
or provider imports, so no stubs are required. Covers
candidate-only authorization, catalogue integrity (only
curated resources can be saved; metadata is never taken
from the client), the honest status lifecycle, upsert
behaviour and ownership isolation.
"""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.api.learning_progress import router
from backend.app.data.learning_resources import CURATED_RESOURCES
from backend.app.database.connection import SessionLocal
from backend.app.models.learning import LearningItem
from backend.app.models.user import User
from backend.app.services.security import create_access_token


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _seed_user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="Learner",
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


def _auth(user):
    token = create_access_token(
        user_id=user.id, email=user.email, role=user.role
    )
    return {"Authorization": f"Bearer {token}"}


def test_requires_authentication(client):
    assert client.get("/learning/items").status_code == 401
    assert client.post(
        "/learning/items", json={"skill": "Docker"}
    ).status_code == 401


def test_recruiter_is_forbidden(client):
    recruiter = _seed_user(role="recruiter")
    response = client.post(
        "/learning/items",
        headers=_auth(recruiter),
        json={"skill": "Docker"},
    )
    assert response.status_code == 403


def test_save_curated_resource_persists_catalogue_metadata(client):
    user = _seed_user()
    resource = CURATED_RESOURCES["docker"]

    response = client.post(
        "/learning/items",
        headers=_auth(user),
        json={"skill": "Docker"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    # Metadata always comes from the curated catalogue.
    assert body["resource_title"] == resource["title"]
    assert body["resource_url"] == resource["url"]
    assert body["resource_provider"] == resource["provider"]
    assert body["resource_type"] == resource["type"]
    assert body["status"] == "saved"
    assert body["normalized_skill"] == "docker"


def test_client_cannot_inject_resource_metadata(client):
    user = _seed_user()

    # Fabricated metadata fields are rejected outright.
    response = client.post(
        "/learning/items",
        headers=_auth(user),
        json={
            "skill": "Docker",
            "resource_title": "Fake Course",
            "resource_url": "https://evil.example",
        },
    )

    assert response.status_code == 422


def test_uncurated_skill_cannot_be_saved(client):
    user = _seed_user()
    response = client.post(
        "/learning/items",
        headers=_auth(user),
        json={"skill": "Quantum Flux"},
    )
    assert response.status_code == 404


def test_empty_skill_is_rejected(client):
    user = _seed_user()
    response = client.post(
        "/learning/items",
        headers=_auth(user),
        json={"skill": "   "},
    )
    assert response.status_code == 422


def test_saving_twice_upserts_not_duplicates(client):
    user = _seed_user()
    headers = _auth(user)

    first = client.post(
        "/learning/items", headers=headers, json={"skill": "Docker"}
    )
    second = client.post(
        "/learning/items", headers=headers, json={"skill": "Docker"}
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]

    session = SessionLocal()
    try:
        count = session.query(LearningItem).count()
    finally:
        session.close()

    assert count == 1


def test_status_lifecycle_persists(client):
    user = _seed_user()
    headers = _auth(user)

    created = client.post(
        "/learning/items", headers=headers, json={"skill": "Docker"}
    )
    item_id = created.json()["id"]

    planned = client.patch(
        f"/learning/items/{item_id}",
        headers=headers,
        json={"status": "planned"},
    )
    assert planned.status_code == 200
    assert planned.json()["status"] == "planned"

    started = client.patch(
        f"/learning/items/{item_id}",
        headers=headers,
        json={"status": "started"},
    )
    assert started.json()["status"] == "started"

    completed = client.patch(
        f"/learning/items/{item_id}",
        headers=headers,
        json={"status": "completed"},
    )
    assert completed.json()["status"] == "completed"


def test_invalid_status_is_rejected(client):
    user = _seed_user()
    headers = _auth(user)

    created = client.post(
        "/learning/items", headers=headers, json={"skill": "Docker"}
    )
    item_id = created.json()["id"]

    response = client.patch(
        f"/learning/items/{item_id}",
        headers=headers,
        json={"status": "mastered"},
    )

    assert response.status_code == 422


def test_list_returns_only_own_items(client):
    owner = _seed_user()
    other = _seed_user()

    client.post(
        "/learning/items",
        headers=_auth(owner),
        json={"skill": "Docker"},
    )
    client.post(
        "/learning/items",
        headers=_auth(other),
        json={"skill": "Python"},
    )

    listed = client.get(
        "/learning/items", headers=_auth(owner)
    ).json()

    assert listed["item_count"] == 1
    assert listed["items"][0]["normalized_skill"] == "docker"


def test_update_is_scoped_to_the_owner(client):
    owner = _seed_user()
    stranger = _seed_user()

    created = client.post(
        "/learning/items",
        headers=_auth(owner),
        json={"skill": "Docker"},
    )
    item_id = created.json()["id"]

    response = client.patch(
        f"/learning/items/{item_id}",
        headers=_auth(stranger),
        json={"status": "completed"},
    )

    assert response.status_code == 404


def test_delete_removes_the_item(client):
    user = _seed_user()
    headers = _auth(user)

    created = client.post(
        "/learning/items", headers=headers, json={"skill": "Docker"}
    )
    item_id = created.json()["id"]

    deleted = client.delete(
        f"/learning/items/{item_id}", headers=headers
    )
    assert deleted.status_code == 204

    assert client.get(
        "/learning/items", headers=headers
    ).json()["item_count"] == 0
