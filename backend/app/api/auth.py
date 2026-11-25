"""Local email/password authentication endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import jwt

from ..database.connection import get_db
from ..models.user import ROLE_CANDIDATE, User
from ..schemas.auth import AuthUserOut, LoginRequest, LoginResponse, RegisterRequest, RegisterResponse
from ..services.auth import get_current_user
from ..services.rate_limit import auth_rate_limiter, limit_auth_login, limit_auth_register
from ..services.security import create_access_token, hash_password, verify_password
from ..services.security import SECRET_KEY, ALGORITHM

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _user_out(user: User) -> AuthUserOut:
    return AuthUserOut(user_id=user.id, name=user.name, email=user.email, role=user.role)


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth_register)],
)
def register_user(data: RegisterRequest, db: Session = Depends(get_db)):
    name = data.name.strip()
    email = str(data.email).strip().lower()
    role = data.role or ROLE_CANDIDATE
    if role == "recruiter":
        try:
            invitation = jwt.decode(data.recruiter_invitation or "", SECRET_KEY,
                algorithms=[ALGORITHM], audience="recruiter-registration",
                options={"require": ["exp", "sub", "aud"]})
            if invitation["sub"] != email:
                raise ValueError("Invitation recipient mismatch")
        except (jwt.InvalidTokenError, ValueError):
            raise HTTPException(status_code=403,
                detail="A valid invitation for this email is required for recruiter registration.") from None
    if not name:
        raise HTTPException(status_code=400, detail="Name is required.")
    if len(data.password) < 8:
        raise HTTPException(status_code=400, detail="Password must contain at least 8 characters.")
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(name=name, email=email, password_hash=hash_password(data.password), role=role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from exc
    db.refresh(user)
    return RegisterResponse(message="Account created successfully.", user=_user_out(user))


@router.post(
    "/login",
    response_model=LoginResponse,
    dependencies=[Depends(limit_auth_login)],
)
def login_user(data: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = str(data.email).strip().lower()
    auth_rate_limiter.check(request, scope="auth-account", identity=email,
        limit=20, window_seconds=300)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return LoginResponse(message="Login successful.", user=_user_out(user), access_token=token, token_type="bearer")


@router.get("/me", response_model=AuthUserOut)
def get_me(user: User = Depends(get_current_user)):
    return _user_out(user)


@router.post("/session", dependencies=[Depends(limit_auth_login)])
def login_browser(data: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    from ..services.browser_session import check_origin, create_session
    check_origin(request)
    authenticated = login_user(data, request, db)
    create_session(authenticated.user.user_id, request, response, db)
    # A non-secret compatibility marker lets existing UI guards restore /me.
    return {"message": "Login successful.", "user": authenticated.user,
            "access_token": "cookie-session", "token_type": "cookie"}


@router.post("/logout", status_code=204)
def logout_browser(request: Request, response: Response,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from ..models.browser_session import BrowserSession
    from ..services.browser_session import COOKIE, CSRF_COOKIE, digest
    token = request.cookies.get(COOKIE)
    if token:
        record = db.get(BrowserSession, digest(token))
        if record:
            db.delete(record)
            db.commit()
    response.delete_cookie(COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    response.headers["Cache-Control"] = "no-store"
