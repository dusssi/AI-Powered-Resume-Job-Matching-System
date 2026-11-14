"""Minimal, server-side Greenhouse Harvest v3 OAuth client.

This module deliberately has no database or FastAPI dependencies. Tests can
inject a requests-compatible session so OAuth and API behavior is mocked.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, unquote, urljoin, urlsplit
import re

import requests

TOKEN_URL = "https://auth.greenhouse.io/token"
API_BASE_URL = "https://harvest.greenhouse.io"
DEFAULT_TIMEOUT_SECONDS = 15.0


class GreenhouseError(RuntimeError):
    """Sanitized Greenhouse integration error safe to show in API responses."""


@dataclass(frozen=True)
class GreenhouseConfig:
    client_id: str
    client_secret: str
    authorizing_user_id: str | None = None
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls) -> "GreenhouseConfig":
        client_id = os.getenv("GREENHOUSE_CLIENT_ID", "").strip()
        client_secret = os.getenv("GREENHOUSE_CLIENT_SECRET", "").strip()
        user_id = os.getenv("GREENHOUSE_AUTHORIZING_USER_ID", "").strip()

        if not client_id or not client_secret:
            raise GreenhouseError(
                "Greenhouse OAuth is not configured. Set "
                "GREENHOUSE_CLIENT_ID and GREENHOUSE_CLIENT_SECRET."
            )
        if user_id and not user_id.isdigit():
            raise GreenhouseError(
                "GREENHOUSE_AUTHORIZING_USER_ID must be a numeric Greenhouse user ID."
            )

        return cls(
            client_id=client_id,
            client_secret=client_secret,
            authorizing_user_id=user_id or None,
        )


class GreenhouseClient:
    """HTTP client with cached client-credentials tokens and one 401 retry."""

    def __init__(
        self,
        config: GreenhouseConfig,
        *,
        session: Any | None = None,
        clock=time.monotonic,
    ) -> None:
        if not config.client_id.strip() or not config.client_secret.strip():
            raise GreenhouseError("Greenhouse OAuth credentials must not be empty.")
        if config.timeout_seconds <= 0:
            raise GreenhouseError("Greenhouse request timeout must be positive.")

        self.config = config
        self.session = session if session is not None else requests.Session()
        self._clock = clock
        self._access_token: str | None = None
        self._token_expires_at = 0.0

    def _get_access_token(self) -> str:
        if self._access_token and self._clock() < self._token_expires_at:
            return self._access_token

        data = {"grant_type": "client_credentials"}
        if self.config.authorizing_user_id:
            data["sub"] = self.config.authorizing_user_id

        try:
            response = self.session.post(
                TOKEN_URL,
                auth=(self.config.client_id, self.config.client_secret),
                data=data,
                headers={"Accept": "application/json"},
                timeout=self.config.timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError, TypeError):
            raise GreenhouseError(
                "Greenhouse OAuth token request failed. Check credentials, "
                "network access, and the configured Greenhouse permissions."
            ) from None

        token = payload.get("access_token") if isinstance(payload, dict) else None
        if not isinstance(token, str) or not token.strip():
            raise GreenhouseError("Greenhouse OAuth response did not contain an access token.")

        try:
            expires_in = max(0, int(payload.get("expires_in", 300)))
        except (TypeError, ValueError):
            expires_in = 300

        # Refresh slightly early to avoid using a token at its expiry boundary.
        self._access_token = token
        self._token_expires_at = self._clock() + max(0, expires_in - 30)
        return token

    @staticmethod
    def _validate_path(path: str) -> str:
        if (
            not isinstance(path, str)
            or not path.startswith("/v3/")
            or path.startswith("//")
            or "://" in path
            or "\\" in path
            or "?" in path
            or "#" in path
        ):
            raise GreenhouseError("Greenhouse API path must be a relative Harvest v3 path.")

        # Reject traversal even when dot segments or separators are URL-encoded.
        decoded_path = unquote(path)
        segments = decoded_path.split("/")
        if (
            any(segment in {".", ".."} for segment in segments)
            or any("/" in segment or "\\" in segment for segment in segments)
            or "//" in decoded_path
        ):
            raise GreenhouseError("Greenhouse API path must not contain traversal segments.")
        return path

    def _request_response(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any | None = None,
    ):
        """Return a validated response; never expose provider response bodies."""
        relative_path = self._validate_path(path)
        method = method.upper()
        if method != "GET":
            raise GreenhouseError(
                "Greenhouse integration is read-only; only GET requests are allowed."
            )

        url = urljoin(API_BASE_URL + "/", relative_path.lstrip("/"))
        for attempt in range(2):
            token = self._get_access_token()
            try:
                response = self.session.request(
                    method,
                    url,
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                    params=params,
                    json=json,
                    timeout=self.config.timeout_seconds,
                )
            except requests.RequestException:
                raise GreenhouseError("Greenhouse API request failed due to a network error.") from None

            if response.status_code == 401 and attempt == 0:
                self._access_token = None
                self._token_expires_at = 0.0
                continue
            if response.status_code == 403:
                raise GreenhouseError(
                    "Greenhouse denied this request. Verify the authorizing user's access "
                    "and the OAuth scopes assigned to this integration."
                )
            if response.status_code == 429:
                raise GreenhouseError(
                    "Greenhouse rate limit reached. Retry the read-only sync after a delay."
                )
            try:
                response.raise_for_status()
            except requests.RequestException:
                raise GreenhouseError(
                    f"Greenhouse API request failed with HTTP {response.status_code}."
                ) from None
            return response

        raise GreenhouseError("Greenhouse authorization failed after renewing the access token.")

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any | None = None,
    ) -> Any:
        """Call a Harvest v3 path; errors are sanitized and never expose URLs."""
        response = self._request_response(method, path, params=params, json=json)
        if response.status_code == 204:
            return None
        try:
            return response.json()
        except (ValueError, TypeError):
            raise GreenhouseError("Greenhouse API returned an invalid JSON response.") from None

    @staticmethod
    def _next_cursor(link_header: str | None, expected_path: str) -> str | None:
        """Accept only same-origin Harvest v3 next links."""
        if not link_header:
            return None
        for part in link_header.split(","):
            if "rel=next" not in part.replace('"', "").replace(" ", "").lower():
                continue
            match = re.search(r"<([^>]+)>", part)
            if not match:
                raise GreenhouseError("Greenhouse pagination response was malformed.")
            parsed = urlsplit(match.group(1))
            try:
                port = parsed.port
            except ValueError:
                raise GreenhouseError("Greenhouse pagination link was malformed.") from None
            if (
                parsed.scheme != "https"
                or parsed.hostname != "harvest.greenhouse.io"
                or port not in {None, 443}
                or parsed.path != expected_path
                or parsed.username
                or parsed.password
                or parsed.fragment
            ):
                raise GreenhouseError("Greenhouse pagination link was not a trusted Harvest v3 URL.")
            cursor = parse_qs(parsed.query).get("cursor", [None])[0]
            if not cursor:
                raise GreenhouseError("Greenhouse pagination link did not contain a cursor.")
            return cursor
        return None

    def list_all(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        max_pages: int = 50,
        max_items: int = 5000,
    ) -> list[dict[str, Any]]:
        """Fetch a bounded cursor-paginated list using the official Link header.

        Repeating a read-only sync is safe because callers upsert by Greenhouse IDs.
        """
        relative_path = self._validate_path(path)
        if params is None:
            params = {}
        if not isinstance(params, dict):
            raise GreenhouseError("Greenhouse list parameters must be an object.")
        if not 1 <= max_pages <= 100 or not 1 <= max_items <= 10000:
            raise GreenhouseError("Greenhouse pagination limits are outside the safe range.")
        if "cursor" in params:
            raise GreenhouseError("Initial Greenhouse list parameters must not include a cursor.")
        page_params = dict(params)
        per_page = page_params.setdefault("per_page", 100)
        try:
            per_page_value = int(per_page)
        except (TypeError, ValueError):
            raise GreenhouseError("Greenhouse per_page must be an integer.") from None
        if not 1 <= per_page_value <= 500:
            raise GreenhouseError("Greenhouse per_page must be between 1 and 500.")

        results: list[dict[str, Any]] = []
        seen_cursors: set[str] = set()
        for _ in range(max_pages):
            response = self._request_response("GET", relative_path, params=page_params)
            if response.status_code == 204:
                payload = []
            else:
                try:
                    payload = response.json()
                except (ValueError, TypeError):
                    raise GreenhouseError("Greenhouse list response was not valid JSON.") from None
            if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
                raise GreenhouseError("Greenhouse list response had an unexpected data shape.")
            if len(results) + len(payload) > max_items:
                raise GreenhouseError("Greenhouse sync exceeded its configured record limit.")
            results.extend(payload)
            headers = getattr(response, "headers", {}) or {}
            cursor = self._next_cursor(headers.get("Link"), relative_path)
            if cursor is None:
                return results
            if cursor in seen_cursors:
                raise GreenhouseError("Greenhouse pagination returned a repeated cursor.")
            seen_cursors.add(cursor)
            page_params = {"cursor": cursor}
        raise GreenhouseError("Greenhouse sync exceeded its configured page limit.")
