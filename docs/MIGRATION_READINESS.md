# PostgreSQL migration and integration readiness

The supported database architecture is local Docker PostgreSQL 16 with a
host-run FastAPI backend. Supabase is not used. PostgreSQL-specific migration
and constraint verification must run against PostgreSQL, not the SQLite
unit-test database.

## Schema and startup

- SQLAlchemy models are registered under `backend/app/models`.
- `backend/migrations/000_core_schema.sql` supplies the fresh-database
  baseline, including users, resumes, jobs, and candidate profiles.
- The ordered migration list is explicit in
  `backend/scripts/apply_migrations.py`; the SQL files, not ORM metadata, are
  authoritative for real database changes.
- `backend/app/main.py` no longer invokes `Base.metadata.create_all()`.
  Test fixtures may create/drop tables in their isolated test database.
- The migration runner stores names and SHA-256 checksums in
  `schema_migrations`, rejects a checksum mismatch, and applies the chain in
  order. It does not automatically reconcile an existing database or supply
  down migrations.
- The optional Greenhouse draft and historical Supabase-auth SQL files are
  excluded from the ordered runner.

## PostgreSQL constraints exercised

The disposable-database verification script applies the complete ordered chain
and checks:

- A saved-only opportunity can have a null resume version.
- Applying converts the same row and preserves `saved_at`, notes, and history.
- Non-saved statuses require a resume version.
- A candidate cannot have duplicate application/saved-opportunity rows for one
  job.
- Composite foreign keys reject a resume version belonging to another
  candidate or job target.
- Blind references are unique and differ across postings.
- Legacy application statuses continue to satisfy the database constraint.
- Role changes are recorded and a supplied non-admin actor is rejected.
- Role-only and bounded pasted-description resume versions persist with stable target keys; duplicate version numbers are rejected, malformed targets fail constraints, and custom targets cannot enter the application tracker.

The GitHub Actions PostgreSQL job uses a PostgreSQL 16 service and runs this
script on an empty CI database. The 20261111 custom-target migration was also
run locally against a newly created disposable PostgreSQL 16 container with
tmpfs storage; all nine ordered migrations and assertions passed. The running
project Compose database and its volumes were not connected to or modified.
The regular pytest suite uses an isolated SQLite fixture for non-database-specific API behavior and does not replace
these PostgreSQL assertions.

## Compatibility, drift, and limitations

- A fresh installation can use the current baseline and ordered chain.
- Existing databases are not safe to adopt by simply running the fresh
  baseline: their actual applied SQL and schema may differ. Inventory and
  rehearse an explicit adoption plan on a restored copy first.
- The `JSON`/`JSONB` types and timestamp variants used by older migration/model
  pairs are PostgreSQL-compatible but not fully uniform. An existing database
  must be compared against the exact application revision before migration.
- There are no automatic down migrations. Use verified backups and reviewed
  forward-fix or recovery procedures.
- Candidate profile sharing beyond the submitted resume for the exact
  eligible application has no consent/policy model and remains unavailable to
  recruiters. Broader sharing requires a product decision.
- Role provisioning is an operator CLI backed by a database audit trigger.
  There is no admin UI or protected admin endpoint. Access to the database URL
  and CLI execution environment must remain restricted.
- Local password reset is unavailable without an approved email-delivery and
  account-recovery design.

For safe PowerShell startup, disposable PostgreSQL testing, and migration
procedures, see [the Docker PostgreSQL development guide](./DOCKER_POSTGRESQL_DEVELOPMENT.md).
