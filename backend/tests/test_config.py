import pytest

from backend.app.config import cors_allowed_origins


def test_cors_defaults_preserve_local_frontend_origins(monkeypatch):
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)

    assert cors_allowed_origins() == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_cors_accepts_configured_origins_and_removes_duplicates(monkeypatch):
    monkeypatch.setenv(
        "CORS_ALLOWED_ORIGINS",
        "https://careermatch.example, https://careermatch.example/",
    )

    assert cors_allowed_origins() == ["https://careermatch.example"]


@pytest.mark.parametrize(
    "value",
    [
        "",
        "*",
        "https://example.test/path",
        "ftp://example.test",
        "http://public.example",
        "not-an-origin",
    ],
)
def test_cors_rejects_empty_wildcard_and_malformed_origins(monkeypatch, value):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", value)

    with pytest.raises(RuntimeError, match="CORS_ALLOWED_ORIGINS"):
        cors_allowed_origins()
