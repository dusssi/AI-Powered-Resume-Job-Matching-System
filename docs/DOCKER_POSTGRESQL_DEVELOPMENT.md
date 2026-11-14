# Docker PostgreSQL development and migration workflow

The supported local database is PostgreSQL 16 in Docker Compose. The API and
Vite development server run on the host. Compose maps host port `5433` to
container port `5432` and persists database files in the named
`postgres_data` volume. Do not remove that volume to troubleshoot or reset a
database.

## Windows PowerShell: start the application

From the repository root:

```powershell
Copy-Item .env.example .env
# Edit .env and replace JWT_SECRET_KEY with a unique random value.
docker compose up -d --wait postgres
docker compose ps
```

Compose waits for PostgreSQL's `pg_isready` health check. The local example
`DATABASE_URL` uses `localhost:5433`; keep the Compose port and URL in sync.
The example database password is for local development only.

In the backend terminal:

```powershell
.\backend\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
$env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY = "1"
$env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE = "resume_match"
python backend/scripts/apply_migrations.py
Remove-Item Env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY
Remove-Item Env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

The Vite `/api` proxy targets `http://127.0.0.1:8000` by default. Set
`API_PROXY_TARGET` in the frontend process environment to override it. The API
is available at `http://127.0.0.1:8000/docs`; Vite prints its local URL.

The app does not create database tables during import or startup. Run the
migration command before starting the API. It applies the versioned migration
list in `backend/scripts/apply_migrations.py`, recording SHA-256 checksums in
`schema_migrations`. An applied migration whose contents change is rejected.
The runner requires explicit opt-in and an exact database-name confirmation.
Each migration and its checksum-ledger row are committed in one transaction.
The optional Greenhouse draft migration and the historical Supabase-auth
migration are not part of this runner.

To stop PostgreSQL while preserving its data:

```powershell
docker compose stop postgres
```

To start it again:

```powershell
docker compose start postgres
docker compose ps
```

Do not use volume removal or database-reset commands on a development database
that may contain needed data.

## Tests and disposable PostgreSQL verification

The normal backend suite uses the repository's isolated test fixture. It is
not a substitute for PostgreSQL constraint tests. For PostgreSQL migration
verification, start a separate disposable PostgreSQL 16 container in its own
PowerShell terminal:

```powershell
docker run --rm --name careermatch-postgres-test `
  -e POSTGRES_USER=postgres `
  -e POSTGRES_PASSWORD=postgres `
  -e POSTGRES_DB=careermatch_test `
  -p 127.0.0.1:5544:5432 postgres:16
```

Wait until `docker exec careermatch-postgres-test pg_isready -U postgres -d careermatch_test`
reports accepting connections. In another terminal, from the repository root:

```powershell
.\backend\.venv\Scripts\Activate.ps1
python -m pip install "psycopg[binary]>=3.1,<4.0" "SQLAlchemy>=2.0,<3.0" "python-dotenv>=1.0,<2.0"
$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5544/careermatch_test"
$env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY = "1"
$env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE = "careermatch_test"
python backend/scripts/verify_saved_opportunities_postgres.py
Remove-Item Env:POSTGRES_TEST_URL
Remove-Item Env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY
Remove-Item Env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE
```

The verifier requires a fresh disposable database, applies the authoritative
ordered migrations, and checks saved-only records, in-place conversion,
timestamps/notes/history, legacy statuses, resume requirements, duplicate
prevention, ownership, blind aliases, and role auditing. Do not point it at
the Compose development database, staging, or production. Stop the disposable
container with Ctrl+C in its terminal; it has no mounted volume.

For regular tests and frontend checks:

```powershell
python -m pytest backend/tests -q
Set-Location frontend
npm test
npm run lint
npm run build
```

The regular backend tests use SQLite only for fast unit/API tests; the
PostgreSQL verifier above exercises database-specific migration behavior.

## Role provisioning

Public registration always creates candidate accounts. Recruiter and admin
roles are assigned by the operator CLI, never by client-supplied role fields.
First-admin creation requires direct access to the database URL and an
operator label:

```powershell
python backend/scripts/provision_role.py `
  --target-user-id 1 `
  --role admin `
  --reason "Initial controlled administrator setup" `
  --bootstrap-operator "Operator identity"
```

After an administrator exists, changes require its database user ID:

```powershell
python backend/scripts/provision_role.py `
  --target-user-id 2 `
  --role recruiter `
  --reason "Recruiter account approved by operations" `
  --actor-user-id 1
```

The database trigger rejects a supplied non-admin actor and records every role
change. Control access to the database URL and CLI execution environment. The
application currently has no admin management UI or admin-protected role
provisioning endpoint; adding one requires an explicit authorization and
operator-workflow decision.

Local email/password recovery is not available because no email-delivery
provider or approved recovery workflow is configured. Do not represent the
forgot/reset password screens as a functioning recovery feature.

## Staging and production migration safety

1. Back up the target PostgreSQL database and verify that the backup can be
   restored to an isolated database.
2. Inventory the deployed schema and migration history. The runner is intended
   for a new database with the complete baseline; do not adopt an existing
   database by blindly running it or inserting migration ledger rows.
3. Apply the same migration checksums to an isolated staging copy, then run
   backend and PostgreSQL integration tests against it.
4. Review the schema diff and application compatibility before scheduling a
   single controlled migration execution. Application startup is not the
   migration mechanism.
5. Verify the migration ledger, constraints, application health, and
   representative read/write flows after migration.
6. There are no automatic down migrations. Prefer a reviewed forward-fix.
   Restore a backup only under an approved recovery plan with writes stopped
   and post-restore consistency checks.

No commands in this guide connect to or migrate any production database.
