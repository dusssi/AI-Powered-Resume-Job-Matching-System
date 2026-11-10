"""Local JWT authentication and database-backed role authorization.

Authorization always uses the database role, never the role claim in a token.
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import PyJWTError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import ROLE_CANDIDATE, ROLE_RECRUITER, User
from .security import decode_access_token

bearer_scheme = HTTPBearer(scheme_name="BearerAuth", bearerFormat="JWT", description="CareerMatch bearer JWT.", auto_error=False)


def _unauthorized(detail="Not authenticated"):
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: Session = Depends(get_db)) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise _unauthorized()
    token = credentials.credentials
    try:
        claims = decode_access_token(token)
        user_id = int(claims.get("sub"))
    except (PyJWTError, ValueError, TypeError):
        raise _unauthorized("Invalid or expired authentication token.")
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise _unauthorized("Account not found. Please sign in again.")
    token_version = claims.get("ver", 0)
    if not isinstance(token_version, int) or token_version != user.token_version:
        raise _unauthorized("This session is no longer valid. Please sign in again.")
    return user


def get_current_user_id(user: User = Depends(get_current_user)) -> int:
    return user.id


def require_role(*allowed_roles: str):
    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to access this resource.")
        return user
    return _guard

require_recruiter = require_role(ROLE_RECRUITER)
require_candidate = require_role(ROLE_CANDIDATE)
