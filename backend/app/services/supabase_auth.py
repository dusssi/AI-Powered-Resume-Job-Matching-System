"""Verify Supabase access JWTs against the project's published JWKS."""
import json
import os
import time
from pathlib import Path
from dotenv import load_dotenv
from urllib.error import URLError
from urllib.request import Request, urlopen
from fastapi import HTTPException
from jose import JWTError, jwt

BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
JWKS_TTL_SECONDS = 300
_jwks_cache: dict | None = None
_jwks_cached_at = 0.0

def _fetch_jwks() -> dict:
    global _jwks_cache, _jwks_cached_at
    now = time.monotonic()
    if _jwks_cache and now - _jwks_cached_at < JWKS_TTL_SECONDS: return _jwks_cache
    if not SUPABASE_URL: raise HTTPException(status_code=503, detail="Supabase Auth is not configured.")
    request = Request(f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json", headers={"Accept":"application/json"})
    try:
        with urlopen(request, timeout=5) as response: payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload.get("keys"), list): raise ValueError("JWKS response has no keys array")
        _jwks_cache, _jwks_cached_at = payload, now
        return payload
    except (URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="Unable to verify Supabase authentication right now.") from exc

def is_supabase_token(token: str) -> bool:
    try: return bool(SUPABASE_URL) and jwt.get_unverified_claims(token).get("iss") == f"{SUPABASE_URL}/auth/v1"
    except JWTError: return False

def verify_supabase_token(token: str) -> dict:
    if not SUPABASE_URL: raise HTTPException(status_code=503, detail="Supabase Auth is not configured.")
    try:
        header = jwt.get_unverified_header(token); kid = header.get("kid"); alg = header.get("alg")
        if not kid or alg not in ("ES256", "RS256"): raise JWTError("Unsupported JWT signing header")
        keys = _fetch_jwks().get("keys", [])
        key = next((item for item in keys if item.get("kid") == kid), None)
        if key is None:
            global _jwks_cached_at
            _jwks_cached_at = 0
            keys = _fetch_jwks().get("keys", [])
            key = next((item for item in keys if item.get("kid") == kid), None)
        if key is None: raise JWTError("Unknown signing key")
        claims = jwt.decode(token, key, algorithms=[alg], audience="authenticated", issuer=f"{SUPABASE_URL}/auth/v1", options={"require_sub":True,"require_exp":True,"require_iss":True,"require_aud":True})
        if not claims.get("email") or claims.get("email_verified") is False:
            raise HTTPException(status_code=401, detail="Email verification is required.", headers={"WWW-Authenticate":"Bearer"})
        return claims
    except HTTPException: raise
    except (JWTError, ValueError, TypeError, StopIteration) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired Supabase token.", headers={"WWW-Authenticate":"Bearer"}) from exc
