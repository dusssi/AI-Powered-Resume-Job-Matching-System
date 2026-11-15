# PostgreSQL: migration, provisioning and recovery runbook

CareerMatch AI runs on standalone PostgreSQL 16. Supabase, Vercel and any managed
database provider are explicitly **not** used. The application never creates or
migrates tables on PostgreSQL: schema changes only happen through the reviewed
migration runner, in a maintenance window, with a backup taken first.

## 1. Why this runbook exists

Before this change, five SQL migrations existed but nine of the seventeen ORM
tables had no migration at all; the migrations also assumed a database that had
already been created by `Base.metadata.create_all()`. A database built only from
migrations therefore failed at runtime (for example `GET /profile/me` returned
500 because `candidate_profiles` did not exist). The P0 fix:

| Problem | Fix |
| --- | --- |
| 9 of 17 tables had no migration | `000_baseline_core.sql`, generated from the ORM metadata |
| No record of what was applied | `schema_migrations` ledger (version + SHA-256) |
| Migrations could not be re-run | every statement is `IF NOT EXISTS` |
| JSON vs JSONB drift | `JSONB` on PostgreSQL via `backend/app/database/types.py` |
| Nullability drift (`learning_items.resource_type`) | model and DDL now agree; verified by tests |
| Broken deployments failed on first request | startup validation fails fast with an actionable message |

## 2. Provisioning

Create the database and a least-privilege role. The application role needs
`CONNECT`, `USAGE` on `public`, and DML rights on the tables; DDL rights can stay
with the operator who runs migrations.

```sql
CREATE ROLE career_match_app LOGIN PASSWORD :'app_password';
CREATE DATABASE career_match OWNER career_match_migrator;
\c career_match
GRANT CONNECT ON DATABASE career_match TO career_match_app;
GRANT USAGE ON SCHEMA public TO career_match_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO career_match_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO career_match_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO career_match_app;
```

Set `DATABASE_URL` in the backend environment (never commit it):

```
DATABASE_URL=postgresql://career_match_app:...@db-host:5432/career_match
```

Do **not** set `AUTO_CREATE_SCHEMA=true` in production. That flag exists only for
throwaway local databases; with it unset, PostgreSQL schema creation is disabled
and startup validation runs instead.

## 3. Applying migrations

```bash
# 1. Inspect what is pending (read-only, safe in production)
python -m backend.scripts.migrate --status

# 2. Take a backup first
pg_dump --format=custom --file=career_match-$(date +%F-%H%M).dump "$DATABASE_URL"

# 3. Apply, in an approved maintenance window
python -m backend.scripts.migrate --apply --allow-non-test
```

The runner refuses to run against anything that is not PostgreSQL, applies files
in filename order, runs each file plus its ledger row in one transaction, and
aborts if an already-applied file's checksum changed (never edit an applied
migration - add a new dated one). It also refuses `--apply` unless the database
name contains `test` or `--allow-non-test` is passed, so a mistyped URL cannot
silently migrate production.

Generate the baseline from the models after any schema change, review the diff,
and commit it; CI fails if the checked-in baseline drifts from the ORM.

```bash
python -m backend.scripts.generate_baseline_sql
git diff backend/migrations/000_baseline_core.sql
```

### Isolated test databases

`backend/tests/test_postgres_schema.py` creates a uniquely named database per
test, applies the migrations with the real runner, and drops it afterwards. It is
skipped unless `POSTGRES_TEST_URL` is set; CI provides a PostgreSQL 16 service
container and runs it on every push. Nothing in the suite can reach a shared or
production database.

## 4. Startup validation

On PostgreSQL the backend inspects the schema at startup. If tables are missing
or migrations are unapplied it raises immediately:

```
SchemaValidationError: PostgreSQL schema is not ready: missing tables: ...;
unapplied migrations: 20261118_applications.sql. Run
`python -m backend.scripts.migrate --apply` in a maintenance window, or set
SKIP_SCHEMA_VALIDATION=true only for diagnostics.
```

`SKIP_SCHEMA_VALIDATION=true` exists for incident diagnostics; never leave it set.

## 5. Backup and recovery

* **Routine:** nightly `pg_dump --format=custom`, retained 14 days, plus weekly
  full-cluster base backup and continuous WAL archiving if PITR is required.
* **Verify backups:** restore the newest dump into a scratch database monthly and
  run `python -m backend.scripts.migrate --status` there (it must report
  "Database is up to date").
* **Point-in-time restore:**

```bash
pg_restore --clean --if-exists --no-owner --dbname "$RESTORE_TARGET" latest.dump
python -m backend.scripts.migrate --status   # confirm the ledger matches
```

* **Failed migration:** each file is transactional, so a failure rolls the whole
  file back and leaves no ledger row. Fix forward with a new dated migration; do
  not edit the failed file in place.
* **Lost or corrupted ledger:** never recreate it by hand. Compare
  `information_schema` against `000_baseline_core.sql`, and restore the ledger
  from backup; if the schema is intact and only the ledger is lost, re-running
  `--apply` is safe because every statement is idempotent and the runner records
  each file as it goes.
* **Accidental data loss:** stop the application, restore to a scratch database,
  extract the affected rows, and re-insert them; do not run ad-hoc `DELETE` on
  production.

## 6. Model and migration rules

1. Change the model, regenerate the baseline, add a dated migration for existing
   deployments, and run the PostgreSQL test module before opening a PR.
2. JSON columns must use `backend.app.database.types.json_type()` so PostgreSQL
   stores `JSONB` and SQLite keeps `JSON`.
3. Never widen a column's nullability in code without a migration that documents
   how existing rows are handled.
4. Migrations are additive by default. Dropping or renaming anything needs a
   separate approval and a documented rollback path.
