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

### Windows notes

**Vite `.vite-temp` EPERM.** Vite's default config loader (`bundle`) writes a
temporary `node_modules/.vite-temp/vite.config.js.timestamp-*.mjs` file on every
start and only tolerates `EACCES` when that fails. On Windows the write or the
directory creation can fail with `EPERM` (antivirus or Controlled Folder Access
scanning `node_modules`, OneDrive-synced checkouts, a second Vite/Vitest process
removing the file, or a read-only `node_modules`). The `dev`, `build`, `preview`
and `test` npm scripts therefore pass `--configLoader runner`, which evaluates
`vite.config.js` in memory and never creates `.vite-temp`. This was verified on
Linux (no `.vite-temp` directory is created; lint, 258 tests and the production
build pass); it has not been executed on a Windows host.

**pytest `PermissionError`.** The backend code path has no remaining unguarded
temp-file handling: uploads are parsed from memory, cleanup in
`backend/app/api/resume.py` is guarded, and `backend/tests/conftest.py` removes
its SQLite directory with `ignore_errors=True`. The only other temp-directory
consumer is pytest's own `tmp_path` fixture (`test_resume_limits.py`), which
creates `%TEMP%\pytest-of-<user>`; on Windows that directory can become
inaccessible when it was created by an elevated shell or a different Python
version. The error could not be reproduced on Linux, so no test was changed,
skipped or suppressed for it. If it recurs, capture the full traceback and run:

```powershell
python -m pytest backend/tests -q --basetemp=.pytest-tmp -p no:cacheprovider
```

If that run passes, the cause is the shared `%TEMP%\pytest-of-<user>` directory
(delete it from a non-elevated shell). If it still fails, the traceback names
the file that is locked and should be reported.

## CI

`.github/workflows/ci.yml` runs backend tests, PostgreSQL migration integration, frontend lint, frontend tests, a production build and Python/npm dependency audits on pull requests. Do not report an audit as passed before CI executes it.

## Workflow coverage and limits

Automated component, service, route and API tests cover authentication, ownership, saved opportunities, resume lifecycle/export, recruiter access and AI services. A real-browser candidate-to-recruiter journey lives in `tests/e2e/test_careermatch_browser.py` and runs in the `browser-e2e` CI job against a disposable PostgreSQL database (see `docs/BROWSER_E2E_TESTING.md`). Live Adzuna/Copilot checks require valid provider configuration. Existing-database adoption, backup/restore and production deployment require isolated operational environments.

Resume Evidence & Trust coverage includes deterministic extraction/category/page-excerpt checks, null confidence, prompt-injection text treated as data, idempotent persistence, owner isolation, optimistic review revisions, conflict prompts and frontend confirm/correct/resolve/error flows. PostgreSQL migration verification checks the real additive SQL and composite owner foreign keys. These tests do not establish extraction completeness or document-layout compatibility; manual review across varied PDFs remains required.

Resume extraction quality regression coverage generates three small synthetic PDFs with conventional, numbered/capitalized and two-column text placement plus a split-page role/date case. The current exact-fact score is reported by `backend/tests/test_resume_extraction_quality.py`; it is a fixture regression measure, not representative-population accuracy. OCR dispatch and safe failure are mocked in tests. A real Tesseract installation and scanned-resume quality run are still required before claiming OCR quality.

Skill-gap coverage includes deterministic priority-label/evidence rules, clause-scoped required/preferred wording, persisted upsert/history behavior, owner isolation, provider-miss preservation and frontend history/priority rendering. PostgreSQL migration verification exercises the new skill-gap table's uniqueness and composite owner constraint. Priority remains a text heuristic and needs manual evaluation against varied job-description writing.

Do not remove tests or relax assertions to obtain green checks. Record full failure output, identify root cause, add focused regression coverage, then rerun the affected and complete suites.
