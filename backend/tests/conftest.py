"""Test harness for the backend.

Everything here runs against a temporary SQLite database with fake
credentials. Nothing talks to PostgreSQL, Adzuna or Hugging Face, and the
spaCy / SentenceTransformer / FAISS modules are never imported by the
profile tests.

The environment is configured *before* any ``backend.app`` import because
``database.connection`` creates its engine at import time. Values are
assigned (not ``setdefault``) so a real DATABASE_URL in the shell or in
a developer's .env can never be used by tests.
"""

import os
import sqlite3
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PYTEST_TEMP_DIR = _REPO_ROOT / ".pytest-temp"
_PYTEST_TEMP_DIR.mkdir(exist_ok=True)
for env_name in ("TMPDIR", "TEMP", "TMP"):
    os.environ[env_name] = str(_PYTEST_TEMP_DIR)
tempfile.tempdir = str(_PYTEST_TEMP_DIR)

_TEST_DB_DIR = Path(tempfile.mkdtemp(prefix="resume_match_tests_"))
_TEST_DB_FILE = _TEST_DB_DIR / "test.db"

# ``check_same_thread=false`` lets the FastAPI TestClient run sync
# endpoints on its worker threadpool against the same file-based SQLite
# database (a fresh connection per thread, all pointing at one file).
os.environ["DATABASE_URL"] = (
    f"sqlite:///{_TEST_DB_FILE.as_posix()}?check_same_thread=false"
)
os.environ["JWT_SECRET_KEY"] = "test-only-secret-not-for-production"
os.environ["ADZUNA_APP_ID"] = "test-app-id"
os.environ["ADZUNA_APP_KEY"] = "test-app-key"

import shutil  # noqa: E402

import pytest  # noqa: E402
from sqlalchemy import event  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402

from backend.app.database.connection import (  # noqa: E402
    Base,
    SessionLocal,
    engine,
)
from backend.app.models import Resume, User  # noqa: E402

assert engine.url.get_backend_name() == "sqlite", (
    "Tests must run against SQLite only."
)
assert Path(engine.url.database).resolve() == _TEST_DB_FILE.resolve()


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _record):
    # SQLite ignores FOREIGN KEY / ON DELETE rules unless this pragma is
    # enabled on every new connection.
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


@pytest.fixture(scope="session", autouse=True)
def _cleanup_test_database():
    yield
    engine.dispose()
    shutil.rmtree(_TEST_DB_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def _fresh_schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _reset_auth_rate_limiter():
    from backend.app.services.rate_limit import auth_rate_limiter

    # Shared counters are reset by the isolated database schema fixture.
    yield


@pytest.fixture
def db():
    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def make_user(db):
    counter = {"n": 0}

    def _make(name: str = "Test User") -> User:
        counter["n"] += 1
        user = User(
            name=name,
            email=f"user{counter['n']}@example.test",
            password_hash="not-a-real-hash",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    return _make


@pytest.fixture
def make_resume(db):
    def _make(user: User, skills=None) -> Resume:
        resume = Resume(
            user_id=user.id,
            filename="resume.pdf",
            file_path="/tmp/not-a-real-file.pdf",
            extracted_text="sample text",
            skills=skills or ["python"],
        )
        db.add(resume)
        db.commit()
        db.refresh(resume)
        return resume

    return _make


@pytest.fixture
def user(make_user):
    return make_user()
