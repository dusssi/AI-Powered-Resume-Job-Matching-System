"""Shared database throttling for authentication and provider calls."""
from __future__ import annotations

from collections import defaultdict, deque
from math import ceil
from threading import Lock
from time import monotonic
from time import time
import hashlib
import hmac
import os

from fastapi import HTTPException, Request
from sqlalchemy import case, delete
from sqlalchemy.exc import SQLAlchemyError
from ..database.connection import SessionLocal
from ..models.rate_limit import RateLimitBucket


class SlidingWindowRateLimiter:
    def __init__(self, *, max_keys: int = 10_000) -> None:
        self._attempts: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = Lock()
        self._max_keys = max_keys
        self._checks = 0

    def check(
        self,
        request: Request,
        *,
        scope: str,
        limit: int,
        window_seconds: int,
    ) -> None:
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
                    item_key
                    for item_key, queue in self._attempts.items()
                    if not queue or queue[-1] <= stale_cutoff
                ]
                for item_key in stale:
                    self._attempts.pop(item_key, None)


class SharedRateLimiter:
    """Atomic fixed windows shared across workers, including rejected attempts.

    Expired buckets are removed in the same transaction. Failure to persist a
    counter fails closed. Forwarded headers are deliberately not trusted here;
    configure the ASGI server's trusted proxy addresses at deployment.
    """

    def check(self, request, *, scope, limit, window_seconds, identity=None):
        host = getattr(getattr(request, "client", None), "host", None) or "unknown"
        key = hmac.new(os.environ["JWT_SECRET_KEY"].encode(),
            f"{scope}:{identity or host}".encode(), hashlib.sha256).hexdigest()
        now = int(time())
        table = RateLimitBucket.__table__
        try:
            with SessionLocal() as session:
                if session.bind.dialect.name == "postgresql":
                    from sqlalchemy.dialects.postgresql import insert
                else:
                    from sqlalchemy.dialects.sqlite import insert
                expired = table.c.expires_at <= now
                statement = insert(table).values(key=key, expires_at=now + window_seconds, attempts=1)
                statement = statement.on_conflict_do_update(
                    index_elements=[table.c.key],
                    set_={
                        "expires_at": case((expired, now + window_seconds), else_=table.c.expires_at),
                        "attempts": case((expired, 1), else_=table.c.attempts + 1),
                    },
                ).returning(table.c.attempts, table.c.expires_at)
                attempts, expires_at = session.execute(statement).one()
                session.execute(delete(table).where(table.c.expires_at <= now))
                session.commit()
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="Request protection is temporarily unavailable.") from None
        if attempts > limit:
            raise HTTPException(status_code=429,
                detail="Too many requests. Please wait before trying again.",
                headers={"Retry-After": str(max(1, expires_at - now))})


copilot_rate_limiter = SharedRateLimiter()


def limit_copilot_chat(request: Request) -> None:
    copilot_rate_limiter.check(
        request, scope="copilot-chat", limit=20, window_seconds=60
    )


def limit_copilot_tool(request: Request) -> None:
    copilot_rate_limiter.check(
        request, scope="copilot-tool", limit=30, window_seconds=60
    )


def limit_resume_suggestions(request: Request) -> None:
    copilot_rate_limiter.check(request, scope="resume-ai-suggestions", limit=10, window_seconds=60)


auth_rate_limiter = SharedRateLimiter()


def limit_auth_login(request: Request) -> None:
    auth_rate_limiter.check(
        request, scope="auth-login", limit=10, window_seconds=60
    )


def limit_auth_register(request: Request) -> None:
    auth_rate_limiter.check(
        request, scope="auth-register", limit=5, window_seconds=60
    )
