"""Tests for registration, login and server-controlled role handling."""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.api.auth import router
from backend.app.database.connection import SessionLocal
from backend.app.models.user import User
from backend.app.services.security import (
    create_access_token,
    decode_access_token,
    hash_password,
)


@pytest.fixture
def client(monkeypatch):
    # Exercise the legacy compatibility path explicitly; it is disabled by default.
    monkeypatch.setenv("ALLOW_LEGACY_AUTH", "true")
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _unique_email():
    return f"{uuid.uuid4().hex}@example.com"


def _register(client, **overrides):
    payload = {
        "name": "Dushyant Kumar",
        "email": _unique_email(),
        "password": "Test@123",
    }
    payload.update(overrides)
    return client.post("/auth/register", json=payload)


def _seed_user(*, email, role, name="Test User"):
    session = SessionLocal()
    try:
        user = User(
            name=name,
            email=email,
            password_hash=hash_password("Test@123"),
            role=role,
        )
        session.add(user)
        session.commit()
        return user.id
    finally:
        session.close()


# ---------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------

def test_legacy_password_auth_is_disabled_by_default(monkeypatch):
    monkeypatch.setenv("ALLOW_LEGACY_AUTH", "false")
    app = FastAPI()
    app.include_router(router)
    test_client = TestClient(app)

    payload = {
        "name": "Migration Check",
        "email": _unique_email(),
        "password": "Test@123",
    }
    register = test_client.post("/auth/register", json=payload)
    login = test_client.post(
        "/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )

    assert register.status_code == 410
    assert login.status_code == 410
    expected = (
        "Password authentication has moved to Supabase Auth. "
        "Please sign in or register through the updated app."
    )
    assert register.json()["detail"] == expected
    assert login.json()["detail"] == expected



def test_register_defaults_to_candidate_role(client):
    response = _register(client)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["message"] == "Account created successfully."
    assert body["user"]["role"] == "candidate"
    assert "password_hash" not in body["user"]
    assert "access_token" not in body["user"]


@pytest.mark.parametrize("role", ["candidate", "recruiter", "admin"])
@pytest.mark.parametrize("legacy_enabled", [True, False])
def test_public_registration_rejects_privilege_assignment(
    client, monkeypatch, role, legacy_enabled
):
    email = _unique_email()
    monkeypatch.setenv(
        "ALLOW_LEGACY_AUTH", "true" if legacy_enabled else "false"
    )
    response = _register(client, email=email, role=role)

    assert response.status_code == 422
    session = SessionLocal()
    try:
        assert session.scalar(select(User).where(User.email == email)) is None
    finally:
        session.close()


def test_register_rejects_duplicate_email(client):
    email = _unique_email()
    assert _register(client, email=email).status_code == 201

    duplicate = _register(client, email=email)
    assert duplicate.status_code == 409
    assert (
        duplicate.json()["detail"]
        == "An account with this email already exists."
    )


def test_register_rejects_short_password(client):
    response = _register(client, password="123")
    assert response.status_code == 400
    assert "at least 6 characters" in response.json()["detail"]


def test_register_rejects_blank_name(client):
    response = _register(client, name="   ")
    assert response.status_code == 400


def test_register_rejects_invalid_email(client):
    response = _register(client, email="not-an-email")
    assert response.status_code == 422


def test_registered_password_is_hashed(monkeypatch):
    monkeypatch.setenv("ALLOW_LEGACY_AUTH", "true")
    email = _unique_email()
    # Register through a throwaway client, then inspect
    # the stored hash directly.
    app = FastAPI()
    app.include_router(router)
    test_client = TestClient(app)

    assert test_client.post(
        "/auth/register",
        json={
            "name": "Hash Check",
            "email": email,
            "password": "Test@123",
        },
    ).status_code == 201

    session = SessionLocal()
    try:
        user = session.scalar(
            select(User).where(User.email == email)
        )
        assert user is not None
        assert user.password_hash != "Test@123"
        assert user.password_hash.startswith("$")
    finally:
        session.close()


# ---------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------

def test_login_returns_role_and_token(client):
    email = _unique_email()
    _seed_user(email=email, role="recruiter")

    response = client.post(
        "/auth/login",
        json={"email": email, "password": "Test@123"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user"]["role"] == "recruiter"
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert "password_hash" not in body["user"]


def test_login_rejects_wrong_password(client):
    email = _unique_email()
    _register(client, email=email)

    response = client.post(
        "/auth/login",
        json={"email": email, "password": "wrong"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Invalid email or password."
    )


def test_login_rejects_unknown_email(client):
    response = client.post(
        "/auth/login",
        json={
            "email": _unique_email(),
            "password": "Test@123",
        },
    )

    assert response.status_code == 401


# ---------------------------------------------------------------------
# /auth/me
# ---------------------------------------------------------------------

def test_me_requires_authentication(client):
    assert client.get("/auth/me").status_code == 401


def test_me_returns_identity_and_role(client):
    email = _unique_email()
    _register(client, email=email)

    login = client.post(
        "/auth/login",
        json={"email": email, "password": "Test@123"},
    ).json()

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == email
    assert response.json()["role"] == "candidate"


# ---------------------------------------------------------------------
# JWT role claim
# ---------------------------------------------------------------------

def test_token_carries_role_claim():
    token = create_access_token(
        user_id=7, email="a@example.com", role="recruiter"
    )

    payload = decode_access_token(token)
    assert payload["sub"] == "7"
    assert payload["role"] == "recruiter"


def test_token_without_role_still_decodes():
    # Backwards compatibility with tokens issued before
    # roles existed.
    token = create_access_token(
        user_id=7, email="a@example.com"
    )

    payload = decode_access_token(token)
    assert payload["sub"] == "7"
    assert "role" not in payload
