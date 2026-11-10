"""Small process-local sliding-window limiter for sensitive authentication routes.

Production multi-worker deployments must also enforce limits at a shared edge
or configure a shared rate-limit store; this in-memory guard is not distributed.
"""
from __future__ import annotations

from collections import defaultdict, deque
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


class SlidingWindowRateLimiter:
    def __init__(self, *, max_keys: int = 10_000) -> None:
        self._attempts: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = Lock()
        self._max_keys = max_keys
        self._checks = 0

    def clear(self) -> None:
        """Clear state; intended for isolated automated tests."""
        with self._lock:
            self._attempts.clear()
            self._checks = 0

    def check(self, request: Request, *, scope: str, limit: int, window_seconds: int) -> None:
        client = getattr(request, "client", None)
        host = getattr(client, "host", None) or "unknown"
        key = (scope, str(host))
        now = monotonic()
        with self._lock:
            attempts = self._attempts[key]
            cutoff = now - window_seconds
            while attempts and attempts[0] <= cutoff:
                attempts.popleft()
            if len(attempts) >= limit:
                retry_after = max(1, ceil(window_seconds - (now - attempts[0])))
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Please wait before trying again.",
                    headers={"Retry-After": str(retry_after)},
                )
            attempts.append(now)
            self._checks += 1
            if self._checks % 256 == 0 and len(self._attempts) > self._max_keys:
                stale_cutoff = now - max(window_seconds, 3600)
                stale = [
                    item_key for item_key, queue in self._attempts.items()
                    if not queue or queue[-1] <= stale_cutoff
                ]
                for item_key in stale:
                    self._attempts.pop(item_key, None)
                if len(self._attempts) > self._max_keys:
                    excess = len(self._attempts) - self._max_keys
                    oldest = sorted(
                        self._attempts.items(),
                        key=lambda entry: entry[1][-1] if entry[1] else 0.0,
                    )[:excess]
                    for item_key, _queue in oldest:
                        self._attempts.pop(item_key, None)


auth_rate_limiter = SlidingWindowRateLimiter()


def limit_auth_login(request: Request) -> None:
    auth_rate_limiter.check(request, scope="auth-login", limit=10, window_seconds=300)


def limit_auth_register(request: Request) -> None:
    auth_rate_limiter.check(request, scope="auth-register", limit=5, window_seconds=3600)


def limit_password_reset_request(request: Request) -> None:
    auth_rate_limiter.check(request, scope="password-reset", limit=5, window_seconds=900)


def limit_resume_upload(request: Request) -> None:
    auth_rate_limiter.check(request, scope="resume-upload", limit=10, window_seconds=3600)


def limit_copilot_chat(request: Request) -> None:
    auth_rate_limiter.check(request, scope="copilot-chat", limit=20, window_seconds=60)


def limit_copilot_tool(request: Request) -> None:
    auth_rate_limiter.check(request, scope="copilot-tool", limit=30, window_seconds=60)


def limit_resume_upload_id(request: Request) -> None:
    """Compatibility-named limiter used by the resume upload API."""
    auth_rate_limiter.check(request, scope="resume-upload", limit=10, window_seconds=3600)
