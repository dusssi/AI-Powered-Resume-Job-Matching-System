# ADR-001 — Deployment architecture: FastAPI + standalone PostgreSQL (no Supabase, no Vercel)

**Status:** accepted by the project owner on 2026-11-15. Replaces any earlier assumption of a Supabase-hosted
database or a Vercel-hosted frontend.
**Scope:** deployment/database architecture only. It does not change product behaviour.
**Implementation state:** **proposal — nothing applied.** No `docker-compose.yml`, schema, migration, CI or
environment file was modified. Items marked *(needs approval)* are the ones that touch infrastructure,
DDL or product code.

---

## 1. Decision

CareerMatch AI keeps its existing **FastAPI + PostgreSQL** architecture. The database is a **standalone
PostgreSQL 16** instance — the repository's Docker Compose service locally, or any self-hosted/managed
PostgreSQL the owner chooses. The frontend is a static build served independently of the backend.

Binding constraints (from the owner, 2026-11-15):

| # | Constraint |
| --- | --- |
| 1 | Supabase is not to be enabled, reconnected, configured or used. |
| 2 | No Supabase PostgreSQL, Auth, Storage or any other Supabase service. |
| 3 | No Vercel deployment or configuration. |
| 4 | No request to enable either service. |
| 5 | Preserve FastAPI + PostgreSQL on a standalone deployment (existing local/Docker setup where applicable). |
| 6 | Frontend and backend deployment stay independent of Vercel. |
| 7 | Remove obsolete Supabase/Vercel dependencies from documentation and environment references. |
| 8 | Verify migrations against the supported standalone PostgreSQL environment, not Supabase. |
| 9 | No infrastructure or production database changes without separate approval. |

**Audit of the repository against these constraints:** there is **no Supabase or Vercel coupling in code or
configuration**. Grep across tracked files returns exactly three hits, all addressed in §7:

