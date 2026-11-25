"""Integration tests for local registration, login, JWTs, and roles."""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.api.auth import router
from backend.app.database.connection import SessionLocal
from backend.app.models.user import ROLE_CANDIDATE, ROLE_RECRUITER, User
from backend.app.services.security import (
    create_access_token,
    decode_access_token,
)


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _unique_email():
    return f"{uuid.uuid4().hex}@example.com"


def _register(client, **overrides):
    payload = {
        "name": "Dushyant Kumar",
        "email": _unique_email(),
        "password": "Secret@123",
    }
    payload.update(overrides)
    if payload.get("role") == ROLE_RECRUITER and "recruiter_invitation" not in payload:
        from datetime import datetime, timedelta, timezone
        import jwt
        from backend.app.services.security import SECRET_KEY
        payload["recruiter_invitation"] = jwt.encode({
            "sub": payload["email"].lower(), "aud": "recruiter-registration",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        }, SECRET_KEY, algorithm="HS256")
    return client.post("/auth/register", json=payload)


# ---------------------------------------------------------------------
# Registration.
# ---------------------------------------------------------------------

def test_register_defaults_to_candidate_and_hashes_password(client):
    email = _unique_email()
    response = _register(client, email=email)

    assert response.status_code == 201, response.text
    assert response.json()["user"]["role"] == ROLE_CANDIDATE
    assert "password_hash" not in response.json()["user"]

    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        assert user.password_hash.startswith("$argon2")
        assert user.password_hash != "Secret@123"
    finally:
        db.close()


def test_register_accepts_recruiter_role(client):
    response = _register(client, role=ROLE_RECRUITER)

    assert response.status_code == 201
    assert response.json()["user"]["role"] == ROLE_RECRUITER


def test_register_rejects_unknown_role(client):
    assert _register(client, role="admin").status_code == 422


@pytest.mark.parametrize("invitation", [None, "", "invalid"])
def test_recruiter_registration_requires_invitation(client, invitation):
    assert _register(client, role=ROLE_RECRUITER, recruiter_invitation=invitation).status_code == 403


def test_access_token_cannot_be_used_as_recruiter_invitation(client):
    token = create_access_token(user_id=1, email="test@example.com")
    assert _register(client, role=ROLE_RECRUITER, recruiter_invitation=token).status_code == 403


@pytest.mark.parametrize("email, hours", [("other@example.com", 1), ("recipient@example.com", -1)])
def test_recruiter_invitation_is_email_bound_and_expires(client, email, hours):
    from datetime import datetime, timedelta, timezone
    import jwt
    from backend.app.services.security import SECRET_KEY
    token = jwt.encode({"sub": email, "aud": "recruiter-registration",
        "exp": datetime.now(timezone.utc) + timedelta(hours=hours)}, SECRET_KEY, algorithm="HS256")
    assert _register(client, email="recipient@example.com", role=ROLE_RECRUITER,
        recruiter_invitation=token).status_code == 403


def test_register_rejects_duplicate_email(client):
    email = _unique_email()
    assert _register(client, email=email).status_code == 201

    response = _register(client, email=email)

    assert response.status_code == 409
    assert response.json()["detail"] == "An account with this email already exists."


@pytest.mark.parametrize(("password", "expected_status"), [("", 422), ("1234567", 400)])
def test_register_rejects_short_password(client, password, expected_status):
    response = _register(client, password=password)

    assert response.status_code == expected_status


def test_register_accepts_eight_character_password(client):
    assert _register(client, password="12345678").status_code == 201


def test_register_rejects_invalid_email(client):
    assert _register(client, email="not-an-email").status_code == 422


# ---------------------------------------------------------------------
# Login, current user, and token validation.
# ---------------------------------------------------------------------

def test_login_returns_identity_and_signed_token(client):
    email = _unique_email()
    registered = _register(client, email=email, role=ROLE_RECRUITER)
    user_id = registered.json()["user"]["user_id"]

    response = client.post(
        "/auth/login",
        json={"email": email, "password": "Secret@123"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user"] == {
        "user_id": user_id,
        "name": "Dushyant Kumar",
        "email": email,
        "role": ROLE_RECRUITER,
    }
    assert body["token_type"] == "bearer"
    assert decode_access_token(body["access_token"])["sub"] == str(user_id)
    assert "password_hash" not in body["user"]


def test_login_rejects_unknown_email(client):
    email = _unique_email()
    response = client.post("/auth/login", json={"email": email, "password": "Secret@123"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_login_rejects_wrong_password(client):
    email = _unique_email()
    assert _register(client, email=email).status_code == 201

    response = client.post("/auth/login", json={"email": email, "password": "wrong"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_login_is_rate_limited(client):
    email = _unique_email()
    assert _register(client, email=email).status_code == 201

    responses = [
        client.post(
            "/auth/login",
            json={"email": email, "password": "wrong"},
        )
        for _ in range(11)
    ]

    assert all(response.status_code in {401, 429} for response in responses)
    assert responses[-1].status_code == 429


def test_me_requires_authentication(client):
    assert client.get("/auth/me").status_code == 401


def test_me_returns_database_identity_and_role(client):
    registration = _register(client, role=ROLE_CANDIDATE).json()
    login = client.post(
        "/auth/login",
        json={"email": registration["user"]["email"], "password": "Secret@123"},
    ).json()

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json() == registration["user"]


def test_me_rejects_invalid_and_expired_tokens(client, monkeypatch):
    assert client.get(
        "/auth/me", headers={"Authorization": "Bearer invalid"}
    ).status_code == 401

    monkeypatch.setattr("backend.app.services.security.ACCESS_TOKEN_EXPIRE_MINUTES", -1)
    expired = create_access_token(user_id=99, email="expired@example.test")
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_token_carries_role_claim():
    token = create_access_token(
        user_id=7, email="a@example.com", role=ROLE_RECRUITER
    )

    payload = decode_access_token(token)
    assert payload["sub"] == "7"
    assert payload["role"] == ROLE_RECRUITER


def test_signed_token_without_expiration_is_rejected(client):
    import jwt
    from backend.app.services.security import SECRET_KEY
    registered = _register(client).json()
    token = jwt.encode({"sub": str(registered["user"]["user_id"])}, SECRET_KEY, algorithm="HS256")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_token_without_role_still_decodes():
    token = create_access_token(user_id=7, email="a@example.com")

    payload = decode_access_token(token)
    assert payload["sub"] == "7"
    assert "role" not in payload
