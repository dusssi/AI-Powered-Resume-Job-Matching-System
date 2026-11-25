# Project Testing Report

## Backend

- Final full suite: **604 passed, 11 skipped**.
- Skips are PostgreSQL integration tests where `POSTGRES_TEST_URL` is not
  configured; skips are not reported as passes.
- Targeted auth/app verification after PyJWT migration: **42 passed**.
- Auth-only PyJWT/rate-limit verification: **17 passed**.
- SQLAlchemy deprecation warnings remain; no test failure.

## Frontend

- Final Vitest run: **299 passed across 42 test files**.
- Frontend lint: passed.
- Production build: passed; one bundle-size advisory remains above 500 kB.

## Database

- 11 PostgreSQL-dependent tests were skipped in the local suite because no
  dedicated `POSTGRES_TEST_URL` was configured for this run.
- Migration implementation tests cover fresh schemas, existing schemas,
  reconciliation and restore rehearsal in isolation.
- No live `resume_match` database write was executed.

## Startup and infrastructure

- Backend smoke start against an isolated SQLite database: passed.
- `/` health response: HTTP 200 with API-running JSON.
- Docker Compose file parsing: passed with `docker compose config`.

## Security

- Python `pip-audit`: no known vulnerabilities found.
- `en-core-web-sm` could not be checked by PyPI audit tooling.
- npm audit found 4 high findings in picomatch/tinyglobby/Vite tooling.
- No secrets or database credentials were printed or committed.

## End-to-end blockers

Live provider credentials, live browser automation and live PostgreSQL writes
were not available for this audit. The remaining evidence is static
implementation plus isolated/unit/API tests.
