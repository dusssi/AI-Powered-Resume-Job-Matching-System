# PostgreSQL migration readiness

## Current decision

**Existing restored database: NOT READY for migration execution.**

Evidence: read-only metadata report for isolated careermatch_audit (PostgreSQL 16.15): 13 tables, 137 columns, 32 constraints and 39 indexes. The public migration ledger is absent. No application rows were queried and no schema/data changes were made. This applies only to the restored resume_match_fixed.dump, not to any separately provisioned staging or production database.

## Why it is blocked

1. The database is populated but has no migration ledger.
2. The fresh-database chain begins with a baseline using CREATE TABLE IF NOT EXISTS; this does not reconcile existing types, defaults, constraints or data.
3. Early recruiter/learning objects exist, but observed JSON columns differ from migration 001 JSONB declarations.
4. Current features are missing: applications, resume versions, Copilot, resume evidence, skill-gap analysis, preferred skills, role audit and consent history.
5. The composite resumes(id, user_id) unique key required by owner-scoped dependent tables is absent.
6. Snapshot FK delete behavior is not compatible with a blanket account-deletion policy.

## Runner safety gate

The runner must require explicit operator opt-in and an exact expected database name; inspect the target before creating the ledger; refuse populated databases when the ledger is missing/empty; verify recorded checksums; commit each migration and ledger row atomically; and never auto-adopt a migration based on table names or approximate schema similarity.

This is operational friction, not remote-host authorization. It does not make deliberate execution against a remote database safe.

## Readiness checklist

| Gate | Requirement | Current state |
|---|---|---|
| Backup | Verified, restorable backup from target environment | Partial: older backup restored; newest target backup not confirmed |
| Restore rehearsal | Restore into a new disposable database | Done for older backup; repeat for newest if available |
| Catalog completeness | Audit role sees all relevant objects | Needs confirmation |
| Migration ledger | Reviewed adoption baseline with provenance | Blocked: no ledger |
| Schema comparison | Models vs migrations vs actual DB | In progress; material drift found |
| Data integrity | Duplicate/orphan/null/backfill checks on restored copy | Not run |
| Migration rehearsal | Exact adoption plan succeeds on disposable copy | Not run |
| Application verification | Startup and APIs work against rehearsed schema | Not run |
| Recovery | Documented restore/rollback and backup retention | Partial |
| Approval | Explicit target and change-window approval | Not granted |

## Required adoption phases

### Phase A — Evidence capture
- Identify the environment represented by the dump.
- Capture backup provenance, file size, checksum, PostgreSQL version and dump format.
- Capture schema metadata and confirm audit-role visibility.

### Phase B — Schema and data reconciliation
- Compare every table, column, type, nullability and default.
- Compare PK/unique/FK/check constraints and indexes.
- Compare triggers, functions, extensions, sequences, ownership and grants.
- On the isolated copy, inspect duplicate/orphan keys, invalid status values and backfill feasibility.
- Determine which early migrations were manually applied or superseded. Do not infer from table presence alone.

### Phase C — Adoption design
- Define explicit preconditions and postconditions for each migration.
- Decide between reviewed baseline adoption, additive forward migrations, or fresh-database restore plus separately reviewed data migration.
- Do not convert JSON to JSONB until compatibility, indexing, locking and data conversion are rehearsed.
- Verify composite owner keys and FK constraints against existing data.
- Define recovery point and exact restore steps.

### Phase D — Disposable rehearsal
- Restore source dump into a new isolated database.
- Apply the reviewed adoption procedure.
- Re-run schema audit and compare expected final schema.
- Run backend tests, migration integration tests and API smoke tests.
- Compare row counts and representative invariants.
- Repeat from original backup to prove reproducibility.

### Phase E — Controlled rollout
- Confirm exact target database and host with the operator.
- Take and verify a fresh pre-change backup.
- Apply approved procedure once.
- Capture logs and post-change audit.
- Run health checks and smoke tests.
- Retain backup and recovery capability through the agreed observation period.

## Prohibited shortcuts

- Do not run the current 17-migration fresh-database chain against this restored database.
- Do not create a fake ledger with all migrations marked applied.
- Do not mark migrations applied because tables exist.
- Do not use Base.metadata.create_all() as a production migration tool.
- Do not use --clean, drop/recreate the database, or reset Docker volumes as a shortcut.
- Do not switch architecture back to Supabase Auth.
- Do not merge or deploy adoption work before rehearsal and review.

## Exit criteria

Readiness becomes READY only when the exact target is backed up, restored in isolation, fully reconciled, adoption is reproducible, data invariants pass, application checks pass, and target/change window are explicitly approved.

## Follow-up migrations added after the legacy audit snapshot

The original restored-database audit snapshot was taken against the 13-file migration chain then present. The current implementation branch adds two later additive migrations:

- 20261116_copilot_context_sources.sql
- 20261117_auth_security_lifecycle.sql

The chain at that historical checkpoint contained 15 migration files. Neither new migration has been applied to the restored legacy audit database. The new reference-versus-target comparator in backend/scripts/compare_postgres_schemas_readonly.py can compare a freshly migrated disposable reference database with that restored copy without modifying either database.

The presence of these new migration files does not make the restored legacy database ready. Continue to treat its missing migration ledger and schema drift as blockers until the isolated comparison, data review, rehearsal and explicit adoption approval are complete.

## Greenhouse migration additions (2026-11-11)

The current guarded fresh-database chain contains 17 ordered entries, including `002_greenhouse_mappings.sql` and `20261111_greenhouse_sync_metadata.sql`. The latter is appended after the authentication lifecycle migration in the runner's explicit order; do not infer execution order from its filename. These migrations create external-ID mapping tables and sanitized sync-run audit metadata. They do not store OAuth tokens or candidate profile payloads.

This does not change the legacy adoption verdict: the restored legacy database remains blocked until an authorized restored copy has been fully audited and a reviewed adoption rehearsal is completed. The Greenhouse migrations must not be run against an untracked populated schema.
