# PostgreSQL schema migrations

Versioned SQL migrations are the authoritative schema-management mechanism.
The application does not create or alter schema during startup. Apply the
ordered, checksum-tracked migration list with:

```powershell
$env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY = "1"
$env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE = "resume_match"
python backend/scripts/apply_migrations.py
Remove-Item Env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY
Remove-Item Env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE
```

The runner is intended for a **new PostgreSQL database** using the complete
baseline. It creates `schema_migrations`, applies each file in the exact order
declared by `backend/scripts/apply_migrations.py`, and records a SHA-256
checksum. It rejects edits to a migration already recorded as applied.
The runner fails closed unless the operator sets
`CAREERMATCH_MIGRATIONS_ALLOW_APPLY=1` and confirms the exact target database
name through `CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE`. Each migration and
its checksum-ledger row are committed in one transaction; transaction wrappers
in SQL files are normalized so the runner owns that boundary.

Before creating a new ledger, the runner also checks for existing non-system
base tables. If tables exist but the ledger is missing or empty, it refuses to
run the fresh-database chain. This prevents an older populated database from
being misidentified as a blank install merely because it predates checksum
tracking. Existing databases must go through a separately reviewed schema
adoption process; do not create a ledger manually or mark migrations as applied
based only on table names.

The ordered chain includes the core schema, recruiter/learning tables,
Greenhouse mapping tables, Copilot storage, ATS application/resume-version
tables, application lifecycle, saved opportunities, blind-review references,
role-change auditing, preferred job skills, candidate-controlled recruiter
profile consent, minimal Copilot context-source summaries, Greenhouse sync
metadata, and token-version/password-reset lifecycle support. See
[password recovery configuration](../../docs/PASSWORD_RECOVERY_CONFIGURATION.md)
for required SMTP settings and security behavior.

`002_greenhouse_mappings.sql` **is included** in the ordered fresh-database
migration chain. The Greenhouse integration remains optional at runtime and
requires its own server-side credentials; the migration creates its local
mapping schema. `20261024_supabase_auth.sql` is historical only and is not
applied or used by the local PostgreSQL/JWT implementation.

The `20261107_ats_resume_applications.sql` migration is part of the fresh
database chain. Its `REVIEW REQUIRED` comment is a warning against applying it
to an existing Supabase or other legacy database without a separately reviewed
schema-adoption plan. It does not authorize migration of a populated database.

## Existing databases

Do not apply the fresh-database runner to an existing deployment without a
schema and data inventory. The current runner does not infer or reconcile
previously applied, untracked SQL. Establish a reviewed baseline/adoption
record, compare every existing table, column, index, default, and constraint,
and rehearse on a restored copy before scheduling any migration.

Never edit a migration after it has been applied. Add a forward migration and
update the explicit runner list only after reviewing its ordering and impact.
There are no automatic rollback scripts. Preserve a verified backup and use a
reviewed recovery plan; prefer forward fixes.

## PostgreSQL integration verification

Run the complete chain and database-specific assertions only against a fresh,
disposable PostgreSQL 16 database:

```powershell
python -m pip install "psycopg[binary]>=3.1,<4.0" "SQLAlchemy>=2.0,<3.0" "python-dotenv>=1.0,<2.0"
$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5544/careermatch_test"
$env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY = "1"
$env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE = "careermatch_test"
python backend/scripts/verify_saved_opportunities_postgres.py
Remove-Item Env:POSTGRES_TEST_URL
Remove-Item Env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY
Remove-Item Env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE
```

See [the Docker PostgreSQL development guide](../../docs/DOCKER_POSTGRESQL_DEVELOPMENT.md)
for a safe disposable-container workflow, PowerShell startup commands, role
provisioning, and staging/production precautions. Never use the verifier
against a developer database with persistent data, staging, or production.

## Read-only schema audit

Before reviewing an existing database, use the [read-only PostgreSQL schema
audit](../../docs/READ_ONLY_POSTGRES_SCHEMA_AUDIT.md) against a separately
restored copy. It reports catalog metadata and migration checksum differences;
it does not apply or approve migrations.

## Read-only data-integrity audit

For aggregate row counts and foreign-key integrity checks on a separately
restored copy, use the [read-only PostgreSQL data-integrity audit](../../docs/READ_ONLY_POSTGRES_DATA_INTEGRITY_AUDIT.md). It requires a dedicated POSTGRES_DATA_AUDIT_URL and exact expected database name. It returns aggregate counts only and does not expose row values or modify schema/data.

For a metadata-only comparison between a freshly migrated disposable reference
database and a restored legacy copy, use
`backend/scripts/compare_postgres_schemas_readonly.py` with dedicated
source/target URLs and exact expected database names. See
`docs/database/SCHEMA_RECONCILIATION.md` for the isolated procedure.
