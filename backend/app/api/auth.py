"""Legacy authentication endpoints retained for controlled rollback only."""
import os
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..database.connection import get_db
from ..models.user import ROLE_CANDIDATE, User
from ..schemas.auth import AuthUserOut, LoginRequest, LoginResponse, RegisterRequest, RegisterResponse
from ..services.auth import get_current_user
from ..services.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])

def _user_out(user: User) -> AuthUserOut:
    return AuthUserOut(user_id=user.id, name=user.name, email=user.email, role=user.role)

def _require_legacy_auth_enabled():
    if os.getenv("ALLOW_LEGACY_AUTH", "false").lower() not in ("1", "true", "yes"):
        raise HTTPException(status_code=410, detail="Password authentication has moved to Supabase Auth. Please sign in or register through the updated app.")

@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register_user(data: RegisterRequest, db: Session = Depends(get_db)):
    _require_legacy_auth_enabled()
    name = data.name.strip(); email = str(data.email).strip().lower(); role = data.role or ROLE_CANDIDATE
    if not name: raise HTTPException(status_code=400, detail="Name is required.")
    if len(data.password) < 6: raise HTTPException(status_code=400, detail="Password must contain at least 6 characters.")
    if db.scalar(select(User).where(User.email == email)) is not None: raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(name=name,email=email,password_hash=hash_password(data.password),role=role)
    db.add(user); db.commit(); db.refresh(user)
    return RegisterResponse(message="Account created successfully.",user=_user_out(user))

@router.post("/login", response_model=LoginResponse)
def login_user(data: LoginRequest, db: Session = Depends(get_db)):
    _require_legacy_auth_enabled()
    email = str(data.email).strip().lower(); user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(data.password,user.password_hash): raise HTTPException(status_code=401,detail="Invalid email or password.")
    token = create_access_token(user_id=user.id,email=user.email,role=user.role)
    return LoginResponse(message="Login successful.",user=_user_out(user),access_token=token,token_type="bearer")

@router.get("/me", response_model=AuthUserOut)
def get_me(user: User = Depends(get_current_user)):
    return _user_out(user)
