# CareerMatch AI — Deployment Guide (Development Baseline)

## Current supported development architecture

- React/Vite/Tailwind frontend.
- FastAPI/SQLAlchemy backend.
- Docker PostgreSQL 16.
- Local backend connects to host port 5433; Compose PostgreSQL listens on container port 5432.
- SQL migrations are applied with the explicit checksum-tracked runner.
- The ordered migration chain currently includes `20261113_skill_gap_analysis.sql` for owner-scoped skill-gap snapshots; run the PostgreSQL integration verifier only against a fresh disposable database.
- Supabase is not used by the active Sprint 3 branch.

## Local setup

1. Install Python 3.12, Node.js 22, Git and Docker Desktop.
2. Clone the repository and switch to the approved implementation branch after review.
3. Create a project-root `.env` from `.env.example`; set a unique local JWT secret and valid Adzuna credentials if live job search is required.
4. Start PostgreSQL using `docker compose up -d postgres`.
5. Wait until `docker compose ps` reports the PostgreSQL health check as healthy.
6. Install backend dependencies from `backend/requirements.txt` and `backend/requirements-dev.txt`.
   Scanned-page resume OCR uses PyMuPDF's optional Tesseract integration. Install the Tesseract executable and English language data on the backend host to enable it; without them, image-only pages fail with a safe client error instead of being treated as empty or successful extraction.
7. Install frontend dependencies using `npm --prefix frontend ci`.
8. For a new disposable development database only, review the migration list and apply `python backend/scripts/apply_migrations.py`.
9. Start FastAPI and Vite using the commands in the root README / Docker PostgreSQL development guide.

## Database safety

The migration runner is intended for a new PostgreSQL database. Do not run it against an existing database until its schema and data have been inventoried and an adoption plan has been rehearsed against a restored copy.

Never run destructive volume deletion or database reset commands as a deployment shortcut. Keep a verified backup before migrations. No automatic down migrations are provided.

## Production deployment status

Production deployment is **not configured or verified** in the audited branch. Do not expose the development Compose password or placeholder JWT secret. A production deployment still needs:

- Managed or hardened persistent PostgreSQL with TLS, encrypted backups and tested restore.
- Backend hosting with TLS, health checks, bounded workers and secret injection.
- Static frontend hosting with exact production API/CORS configuration.
- Production-grade JWT secret/key rotation.
- Secure file storage and retention/deletion policy.
- Adzuna and Copilot provider secrets configured server-side.
- CI/CD with required checks and protected deployment environments.
- Shared rate limiting at the API gateway/WAF or Redis-backed store (the application auth limiter is process-local and is not sufficient across multiple workers), monitoring, structured redacted logs and alerting.
- Migration runbook and rollback/recovery rehearsal.
- Post-deploy auth, upload, matching, application, recruiter privacy and health smoke tests.

## Environment variable policy

- Never commit `.env` or provider/database credentials.
- `.env.example` contains placeholders/development defaults only.
- Do not place secrets in `VITE_*` variables; they are browser-visible.
- Supabase variables are not part of the active local JWT/PostgreSQL architecture.
- `COPILOT_API_KEY` and model/provider settings belong only in backend environment configuration.
- `RESUME_MAX_OCR_PAGES` bounds OCR work per upload (default 10, hard maximum 50); upload size, total pages and extracted characters have separate bounded settings in `backend/app/config.py`.

## Local PostgreSQL operations

See [DOCKER_POSTGRESQL_DEVELOPMENT.md](./DOCKER_POSTGRESQL_DEVELOPMENT.md) and [MIGRATION_READINESS.md](./MIGRATION_READINESS.md) for health checks, disposable integration testing and migration precautions.
