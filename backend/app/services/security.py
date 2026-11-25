import os
from pathlib import Path
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash


# Load project-root .env
BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


# Password hashing
password_hash = PasswordHash.recommended()


# JWT configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY is not configured in the project root .env"
    )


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
) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "email": email,
        "exp": expire,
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
            options={"require": ["sub", "exp"]},
        )

        user_id = payload.get("sub")

        if user_id is None:
            raise ValueError(
                "Token does not contain a user ID."
            )

        return payload

    except InvalidTokenError as exc:
        raise ValueError(
            "Invalid or expired token."
        ) from exc
