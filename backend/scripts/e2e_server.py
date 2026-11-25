"""Local browser-test server with a fresh isolated SQLite or PostgreSQL database.

No .env database is used. Model credentials require E2E_LIVE_AI=1. Test identities are fixtures.
"""
import os
from pathlib import Path
import tempfile

root = Path(__file__).resolve().parents[2]
scratch = root / ".pytest-temp"
scratch.mkdir(exist_ok=True)
run = Path(tempfile.mkdtemp(prefix="browser_", dir=scratch))
database_url = f"sqlite:///{(run / 'e2e.db').as_posix()}?check_same_thread=false"
if os.getenv('E2E_POSTGRES_ADMIN_URL'):
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    import uuid
    admin_url = make_url(os.environ['E2E_POSTGRES_ADMIN_URL'])
    if admin_url.database != 'postgres' or admin_url.host not in {'127.0.0.1', 'localhost'}:
        raise RuntimeError('Browser PostgreSQL setup requires a local postgres administrative database.')
    database_name = 'browser_test_' + uuid.uuid4().hex[:12]
    engine = create_engine(admin_url, isolation_level='AUTOCOMMIT')
    with engine.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    engine.dispose()
    database_url = admin_url.set(database=database_name).render_as_string(hide_password=False)
    print(f'Browser fixture database: {database_name}', flush=True)
import pymupdf
with pymupdf.open() as fixture:
    page = fixture.new_page()
    page.insert_text((72, 72), "Browser Candidate\nPython FastAPI SQL developer\nBuilt Python APIs.")
    fixture.save(scratch / "browser-upload.pdf")
os.environ.update({
    "DATABASE_URL": database_url,
    "JWT_SECRET_KEY": "browser-test-only-never-for-production",
    "SESSION_COOKIE_SECURE": "false",
    "CORS_ALLOW_ORIGINS": "http://127.0.0.1:5178",
    "ADZUNA_APP_ID": "", "ADZUNA_APP_KEY": "", "COPILOT_API_KEY": "", "COPILOT_MODEL": "",
})

# Explicit opt-in uses only model credentials with this disposable synthetic DB.
# Ordinary CI/browser runs continue to exercise the unconfigured-provider path.
if os.getenv("E2E_LIVE_AI") == "1":
    from dotenv import dotenv_values
    provider_config = dotenv_values(root / ".env")
    for key in ("COPILOT_API_KEY", "COPILOT_MODEL", "COPILOT_API_BASE_URL"):
        if provider_config.get(key):
            os.environ[key] = provider_config[key]

from backend.app.main import app
from backend.app.api import resume as resume_api
from backend.app.database.connection import SessionLocal
from backend.app.models import User, Resume, CandidateProfile, ProfileEducation, ProfileSkill
from backend.app.services.security import hash_password

resume_api.UPLOAD_DIR = run
with SessionLocal() as db:
    candidate = User(name="Browser Candidate", email="candidate@example.com",
        password_hash=hash_password("Example-password-123"), role="candidate")
    recruiter = User(name="Browser Recruiter", email="recruiter@example.com",
        password_hash=hash_password("Example-password-123"), role="recruiter")
    db.add_all([candidate, recruiter])
    db.flush()
    profile = CandidateProfile(user_id=candidate.id, headline="Backend engineer focused on Python and FastAPI",
        current_city="Pune", current_country="India", phone="+91-90000-00000")
    db.add(profile)
    db.flush()
    db.add(ProfileEducation(profile_id=profile.id, institution="Example Institute",
        degree="Master of Computer Applications", field_of_study="Computer Science"))
    db.add(ProfileSkill(profile_id=profile.id, name="Python", normalized_name="python", category="technical"))
    db.add(Resume(user_id=candidate.id, filename="browser-fixture.pdf", file_path=str(run / "fixture.pdf"),
        extracted_text="EDUCATION\nExample Institute\nMaster of Computer Applications\nEXPERIENCE\nBackend Engineering Intern, Example Analytics\nMay 2024 - Jun 2024\nBuilt Python APIs.\nPROJECTS\nBuilt Python REST endpoints with FastAPI and SQL in a backend project.\nSKILLS\nPython, FastAPI, SQL\n",
        skills=["python", "fastapi", "sql"]))
    db.commit()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8018, access_log=False)
