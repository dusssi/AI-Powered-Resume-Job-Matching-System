"""Tests for registration, login and server-controlled role handling."""

import base64
import json
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.api.auth import router
from backend.app.database.connection import SessionLocal
from backend.app.models.user import User
from backend.app.services.auth import require_recruiter
from backend.app.services.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ALGORITHM,
    SECRET_KEY,
    create_access_token,
    decode_access_token,
    hash_password,
)


@pytest.fixture
def client(monkeypatch):
    # Legacy rollback configuration must not change the public role boundary.
    monkeypatch.setenv("ALLOW_LEGACY_AUTH", "true")
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _unique_email():
    return f"{uuid.uuid4().hex}@example.com"


@pytest.fixture
def frozen_rate_limit_clock(monkeypatch):
    """Freeze the limiter clock so exact Retry-After values are deterministic.

    Retry-After is ``ceil(window - elapsed)``. Without a frozen clock, the
    exact-value assertions below fail whenever the preceding requests (Argon2
    hashing) take one second or longer on a slow or loaded machine.
    """
    import backend.app.services.rate_limit as rate_limit

    monkeypatch.setattr(rate_limit, "monotonic", lambda: 1_000.0)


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

@pytest.mark.parametrize("legacy_enabled", [None, "false", "true"])
def test_local_password_auth_is_available_independent_of_legacy_toggle(
    monkeypatch, legacy_enabled
):
    if legacy_enabled is None:
        monkeypatch.delenv("ALLOW_LEGACY_AUTH", raising=False)
    else:
        monkeypatch.setenv("ALLOW_LEGACY_AUTH", legacy_enabled)
    app = FastAPI()
    app.include_router(router)
    test_client = TestClient(app)

    payload = {
        "name": "Migration Check",
        "email": _unique_email(),
        "password": "Test@123",
    }
    register = test_client.post("/auth/register", json=payload)
    assert register.status_code == 201
    assert register.json()["user"]["role"] == "candidate"
    login = test_client.post(
        "/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "candidate"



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
    assert "at least 8 characters" in response.json()["detail"]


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
    assert "refresh_token" not in body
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


def test_access_token_keeps_standard_hs256_jwt_wire_format_and_expiry():
    token = create_access_token(user_id=7, email="a@example.com", role="candidate")
    header_segment, payload_segment, signature_segment = token.split(".")
    header = json.loads(base64.urlsafe_b64decode(header_segment + "=="))
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

    assert header == {"alg": "HS256", "typ": "JWT"}
    assert signature_segment
    assert payload["sub"] == "7"
    assert payload["email"] == "a@example.com"
    assert payload["role"] == "candidate"
    assert datetime.now(timezone.utc).timestamp() < payload["exp"]
    assert payload["exp"] <= (
        datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES + 1)
    ).timestamp()
    # The payload remains ordinary base64url JSON, as expected by existing
    # clients and tokens already issued by python-jose.
    decoded_payload = json.loads(base64.urlsafe_b64decode(payload_segment + "=="))
    assert decoded_payload["sub"] == "7"


def test_expired_and_wrong_algorithm_jwts_are_rejected():
    expired = jwt.encode(
        {"sub": "7", "exp": datetime.now(timezone.utc) - timedelta(seconds=1)},
        SECRET_KEY,
        algorithm="HS256",
    )
    wrong_algorithm = jwt.encode(
        {"sub": "7", "exp": datetime.now(timezone.utc) + timedelta(minutes=1)},
        SECRET_KEY + "0123456789abcdef",
        algorithm="HS384",
    )

    with pytest.raises(ValueError, match="Invalid or expired token"):
        decode_access_token(expired)
    with pytest.raises(ValueError, match="Invalid or expired token"):
        decode_access_token(wrong_algorithm)
    with pytest.raises(ValueError, match="Invalid or expired token"):
        decode_access_token("not.a.jwt")


