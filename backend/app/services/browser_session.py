"""Same-origin, revocable browser sessions with session-bound CSRF tokens."""
import hashlib
import hmac
import os
import secrets
from time import time

from fastapi import HTTPException
from sqlalchemy import delete

from ..models.browser_session import BrowserSession
from .security import SECRET_KEY

COOKIE = "careermatch_session"
CSRF_COOKIE = "careermatch_csrf"
MAX_AGE = 3600


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def csrf_token(token):
    return hmac.new(SECRET_KEY.encode(), ("csrf:" + token).encode(), hashlib.sha256).hexdigest()


def check_origin(request):
    origin = request.headers.get("origin")
    allowed = {item.strip() for item in os.getenv("CORS_ALLOW_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173").split(",")}
    allowed.add(str(request.base_url).rstrip("/"))
    if origin and origin not in allowed:
        raise HTTPException(status_code=403, detail="Untrusted request origin.")


def create_session(user_id, request, response, db):
    token = secrets.token_urlsafe(32)
    old = request.cookies.get(COOKIE)
    if old:
        db.execute(delete(BrowserSession).where(BrowserSession.token_hash == digest(old)))
    db.execute(delete(BrowserSession).where(BrowserSession.expires_at <= int(time())))
    db.add(BrowserSession(token_hash=digest(token), user_id=user_id, expires_at=int(time()) + MAX_AGE))
    db.commit()
    # Secure is the default. Local HTTP development must opt out explicitly.
    secure = os.getenv("SESSION_COOKIE_SECURE", "true").lower() != "false"
    response.set_cookie(COOKIE, token, httponly=True, secure=secure, samesite="lax", max_age=MAX_AGE, path="/")
    response.set_cookie(CSRF_COOKIE, csrf_token(token), httponly=False, secure=secure, samesite="lax", max_age=MAX_AGE, path="/")
    response.headers["Cache-Control"] = "no-store"


def session_user_id(request, db):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    record = db.get(BrowserSession, digest(token))
    if record is None or record.expires_at <= int(time()):
        raise HTTPException(status_code=401, detail="Invalid or expired session.")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        check_origin(request)
        if not hmac.compare_digest(request.headers.get("x-csrf-token", ""), csrf_token(token)):
            raise HTTPException(status_code=403, detail="Invalid CSRF token.")
    return record.user_id
