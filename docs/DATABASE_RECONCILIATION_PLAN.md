# Existing PostgreSQL Database Reconciliation Plan

**Status: reconciliation implemented and verified in isolation; no live schema or data changes made.**

The previous live-database investigation below remains the basis for this
plan. Phase 3 added schema-diff and provenance checks, an additive
reconciliation path, an independently gated JSONB conversion, and startup
validation against actual schema state. The migration runner was exercised on
a disposable PostgreSQL 16 database and on a separately restored copy of the
backup. Nothing in this document authorizes a live write.

The configured database was inspected through a PostgreSQL `READ ONLY`
transaction. The migration runner's `--plan` was also run against it. No ledger
was created and no migration was applied. Do not run `--apply` against this
database using the current runner.

## 1. Current database inventory

The configured database is `resume_match`, on PostgreSQL 16.16. The live
database was reachable. The `schema_migrations` table does not exist.

All 17 ORM application tables exist; there are no missing or extra core
application tables and no missing or extra columns relative to ORM metadata.

| Table | Rows |
|---|---:|
| applications | 0 |
| candidate_profiles | 0 |
| copilot_conversations | 2 |
| copilot_messages | 6 |
| job_postings | 0 |
| jobs | 0 |
| learning_items | 5 |
| matched_jobs | 30 |
| profile_certifications | 0 |
| profile_education | 0 |
| profile_experience | 0 |
| profile_projects | 0 |
| profile_skills | 0 |
| resume_versions | 3 |
| resumes | 5 |
| shortlists | 0 |
| users | 3 |

These are row counts only; no candidate or recruiter record content was read.

The live database has 17 primary keys, 21 foreign-key constraints, 7 unique
constraints, and 3 check constraints (48 total). These match the ORM-declared
constraints semantically. The ORM's unnamed unique constraint on
`candidate_profiles.user_id` is represented by PostgreSQL as
`candidate_profiles_user_id_key`. All ORM-declared indexes were found with
matching names and column signatures.

All 17 `id` sequences are attached to their tables. Read-only high-water checks
found every sequence at or above the corresponding table's maximum `id`; empty
tables have unused sequences. No sequence repair is indicated.

The optional Greenhouse tables are absent:

- `greenhouse_record_mappings`
- `greenhouse_application_mappings`

## 2. ORM versus live-schema comparison

`backend/app/database/types.py` defines `json_type()` as PostgreSQL `JSONB`
(SQLite uses `JSON`). The live database has **JSON**, not JSONB, in these ten
columns:

- `candidate_profiles.preferred_domains`
- `candidate_profiles.preferred_roles`
- `candidate_profiles.preferred_locations`
- `candidate_profiles.preferred_work_modes`
- `job_postings.required_skills`
- `jobs.required_skills`
- `matched_jobs.matched_skills`
- `profile_projects.skills`
- `resume_versions.content`
- `resumes.skills`

The ORM type helper and generated baseline therefore establish JSONB as the
intended PostgreSQL type. Application code reads/writes these as Python JSON
values; no PostgreSQL-specific JSON operators were found in application query
code. The live JSON type is still a real schema mismatch, but the code search
does not establish an operational need for JSONB operators. Do not convert
these columns in this recovery step. A reviewed migration would need to
preflight casts, retain data, and account for table rewrites and locks.

The other confirmed ORM mismatch is `learning_items.resource_type`: ORM
metadata and migration 001 declare it nullable, while the live column is
`NOT NULL`. There are currently zero rows with a null value. Relaxing this
constraint would preserve existing values, but should be included only in an
approved reconciliation migration.

All other live column types and nullability match ORM metadata after accounting
for equivalent PostgreSQL inspector representations (for example
`timestamp` / `timestamp without time zone`). No ORM column is missing.

## 3. Migration-runner behavior and read-only review

The current `--status` and `--plan` call only the runner's connection, ledger
existence, applied-version and pending-file functions. These issue `SELECT`
queries against `information_schema` and, if present, `schema_migrations`.
Neither path calls `apply()` or executes DDL/DML; closing the non-autocommit
connection rolls back its read transaction. No indirect ledger creation was
found.

