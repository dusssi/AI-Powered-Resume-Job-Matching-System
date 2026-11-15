import json

import pytest

from backend.app.services.copilot_provider import (
    OpenRouterProvider,
    ProviderNotConfigured,
    ProviderResponseError,
)


def test_provider_requires_api_key_and_model(monkeypatch):
    monkeypatch.delenv("COPILOT_API_KEY", raising=False)
    monkeypatch.setenv("COPILOT_MODEL", "test-model")
    with pytest.raises(ProviderNotConfigured):
        OpenRouterProvider()


def test_provider_sends_only_allowlisted_function_tools(monkeypatch):
    monkeypatch.setenv("COPILOT_API_KEY", "test-secret")
    monkeypatch.setenv("COPILOT_MODEL", "test-model")
    calls = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Hello."}}]}

    def post(url, **kwargs):
        calls["url"] = url
        calls["kwargs"] = kwargs
        return Response()

    monkeypatch.setattr("backend.app.services.copilot_provider.requests.post", post)
    provider = OpenRouterProvider()
    turn = provider.complete(
        messages=[{"role": "user", "content": "Hello"}],
        tools=[{
            "name": "get_resume_summary",
            "description": "Read resume metadata.",
            "access": "read",
        }],
    )

    assert turn.text == "Hello."
    assert calls["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert calls["kwargs"]["headers"]["Authorization"] == "Bearer test-secret"
    assert calls["kwargs"]["json"]["tools"][0]["function"]["name"] == "get_resume_summary"
    assert "shell" not in json.dumps(calls["kwargs"]["json"]["tools"])


def test_provider_rejects_unregistered_tools_before_network_call(monkeypatch):
    monkeypatch.setenv("COPILOT_API_KEY", "test-secret")
    monkeypatch.setenv("COPILOT_MODEL", "test-model")
    monkeypatch.setattr(
        "backend.app.services.copilot_provider.requests.post",
        lambda *args, **kwargs: pytest.fail("network call"),
    )
    provider = OpenRouterProvider()
    with pytest.raises(ProviderResponseError, match="unsupported Copilot tool"):
        provider.complete(
            messages=[{"role": "user", "content": "Hello"}],
            tools=[{"name": "run_shell", "description": "bad", "access": "read"}],
        )
