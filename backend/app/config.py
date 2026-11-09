"""Validated application configuration with conservative local defaults."""

import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def cors_allowed_origins() -> list[str]:
    """Read a comma-separated origin list; reject unsafe or malformed values."""

    raw = os.getenv("CORS_ALLOWED_ORIGINS")
    if raw is None:
        return list(DEFAULT_CORS_ORIGINS)
    if not raw.strip():
        raise RuntimeError("CORS_ALLOWED_ORIGINS must contain at least one origin.")

    origins: list[str] = []
    for entry in raw.split(","):
        value = entry.strip()
        try:
            parsed = urlsplit(value)
            # Accessing .port also validates malformed/non-numeric ports.
            _ = parsed.port
        except ValueError as exc:
            raise RuntimeError("CORS_ALLOWED_ORIGINS contains an invalid origin.") from exc

        if (
            not value
            or value == "*"
            or parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
            or (
                parsed.scheme == "http"
                and parsed.hostname.lower() not in ("localhost", "127.0.0.1", "::1")
            )
        ):
            raise RuntimeError("CORS_ALLOWED_ORIGINS contains an invalid origin.")

        normalized = f"{parsed.scheme.lower()}://{parsed.netloc.rstrip('/')}"
        if normalized not in origins:
            origins.append(normalized)

    return origins


def _bounded_int(name: str, default: int, maximum: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a positive integer no greater than {maximum}.") from exc
    if value < 1 or value > maximum:
        raise RuntimeError(f"{name} must be a positive integer no greater than {maximum}.")
    return value


# Keep the existing 5 MiB upload contract. Operators can tune the caps within
# hard ceilings so a deployment typo cannot disable the resource limits.
MAX_RESUME_UPLOAD_BYTES = _bounded_int("RESUME_MAX_UPLOAD_BYTES", 5 * 1024 * 1024, 20 * 1024 * 1024)
MAX_RESUME_PAGES = _bounded_int("RESUME_MAX_PDF_PAGES", 100, 1000)
MAX_RESUME_EXTRACTED_CHARS = _bounded_int("RESUME_MAX_EXTRACTED_CHARS", 100_000, 1_000_000)
MAX_RESUME_OCR_PAGES = _bounded_int("RESUME_MAX_OCR_PAGES", 10, 50)
