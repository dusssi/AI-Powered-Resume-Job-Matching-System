"""Legacy JWT and Supabase JWT authentication dependencies.

Both token types resolve to the existing integer users.id. Authorization always
uses the database role, preserving ownership checks and existing foreign keys.
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import ROLE_CANDIDATE, ROLE_RECRUITER, User
from .security import decode_access_token
from .supabase_auth import is_supabase_token, verify_supabase_token

bearer_scheme = HTTPBearer(scheme_name="BearerAuth", bearerFormat="JWT", description="Supabase or legacy bearer JWT.", auto_error=False)


def _unauthorized(detail="Not authenticated"):
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme), db: Session = Depends(get_db)) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise _unauthorized()
    token = credentials.credentials
    if is_supabase_token(token):
        claims = verify_supabase_token(token)
        # JWT subject is a Supabase UUID, not the legacy integer user ID.
        # Bootstrap links the verified UUID to the legacy row before protected
        # requests are made; never create or assign a role from JWT metadata here.
        from uuid import UUID
        try:
            supabase_id = UUID(claims["sub"])
        except (KeyError, ValueError, TypeError) as exc:
            raise _unauthorized("Invalid Supabase identity.") from exc
        user = db.scalar(select(User).where(User.supabase_user_id == supabase_id))
    else:
        try:
            claims = decode_access_token(token)
            user_id = int(claims.get("sub"))
        except (JWTError, ValueError, TypeError):
            raise _unauthorized("Invalid or expired authentication token.")
        user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise _unauthorized("Account identity is not linked. Please sign in again.")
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
