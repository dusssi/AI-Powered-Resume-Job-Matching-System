import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from dotenv import load_dotenv
from jwt.exceptions import PyJWTError
from pwdlib import PasswordHash


# Load project-root .env
BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


# Password hashing
password_hash = PasswordHash.recommended()


# JWT configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
_JWT_SECRET_PLACEHOLDERS = {
    "change-me-to-a-long-random-secret",
    "your-secret-key",
    "replace-this-placeholder-with-a-unique-random-secret",
}

if not SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY is not configured in the project root .env"
    )
if len(SECRET_KEY) < 32:
    raise RuntimeError("JWT_SECRET_KEY must be at least 32 characters long.")
if SECRET_KEY.lower() in _JWT_SECRET_PLACEHOLDERS:
    raise RuntimeError("JWT_SECRET_KEY must be replaced with a unique random secret.")


ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(
    password: str,
    hashed_password: str,
) -> bool:
    return password_hash.verify(
        password,
        hashed_password,
    )


def create_access_token(
    user_id: int,
    email: str,
    role: str | None = None,
    token_version: int = 0,
) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "email": email,
        "exp": expire,
        "ver": token_version,
    }

    # The role claim is a convenience copy for the frontend. It is
    # never trusted for authorization: the backend re-reads the
    # authoritative role from the database on every guarded call.
    if role:
        payload["role"] = role

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )

        user_id = payload.get("sub")

        if user_id is None:
            raise ValueError(
                "Token does not contain a user ID."
            )

        return payload

    except PyJWTError as exc:
        raise ValueError(
            "Invalid or expired token."
        ) from exc
