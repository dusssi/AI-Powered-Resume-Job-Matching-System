"""Local JWT registration, login, logout and password recovery endpoints."""
import logging
from datetime import datetime, timedelta
import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.password_reset import PasswordResetToken
from ..models.user import ROLE_CANDIDATE, User
from ..schemas.auth import (
    AuthUserOut, LoginRequest, LoginResponse, RegisterRequest, RegisterResponse,
    PasswordResetRequest, PasswordResetConfirm,
)
from ..services.auth import get_current_user
from ..services.rate_limit import limit_auth_login, limit_auth_register, limit_password_reset_request
from ..services.password_reset import (
    PasswordResetDeliveryError, send_password_reset_email,
    validate_password_reset_delivery,
)
from ..services.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)


def _user_out(user: User) -> AuthUserOut:
    return AuthUserOut(user_id=user.id, name=user.name, email=user.email, role=user.role)


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(limit_auth_register)])
def register_user(data: RegisterRequest, db: Session = Depends(get_db)):
    name = data.name.strip()
    email = str(data.email).strip().lower()
    if not name:
        raise HTTPException(status_code=400, detail="Name is required.")
    if len(data.password) < 8:
        raise HTTPException(status_code=400, detail="Password must contain at least 8 characters.")
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(name=name, email=email, password_hash=hash_password(data.password), role=ROLE_CANDIDATE)
    db.add(user)
    db.commit()
    db.refresh(user)
    return RegisterResponse(message="Account created successfully.", user=_user_out(user))


@router.post("/login", response_model=LoginResponse, dependencies=[Depends(limit_auth_login)])
def login_user(data: LoginRequest, db: Session = Depends(get_db)):
    email = str(data.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(
        user_id=user.id, email=user.email, role=user.role,
        token_version=user.token_version,
    )
    return LoginResponse(message="Login successful.", user=_user_out(user), access_token=token, token_type="bearer")


@router.get("/me", response_model=AuthUserOut)
def get_me(user: User = Depends(get_current_user)):
    return _user_out(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Revoke every access token issued before this account token-version change."""
    response.headers["Cache-Control"] = "no-store"
    user.token_version += 1
    db.add(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT, headers={"Cache-Control": "no-store"})


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(limit_password_reset_request)])
def request_password_reset(data: PasswordResetRequest, response: Response, db: Session = Depends(get_db)):
    """Send a one-time reset link without disclosing whether an account exists."""
    response.headers["Cache-Control"] = "no-store"
    try:
        validate_password_reset_delivery()
    except PasswordResetDeliveryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    email = str(data.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    if user is not None:
        now = datetime.utcnow()
        latest = db.scalar(
            select(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.id)
            .order_by(PasswordResetToken.created_at.desc())
            .limit(1)
        )
        # Avoid repeated email delivery to the same account during the cooldown.
        if latest is None or latest.created_at <= now - timedelta(seconds=60):
            raw_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            db.execute(
                delete(PasswordResetToken).where(
                    PasswordResetToken.user_id == user.id,
                    PasswordResetToken.used_at.is_(None),
                )
            )
            reset_record = PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                expires_at=now + timedelta(minutes=30),
            )
            db.add(reset_record)
            # Commit the hashed token before delivery. Sending first could
            # deliver a link whose database transaction later rolls back.
            db.commit()
            try:
                send_password_reset_email(email, raw_token)
            except PasswordResetDeliveryError:
                # Delivery failures must not reveal whether the account exists.
                # Remove the committed token so an undelivered link cannot be used.
                try:
                    db.delete(reset_record)
                    db.commit()
                except Exception:
                    db.rollback()
                    logger.error("Unable to remove a password-reset token after delivery failure.")
                logger.warning("Password-reset email delivery failed.")
            except Exception:
                # Unexpected provider errors must have the same public response;
                # otherwise they create an account-enumeration side channel.
                try:
                    db.delete(reset_record)
                    db.commit()
                except Exception:
                    db.rollback()
                    logger.error("Unable to remove a password-reset token after unexpected delivery failure.")
                logger.error("Unexpected password-reset email delivery failure.")

    return {"message": "If an account exists for that email, a password reset link will be sent."}


@router.post("/password-reset/confirm")
def confirm_password_reset(data: PasswordResetConfirm, response: Response, db: Session = Depends(get_db)):
    """Consume a single-use reset token and revoke previously issued sessions."""
    response.headers["Cache-Control"] = "no-store"
    token_hash = hashlib.sha256(data.token.encode("utf-8")).hexdigest()
    now = datetime.utcnow()
    reset_record = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == token_hash)
        .with_for_update()
    )
    if reset_record is None or reset_record.used_at is not None or reset_record.expires_at <= now:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired.")

    user = db.get(User, reset_record.user_id)
    if user is None:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired.")

    user.password_hash = hash_password(data.new_password)
    user.token_version += 1
    reset_record.used_at = now
    db.execute(
        delete(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.id != reset_record.id,
        )
    )
    db.add(user)
    db.add(reset_record)
    db.commit()
    return {"message": "Password updated. Please sign in with your new password."}
