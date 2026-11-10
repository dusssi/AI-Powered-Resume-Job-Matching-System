# Browser end-to-end testing

CareerMatch AI includes a real-browser workflow test that exercises a candidate and recruiter against an isolated PostgreSQL database and a production-built frontend.

## What the workflow covers

The Playwright test in \`tests/e2e/test_careermatch_browser.py\`:

1. Registers synthetic administrator, recruiter and candidate accounts.
2. Provisions administrator and recruiter roles through the audited role-provisioning command.
3. Creates a recruiter-owned job posting through the API.
4. Logs the candidate into the React application.
5. Uploads a generated synthetic PDF resume through the browser.
6. Reviews extracted resume facts using the authenticated evidence API.
7. Opens Resume AI Lab without a preselected resume and verifies the backend resume-list response is normalized correctly.
8. Generates, saves and approves a job-targeted immutable resume version.
9. Submits an application through the candidate workflow.
10. Logs the recruiter into a separate browser context, opens the job's Applications tab, and moves the application to Interview.
11. Refreshes the candidate tracker and verifies the updated status.

The recruiter Applications tab deliberately does not request semantic candidate ranking. Ranking is loaded only on the Ranked candidates tab, avoiding unnecessary embedding/model work during application review.

## GitHub Actions

The \`browser-e2e\` job in \`.github/workflows/ci.yml\` runs after backend tests, PostgreSQL migration integration, frontend lint/tests/build and dependency audit succeed.

It creates a disposable PostgreSQL 16 database named \`careermatch_e2e\`, applies the full migration chain, starts FastAPI and the production Vite preview, and runs the Playwright Chromium test. Screenshots and service logs are uploaded as workflow artifacts on failure.

The test uses synthetic accounts and a generated resume. It does not require live Adzuna, Copilot or SMTP credentials.

## Local execution

**Use a new, disposable PostgreSQL database. Do not point this test at the project database, Supabase, or any database containing real candidate or recruiter data.** The first run bootstraps an administrator, creates accounts and writes application test records.

Install dependencies:

\`\`\`powershell
python -m pip install -r backend/requirements.txt pytest "playwright==1.56.0"
python -m playwright install chromium
cd frontend
npm ci
cd ..
\`\`\`

Set a disposable PostgreSQL target and apply migrations only to that named database:

\`\`\`powershell
$env:DATABASE_URL = "postgresql+psycopg://postgres:YOUR_LOCAL_PASSWORD@localhost:5432/careermatch_e2e"
$env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY = "1"
$env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE = "careermatch_e2e"

try {
    python backend\scripts\apply_migrations.py
}
finally {
    Remove-Item Env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY -ErrorAction SilentlyContinue
    Remove-Item Env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE -ErrorAction SilentlyContinue
}
\`\`\`

Start FastAPI in one terminal:

\`\`\`powershell
$env:DATABASE_URL = "postgresql+psycopg://postgres:YOUR_LOCAL_PASSWORD@localhost:5432/careermatch_e2e"
$env:JWT_SECRET_KEY = "local-e2e-only-secret-not-for-production"
$env:CORS_ALLOWED_ORIGINS = "http://127.0.0.1:4173"
$env:PYTHONPATH = "backend"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
\`\`\`

Build and serve the frontend in another terminal:

\`\`\`powershell
cd frontend
$env:VITE_API_BASE_URL = "http://127.0.0.1:8000"
npm run build
npm run preview -- --host 127.0.0.1 --port 4173
\`\`\`

Run the browser workflow from the repository root:

\`\`\`powershell
$env:E2E_API_BASE_URL = "http://127.0.0.1:8000"
$env:E2E_FRONTEND_BASE_URL = "http://127.0.0.1:4173"
python -m pytest tests/e2e -q
\`\`\`

The test bootstraps the first administrator and creates new synthetic accounts. Run it once against a fresh disposable database. For a repeat run, provision another fresh disposable database rather than deleting or resetting an existing project database.

## What this test does not prove

- Production deployment, TLS, domain routing, backups or cloud storage.
- Live email delivery or real password-reset inbox behavior.
- Live Adzuna or Copilot provider availability.
- Resume extraction accuracy across arbitrary real-world documents.
- Distributed rate limiting across multiple API workers.
- Production database adoption or legacy schema migration safety.

These require separate environment-specific acceptance checks and explicit operational approval.
