# Project Development Handoff

## Changed files from this audit

- `backend/app/main.py`: environment-configurable CORS allowlist.
- `backend/app/services/rate_limit.py`: login and registration throttling.
- `backend/app/api/auth.py`: auth route dependencies for throttling.
- `backend/app/services/security.py`: PyJWT HS256 implementation.
- `backend/app/services/auth.py`: PyJWT exception handling.
- `backend/requirements.txt`: replaced `python-jose` with `PyJWT`.
- `backend/requirements-dev.txt`: updated dependency comment.
- `backend/tests/conftest.py`: reset auth rate-limit state between tests.
- `backend/tests/test_auth_roles.py`: login throttling coverage.
- `.env.example`: documented `CORS_ALLOW_ORIGINS`.

The migration reconciliation files and database recovery documents were
pre-existing working-tree changes and were preserved, inspected and included
in the audit.

## Start application

Backend:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
& .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
& npm.cmd run dev
```

PostgreSQL via Compose:

```powershell
docker compose up -d postgres
```

Do not start against a live PostgreSQL database until the read-only
`--status`/`--plan` output has been reviewed and the live reconciliation
maintenance procedure is explicitly approved.
