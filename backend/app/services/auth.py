"""Authentication dependencies.

``get_current_user_id`` resolves and validates the JWT and returns
the numeric user id. ``get_current_user`` additionally loads the
full ``User`` row so role-aware endpoints can enforce permissions
against the authoritative database role (never the token claim).

Role guards (``require_recruiter`` / ``require_candidate``) are
dependencies that raise ``403`` for the wrong role, so candidate
and recruiter capabilities are separated at the API layer and not
merely hidden in the UI.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import ROLE_CANDIDATE, ROLE_RECRUITER, User
from .security import decode_access_token


bearer_scheme = HTTPBearer(
    scheme_name="BearerAuth",
    bearerFormat="JWT",
    description="JWT returned by POST /auth/login.",
    auto_error=False,
)


def _token_subject(credentials) -> int:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(credentials.credentials)

        user_id = payload.get("sub")

        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return int(user_id)

    except (JWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
) -> int:
    return _token_subject(credentials)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User:
    """Return the authenticated, existing ``User`` row."""

    user_id = _token_subject(credentials)

    user = db.scalar(select(User).where(User.id == user_id))

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_role(*allowed_roles: str):
    """Dependency factory enforcing an authoritative DB role."""

    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return user

    return _guard


require_recruiter = require_role(ROLE_RECRUITER)
require_candidate = require_role(ROLE_CANDIDATE)
