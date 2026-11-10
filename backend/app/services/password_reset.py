"""SMTP delivery for password reset links; tokens are never logged."""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from urllib.parse import urlencode, urlsplit


class PasswordResetDeliveryError(RuntimeError):
    """Raised when secure password-reset email delivery is unavailable."""


def _configuration() -> dict[str, object]:
    host = os.getenv("EMAIL_SMTP_HOST", "").strip()
    username = os.getenv("EMAIL_SMTP_USERNAME", "").strip()
    password = os.getenv("EMAIL_SMTP_PASSWORD", "")
    sender = os.getenv("EMAIL_FROM_ADDRESS", "").strip()
    frontend = os.getenv("FRONTEND_BASE_URL", "").strip()
    if not all((host, username, password, sender, frontend)):
        raise PasswordResetDeliveryError("Password recovery email delivery is not configured.")
    try:
        port = int(os.getenv("EMAIL_SMTP_PORT", "587"))
    except ValueError as exc:
        raise PasswordResetDeliveryError("Password recovery email delivery is not configured.") from exc
    if not 1 <= port <= 65535:
        raise PasswordResetDeliveryError("Password recovery email delivery is not configured.")
    parsed = urlsplit(frontend)
    if (
        parsed.scheme not in {"https", "http"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or (parsed.scheme == "http" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"})
    ):
        raise PasswordResetDeliveryError("FRONTEND_BASE_URL must be HTTPS except for local development.")
    use_ssl = os.getenv("EMAIL_SMTP_SSL", "false").strip().lower() in {"1", "true", "yes"}
    use_starttls = os.getenv("EMAIL_SMTP_STARTTLS", "true").strip().lower() in {"1", "true", "yes"}
    if use_ssl and use_starttls:
        raise PasswordResetDeliveryError("Configure either SMTP SSL or STARTTLS, not both.")
    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "sender": sender,
        "frontend": frontend.rstrip("/"),
        "use_ssl": use_ssl,
        "use_starttls": use_starttls,
    }


def validate_password_reset_delivery() -> None:
    _configuration()


def send_password_reset_email(recipient: str, raw_token: str) -> None:
    config = _configuration()
    link = f"{config['frontend']}/reset-password?{urlencode({'token': raw_token})}"
    message = EmailMessage()
    message["Subject"] = "Reset your CareerMatch AI password"
    message["From"] = str(config["sender"])
    message["To"] = recipient
    message.set_content(
        "A password reset was requested for your CareerMatch AI account.\n\n"
        f"Use this one-time link within 30 minutes:\n{link}\n\n"
        "If you did not request this change, you can ignore this email. "
        "Your password will not change unless the link is used."
    )
    try:
        if config["use_ssl"]:
            with smtplib.SMTP_SSL(str(config["host"]), int(config["port"]), timeout=10) as server:
                server.login(str(config["username"]), str(config["password"]))
                server.send_message(message)
        else:
            with smtplib.SMTP(str(config["host"]), int(config["port"]), timeout=10) as server:
                server.ehlo()
                if config["use_starttls"]:
                    server.starttls()
                    server.ehlo()
                server.login(str(config["username"]), str(config["password"]))
                server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise PasswordResetDeliveryError("Password recovery email could not be delivered.") from exc