Both commands were run against the configured database. `--status` and
`--plan` reported a missing ledger and six unregistered migration files. A
follow-up catalog check confirmed the ledger remains absent.

Important limitations and hazards:

- “Pending” currently means **not recorded in the ledger**, not that all SQL
  effects are absent. The runner has no history to distinguish an already
  existing schema from an unapplied migration.
- `--plan` is read-only, but it does not inspect migration SQL effects or
  compare live tables, columns, constraints, indexes, or types. It lists files
  only; it is not a schema reconciliation plan.
- `--apply` creates the ledger and runs every discovered SQL file. Existing
  `CREATE TABLE IF NOT EXISTS` statements can no-op against populated tables,
  after which the runner can record a migration despite missing defaults,
  checks, or expected types.
- `002_greenhouse_mappings.sql` is documented as optional/review-only, but the
  runner discovers all `*.sql` files and would include it in `--apply`.
  Startup validation likewise treats every migration file as required.
- Startup validation checks required table names and ledger version names; it
  does not verify each migration checksum or the complete schema effects.

Accordingly, do not use `--apply` to “fix” the missing ledger or to bootstrap
the live database. `--allow-non-test` does not make that reconciliation safe.

## 4. Migration-by-migration findings

No migration can be reported as historically applied: the ledger is absent.
“Reflected” below describes live schema objects only, not proven execution
history.

| Migration | Live evidence | Classification |
|---|---|---|
| `000_baseline_core.sql` | All baseline tables, columns, ORM indexes and ORM constraints exist. Ten ORM JSONB columns are JSON instead; `learning_items.resource_type` is more restrictive than the ORM. | Schema substantially present, but not fully matching the baseline/ORM. Do not mark as verified yet. |
| `001_recruiter_learning_snapshots.sql` | `users.role`, `matched_jobs`, `job_postings`, `shortlists`, and `learning_items` exist with their columns. The migration's server defaults are absent: `users.role`; `job_postings.required_skills`, `is_blind`, `is_active`; `matched_jobs.matched_skills`; `shortlists.status`; and `learning_items.status`. The migration's nullable `resource_type` is `NOT NULL` live. | Partially reflected; do not mark as applied/verified. |
| `002_greenhouse_mappings.sql` | Both mapping tables and their constraints/indexes are absent. No core application dependency on these tables was found in the repository. | Optional and not required for core startup. Keep excluded unless Greenhouse integration is approved. |
| `20261020_copilot_conversations.sql` | Both tables, columns, foreign keys, and indexes exist. `copilot_messages.context_sources` is JSONB. Missing migration effects: `role IN ('user','assistant')` check, `tool_calls_used >= 0` check, and database defaults `tool_calls_used=0` and `context_sources='[]'::jsonb`. There are 2 conversations and 6 messages; read-only counts found zero invalid roles and zero negative tool counts. | Partially reflected; do not mark as applied/verified. |
| `20261117_resume_versions.sql` | Table, columns, unique constraint, foreign keys, indexes, and approval-status check exist. `content` is JSON rather than JSONB; `version_number > 0` check is absent. Migration defaults for `approval_status`, `review_confirmed`, and `created_at` are absent. Three rows exist; none have a non-positive version number. | Partially reflected; do not mark as applied/verified. |
| `20261118_applications.sql` | Table, columns, unique/check constraints, foreign keys, indexes, and JSONB `status_history` exist. Migration defaults for `status`, `notes`, `status_history`, `created_at`, and `updated_at` are absent. Table has zero rows. | Schema structure present, but migration effects are incomplete; do not mark as applied/verified. |

The three dated migrations use identity columns, while the current tables use
serial-backed sequences (as generated by the baseline/ORM). All current
sequences are attached and in range. This is a DDL-history difference, not a
reason to replace or rebuild tables.

The baseline and the dated migrations overlap: the baseline already creates
Copilot, resume-version, and application tables, while later files define
additional checks/defaults for those tables. Since those later files use
`CREATE TABLE IF NOT EXISTS`, they cannot add their missing effects to a table
already created by the baseline. This must be resolved in a reviewed
reconciliation migration, not by replaying the files blindly.

