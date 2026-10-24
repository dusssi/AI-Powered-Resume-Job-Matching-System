"""Focused unit tests for Supabase JWT validation helpers."""
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.services.supabase_auth import verify_supabase_token


def test_rejects_missing_supabase_configuration():
    with patch("app.services.supabase_auth.SUPABASE_URL", ""), patch(
        "app.services.supabase_auth._fetch_jwks", side_effect=AssertionError("must not fetch")
    ):
        with pytest.raises(HTTPException) as exc:
            verify_supabase_token("header.payload.signature")
    assert exc.value.status_code == 503


def test_rejects_malformed_token():
    with patch("app.services.supabase_auth.SUPABASE_URL", "https://example.supabase.co"):
        with pytest.raises(HTTPException) as exc:
            verify_supabase_token("not-a-jwt")
    assert exc.value.status_code == 401