def test_authorization_uses_database_role_not_jwt_role_claim():
    email = _unique_email()
    user_id = _seed_user(email=email, role="candidate")
    app = FastAPI()
    app.include_router(router)

    @app.get("/recruiter-only")
    def recruiter_only(user=Depends(require_recruiter)):
        return {"role": user.role}

    test_client = TestClient(app)
    forged_recruiter_token = create_access_token(
        user_id=user_id, email=email, role="recruiter"
    )
    denied = test_client.get(
        "/recruiter-only",
        headers={"Authorization": f"Bearer {forged_recruiter_token}"},
    )
    assert denied.status_code == 403

    session = SessionLocal()
    try:
        user = session.get(User, user_id)
        user.role = "recruiter"
        session.commit()
    finally:
        session.close()

    stale_candidate_token = create_access_token(
        user_id=user_id, email=email, role="candidate"
    )
    allowed = test_client.get(
        "/recruiter-only",
        headers={"Authorization": f"Bearer {stale_candidate_token}"},
    )
    assert allowed.status_code == 200
    assert allowed.json()["role"] == "recruiter"


def test_logout_revokes_previously_issued_access_tokens(client):
    email = _unique_email()
    assert _register(client, email=email).status_code == 201
    login = client.post("/auth/login", json={"email": email, "password": "Test@123"})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    logout = client.post("/auth/logout", headers=headers)
    assert logout.status_code == 204
    assert logout.headers.get("cache-control") == "no-store"
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_password_reset_request_is_non_enumerating_and_stores_only_a_hash(client, monkeypatch):
    import hashlib
    from backend.app.api import auth as auth_api
    from backend.app.models.password_reset import PasswordResetToken

    email = _unique_email()
    assert _register(client, email=email).status_code == 201
    delivered = []
    monkeypatch.setattr(auth_api, "validate_password_reset_delivery", lambda: None)
    monkeypatch.setattr(auth_api, "send_password_reset_email", lambda recipient, token: delivered.append((recipient, token)))

    known = client.post("/auth/password-reset/request", json={"email": email})
    unknown = client.post("/auth/password-reset/request", json={"email": _unique_email()})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert len(delivered) == 1 and delivered[0][0] == email

    session = SessionLocal()
    try:
        record = session.scalar(select(PasswordResetToken).where(PasswordResetToken.user_id == session.scalar(select(User.id).where(User.email == email))))
        assert record is not None
        assert record.token_hash == hashlib.sha256(delivered[0][1].encode("utf-8")).hexdigest()
        assert delivered[0][1] not in record.token_hash
    finally:
        session.close()


def test_password_reset_is_single_use_and_revokes_existing_sessions(client, monkeypatch):
    from backend.app.api import auth as auth_api

    email = _unique_email()
    assert _register(client, email=email).status_code == 201
    old_login = client.post("/auth/login", json={"email": email, "password": "Test@123"})
    old_headers = {"Authorization": f"Bearer {old_login.json()['access_token']}"}

    delivered = []
    monkeypatch.setattr(auth_api, "validate_password_reset_delivery", lambda: None)
    monkeypatch.setattr(auth_api, "send_password_reset_email", lambda recipient, token: delivered.append(token))
    requested = client.post("/auth/password-reset/request", json={"email": email})
    assert requested.status_code == 202 and len(delivered) == 1

    reset = client.post("/auth/password-reset/confirm", json={
        "token": delivered[0],
        "new_password": "New@Password123",
    })
    assert reset.status_code == 200, reset.text
    assert client.get("/auth/me", headers=old_headers).status_code == 401
    assert client.post("/auth/password-reset/confirm", json={
        "token": delivered[0],
        "new_password": "Another@Password123",
    }).status_code == 400
    assert client.post("/auth/login", json={
        "email": email,
        "password": "New@Password123",
    }).status_code == 200


def test_password_reset_is_unavailable_when_smtp_is_not_configured(client, monkeypatch):
    from backend.app.api import auth as auth_api
    from backend.app.services.password_reset import PasswordResetDeliveryError

    monkeypatch.setattr(
        auth_api,
        "validate_password_reset_delivery",
        lambda: (_ for _ in ()).throw(PasswordResetDeliveryError("Password recovery email delivery is not configured.")),
    )
    response = client.post("/auth/password-reset/request", json={"email": _unique_email()})
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]


def test_login_rate_limit_returns_retry_after(client, frozen_rate_limit_clock):
    payload = {"email": "unknown@example.com", "password": "incorrect"}
    for _ in range(10):
        response = client.post("/auth/login", json=payload)
        assert response.status_code == 401
    limited = client.post("/auth/login", json=payload)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "300"


