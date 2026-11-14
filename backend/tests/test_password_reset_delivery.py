"""Unit tests for Brevo-compatible SMTP password-reset delivery."""

import smtplib

import pytest

from backend.app.services.password_reset import (
    PasswordResetDeliveryError,
    _configuration,
    send_password_reset_email,
)


def _brevo_env(monkeypatch):
    monkeypatch.setenv("EMAIL_SMTP_HOST", "smtp-relay.brevo.com")
    monkeypatch.setenv("EMAIL_SMTP_PORT", "587")
    monkeypatch.setenv("EMAIL_SMTP_USERNAME", "brevo-login")
    monkeypatch.setenv("EMAIL_SMTP_PASSWORD", "brevo-smtp-key")
    monkeypatch.setenv("EMAIL_FROM_ADDRESS", "verified@example.test")
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://careermatch.example.test")
    monkeypatch.setenv("EMAIL_SMTP_STARTTLS", "true")
    monkeypatch.setenv("EMAIL_SMTP_SSL", "false")


def test_brevo_smtp_configuration_uses_starttls(monkeypatch):
    _brevo_env(monkeypatch)
    config = _configuration()
    assert config["host"] == "smtp-relay.brevo.com"
    assert config["port"] == 587
    assert config["use_starttls"] is True
    assert config["use_ssl"] is False


def test_smtp_requires_sender_and_frontend_configuration(monkeypatch):
    _brevo_env(monkeypatch)
    monkeypatch.delenv("EMAIL_FROM_ADDRESS")
    with pytest.raises(PasswordResetDeliveryError, match="not configured"):
        _configuration()


def test_smtp_rejects_non_local_http_frontend(monkeypatch):
    _brevo_env(monkeypatch)
    monkeypatch.setenv("FRONTEND_BASE_URL", "http://careermatch.example.test")
    with pytest.raises(PasswordResetDeliveryError, match="HTTPS"):
        _configuration()


def test_smtp_rejects_ssl_and_starttls_together(monkeypatch):
    _brevo_env(monkeypatch)
    monkeypatch.setenv("EMAIL_SMTP_SSL", "true")
    with pytest.raises(PasswordResetDeliveryError, match="either SMTP SSL or STARTTLS"):
        _configuration()


def test_smtp_starttls_delivery_sends_one_time_reset_link(monkeypatch):
    _brevo_env(monkeypatch)
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port, timeout))

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def ehlo(self):
            calls.append(("ehlo",))

        def starttls(self):
            calls.append(("starttls",))

        def login(self, username, password):
            calls.append(("login", username, password))

        def send_message(self, message):
            calls.append(("send", message["To"], message["Subject"], message.get_content()))

    monkeypatch.setattr("backend.app.services.password_reset.smtplib.SMTP", FakeSMTP)
    send_password_reset_email("candidate@example.test", "one-time-token")
    assert ("connect", "smtp-relay.brevo.com", 587, 10) in calls
    assert ("starttls",) in calls
    assert ("login", "brevo-login", "brevo-smtp-key") in calls
    sent = next(call for call in calls if call[0] == "send")
    assert sent[1] == "candidate@example.test"
    assert "one-time-token" in sent[3]
    assert "#token=one-time-token" in sent[3]
    assert "reset-password?token=" not in sent[3]
    assert "within 30 minutes" in sent[3]


def test_smtp_failure_is_sanitized(monkeypatch):
    _brevo_env(monkeypatch)

    class BrokenSMTP:
        def __init__(self, *_args, **_kwargs):
            raise smtplib.SMTPConnectError(421, b"provider-secret-detail")

    monkeypatch.setattr("backend.app.services.password_reset.smtplib.SMTP", BrokenSMTP)
    with pytest.raises(PasswordResetDeliveryError, match="could not be delivered") as exc:
        send_password_reset_email("candidate@example.test", "token")
    assert "provider-secret-detail" not in str(exc.value)
