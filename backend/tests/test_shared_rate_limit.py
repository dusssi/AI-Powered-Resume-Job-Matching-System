from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from backend.app.services.rate_limit import SharedRateLimiter


def request(host="127.0.0.1"):
    return Request({"type": "http", "client": (host, 1234), "headers": []})


def test_independent_instances_share_atomic_limit():
    def attempt(_):
        try:
            SharedRateLimiter().check(request(), scope="concurrent", limit=3, window_seconds=60)
            return 200
        except HTTPException as exc:
            return exc.status_code
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(attempt, range(12)))
    assert results.count(200) == 3
    assert results.count(429) == 9


def test_account_limit_is_shared_across_addresses_and_expires(monkeypatch):
    monkeypatch.setattr("backend.app.services.rate_limit.time", lambda: 1000)
    for host in ("host-a", "host-b"):
        SharedRateLimiter().check(request(host), scope="account", identity="test@example.test",
            limit=2, window_seconds=60)
    with pytest.raises(HTTPException) as error:
        SharedRateLimiter().check(request("host-c"), scope="account", identity="test@example.test",
            limit=2, window_seconds=60)
    assert error.value.status_code == 429
    assert error.value.headers["Retry-After"] == "60"
    monkeypatch.setattr("backend.app.services.rate_limit.time", lambda: 1060)
    SharedRateLimiter().check(request(), scope="account", identity="test@example.test",
        limit=2, window_seconds=60)


def test_storage_outage_fails_closed(monkeypatch):
    from sqlalchemy.exc import OperationalError
    def unavailable():
        raise OperationalError("hidden", {}, Exception("hidden"))
    monkeypatch.setattr("backend.app.services.rate_limit.SessionLocal", unavailable)
    with pytest.raises(HTTPException) as error:
        SharedRateLimiter().check(request(), scope="outage", limit=2, window_seconds=60)
    assert error.value.status_code == 503
    assert "hidden" not in error.value.detail
