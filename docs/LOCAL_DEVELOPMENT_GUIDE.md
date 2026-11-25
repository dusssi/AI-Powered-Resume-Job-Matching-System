# Local Development Guide

## 1. Python environment

This project expects a Python 3.12 environment and uses a repo-local virtual environment at `.venv`.

PowerShell example:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
.\.venv\Scripts\Activate.ps1
python --version
```

## 2. Backend setup

Install backend dependencies:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Ensure the repository-root `.env` contains a valid `DATABASE_URL` for the local or test database.

Start the API:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

The API documentation is served at:

- http://127.0.0.1:8000/docs
- http://127.0.0.1:8000/redoc

## 3. Frontend setup

Install and build the frontend:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
npm install
npm run build
npm run test
```

Run the frontend dev server:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
npm run dev
```

The frontend is usually served at:

- http://localhost:5173

## 4. Database configuration

The repo expects `DATABASE_URL` in the root `.env` file. The backend loads this file before creating the SQLAlchemy engine.

Avoid duplicate `.env` loading in multiple modules. The canonical environment setup is handled in the backend database connection and migration runner paths.

## 5. Testing commands

Backend:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
.\.venv\Scripts\python.exe -m pytest backend -q
```

Frontend:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
npm run test
npm run build
```

## 6. Common troubleshooting

### Migrations fail with missing `DATABASE_URL`

Check that `.env` exists in the repo root and that it contains a valid `DATABASE_URL`.

### Pytest fails with temp-directory permissions

This environment was corrected by redirecting the temp directory to the repo-local `.pytest-temp` folder so tests do not depend on the system temp path under the Windows user profile.

### Schema validation stops startup

Run:

```powershell
python -m backend.scripts.migrate --status
python -m backend.scripts.migrate --plan
```

If the database is not yet migrated, apply only after backup and approval with the documented migration guide.

### Frontend script policy issue on Windows PowerShell

Use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

before invoking `npm` scripts if PowerShell blocks local scripts.


## Active isolated development instance ? 2026-11-23

The current servers use frontend `http://127.0.0.1:5173`, API `http://127.0.0.1:8000`, and docs `/docs`. `/health` is liveness; `/ready` performs a database probe and returns sanitized 503 when unavailable. Vite forwards `/api` to port 8000.

The existing `.env` database on 5433 has schema drift and was left unchanged. A separate database `careermatch_local_dev_20261123` was created in the existing local verification PostgreSQL container on loopback port 55439. All nine migrations applied; schema validation passed. This is persistent local demo data, not production. Do not point destructive test setup at it.

To restart this exact local instance if needed, use two terminals:

```powershell
docker start careermatch-verification-20261122
$env:DATABASE_URL='postgresql+psycopg://postgres@127.0.0.1:55439/careermatch_local_dev_20261123'
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --reload-dir backend/app --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

This container uses trust authentication on loopback for local testing; never expose it externally or reuse it for deployment. Original environment credentials were not modified. Registration and login of a synthetic candidate and protected dashboard reload were verified against this PostgreSQL instance.