| File | Hit | Classification |
| --- | --- | --- |
| `backend/app/data/learning_resources.py:150` | `"provider": "Vercel"` | A **learning resource** (Vercel's docs offered as a documented skill resource). Not a hosting dependency. |
| `docs/PRD_v3_ATS_Resume_SkillGap_Fixes.md:35` | BUG-03 "Supabase URL … password @ not URL-encoded" | Historical defect text — reframed. |
| `docs/PRD_v3_ATS_Resume_SkillGap_Fixes.md:43` | "Verify Supabase connection … before removing local PostgreSQL/Docker" | Implementation-order text — reframed. |

No `supabase` / `vercel` packages in `backend/requirements*.txt` or `frontend/package.json`, no `vercel.json`,
no Supabase client, no Vercel-specific environment variables.

---

## 2. What exists today (inspection results)

| Area | Current state |
| --- | --- |
| `docker-compose.yml` | One service: `postgres:16`, container `resume-match-postgres`, `restart: unless-stopped`, `POSTGRES_DB=resume_match`, `POSTGRES_USER/PASSWORD=postgres`, published as `5433:5432`, named volume `postgres_data`. **No healthcheck, no backend/frontend service, no `.env` wiring, image tag not pinned to a digest.** |
| `backend/app/database/connection.py` | Reads `DATABASE_URL` from the repo-root `.env`; creates the engine at import; raises only when the variable is missing (no format/connection validation). |
| `backend/app/main.py` | `Base.metadata.create_all()` runs **only** when the dialect is SQLite or `AUTO_CREATE_SCHEMA=true`; otherwise it logs "apply reviewed migrations". |
| `backend/migrations/` | Five hand-written SQL files, two styles (`SERIAL` vs `GENERATED … AS IDENTITY`), applied manually with `psql`. No migration runner, no ledger/version table, no rollback scripts beyond comments. |
| `.github/workflows/ci.yml` | Backend job runs the suite against `sqlite:///./ci-test.db`; frontend job runs tests/lint/build. **No PostgreSQL job.** |
| `backend/tests/conftest.py` | Hard-asserts the test engine is SQLite: `assert engine.url.get_backend_name() == "sqlite"`. |
| Frontend | Browser calls same-origin `/api/...`; Vite dev server proxies `/api` → `127.0.0.1:8000` server-side (`API_PROXY_TARGET` override, dev only). `VITE_API_BASE_URL` is the optional public base. |
| Reverse proxy / production hosting | Not configured or documented anywhere. |
| `.env.example` | Adzuna, `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5433/resume_match`, `JWT_SECRET_KEY`, Greenhouse, `COPILOT_*`, `OPENROUTER_*`, and a comment that `AUTO_CREATE_SCHEMA` is intentionally unset. |

## 3. Migration verification on a standalone PostgreSQL 16.2 (performed)

**Method.** A throwaway PostgreSQL 16.2 cluster was started from a PyPI-bundled PostgreSQL distribution
(`pgserver` wheel) inside this sandbox, at `/tmp/pgverify/data`, listening on a Unix socket. Nothing was
written to the repository, no Docker daemon, **no Supabase**, no network database. Verification scripts lived
in `/tmp`. The cluster was stopped afterwards.

### 3.1 Each migration on a database that already has `users` + `resumes`

| Order | Migration | Result |
| --- | --- | --- |
| 1 | `001_recruiter_learning_snapshots.sql` | **OK** |
| 2 | `002_greenhouse_mappings.sql` | **OK** |
| 3 | `20261020_copilot_conversations.sql` | **OK** |
| 4 | `20261117_resume_versions.sql` | **OK** |
| 5 | `20261118_applications.sql` | **OK** |

All five apply cleanly on PostgreSQL 16.2; all expected tables are created
(`applications, copilot_conversations, copilot_messages, greenhouse_application_mappings,
greenhouse_record_mappings, job_postings, learning_items, matched_jobs, resume_versions, shortlists`).

### 3.2 Re-running the same migrations (idempotency)

| Migration | Re-run |
| --- | --- |
| `001…` | OK (`IF NOT EXISTS` throughout) |
| `002…` | OK (`IF NOT EXISTS` throughout) |
| `20261020…` | **FAIL** — `relation "copilot_conversations" already exists` |
| `20261117…` | **FAIL** — `relation "resume_versions" already exists` |
| `20261118…` | **FAIL** — transaction aborted by the previous failure |

### 3.3 ORM round-trip on the migration-built schema

Insert + read through the real SQLAlchemy models on PostgreSQL: `resume_versions.content`,
`copilot_messages.context_sources`, `applications.status_history`, `matched_jobs.matched_skills` all
round-trip correctly as JSONB. Database constraints hold: duplicate
`(user_id, source_resume_id, version_number)` rejected, `applications` "exactly one target" CHECK rejected.

### 3.4 Coverage: ORM tables vs tables with a migration

| | Count |
| --- | --- |
| ORM tables | 17 |
| Tables created by a SQL migration | 10 |
| **ORM tables with no migration at all** | **9** — `users`, `resumes`, `jobs`, `candidate_profiles`, `profile_education`, `profile_experience`, `profile_skills`, `profile_projects`, `profile_certifications` |
| Migration-only tables (not in ORM) | `greenhouse_record_mappings`, `greenhouse_application_mappings` |

### 3.5 End-to-end API smoke — two provisioning paths compared

Same smoke script, real FastAPI app, real JWT, real PostgreSQL:

| Endpoint | (A) schema from `create_all` (`AUTO_CREATE_SCHEMA=true`) | (B) schema from migrations only |
| --- | --- | --- |
| `POST /auth/register`, `POST /auth/login` | 201 / 200 | 201 / 200 |
| `GET /resumes/my`, `GET /resumes/{id}` | 200 | 200 |
| `GET /profile/options` | 200 | 200 |
| `GET /profile/me` | 404 (no profile) | **500 — `relation "candidate_profiles" does not exist`** |
| `PUT /profile/me` | 200 | unusable (same missing table) |
| `POST /resume-versions/preview` → save → approve | 200 / 201 / 200 | not reached |
| `GET /resume-versions/{id}/export/docx` and `/pdf` | 200 (1 023 B / 1 249 B) | not reached |
| `POST /copilot/conversations`, `GET /copilot/conversations` | 201 / 200 | not reached |
| `POST /copilot/chat` (no key configured) | 503 as designed | not reached |
| `GET /applications` | 200 | not reached |

**Conclusion:** the application *works* on standalone PostgreSQL, but only when the schema is produced by
`create_all`. The documented "apply the reviewed migrations" path cannot build a complete database, because
nine tables — including every Candidate Profile table — have no migration.

### 3.6 Cross-path schema drift (same server, two databases)

| Table.column | `create_all` schema | Migration schema |
| --- | --- | --- |
| `job_postings.required_skills` | `json` | `jsonb` |
| `matched_jobs.matched_skills` | `json` | `jsonb` |
| `resume_versions.content` | `json` | `jsonb` |
| `learning_items.resource_type` | `NOT NULL` | nullable |
| `greenhouse_*` tables | absent | present |
| CHECK constraints | 128 (SQLAlchemy enum checks) | 107 (migration checks only) |
| JSON/JSONB columns overall | 10 `json` + 2 `jsonb` | 1 `json` + 5 `jsonb` |

Root cause: three models declare plain `JSON` while their migrations declare `JSONB`; two other models
(`copilot_messages.context_sources`, `applications.status_history`) already use
`JSON().with_variant(JSONB, "postgresql")` correctly.

---

## 4. Deployment findings (new — deployment-specific)

| ID | Sev | Finding |
| --- | --- | --- |
| **D-01** | P0 | **No baseline migration.** 9 of 17 tables have no SQL migration, so a fresh standalone PostgreSQL built from `backend/migrations/` cannot serve `/profile/*` (500). Verified in §3.5. |
| **D-02** | P1 | **Migrations are not re-runnable** (the three dated files) and there is no `schema_migrations` ledger, so "has this been applied?" cannot be answered from the database. Verified in §3.2. |
| **D-03** | P1 | **Dialect drift between the two schema sources**: `json` vs `jsonb` on three columns, a nullability difference, migration-only tables, and enum CHECKs only in `create_all`. Verified in §3.6. |
| **D-04** | P1 | **Two mutually exclusive provisioning paths are both half-supported.** `create_all` + migrations cannot coexist (migrations fail on existing tables); migrations alone are incomplete. No supported path is documented. |
| **D-05** | P2 | **No migration tooling or documented order.** Files must be applied `001 → 002 → 2026*` because of FK dependencies (`applications` → `job_postings`, `greenhouse_*` → `job_postings`); this ordering is nowhere stated. |
| **D-06** | P2 | **`docker-compose.yml` has no healthcheck and no service topology** (no backend/frontend, no `.env` bootstrap, image not digest-pinned); nothing in the README explains how to use it. |
| **D-07** | P2 | **`DATABASE_URL` is unvalidated.** A password containing `@`, `:`, `/` or `%` breaks URL parsing (the old BUG-03 failure mode, re-expressed without any hosted dependency); the only guard is "variable missing". |
| **D-08** | P2 | **CI never runs PostgreSQL**, so D-01…D-04 cannot be caught automatically. |
| **D-09** | P3 | **The suite hard-asserts SQLite** (`conftest.py`), so there is not even an opt-in way to run the existing 518 tests against PostgreSQL. |

These supersede/absorb the earlier audit finding **X-02** ("PostgreSQL unverified") with measured evidence.

### 4.1 Resolution status (Phase 4)

| ID | Status | Resolution |
| --- | --- | --- |
| **D-01** | **Fixed** | `backend/migrations/000_baseline_core.sql` creates all 17 ORM tables, generated from `Base.metadata` by `backend/scripts/generate_baseline_sql.py`. `test_postgres_schema.py` asserts no ORM table is missing on a migrations-only database, and that a candidate profile round-trip works. |
| **D-02** | **Fixed** | `schema_migrations` ledger (`version`, `checksum`, `applied_at`) managed by `backend/scripts/migrate.py`; every migration is idempotent (`IF NOT EXISTS`); a changed checksum aborts instead of guessing. |
| **D-03** | **Fixed** | `backend/app/database/types.py::json_type()` makes every JSON column `JSONB` on PostgreSQL; `learning_items.resource_type` is nullable in both sources. A test compares types, nullability and indexes for every column against `information_schema`. |
| **D-04** | **Fixed** | One documented path: migrations only. Startup validation refuses to serve an unmigrated PostgreSQL database, and `AUTO_CREATE_SCHEMA` is now explicitly a development-only escape hatch (skipped on SQLite, logged as unsafe elsewhere). |
| **D-05** | **Fixed** | Filename order is the documented order (`000` → `001` → `002` → dated files); the runner enforces it and `backend/migrations/README.md` lists it. |
| **D-06** | **Partially fixed** | `docker-compose.yml` now has a healthcheck, restart policy, configurable password and `no-new-privileges`. Backend/frontend container images are deliberately not added: deployment stays independent and no Docker build could be verified in this environment. |
| **D-07** | **Fixed** | `validate_database_url()` fails fast with a percent-encoding hint, driver allow-list and database-name check; covered by unit tests. |
| **D-08** | **Fixed** | CI job `PostgreSQL migrations` runs a `postgres:16` service container: fresh apply, second apply (idempotency), baseline-vs-ORM drift check, then the PostgreSQL test module. |
| **D-09** | **Partially fixed** | Opt-in PostgreSQL coverage exists through `backend/tests/test_postgres_schema.py` (`POSTGRES_TEST_URL`). Running the whole API suite against PostgreSQL is still not supported because `backend/tests/conftest.py` builds the schema from metadata on SQLite; that remains a documented gap. |

Verification for Phase 4 ran against a local PostgreSQL 16.2 cluster: six migrations
applied to an empty database, a second apply was a no-op, the ledger held six
checksummed rows, all twelve JSON columns were `jsonb`, and the six PostgreSQL
schema tests passed.

---

## 5. Proposed target architecture (no new hosting dependency)

```text
                    ┌──────────────────────────────┐
   Browser  ───────▶ │ Static frontend build        │   independent deployment
                    │ (React/Vite → dist/)         │   nginx / Apache / Caddy, or any
                    │ serves /  and proxies /api   │   static server + reverse proxy
                    └──────────────┬───────────────┘
                                   │  /api/*  (same origin, prefix stripped)
                                   ▼
                    ┌──────────────────────────────┐
                    │ FastAPI + uvicorn            │   independent deployment
                    │ standalone process/container│   (systemd unit, Docker, or PaaS
                    │ env: DATABASE_URL, JWT_*, …  │    chosen separately — not Vercel)
                    └──────────────┬───────────────┘
                                   │ psycopg (SQLAlchemy 2.0)
                                   ▼
                    ┌──────────────────────────────┐
                    │ PostgreSQL 16 (standalone)   │   docker compose locally,
                    │ database: resume_match       │   or self-hosted/managed later
                    │ volume: postgres_data        │   NOT Supabase
                    └──────────────────────────────┘
```

**Rules that follow from the constraints**

* The frontend build artefact is plain static files: it can be served by nginx, Apache, Caddy, or any host,
  so the deployment choice stays open and no platform-specific config is needed. The only production
  requirement is a reverse proxy for `/api` (documented in `docs/phase3-profile-frontend.md`).
* The backend is a normal long-running uvicorn process; it needs only `DATABASE_URL`, `JWT_SECRET_KEY`,
  provider credentials and outbound HTTPS.
* PostgreSQL is an ordinary PostgreSQL 16 server reachable over TCP (local Compose, a VM, or a managed
  non-Supabase provider chosen later). Nothing in the code is Supabase-specific — `DATABASE_URL` already
  uses `postgresql+psycopg://`.
* No service mesh, no serverless functions, no platform config files.

## 6. Proposals (each needs explicit approval before implementation)

### 6.1 Schema provisioning — recommended: one path, baseline + increments

**Option A (recommended).** Treat SQL migrations as the single source of schema truth:
1. Add a **baseline migration** (`000_baseline.sql`) that creates the 9 unmigrated tables exactly as the ORM
   does, generated from `Base.metadata` for PostgreSQL and reviewed by hand. *(needs approval — DDL)*
2. Add a **`schema_migrations`** ledger (`version`, `checksum`, `applied_at`, `applied_by`) and a documented
   `psql` runner that skips already-applied files. *(needs approval — DDL/tooling)*
3. Make the three dated migrations idempotent or ledger-guarded, so a partial run cannot cascade failures.
4. Stop supporting `AUTO_CREATE_SCHEMA` outside SQLite.

**Option B (zero-DDL interim).** Document `create_all` as the only supported PostgreSQL bootstrap
(`AUTO_CREATE_SCHEMA=true` on first boot), keep migrations as incremental patches for existing databases,
and state the drift explicitly. Faster, but keeps D-03/D-04 alive.

**Option C.** Adopt Alembic. Most standard long-term, but adds a runtime dependency and a large diff; the
constraints do not require it.

### 6.2 JSONB parity *(needs approval — product code)*

Change the three models to `JSON().with_variant(JSONB, "postgresql")` so both schema sources agree.
Small, testable, and removes half of D-03.

### 6.3 Docker topology *(needs approval — infrastructure)*

Proposed additions to `docker-compose.yml`, kept minimal and offline-friendly:

```yaml
services:
  postgres:
    image: postgres:16          # optionally pin a digest
    environment: ...            # unchanged
    ports: ["5433:5432"]
    volumes: [postgres_data:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d resume_match"]
      interval: 10s
      timeout: 5s
      retries: 5
```

An optional `backend` service (build from `backend/`, `depends_on: postgres: {condition: service_healthy}`,
`env_file: .env`) can be added if the owner wants one-command startup; it is **not** required by the
constraints and is deliberately left out of this proposal's default.

### 6.4 PostgreSQL verification in CI *(needs approval — CI)*

Add a GitHub Actions job with a `postgres:16` **service container** that (a) applies the full ordered
migration set to an empty database, (b) applies them twice to prove idempotency, and (c) runs the API smoke
(register → login → resume → profile → resume-version export → copilot conversation). This is the automated
equivalent of §3 and closes D-08. It uses no hosted database.

### 6.5 Opt-in PostgreSQL test run *(needs approval — test harness)*

Relax the `conftest.py` SQLite assertion behind an explicit `TEST_DATABASE_URL` so the existing suite can be
run against a disposable PostgreSQL database; keep SQLite as the default. Closes D-09.

### 6.6 `DATABASE_URL` validation *(needs approval — product code)*

Fail fast at startup with an actionable message when `DATABASE_URL` is missing, malformed, or unreachable,
and document that reserved characters in the password must be percent-encoded
(`p@ss:w/rd` → `p%40ss%3Aw%2Frd`). Addresses D-07 and the historical defect behind it.

### 6.7 Documentation (this turn, no approval needed)

* This ADR.
* README: deployment topology, Docker/Compose quick start for the existing service, ordered migration
  runbook with ledger check, URL-encoding rule, corrected statement about PostgreSQL auto-creation, and the
  measured verification results.
* PRD v3: BUG-03 reframed as a generic `DATABASE_URL` encoding defect; implementation-order step 3 reframed
  to standalone PostgreSQL.
* Audit: X-02 replaced by the measured results; D-01…D-09 added to the plan.

## 7. Environment and configuration contract (target)

| Variable | Where | Required | Notes |
| --- | --- | --- | --- |
| `DATABASE_URL` | backend `.env` | yes | `postgresql+psycopg://USER:PASSWORD@HOST:5433/resume_match`; percent-encode reserved characters |
| `JWT_SECRET_KEY` | backend `.env` | yes | long random secret; never in `VITE_*` |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | backend `.env` | for live jobs | provider credentials stay server-side |
| `GREENHOUSE_*` | backend `.env` | optional | recruiter import |
| `COPILOT_API_KEY` / `COPILOT_MODEL` / `COPILOT_API_BASE_URL` | backend `.env` | optional | Copilot disabled without them (`503`) |
| `OPENROUTER_HTTP_REFERER` / `OPENROUTER_APP_TITLE` | backend `.env` | optional | provider headers |
| `AUTO_CREATE_SCHEMA` | backend env | no (dev only) | proposed to be SQLite-only under Option A |
| `API_PROXY_TARGET` | frontend dev server | optional | dev-only proxy target, never exposed to the browser |
| `VITE_API_BASE_URL` | frontend build | optional | defaults to same-origin `/api`; no secrets |

No variable in this contract references Supabase or Vercel.

## 8. Migration runbook (proposed, to be applied only with approval)

```sh
# 1. Back up first, always.
pg_dump "$DATABASE_URL" -Fc -f "backup-$(date +%F-%H%M).dump"

# 2. Confirm connectivity and the target database (read-only).
psql "$DATABASE_URL" -c 'select current_database(), version();'

# 3. Apply in dependency order on a maintenance window.
for f in backend/migrations/001_recruiter_learning_snapshots.sql \
         backend/migrations/002_greenhouse_mappings.sql \
         backend/migrations/20261020_copilot_conversations.sql \
         backend/migrations/20261117_resume_versions.sql \
         backend/migrations/20261118_applications.sql; do
  echo "== $f"; psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$f" || break
done

# 4. Verify (after Option A lands, this reads schema_migrations instead).
psql "$DATABASE_URL" -c "\dt"
```

Until the ledger exists, step 3 must be tracked manually; the three dated files will fail if re-run (§3.2).

## 9. Explicit non-goals of this ADR

* No choice of a production hosting provider beyond "not Vercel" — that remains open and needs a separate
  decision.
* No change to `docker-compose.yml`, `.env`, CI, models, migrations, or any database.
* No secrets provisioning or credential rotation.
* No Supabase or Vercel action of any kind, now or later in this project.

## 10. Approval checklist

| Item | Needs approval | Status |
| --- | --- | --- |
| Documentation updates (§6.7) | no | **done in this change** |
| Baseline migration + ledger (Option A) | yes — DDL | proposed |
| Make dated migrations idempotent | yes — DDL | proposed |
| JSONB parity in models | yes — product code | proposed |
| Docker Compose healthcheck/backend service | yes — infrastructure | proposed, **not applied** |
| PostgreSQL CI job | yes — CI | proposed |
| Opt-in PG test run in `conftest.py` | yes — tests | proposed |
| `DATABASE_URL` startup validation | yes — product code | proposed |
| Production database changes | yes — separate approval | **none performed** |
# Current implementation addendum — 2026-11-22

This addendum supersedes historical proposals below where they differ. Browser authentication now
uses `/auth/session`, opaque HttpOnly cookies and database-backed session revocation, with a
session-bound CSRF header for unsafe methods. `/auth/login` remains a legacy bearer API.
Use a single HTTPS origin for the static UI and the `/api` reverse proxy. Keep
`SESSION_COOKIE_SECURE=true`; set it false only for local HTTP development. Configure exact allowed
origins and trust proxy headers only from the actual reverse proxy.

Login, registration and Copilot throttling share atomic database counters. Apply the additive
`20261122_shared_rate_limits.sql` and `20261123_browser_sessions.sql` migrations before running the
new application version. The published baseline checksum is preserved. Existing-schema reconciliation
includes these additions; any user-owned database change still requires explicit approval.

Recruiter accounts now require administrator-issued email-bound invitations; existing roles are preserved.
See [security remediation](SECURITY_REMEDIATION_REPORT.md), [test evidence](END_TO_END_TEST_RESULTS.md)
and [release checklist](PRODUCTION_READINESS_CHECKLIST.md). Production readiness remains NOT READY.
