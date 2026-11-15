import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, DeclarativeBase


BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is not configured in the project root .env"
    )


SUPPORTED_DRIVERS = ("postgresql", "postgresql+psycopg", "postgresql+psycopg2", "sqlite")

_ENCODING_HINT = (
    "Reserved characters in the password must be percent-encoded: "
    "p@ss:w/rd becomes p%40ss%3Aw%2Frd. "
    "Example: postgresql://user:p%40ss%3Aw%2Frd@host:5433/resume_match"
)


def validate_database_url(raw: str) -> str:
    """Fail fast on a malformed DATABASE_URL with an actionable message."""

    if raw.count("@") > 1:
        raise RuntimeError(
            "DATABASE_URL contains more than one '@', which usually means an "
            "unencoded character in the password. " + _ENCODING_HINT
        )
    try:
        url = make_url(raw)
    except Exception as exc:  # SQLAlchemy raises ArgumentError on bad URLs
        raise RuntimeError(
            f"DATABASE_URL could not be parsed: {exc}. " + _ENCODING_HINT
        ) from exc
    if url.drivername not in SUPPORTED_DRIVERS:
        raise RuntimeError(
            f"Unsupported DATABASE_URL driver '{url.drivername}'. "
            f"Use one of: {', '.join(SUPPORTED_DRIVERS)}."
        )
    if url.get_backend_name() == "postgresql" and not url.database:
        raise RuntimeError(
            "DATABASE_URL is missing the database name, e.g. "
            "postgresql://user:password@host:5432/resume_match."
        )
    return raw


validate_database_url(DATABASE_URL)


engine = create_engine(
    DATABASE_URL,
    echo=False,
)


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()