# Database Recovery and Reconciliation Report

## Outcome and safety

The safe reconciliation mechanism is implemented and verified on disposable
PostgreSQL databases, including a separately restored copy of the supplied
backup. **No live database changes were made:** `resume_match` received no
DDL, DML, migration ledger, or verification records during this phase.

Do not run a live `--apply` or `--reconcile` command. The implementation and
isolated test results are not operator approval for a maintenance window.

## Root cause and confirmed live state

The existing PostgreSQL database had application tables and data but no
`schema_migrations` history. Its schema also differed from ORM/migration
expectations. Treating missing history as an instruction to replay the old
overlapping `IF NOT EXISTS` migrations could falsely record incomplete
migrations as applied. Startup therefore needs to validate schema effects and
provenance separately.

The prior read-only investigation found:

- PostgreSQL 16.16; 17 application tables and 54 records.
- `schema_migrations` absent.
- Ten ORM JSON columns were PostgreSQL `json`, while ORM metadata uses JSONB.
- `learning_items.resource_type` was `NOT NULL` although ORM metadata allows
  null.
- Migration defaults and three migration-specific checks were missing.
- Sequences, application relationships, and the 48 existing constraints
  matched their expected semantics.
- Greenhouse migration 002 is optional.

The original inventory is retained in
[DATABASE_RECONCILIATION_PLAN.md](./DATABASE_RECONCILIATION_PLAN.md).

## Implemented changes

- Added read-only PostgreSQL schema inspection for tables, columns/types,
  nullability, defaults, primary/unique/foreign/check constraints, indexes,
  ID sequences, JSONB cast preflights, and proposed-check data preflights.
- Added migration states that distinguish `executed`,
  `verified-existing`, `partially-reflected`, `present-unverified`,
  `missing`, `checksum-mismatch`, and `optional-excluded`.
- Added `schema_migration_verifications`, which records migration filename,
  current checksum, schema fingerprint, verification time, and operator.
  Existing migration files are never fabricated as historically executed.
- Updated startup validation to compare actual schema effects and require
  checksum-matched execution or verification provenance. Startup validation
  remains enabled.
- Updated the migration runner so `--status` and `--plan` inspect actual
  schema state without writes, Greenhouse is excluded from core requirements,
  and existing schemas require the explicit reconciliation path.
- Added an additive schema reconciliation migration for defaults, nullability,
  missing check constraints, and the verification ledger.
- Added a separately gated JSON-to-JSONB rewrite migration. The rewrite runs
  only after cast preflight and explicit `--allow-jsonb-rewrite`.
- Guarded the PostgreSQL integration fixture against a base test URL targeting
  the database named `resume_match`.

## Tests and isolated results

The dedicated PostgreSQL 16.16 test instance used only disposable databases.
Coverage includes:

- Fresh and fully verified schemas.
- Populated schemas without a migration ledger.
- Partial reflection, JSON/JSONB drift, missing defaults and checks.
- Invalid data that blocks check creation without writing a ledger.
- Checksum mismatch, optional Greenhouse absence, and startup rejection of
  incomplete schemas.
- Status/plan read-only behavior and preservation of existing rows.

The test and build counts from the final run are recorded after the
verification section below. Tests that require PostgreSQL must be reported as
skipped, not passed, if `POSTGRES_TEST_URL` is unset.

## Backup restore rehearsal

The source archive
`E:\CareerMatchBackup\resume_match_before_migration.dump` was restored into a
separately named database inside the disposable PostgreSQL 16.16 container.
The archive was not restored over `resume_match` or modified.

The installed `pg_restore` was version 18.7 and generated a PG18-only
`SET transaction_timeout` statement, unsupported by PostgreSQL 16. For this
isolated rehearsal only, the archive was rendered as SQL and that single
setting was removed before running `psql` with `ON_ERROR_STOP`. Restore exit
status was 0.

Pre-reconciliation restore verification:

- Exact inventory of 17 application tables and 54 records.
- 48 existing constraints and 58 indexes.
- All 17 ID sequences attached and at or above their table high-water marks.
- Resume/Copilot relationship checks and proposed constraint checks had zero
  violations.

The additive reconciliation plus separately gated JSONB conversion then
completed in the isolated restore. All 54 rows remained; all 17 application
tables remained; schema inspection and startup validation passed. Semantic
hashes matched for all ten JSON columns before and after the JSONB conversion.
The converted tables occupied approximately 450,560 bytes before and
442,368 bytes after on this tiny restore. End-to-end reconciliation took
approximately 15 seconds; this is not a lock-contention benchmark.

## Test outcomes and remaining work

Update this section with the final backend suite result before release. At
minimum record:

- Backend: pass/fail and passed/skipped counts.
- PostgreSQL integration: pass/fail and skipped count.
- Frontend tests/build: prior verified results were 299 tests across 42 files
  and production build passed; they were not rerun for this backend-only
  reconciliation phase.
- Live database changes: **zero**.

## Remaining risks and approval gates

- PostgreSQL `ALTER COLUMN ... TYPE jsonb` can rewrite tables and require
  strong locks. The isolated small-data rehearsal does not predict production
  lock duration or contention.
- The backup restore compatibility edit demonstrates a PG18-client-to-PG16
  workaround, but a production restore should use a tool/server-compatible
  procedure vetted by the database operator.
- A fresh backup and independently verified restore are still mandatory
  immediately before any live maintenance.
- An operator must review current live `--status`/`--plan` output, confirm
  there is no drift beyond this reviewed plan, approve the JSONB conversion,
  choose a maintenance window, and name a rollback owner.
- Greenhouse migration 002 remains optional and excluded.
- No live apply command is documented or authorized in this report.
