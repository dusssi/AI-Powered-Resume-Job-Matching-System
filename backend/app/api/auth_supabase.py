"""Endpoints that map a verified Supabase identity to the legacy app user row."""
import os
import secrets
from uuid import UUID
from urllib.request import Request, urlopen
import json

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import ROLE_CANDIDATE, User
from ..services.auth import get_current_user
from ..services.security import hash_password
from ..services.supabase_auth import SUPABASE_URL, verify_supabase_token

router = APIRouter(prefix="/auth/supabase", tags=["Supabase Authentication"])


class SupabaseBootstrapRequest(BaseModel):
    name: str = Field(default="", max_length=100)


def _confirmed_supabase_identity(token: str) -> tuple[dict, UUID, str]:
    claims = verify_supabase_token(token)
    # Verify the actual Auth user record as an extra safeguard: not all JWT
    # templates include a verified-email claim. The publishable key is public;
    # no service-role credential is required for this user-scoped endpoint.
    publishable_key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    if not publishable_key:
        raise HTTPException(status_code=503, detail="SUPABASE_PUBLISHABLE_KEY is not configured on the backend.")
    request = Request(
        f"{SUPABASE_URL}/auth/v1/user",
        headers={"Authorization": f"Bearer {token}", "apikey": publishable_key, "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=5) as response:
            identity = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Unable to validate Supabase user session.", headers={"WWW-Authenticate": "Bearer"}) from exc
    if not identity.get("email_confirmed_at"):
        raise HTTPException(status_code=403, detail="Please verify your email before continuing.")
    try:
        user_uuid = UUID(str(identity["id"]))
        email = str(identity["email"]).strip().lower()
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=401, detail="Supabase user identity is invalid.") from exc
    if claims.get("sub") != str(user_uuid) or claims.get("email", "").strip().lower() != email:
        raise HTTPException(status_code=401, detail="Supabase token identity mismatch.")
    return claims, user_uuid, email


def _app_user(db: Session, token: str, requested_name: str = "") -> User:
    _, user_uuid, email = _confirmed_supabase_identity(token)
    user = db.scalar(select(User).where(User.supabase_user_id == user_uuid))
    if user is None:
        # Preserve existing application records by linking an existing account
        # with the same confirmed email before creating any new local row.
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            if user.supabase_user_id and user.supabase_user_id != user_uuid:
                raise HTTPException(status_code=409, detail="This email is already linked to another Supabase identity.")
            user.supabase_user_id = user_uuid
        else:
            name = " ".join(requested_name.split())[:100] or email.split("@", 1)[0][:100] or "Candidate"
            # The old password flow cannot authenticate this random, discarded
            # password; the account is managed by Supabase Auth from here on.
            user = User(name=name, email=email, password_hash=hash_password(secrets.token_urlsafe(48)), role=ROLE_CANDIDATE, supabase_user_id=user_uuid)
            db.add(user)
        db.commit()
        db.refresh(user)
    return user


@router.post("/bootstrap")
def bootstrap_supabase_identity(
    payload: SupabaseBootstrapRequest,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required.", headers={"WWW-Authenticate": "Bearer"})
    token = authorization.split(" ", 1)[1].strip()
    user = _app_user(db, token, payload.name)
    return {"user_id": user.id, "name": user.name, "email": user.email, "role": user.role}


@router.post("/sync")
def sync_supabase_identity(user: User = Depends(get_current_user)):
    return {"user_id": user.id, "name": user.name, "email": user.email, "role": user.role}
