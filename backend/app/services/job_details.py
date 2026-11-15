"""Job advert detail resolution for a stored match snapshot.

Adzuna's public Jobs API documents its search response ``description`` as
"truncated to 500 characters" and its published OpenAPI path list exposes no
job-by-id details route (see https://developer.adzuna.com/docs/search and
https://developer.adzuna.com/swagger/spec/test2.json, reviewed 2026-11-15).
A complete advert therefore cannot be fetched from that API as documented.

This module never fabricates advert text. It returns the stored provider
excerpt, labelled as an excerpt, and only replaces it with a longer description
when an operator has configured a provider details endpoint explicitly through
``JOB_DETAILS_URL_TEMPLATE``. Provider responses are cached briefly and
throttled so a dashboard refresh cannot hammer the provider.
"""
from __future__ import annotations

import os
import re
import threading
import time
from urllib.parse import quote

import requests

#: Adzuna documents its search description as truncated to 500 characters.
EXCERPT_CHARACTER_LIMIT = 500
DEFAULT_TIMEOUT_SECONDS = 8.0
DEFAULT_CACHE_TTL_SECONDS = 6 * 60 * 60
DEFAULT_FAILURE_TTL_SECONDS = 60.0
DEFAULT_MIN_INTERVAL_SECONDS = 1.0

_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_LOCK = threading.Lock()
_LAST_CALL_AT = 0.0

_LIST_ITEM_PATTERN = re.compile(r"<\s*li[^>]*>", re.IGNORECASE)
_BLOCK_TAG_PATTERN = re.compile(
    r"<\s*(?:br|/?(?:p|div|li|ul|ol|h[1-6]))[^>]*>",
    re.IGNORECASE,
)
_TAG_STRIPPER = re.compile(r"<[^>]+>")
_WHITESPACE = re.compile(r"[ \t\u00a0]+")
_BLANK_LINES = re.compile(r"\n{3,}")