## 5. Missing and incompatible objects

### Missing required objects

- `schema_migrations` ledger.
- Three migration-defined checks: Copilot role, Copilot nonnegative tool count,
  and positive resume version number.
- Database defaults listed in the migration table above.
- Optional Greenhouse mapping tables and their indexes/constraints.

### Incompatible live objects

- Ten JSON columns are JSON instead of the ORM/baseline JSONB.
- `learning_items.resource_type` is `NOT NULL` rather than nullable.
- Existing core tables use serial sequences where dated migrations specify
  identity columns; sequence links and high-water marks are currently valid.

No missing core tables, ORM columns, ORM-declared indexes, ORM constraints,
foreign keys, unique constraints, primary keys, or sequences were identified.

## 6. Proposed reconciliation changes

These operations are implemented and have been exercised only against isolated
test databases and a restored backup copy. None were executed against the live
`resume_match` database.

1. Keep all existing tables and rows. Do not drop/recreate, truncate, reset, or
   replace the database.
2. Before migration execution, create a dedicated reconciliation mechanism
   that inspects all schema effects and reports conflicts. Do not let the
   existing runner apply old `IF NOT EXISTS` files and then claim success.
3. Keep actual execution history separate from verified-existing state. Use an
   auditable verification record (migration filename/checksum, schema snapshot
   digest, verification time and operator) rather than fabricating historical
   `schema_migrations` application rows. Update startup validation to accept
   only checksum-matched executed or verified-existing entries after checking
   their required schema effects.
4. In a separate approved, additive reconciliation migration:
   - Add the three missing check constraints after validating current rows.
   - Add the missing database defaults listed above.
   - Change `learning_items.resource_type` to nullable to match ORM and
     migration intent.
   - Consider converting the ten JSON columns to JSONB only after cast
     preflight and an approved maintenance window. This may rewrite/lock
     tables. No data should be deleted or replaced.
5. Exclude Greenhouse migration 002 from required core migration status and
   application unless that integration is separately approved.
6. Re-run the schema/constraint/index/type/default/sequence comparison and
   row-count checks, then record the verified state with the dedicated audit
   mechanism. Never record success before the transaction and verification
   complete.

### Risk by proposed change

| Change | Risk | Reason |
|---|---|---|
| Add server defaults | Low | Affects future inserts; does not rewrite existing values. |
| Add missing checks | Low to medium | Current preflight found no violating rows; constraint validation still takes locks and must be repeated at apply time. |
| Drop `NOT NULL` on `learning_items.resource_type` | Low | Relaxes a constraint; current five rows contain no nulls. |
| JSON to JSONB conversions | High | Cast preflight and conversion succeeded on the isolated backup restore, with semantic hashes matching for all ten columns. PostgreSQL may rewrite and exclusively lock each affected table; live execution still requires maintenance approval. |
| Create reconciliation audit/ledger support and change startup validation | Medium | Changes migration provenance and startup gates; requires tests against both fresh and pre-populated schemas. |
| Greenhouse tables | Optional / medium | Not a core dependency; expands schema and should remain unapplied unless requested. |

## 7. Backup and rollback strategy

The configured backup file exists:
`E:\CareerMatchBackup\resume_match_before_migration.dump` (87,287 bytes).
`pg_restore --list` completed with exit code 0 and showed a custom-format
archive with 221 TOC entries. This verifies that it can be listed, **not** that
it has been successfully restored.

Before any approved maintenance:

1. Create a fresh, timestamped custom-format dump and verify `pg_dump` exit
   status and `pg_restore --list`.
2. Restore the dump into a separately named isolated validation database,
   never over the live database; verify tables, constraints and record counts.
3. Apply the proposed reconciliation to that isolated restore first.
4. Keep a pre-change snapshot of the live schema, row counts, constraint/index
   definitions, and sequence values.
5. Use one transaction for each supported DDL unit and record verification
   only after post-change checks pass.
