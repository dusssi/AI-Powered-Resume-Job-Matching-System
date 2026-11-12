"""Unit tests for the optional OpenAI-compatible provider adapter."""
import json

import pytest

from backend.app.services.copilot_provider import OpenAICompatibleAdapter, ProviderNotConfigured
from backend.app.services.copilot_orchestrator import ModelTurn


def test_provider_requires_server_side_key_and_model(monkeypatch):
    monkeypatch.delenv("COPILOT_API_KEY", raising=False)
    monkeypatch.delenv("COPILOT_MODEL", raising=False)
    with pytest.raises(ProviderNotConfigured):
        OpenAICompatibleAdapter()


def test_provider_defaults_to_openrouter(monkeypatch):
    monkeypatch.setenv("COPILOT_API_KEY", "test-key")
    monkeypatch.setenv("COPILOT_MODEL", "deepseek/deepseek-v4.1-flash-1017")
    monkeypatch.delenv("COPILOT_API_BASE_URL", raising=False)
    adapter = OpenAICompatibleAdapter()
    assert adapter.base_url == "https://openrouter.ai/api/v1"
    assert adapter.model == "deepseek/deepseek-v4.1-flash-1017"


def test_provider_rejects_non_https_endpoint(monkeypatch):
    monkeypatch.setenv("COPILOT_API_KEY", "test-key")
    monkeypatch.setenv("COPILOT_MODEL", "test-model")
    monkeypatch.setenv("COPILOT_API_BASE_URL", "http://localhost:8080/v1")
    with pytest.raises(ProviderNotConfigured):
        OpenAICompatibleAdapter()


def test_provider_converts_tool_calls_and_preserves_call_id(monkeypatch):
    monkeypatch.setenv("COPILOT_API_KEY", "test-key")
    monkeypatch.setenv("COPILOT_MODEL", "test-model")
    monkeypatch.setenv("COPILOT_API_BASE_URL", "https://provider.example/v1")
    monkeypatch.setenv("OPENROUTER_HTTP_REFERER", "https://careermatch.example")
    monkeypatch.setenv("OPENROUTER_APP_TITLE", "CareerMatch AI Test")
    adapter = OpenAICompatibleAdapter()

    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"choices": [{"message": {
                "content": None,
                "tool_calls": [{
                    "id": "call_abc",
                    "function": {
                        "name": "get_resume_summary",
                        "arguments": json.dumps({"resume_id": 9}),
                    },
                }],
            }}]}

    def fake_post(url, **kwargs):
        assert url == "https://provider.example/v1/chat/completions"
        assert kwargs["headers"]["Authorization"] == "Bearer test-key"
        assert kwargs["headers"]["HTTP-Referer"] == "https://careermatch.example"
        assert kwargs["headers"]["X-OpenRouter-Title"] == "CareerMatch AI Test"
        assert kwargs["json"]["parallel_tool_calls"] is False
        assert kwargs["timeout"] == (5, 45)
        return Response()

    monkeypatch.setattr("backend.app.services.copilot_provider.requests.post", fake_post)
    turn = adapter.complete(messages=[{"role": "user", "content": "Summarize"}], tools=[{
        "name": "get_resume_summary", "description": "Read my resume."
    }])
    assert isinstance(turn, ModelTurn)
    assert turn.tool_calls[0].call_id == "call_abc"
    assert turn.tool_calls[0].arguments == {"resume_id": 9}


def test_provider_tool_schemas_disallow_extra_properties():
    schema = OpenAICompatibleAdapter._tool_schema({
        "name": "get_resume_summary", "description": "Read my resume."
    })
    assert schema["function"]["parameters"]["additionalProperties"] is False