@pytest.mark.parametrize("unexpected_failure", [False, True])
def test_password_reset_token_is_committed_before_delivery_and_removed_on_failure(
    client, monkeypatch, unexpected_failure
):
    from backend.app.api import auth as auth_api
    from backend.app.models.password_reset import PasswordResetToken
    from backend.app.services.password_reset import PasswordResetDeliveryError

    email = _unique_email()
    assert _register(client, email=email).status_code == 201
    observed = []

    monkeypatch.setattr(auth_api, "validate_password_reset_delivery", lambda: None)

    def fail_after_check(recipient, raw_token):
        with SessionLocal() as independent_session:
            user = independent_session.scalar(select(User).where(User.email == recipient))
            record = independent_session.scalar(
                select(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
            )
            observed.append(record is not None)
        if unexpected_failure:
            raise RuntimeError("provider-private-error")
        raise PasswordResetDeliveryError("Password recovery email could not be delivered.")

    monkeypatch.setattr(auth_api, "send_password_reset_email", fail_after_check)
    response = client.post("/auth/password-reset/request", json={"email": email})
    unknown_response = client.post(
        "/auth/password-reset/request",
        json={"email": _unique_email()},
    )
    assert response.status_code == unknown_response.status_code == 202
    assert response.json() == unknown_response.json()
    assert observed == [True]

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        remaining = db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
        )
        assert remaining is None


def test_register_rejects_seven_character_password(client):
    response = _register(client, password="Abc1234")
    assert response.status_code == 400
    assert response.json()["detail"] == "Password must contain at least 8 characters."


def test_register_rejects_password_over_128_characters(client):
    response = _register(client, password="A" * 129)
    assert response.status_code == 422


def test_login_rejects_password_over_128_characters_before_authentication(client):
    response = client.post(
        "/auth/login",
        json={"email": _unique_email(), "password": "A" * 129},
    )
    assert response.status_code == 422


def test_password_reset_rejects_expired_token(client):
    import hashlib
    import secrets
    from backend.app.models.password_reset import PasswordResetToken

    email = _unique_email()
    user_id = _seed_user(email=email, role="candidate")
    raw_token = secrets.token_urlsafe(32)
    session = SessionLocal()
    try:
        session.add(
            PasswordResetToken(
                user_id=user_id,
                token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
                expires_at=datetime.utcnow() - timedelta(seconds=1),
            )
        )
        session.commit()
    finally:
        session.close()

    response = client.post(
        "/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": "New@Password123"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == (
        "This password reset link is invalid or expired."
    )
    assert client.post(
        "/auth/login",
        json={"email": email, "password": "Test@123"},
    ).status_code == 200

def test_registration_rate_limit_returns_retry_after(client, frozen_rate_limit_clock):
    for _ in range(5):
        response = _register(client, email=_unique_email())
        assert response.status_code == 201
    limited = _register(client, email=_unique_email())
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "3600"


def test_password_reset_request_rate_limit_returns_retry_after(client, monkeypatch, frozen_rate_limit_clock):
    from backend.app.api import auth as auth_api

    monkeypatch.setattr(auth_api, "validate_password_reset_delivery", lambda: None)
    payload = {"email": _unique_email()}
    for _ in range(5):
        response = client.post("/auth/password-reset/request", json=payload)
        assert response.status_code == 202
    limited = client.post("/auth/password-reset/request", json=payload)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "900"


def test_password_reset_rejects_short_new_password_without_consuming_token(client):
    import hashlib
    import secrets
    from backend.app.models.password_reset import PasswordResetToken

    email = _unique_email()
    user_id = _seed_user(email=email, role="candidate")
    raw_token = secrets.token_urlsafe(32)
    session = SessionLocal()
    try:
        session.add(
            PasswordResetToken(
                user_id=user_id,
                token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
                expires_at=datetime.utcnow() + timedelta(minutes=30),
            )
        )
        session.commit()
    finally:
        session.close()

    response = client.post(
        "/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": "short"},
    )
    assert response.status_code == 422
    with SessionLocal() as db:
        record = db.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash
                == hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            )
        )
        assert record is not None
        assert record.used_at is None
