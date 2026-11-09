# Testing guide

## Local automated checks

From the repository root:

```powershell
python -m pytest backend/tests -q
python backend/scripts/verify_saved_opportunities_postgres.py
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend test -- --passWithNoTests
npm --prefix frontend run build
```

The backend suite uses a temporary SQLite database for ordinary API/unit behavior. PostgreSQL-specific migration and constraint behavior is separately verified on a fresh PostgreSQL 16 database. Set `POSTGRES_TEST_URL` only to a disposable database created for this purpose; details are in [Docker PostgreSQL development](DOCKER_POSTGRESQL_DEVELOPMENT.md).

On Windows PowerShell, `npm.cmd` may be needed if execution policy blocks the `npm.ps1` shim. A single Vitest worker can be selected with `npm --prefix frontend test -- --maxWorkers=1` when diagnosing timeout failures; this does not change assertions.

## CI

`.github/workflows/ci.yml` runs backend tests, PostgreSQL migration integration, frontend lint, frontend tests, a production build and Python/npm dependency audits on pull requests. Do not report an audit as passed before CI executes it.

## Workflow coverage and limits

Automated component, service, route and API tests cover authentication, ownership, saved opportunities, resume lifecycle/export, recruiter access and AI services. The repository does not currently contain full browser E2E tests for the complete candidate and recruiter journeys. Live Adzuna/Copilot checks require valid provider configuration. Existing-database adoption, backup/restore and production deployment require isolated operational environments.

Resume Evidence & Trust coverage includes deterministic extraction/category/page-excerpt checks, null confidence, prompt-injection text treated as data, idempotent persistence, owner isolation, optimistic review revisions, conflict prompts and frontend confirm/correct/resolve/error flows. PostgreSQL migration verification checks the real additive SQL and composite owner foreign keys. These tests do not establish extraction completeness or document-layout compatibility; manual review across varied PDFs remains required.

Resume extraction quality regression coverage generates three small synthetic PDFs with conventional, numbered/capitalized and two-column text placement plus a split-page role/date case. The current exact-fact score is reported by `backend/tests/test_resume_extraction_quality.py`; it is a fixture regression measure, not representative-population accuracy. OCR dispatch and safe failure are mocked in tests. A real Tesseract installation and scanned-resume quality run are still required before claiming OCR quality.

Skill-gap coverage includes deterministic priority-label/evidence rules, clause-scoped required/preferred wording, persisted upsert/history behavior, owner isolation, provider-miss preservation and frontend history/priority rendering. PostgreSQL migration verification exercises the new skill-gap table's uniqueness and composite owner constraint. Priority remains a text heuristic and needs manual evaluation against varied job-description writing.

Do not remove tests or relax assertions to obtain green checks. Record full failure output, identify root cause, add focused regression coverage, then rerun the affected and complete suites.
