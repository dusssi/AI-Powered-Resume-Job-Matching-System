"""Mocked tests for the Greenhouse Harvest v3 client; no network calls."""
import requests
import pytest

from backend.app.integrations.greenhouse import (
    GreenhouseClient,
    GreenhouseConfig,
    GreenhouseError,
    TOKEN_URL,
)


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None):
        self.status_code = status_code
        self.headers = headers or {}
        self.payload = payload if payload is not None else {"access_token": "token-1", "expires_in": 3600}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class FakeSession:
    def __init__(self, token_responses=None, api_responses=None):
        self.token_responses = list(token_responses or [FakeResponse()])
        self.api_responses = list(api_responses or [FakeResponse(payload={"data": []})])
        self.post_calls = []
        self.request_calls = []

    def post(self, url, **kwargs):
        self.post_calls.append((url, kwargs))
        return self.token_responses.pop(0)

    def request(self, method, url, **kwargs):
        self.request_calls.append((method, url, kwargs))
        return self.api_responses.pop(0)


def config(**kwargs):
    return GreenhouseConfig(client_id="client-id", client_secret="client-secret", **kwargs)


def test_token_request_uses_client_credentials_and_basic_auth():
    session = FakeSession()
    client = GreenhouseClient(config(authorizing_user_id="1234"), session=session)

    assert client._get_access_token() == "token-1"
    url, call = session.post_calls[0]
    assert url == TOKEN_URL
    assert call["auth"] == ("client-id", "client-secret")
    assert call["data"] == {"grant_type": "client_credentials", "sub": "1234"}
    assert call["timeout"] > 0


def test_token_is_cached():
    session = FakeSession()
    client = GreenhouseClient(config(), session=session)

    assert client._get_access_token() == "token-1"
    assert client._get_access_token() == "token-1"
    assert len(session.post_calls) == 1


def test_request_sends_bearer_token_and_returns_json():
    session = FakeSession(api_responses=[FakeResponse(payload={"jobs": []})])
    client = GreenhouseClient(config(), session=session)

    assert client.request("GET", "/v3/job_posts", params={"per_page": 10}) == {"jobs": []}
    method, url, call = session.request_calls[0]
    assert method == "GET"
    assert url == "https://harvest.greenhouse.io/v3/job_posts"
    assert call["headers"]["Authorization"] == "Bearer token-1"
    assert call["params"] == {"per_page": 10}


def test_401_renews_token_and_retries_once():
    session = FakeSession(
        token_responses=[
            FakeResponse(payload={"access_token": "old-token", "expires_in": 3600}),
            FakeResponse(payload={"access_token": "new-token", "expires_in": 3600}),
        ],
        api_responses=[
            FakeResponse(status_code=401, payload={}),
            FakeResponse(payload={"ok": True}),
        ],
    )
    client = GreenhouseClient(config(), session=session)

    assert client.request("GET", "/v3/job_posts") == {"ok": True}
    assert len(session.post_calls) == 2
    assert len(session.request_calls) == 2
    assert session.request_calls[1][2]["headers"]["Authorization"] == "Bearer new-token"


def test_403_has_permission_guidance_without_raw_response():
    session = FakeSession(api_responses=[FakeResponse(status_code=403, payload={"secret": "hidden"})])
    client = GreenhouseClient(config(), session=session)

    with pytest.raises(GreenhouseError, match="scopes"):
        client.request("GET", "/v3/job_posts")


def test_429_is_sanitized():
    session = FakeSession(api_responses=[FakeResponse(status_code=429, payload={"detail": "sensitive"})])
    client = GreenhouseClient(config(), session=session)

    with pytest.raises(GreenhouseError, match="rate limit"):
        client.request("GET", "/v3/job_posts")