class JobDetailsUnavailable(RuntimeError):
    """Raised when configured provider details cannot be retrieved."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def provider_details_supported() -> bool:
    """Whether an operator has configured a provider details endpoint."""
    return bool(_endpoint_template())


def _endpoint_template() -> str:
    return (os.getenv("JOB_DETAILS_URL_TEMPLATE") or "").strip()


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "") or default)
    except (TypeError, ValueError):
        return default


def clear_cache() -> None:
    """Drop cached provider responses (used by tests and admin tooling)."""
    global _LAST_CALL_AT
    with _CACHE_LOCK:
        _CACHE.clear()
        _LAST_CALL_AT = 0.0


def _cache_read(key: str) -> dict | None:
    with _CACHE_LOCK:
        entry = _CACHE.get(key)
        if entry is None:
            return None
        expires_at, payload = entry
        if expires_at <= time.monotonic():
            _CACHE.pop(key, None)
            return None
        return payload


def _cache_write(key: str, payload: dict, ttl: float) -> None:
    with _CACHE_LOCK:
        _CACHE[key] = (time.monotonic() + ttl, payload)


def _throttle() -> None:
    """Space provider calls so a burst cannot breach provider rate limits."""
    global _LAST_CALL_AT
    minimum = _env_float(
        "JOB_DETAILS_MIN_INTERVAL_SECONDS",
        DEFAULT_MIN_INTERVAL_SECONDS,
    )
    with _CACHE_LOCK:
        wait = minimum - (time.monotonic() - _LAST_CALL_AT)
        _LAST_CALL_AT = time.monotonic() + max(0.0, wait)
    if wait > 0:
        time.sleep(wait)


def normalize_description_text(value: str) -> str:
    """Turn advert HTML or wrapped plain text into readable paragraphs."""
    text = _LIST_ITEM_PATTERN.sub("\n- ", value or "")
    text = _BLOCK_TAG_PATTERN.sub("\n", text)
    text = _TAG_STRIPPER.sub("", text)
    text = (
        text.replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u2022", "-")
        .replace("\u00a0", " ")
    )
    lines = [_WHITESPACE.sub(" ", line).strip() for line in text.split("\n")]
    joined = "\n".join(lines)
    return _BLANK_LINES.sub("\n\n", joined).strip()


def _extract_description(payload) -> str:
    """Pull advert text out of an unknown provider payload shape."""
    if isinstance(payload, dict):
        direct = payload.get("description")
        if isinstance(direct, str) and direct.strip():
            return direct
        for key in ("ad", "job", "result", "data"):
            nested = payload.get(key)
            if isinstance(nested, dict):
                found = _extract_description(nested)
                if found:
                    return found
        results = payload.get("results")
        if isinstance(results, list):
            for entry in results:
                found = _extract_description(entry)
                if found:
                    return found
    elif isinstance(payload, list):
        for entry in payload:
            found = _extract_description(entry)
            if found:
                return found
    return ""


def fetch_provider_description(external_id: str) -> dict:
    """Fetch one advert from the configured provider details endpoint.

    Returns ``{"description": str, "cached": bool}``. Raises
    :class:`JobDetailsUnavailable` when the endpoint is not configured, the
    advert no longer exists, or the provider cannot be reached. Credentials are
    sent as request parameters and are never logged or returned.
    """
    template = _endpoint_template()
    if not template:
        raise JobDetailsUnavailable("provider_details_not_supported")

    key = str(external_id)
    cached = _cache_read(key)
    if cached is not None:
        if cached.get("missing"):
            raise JobDetailsUnavailable("provider_details_unavailable")
        return {**cached, "cached": True}

    url = template.format(external_id=quote(key, safe=""))
    params = {}
    app_id = os.getenv("ADZUNA_APP_ID")
    app_key = os.getenv("ADZUNA_APP_KEY")
    if app_id:
        params["app_id"] = app_id
    if app_key:
        params["app_key"] = app_key

    _throttle()
    try:
        response = requests.get(
            url,
            params=params or None,
            timeout=_env_float(
                "JOB_DETAILS_TIMEOUT_SECONDS",
                DEFAULT_TIMEOUT_SECONDS,
            ),
        )
    except requests.RequestException as exc:
        # Never surface the exception text: the URL carries provider keys.
        raise JobDetailsUnavailable("provider_details_failed") from exc

    if response.status_code == 404:
        _cache_write(
            key,
            {"missing": True},
            _env_float(
                "JOB_DETAILS_FAILURE_TTL_SECONDS",
                DEFAULT_FAILURE_TTL_SECONDS,
            ),
        )
        raise JobDetailsUnavailable("provider_details_unavailable")
    if response.status_code >= 400:
        raise JobDetailsUnavailable("provider_details_failed")

    try:
        payload = response.json()
    except ValueError as exc:
        raise JobDetailsUnavailable("provider_details_failed") from exc

    description = normalize_description_text(_extract_description(payload))
    if not description:
        _cache_write(
            key,
            {"missing": True},
            _env_float(
                "JOB_DETAILS_FAILURE_TTL_SECONDS",
                DEFAULT_FAILURE_TTL_SECONDS,
            ),
        )
        raise JobDetailsUnavailable("provider_details_unavailable")

    _cache_write(
        key,
        {"description": description},
        _env_float("JOB_DETAILS_CACHE_TTL_SECONDS", DEFAULT_CACHE_TTL_SECONDS),
    )
    return {"description": description, "cached": False}


def looks_truncated(value: str) -> bool:
    """Whether a stored description looks like a provider excerpt."""
    text = (value or "").strip()
    if not text:
        return False
    if len(text) >= EXCERPT_CHARACTER_LIMIT:
        return True
    return text.endswith("\u2026") or text.endswith("...")


def resolve_job_details(snapshot, *, fetcher=None) -> dict:
    """Build the advert-detail payload for one stored match snapshot.

    ``fetcher`` is injectable so tests never touch the network.
    """
    stored = (snapshot.description or "").strip()
    excerpt_truncated = looks_truncated(stored)
    supported = provider_details_supported()

    description = stored
    source = "provider_excerpt"
    complete = False
    fallback_reason: str | None = None
    cached = False

    if not supported:
        fallback_reason = "provider_details_not_supported"
    else:
        try:
            result = (fetcher or fetch_provider_description)(snapshot.external_id)
        except JobDetailsUnavailable as exc:
            fallback_reason = exc.reason
        else:
            fetched = (result or {}).get("description") or ""
            if fetched and len(fetched) > len(stored):
                description = fetched
                source = "provider_details"
                complete = True
                cached = bool((result or {}).get("cached"))
            else:
                fallback_reason = "provider_details_unavailable"

    return {
        "external_id": snapshot.external_id,
        "title": snapshot.title or "",
        "company": snapshot.company or "",
        "location": snapshot.location or "",
        "url": snapshot.url or "",
        "category": snapshot.category,
        "contract_time": snapshot.contract_time,
        "description": description,
        "description_source": source,
        "description_complete": complete,
        "description_characters": len(description),
        "excerpt_truncated": excerpt_truncated,
        "provider_details_supported": supported,
        "fallback_reason": fallback_reason,
        "cached": cached,
    }
