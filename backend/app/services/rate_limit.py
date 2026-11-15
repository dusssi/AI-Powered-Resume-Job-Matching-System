"""Process-local sliding-window limits for authenticated provider calls."""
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


copilot_rate_limiter = SlidingWindowRateLimiter()


def limit_copilot_chat(request: Request) -> None:
    copilot_rate_limiter.check(
        request, scope="copilot-chat", limit=20, window_seconds=60
    )


def limit_copilot_tool(request: Request) -> None:
    copilot_rate_limiter.check(
        request, scope="copilot-tool", limit=30, window_seconds=60
    )
