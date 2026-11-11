# CareerMatch AI — AI-Powered Resume & Job Matching System

CareerMatch AI is a full-stack recruitment and career-matching application. Candidates upload and review resumes, analyze skills, discover and save jobs, create approved job-targeted resume versions, and track applications. Recruiters manage their own job postings and review eligible applicants with application-scoped consent and blind-review controls.

> **Project status (2026-11-11):** The implementation is in integration and release-hardening. Backend/frontend checks, disposable PostgreSQL migration checks, dependency audits, Docker image builds and a synthetic browser happy path have passed on the earlier validated code head. The full Docker Compose runtime smoke test is newly added and is awaiting its first completed CI result. This repository is **not yet approved for production release**. See [current GitHub state](docs/implementation/LATEST_GITHUB_STATE.md), [acceptance evidence](docs/implementation/ACCEPTANCE_EVIDENCE.md) and [production readiness](docs/deployment/PRODUCTION_READINESS.md).

## Product capabilities

### Candidate experience
- Candidate registration and JWT login/logout.
- Resume PDF upload, bounded text extraction, scanned-PDF OCR and skill extraction.
- Resume facts/conflict review with explicit candidate confirmation.
- Resume history, job-targeted resume drafting, immutable versions and explicit approval.
- Semantic job matching, skill compatibility and skill-gap analysis.
- Active recruiter job discovery, saved opportunities and application tracking.
- Application-scoped profile-sharing consent, with auditable revocation.
- Career Copilot with bounded, allowlisted, read-only tools.

### Recruiter experience
- Greenhouse Harvest v3 Integration Center for read-only job, candidate-ID and application-status synchronization.
- Recruiter-only job posting management and ownership checks.
- Applications and eligible candidate discovery scoped to owned postings.
- Candidate ranking with semantic/skill explanations.
- Blind-review masking and candidate-authored label redaction.
- Consent-aware profile detail visibility.
- Shortlist and application status management.
- Recruiter activity derived from persisted application history.

### Security and data integrity
- Greenhouse OAuth credentials and access tokens stay server-side; read-only sync stores external IDs/status metadata, not candidate profile payloads.
- Argon2 password hashing and server-side role resolution.
- JWT token-version invalidation, logout revocation and single-use password-reset tokens.
- Process-local rate limits on selected sensitive endpoints; shared rate limiting is still required for multi-worker production.
- Candidate/recruiter ownership validation and database constraints.
- Ordered, checksum-tracked PostgreSQL migrations with fail-closed target confirmation.
- Read-only PostgreSQL schema and aggregate data-integrity audits.
- Explicit resume-version approval before application/export.
- No public recruiter/admin registration.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Tailwind CSS |
| Backend | Python 3.12, FastAPI, Uvicorn |
| Database | PostgreSQL 16, SQLAlchemy, psycopg |
| Resume processing | PyMuPDF, Tesseract OCR, spaCy |
| AI matching | Sentence-BERT / Sentence-Transformers, FAISS, NumPy |
| External jobs | Adzuna API |
| Testing | Pytest, Vitest, Playwright |
| Delivery | Docker, Docker Compose, Nginx, GitHub Actions |

## Architecture

```text
Browser (React / Vite)
        |
        | same-origin /api/*
        v
Nginx reverse proxy
        |
        v
FastAPI application
   |       |          |
   |       |          +--> Adzuna / configured Copilot provider / SMTP
   |       |
   |       +--> Resume parsing, OCR, NLP, embeddings and ranking
   |
   +--> PostgreSQL 16
          |-- users and roles
          |-- resumes, facts and conflicts
          |-- resume versions and approvals
          |-- job postings and applications
          |-- consent and status history
          +-- Copilot conversations/context
```

## Repository layout

```text
backend/
  app/                 FastAPI routes, models, schemas and services
  migrations/          Ordered PostgreSQL SQL migrations
  scripts/             Migration, role-provisioning and read-only audit tools
  tests/               Backend API/service tests
frontend/
  src/                 React pages, components and API services
  nginx.conf           Production SPA and /api reverse-proxy configuration
tests/e2e/              Playwright candidate-to-recruiter browser journey
docs/                   Product, database, security, test and deployment records
docker-compose.yml      Existing PostgreSQL-only local development stack
docker-compose.app.yml  Full PostgreSQL + FastAPI + Nginx application stack
```

## Local development

### Prerequisites
- Python 3.12.
- Node.js 22.22.x and npm.
- PostgreSQL 16 (or Docker Desktop with Compose).
- Tesseract OCR for scanned-PDF processing.
- Git.

### 1. Start the local PostgreSQL development database

The existing `docker-compose.yml` is the PostgreSQL-only development setup:

```powershell
docker compose up -d postgres
```

It exposes PostgreSQL on host port 5433 and creates the local `resume_match` database. Do not confuse this with the separate full application Compose stack.

### 2. Configure backend environment

Create a private project-root `.env` file. Example values for the existing local development database:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5433/resume_match
JWT_SECRET_KEY=replace-with-a-unique-random-secret-at-least-32-characters
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_APP_KEY=your_adzuna_app_key
```

Generate a strong JWT secret. Do not commit `.env`, API credentials or database passwords. Password-reset delivery requires the SMTP configuration documented in [PASSWORD_RECOVERY_CONFIGURATION.md](docs/PASSWORD_RECOVERY_CONFIGURATION.md).

### 3. Install and start the backend

From the repository root (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
python -m pip install pytest
$env:PYTHONPATH = "backend"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API root: `http://127.0.0.1:8000/`

Swagger UI: `http://127.0.0.1:8000/docs`

