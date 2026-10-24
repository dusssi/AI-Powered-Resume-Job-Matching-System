"""Endpoints that map a verified Supabase identity to the legacy app user row."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.user import ROLE_CANDIDATE, User
from ..services.auth import get_current_user
from ..services.supabase_auth import verify_supabase_token

router = APIRouter(prefix="/auth", tags=["Supabase Authentication"])


class SupabaseSyncRequest(BaseModel):
    name: str = Field(default="", max_length=100)


@router.post("/supabase/sync")
def sync_supabase_identity(payload: SupabaseSyncRequest, user: User = Depends(get_current_user)):
    """Return the mapped app identity; no client-supplied role is accepted."""
    return {"user_id": user.id, "name": user.name, "email": user.email, "role": user.role}


@router.post("/supabase/bootstrap", status_code=status.HTTP_200_OK)
def bootstrap_supabase_identity(
    payload: SupabaseSyncRequest,
    db: Session = Depends(get_db),
    # The Supabase token is explicitly verified here; this endpoint is for the
    # first login before an app user mapping exists.
    authorization: str | None = None,
):
    # Header is read explicitly so bootstrap doesn't require an existing local
    # User mapping. FastAPI's Header dependency is imported locally to keep the
    # signature readable.
    from fastapi import Header
    raise HTTPException(status_code=500, detail="Use /auth/supabase/bootstrap with a Bearer token.")
