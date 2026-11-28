# Database Migration and Reconciliation Guide

## Safety status

The migration runner now distinguishes applied history from independently
verified existing schema. `--status` and `--plan` are read-only. Startup checks
the actual ORM/migration schema contract and migration provenance.

The reconciliation implementation passed isolated PostgreSQL tests and a
backup-restore rehearsal. This does **not** authorize a live write. There is no
live `--apply` or `--reconcile` command in this guide; wait for explicit
operator approval and a separately approved maintenance procedure.

Never use `resume_match` as a test database. Do not create the migration
ledger manually, replay historical migrations over an existing database, or
apply optional Greenhouse migration 002 as part of core setup.

## Read-only inspection

After confirming that the configured URL points to the intended database,
these commands inspect schema state and migration provenance without
executing DDL or DML:

```powershell
Set-Location 'E:\Projects\AI-Powered-Resume-Job-Matching-System'
& .\.venv\Scripts\python.exe -m backend.scripts.migrate --status
& .\.venv\Scripts\python.exe -m backend.scripts.migrate --plan
```

The output includes missing/incompatible objects, preflight results, schema
fingerprint, and migration state. `optional-excluded` for
`002_greenhouse_mappings.sql` is expected unless that integration is separately
approved.

## Isolated PostgreSQL tests

Configure `POSTGRES_TEST_URL` through the local secure environment to point to
a dedicated disposable PostgreSQL server, never the application's
`resume_match` database. The test fixture creates uniquely named temporary
databases and drops only those fixture databases afterwards. It refuses to run
if the base URL's database name is `resume_match`.

```powershell
Set-Location 'E:\Projects\AI-Powered-Resume-Job-Matching-System'
if (-not $env:POSTGRES_TEST_URL) {
    throw 'Set POSTGRES_TEST_URL to a dedicated disposable PostgreSQL instance.'
}
& .\.venv\Scripts\python.exe -m pytest backend -q
```

Without `POSTGRES_TEST_URL`, PostgreSQL integration tests are skipped; a skip
is not a passing test.

## Reconciliation behavior

For an existing populated schema, inspection is read-only. Reconciliation
refuses missing core tables, unsupported schema drift, failed JSON casts, or
data violating proposed checks. The reviewed
`20261125_candidate_application_workflow.sql` adds only
`job_postings.details` (JSONB with an empty-object default), the nullable
`applications.resume_version_id` reference to `resume_versions` with
`ON DELETE RESTRICT`, and its lookup index. Existing non-null job details,
applications, uploaded resumes and approved resume versions are preserved;
only null details values are backfilled to `{}`. Orphaned or conflicting
resume-version references stop the transaction.

The guarded `--reconcile` path executes this additive migration and records
its checksum in `schema_migrations` only after executing the SQL. Historical
migrations are not replayed: absent legacy provenance continues to be stored
through `schema_migration_verifications` and its schema fingerprint.
JSON-to-JSONB table rewrites are separately gated and require explicit cast
preflight approval.

Fresh database setup and existing database reconciliation are distinct
workflows. Do not use fresh `--apply` on an existing schema: overlapping
historical migrations can no-op and must never be treated as evidence of
historical execution.

## Backup and restore

Before any future approved live maintenance:

1. Create a new custom-format backup using secure authentication.
2. Verify its archive listing and restore it to a new isolated validation
   database.
3. Check all table counts, constraints, indexes, sequences and application
   data relationships.
4. Rehearse the reviewed reconciliation on that restore.
5. Record a fresh live schema inventory and row counts immediately before
   maintenance.

The existing archive was successfully restored and reconciled in isolation.
`pg_restore` 18.7 emitted a PostgreSQL 18-only session setting when targeting
PostgreSQL 16; the isolated rehearsal removed that one setting from generated
restore SQL. Use a tool/server-compatible restore procedure approved by the
operator for future maintenance.

## Approval requirements

No live write is authorized by this guide. A separate operator-approved
maintenance procedure must specify:

- Fresh backup and restore verification.
- Exact reviewed schema differences and migration checksums.
- Explicit decision on the JSONB rewrite and its table-lock/rewrite risk.
- Maintenance window, monitoring, stop conditions, and rollback owner.
- Explicit exclusion or separately approved application of Greenhouse.

Do not pass `--allow-non-test` or `--allow-jsonb-rewrite` against a live
database without that approval. Never print database URLs or credentials.

For the already-approved local development upgrade only, after confirming the
target URL and backup, run the read-only status first, then:

```powershell
& .\.venv\Scripts\python.exe -m backend.scripts.migrate `
  --database-url $env:DATABASE_URL `
  --reconcile --confirm-existing-schema --allow-non-test
& .\.venv\Scripts\python.exe -m backend.scripts.migrate `
  --database-url $env:DATABASE_URL --status
```

Do not add `--allow-jsonb-rewrite` unless the status output specifically
reports a JSON-to-JSONB rewrite and its preflight has been separately reviewed.

## Troubleshooting

For `SchemaValidationError`, run the read-only status and plan commands and
correct the verified schema/provenance issue through an approved procedure.
Do not disable schema validation or manually fabricate migration history.