@pytest.mark.parametrize("path", ["https://evil.example/v3/jobs", "//evil.example/v3/jobs", "/v1/jobs", "v3/jobs", "/v3/../v3/jobs", "/v3/%2e%2e/v3/jobs", "/v3/jobs%2f..%2fsecret", "/v3//jobs", "/v3/jobs?next=/v3/other", "/v3/jobs#fragment"])
def test_rejects_non_v3_or_external_paths(path):
    client = GreenhouseClient(config(), session=FakeSession())

    with pytest.raises(GreenhouseError, match="Greenhouse API path"):
        client.request("GET", path)


def test_from_env_requires_credentials(monkeypatch):
    monkeypatch.delenv("GREENHOUSE_CLIENT_ID", raising=False)
    monkeypatch.delenv("GREENHOUSE_CLIENT_SECRET", raising=False)

    with pytest.raises(GreenhouseError, match="not configured"):
        GreenhouseConfig.from_env()


def test_from_env_rejects_non_numeric_authorizing_user_id(monkeypatch):
    monkeypatch.setenv("GREENHOUSE_CLIENT_ID", "client-id")
    monkeypatch.setenv("GREENHOUSE_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("GREENHOUSE_AUTHORIZING_USER_ID", "not-a-number")

    with pytest.raises(GreenhouseError, match="numeric"):
        GreenhouseConfig.from_env()


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_greenhouse_client_rejects_external_write_methods(method):
    session = FakeSession()
    client = GreenhouseClient(config(), session=session)

    with pytest.raises(GreenhouseError, match="read-only"):
        client.request(method, "/v3/some_resource/1")

    assert session.request_calls == []


def test_list_all_follows_only_trusted_cursor_links():
    session = FakeSession(api_responses=[
        FakeResponse(payload=[{"id": 1}], headers={"Link": '<https://harvest.greenhouse.io/v3/job_posts?cursor=next-1>; rel="next"'}),
        FakeResponse(payload=[{"id": 2}]),
    ])
    client = GreenhouseClient(config(), session=session)
    assert client.list_all("/v3/job_posts", params={"per_page": 100}) == [{"id": 1}, {"id": 2}]
    assert session.request_calls[0][2]["params"] == {"per_page": 100}
    assert session.request_calls[1][2]["params"] == {"cursor": "next-1"}


@pytest.mark.parametrize("link", [
    '<https://evil.example/v3/job_posts?cursor=x>; rel="next"',
    '<http://harvest.greenhouse.io/v3/job_posts?cursor=x>; rel="next"',
    '<https://harvest.greenhouse.io/v3/candidates?cursor=x>; rel="next"',
    '<https://harvest.greenhouse.io/v3/job_posts>; rel="next"',
])
def test_list_all_rejects_untrusted_or_malformed_next_links(link):
    session = FakeSession(api_responses=[FakeResponse(payload=[], headers={"Link": link})])
    client = GreenhouseClient(config(), session=session)
    with pytest.raises(GreenhouseError, match="pagination"):
        client.list_all("/v3/job_posts")


def test_list_all_enforces_item_limit_and_expected_list_shape():
    client = GreenhouseClient(config(), session=FakeSession(api_responses=[FakeResponse(payload=[{"id": 1}, {"id": 2}])]))
    with pytest.raises(GreenhouseError, match="record limit"):
        client.list_all("/v3/job_posts", max_items=1)
    wrong_shape = GreenhouseClient(config(), session=FakeSession(api_responses=[FakeResponse(payload={"data": []})]))
    with pytest.raises(GreenhouseError, match="data shape"):
        wrong_shape.list_all("/v3/job_posts")


def test_list_all_rejects_repeated_cursor():
    link = '<https://harvest.greenhouse.io/v3/job_posts?cursor=repeat>; rel="next"'
    session = FakeSession(api_responses=[
        FakeResponse(payload=[{"id": 1}], headers={"Link": link}),
        FakeResponse(payload=[{"id": 2}], headers={"Link": link}),
    ])
    client = GreenhouseClient(config(), session=session)
    with pytest.raises(GreenhouseError, match="repeated cursor"):
        client.list_all("/v3/job_posts")
