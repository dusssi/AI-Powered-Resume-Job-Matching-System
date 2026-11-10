# CareerMatch AI container build guide

This repository includes separate production-oriented container images for the FastAPI backend and static React frontend.

## Build images

Run from the repository root:

~~~powershell
docker build -f backend/Dockerfile -t careermatch-api:local .
docker build -f frontend/Dockerfile --build-arg VITE_API_BASE_URL=http://localhost:8000 -t careermatch-web:local .
~~~

The backend image uses Python 3.12, installs the pinned spaCy English model with a SHA-256 check, includes Tesseract English OCR and libgomp, and runs as a non-root user. The frontend image builds with Node 22 and serves the Vite production bundle through Nginx with SPA route fallback and basic security headers.

## Run the backend

Create a dedicated environment file outside version control with at least:

- DATABASE_URL: PostgreSQL URL reachable from the container.
- JWT_SECRET_KEY: a unique high-entropy production secret.
- CORS_ALLOWED_ORIGINS: exact frontend origin(s), using the format accepted by backend/app/config.py.
- ADZUNA_APP_ID and ADZUNA_APP_KEY if live job discovery is enabled.
- SMTP and Copilot provider settings only when those features are enabled.

Example for a local PostgreSQL instance published on host port 5433:

~~~powershell
docker volume create careermatch-resume-uploads
docker run --rm --name careermatch-api --env-file .env -e DATABASE_URL=postgresql://postgres:postgres@host.docker.internal:5433/resume_match -p 8000:8000 -v careermatch-resume-uploads:/app/backend/uploads/resumes careermatch-api:local
~~~

The frontend can be run with:

~~~powershell
docker run --rm --name careermatch-web -p 5173:80 careermatch-web:local
~~~

The frontend build argument VITE_API_BASE_URL is embedded in browser assets and is not a secret. Rebuild the frontend image when the API origin changes. Configure backend CORS to allow the exact browser origin, for example http://localhost:5173.

## Database and safety

- Images never apply migrations automatically.
- Review docs/database/MIGRATION_READINESS.md before applying migrations.
- Do not point a new image at the populated legacy database until schema adoption has been reconciled and rehearsed on a separate restored copy.
- Preserve the existing PostgreSQL data volume and resume uploads volume.
- Do not use docker compose down -v, docker volume prune, or destructive database reset commands as part of deployment.
- Store secrets in the deployment secret manager; never bake them into image layers or build arguments.
- The backend's process-local authentication rate limiter is not distributed. Production multi-worker deployments must add shared gateway/WAF or Redis-backed limits.
- Production deployment, TLS termination, managed database backup/restore, and provider integrations still require environment-specific configuration and acceptance testing.

## Verification status

The Dockerfiles are implementation artifacts. They are not considered production-verified until both images build in CI, the backend starts against a separately migrated disposable PostgreSQL database, the frontend can reach the backend from a browser, and upload/OCR/auth/application smoke tests pass.