6. If verification fails, stop. Do not run reverse/drop SQL against the live
   database. Recover by restoring the verified backup to a separate database
   and use an explicitly approved recovery/cutover procedure.

The custom-format backup was restored successfully to
`career_match_validation_restore_v2` in the disposable PostgreSQL 16.16
container. `pg_restore` 18.7 initially emitted the PostgreSQL 18-only
`SET transaction_timeout` statement, which PostgreSQL 16 does not support.
For the isolated rehearsal only, the archive was rendered as SQL and that
single compatibility setting was removed before execution with `psql
ON_ERROR_STOP`. The source archive was not modified.

The restored database contained the same 17 application tables and 54 rows as
the recorded inventory. All 17 ID sequences were attached and at or above
their table high-water marks; there were 48 existing constraints and 58
indexes. Resume/Copilot relationship and proposed-check preflights found zero
violations.

The isolated additive reconciliation and JSON-to-JSONB rewrite then completed
successfully. It preserved all 54 rows, retained all 17 application tables,
validated the schema at startup, and passed semantic JSON hashes for all ten
converted columns. The final database had 19 tables including the two audit
ledgers, 53 constraints (including their two primary keys and three new
checks), and 60 indexes. Total end-to-end reconciliation time was about 15
seconds for this small restore; this is not a production lock-duration or
contention benchmark.

## 8. PowerShell commands for a later approved window

Read-only review commands remain safe after an operator confirms the
configured target. Do not echo or paste the connection URL.

Read-only review:

```powershell
Set-Location 'E:\Projects\AI-Powered-Resume-Job-Matching-System'
& .\.venv\Scripts\python.exe -m backend.scripts.migrate --status
& .\.venv\Scripts\python.exe -m backend.scripts.migrate --plan
```

The backup archive has already been restore-tested in isolation as described
above. Do not target a live database with a write-capable process during this
phase.

```powershell
$backup = 'E:\CareerMatchBackup\resume_match_before_migration_approved.dump'
pg_dump --format=custom --file $backup $env:DATABASE_URL
if ($LASTEXITCODE -ne 0) { throw 'pg_dump failed; stop before schema changes.' }
pg_restore --list $backup | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Backup archive verification failed.' }
```

Any future restore rehearsal must target a newly named isolated database and
use secure PostgreSQL authentication. Do not use `pg_restore --clean` or
target `resume_match`.

**No live apply/reconcile command is provided.** Although the implementation
passed isolated tests, the operator has not approved a maintenance procedure.
Live execution requires a separately approved maintenance window, a fresh
backup and verified restore, an exact review of current `--status`/`--plan`
output, explicit approval of the JSONB rewrite and its locks, and a rollback
owner. Greenhouse remains excluded. Do not run `--apply` or `--reconcile`
against `resume_match`.

## 9. Verification performed in this phase

- The dedicated PostgreSQL suite exercised fresh schema, populated/unledgered
  reconciliation, partial drift, JSON type mismatch, missing defaults and
  checks, invalid check data, optional Greenhouse exclusion, checksum
  mismatch, and status/plan read-only behavior.
- The backup archive restored successfully to an isolated PostgreSQL 16.16
  database after removing only the PostgreSQL 18-only session setting from
  the generated restore script. Restore exit status was 0.
- The restored inventory matched 17 application tables and 54 rows; all
  sequences and Resume/Copilot integrity checks passed.
- The additive reconciliation and separately gated JSONB conversion passed
  on the isolated restore. All ten converted JSON columns had matching
  canonical semantic hashes before and after; row counts were unchanged.
- Post-reconciliation startup validation passed. Five core legacy migrations
  were recorded as `verified-existing` with checksums and a schema
  fingerprint, not as historically executed. Two new reconciliation
  migrations were recorded as `executed`. Greenhouse remained
  `optional-excluded`.
- The full backend suite is run with `POSTGRES_TEST_URL` directed to the
  disposable PostgreSQL instance; results are recorded in the accompanying
  recovery report after completion.
- **Live database changes: zero.** No live migration ledger was created and
  no live DDL/DML was run.