### 4. Apply migrations only to a fresh, explicitly named database

The migration runner intentionally refuses a populated database with no migration ledger. For a new empty local database, set the exact expected database name before running it:

```powershell
$env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY = "1"
$env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE = "resume_match"
try {
    python backend\scripts\apply_migrations.py
}
finally {
    Remove-Item Env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY -ErrorAction SilentlyContinue
    Remove-Item Env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE -ErrorAction SilentlyContinue
}
```

The database name must match the name in `DATABASE_URL`. The example assumes `resume_match` is a newly created empty database. If that local database already contains tables without a valid migration ledger, stop: do not try to repair it by running migrations. Create a separate empty development database and point `DATABASE_URL` to it, or follow the isolated legacy-adoption process. This command is only for a newly created empty database or a database with a valid existing migration ledger. Do not use it to adopt the older restored audit database or any production database.

### 5. Install and start the frontend

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Frontend: `http://localhost:5173`

The Vite development server proxies same-origin `/api` requests to FastAPI at `http://127.0.0.1:8000` by default. Set `API_PROXY_TARGET` if your local API runs elsewhere.

## Greenhouse ATS integration

The recruiter Integration Center is available at `/recruiter/integrations`. It supports read-only Greenhouse Harvest v3 synchronization for public/live job posts, external candidate IDs and application status metadata. Configure `GREENHOUSE_CLIENT_ID`, `GREENHOUSE_CLIENT_SECRET` and (where required) `GREENHOUSE_AUTHORIZING_USER_ID` in the private backend environment. Candidate PII is not imported by the sync flow. External candidate export remains disabled until candidate-specific consent, recruiter confirmation, approved resume attachment handling and idempotent write reconciliation are implemented. See [Greenhouse Harvest v3 integration](docs/integrations/GREENHOUSE_HARVEST_V3.md).

## Full-stack Docker Compose

For the full PostgreSQL + FastAPI + Nginx application stack, use the separate deployment file:

1. Copy `docker-compose.app.env.example` to `.env.app`.
2. Generate two independent random hex secrets and place them in `.env.app` as `POSTGRES_PASSWORD` and `JWT_SECRET_KEY`.
3. Start the stack:

```powershell
docker compose --env-file .env.app -f docker-compose.app.yml config --quiet
docker compose --env-file .env.app -f docker-compose.app.yml up -d --build --wait
```

Open `http://localhost:8080`. Nginx serves the React app and forwards `/api/*` to FastAPI. PostgreSQL and FastAPI are internal to the Compose network by default. Ordinary shutdown preserves both database and resume-upload volumes:

```powershell
docker compose --env-file .env.app -f docker-compose.app.yml down
```

Read [Docker Compose deployment](docs/deployment/DOCKER_COMPOSE_DEPLOYMENT.md) before running it. Do not use `down --volumes` for an ordinary stop.

## Testing

### Backend
```powershell
$env:PYTHONPATH = "backend"
python -m pytest backend/tests -q
```

### Frontend
```powershell
cd frontend
npm ci
npm run lint
npm test -- --passWithNoTests
npm run build
```

### Browser E2E
The Playwright workflow exercises a synthetic candidate-to-recruiter journey against a disposable PostgreSQL database and production frontend preview. Follow [Browser E2E testing](docs/BROWSER_E2E_TESTING.md). Never point E2E tests at a database containing real candidate data.

### CI
GitHub Actions validates backend tests, frontend lint/tests/build, PostgreSQL migration/audit scripts, dependency security and Docker image builds. A Docker Compose runtime smoke test has now been added to validate the full Nginx-to-FastAPI path and migration startup. Only the result on the current PR head counts as current evidence.

## Database safety and legacy adoption

The older restored database snapshot is missing the current migration ledger and contains material schema drift. It is **not ready for automatic adoption**. See:
- [Schema reconciliation](docs/database/SCHEMA_RECONCILIATION.md)
- [Migration readiness](docs/database/MIGRATION_READINESS.md)
- [Implementation backlog](docs/implementation/IMPLEMENTATION_BACKLOG.md)

Do not run the fresh-database migration chain against the populated legacy snapshot. Do not fabricate migration-ledger rows, drop/recreate the database, delete Docker volumes or change retention/deletion behavior without a reviewed plan and explicit approval.

## Release status

**Not yet production-ready.** Remaining gates include:
- Greenhouse live OAuth/scope verification and the separate candidate-consent + recruiter-confirmed external export workflow.
- Current-head CI including Docker Compose runtime smoke.
- Legacy database backup/restore reconciliation and isolated migration rehearsal.
- Full negative authorization, consent and blind-review acceptance.
- Live SMTP, Adzuna and Copilot integration verification where credentials are available.
- Responsive and accessibility acceptance.
- Production secrets, TLS, shared rate limiting, monitoring, private storage and backup/restore controls.
- Approved retention and deletion policy.

See [requirements traceability](docs/implementation/REQUIREMENTS_TRACEABILITY.md), [acceptance evidence](docs/implementation/ACCEPTANCE_EVIDENCE.md), [security audit](docs/SECURITY_AUDIT.md), [production security checklist](docs/security/PRODUCTION_SECURITY_CHECKLIST.md) and [production readiness](docs/deployment/PRODUCTION_READINESS.md).

## Active implementation branch

`test/browser-e2e-and-frontend-integration-2026-11-10`

Pull request: [#59 — Browser E2E and frontend integration](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/pull/59)

The stacked PR order remains #53 → #54 → #58 → #59. Keep the stack unmerged until all required checks and owner acceptance gates are reviewed.
