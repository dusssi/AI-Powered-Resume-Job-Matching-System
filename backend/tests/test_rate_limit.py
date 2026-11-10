import pytest
from fastapi import HTTPException
from types import SimpleNamespace

from backend.app.services.rate_limit import SlidingWindowRateLimiter


class FakeRequest:
    def __init__(self, host="192.0.2.10"):
        self.client = SimpleNamespace(host=host)


def test_sliding_window_rejects_excess_attempts_and_expires_old_entries(monkeypatch):
    import backend.app.services.rate_limit as rate_limit

    clock = [100.0]
    monkeypatch.setattr(rate_limit, "monotonic", lambda: clock[0])
    limiter = SlidingWindowRateLimiter()
    request = FakeRequest()

    limiter.check(request, scope="login", limit=2, window_seconds=60)
    limiter.check(request, scope="login", limit=2, window_seconds=60)
    with pytest.raises(HTTPException) as raised:
        limiter.check(request, scope="login", limit=2, window_seconds=60)
    assert raised.value.status_code == 429
    assert raised.value.headers["Retry-After"] == "60"

    clock[0] = 161.0
    limiter.check(request, scope="login", limit=2, window_seconds=60)


def test_sliding_window_scopes_are_isolated_by_client_and_route(monkeypatch):
    import backend.app.services.rate_limit as rate_limit

    monkeypatch.setattr(rate_limit, "monotonic", lambda: 200.0)
    limiter = SlidingWindowRateLimiter()
    limiter.check(FakeRequest("192.0.2.10"), scope="login", limit=1, window_seconds=60)
    limiter.check(FakeRequest("192.0.2.11"), scope="login", limit=1, window_seconds=60)
    limiter.check(FakeRequest("192.0.2.10"), scope="register", limit=1, window_seconds=60)
