# PostgreSQL database and migrations

## Approved local database

Docker Compose runs PostgreSQL 16 and maps host `5433` to container `5432`. The application connects from the host using a PostgreSQL `DATABASE_URL`. Do not migrate this project to Supabase or replace PostgreSQL integration assertions with SQLite.

## Migration chain

`backend/scripts/apply_migrations.py` owns an explicit ordered list of SQL migrations and records a SHA-256 checksum in `schema_migrations`. An already-applied migration with changed contents is rejected. Application startup does not call `Base.metadata.create_all()`.

Apply the chain only to a new database whose emptiness and target have been confirmed:

```powershell
python backend/scripts/apply_migrations.py
```

The current runner does not adopt or reconcile a pre-existing schema. For an existing database, inventory schema and data, create and verify a backup, and rehearse a reviewed adoption plan against a restored copy. No automatic down migrations are provided. Do not delete volumes or reset a database to make tests pass.

## Disposable PostgreSQL integration verification

The CI workflow runs `backend/scripts/verify_saved_opportunities_postgres.py` against a fresh PostgreSQL 16 service database. It checks the ordered migration chain and database-level ownership, uniqueness, status and target constraints. The normal unit/API suite has an isolated SQLite fixture for database-agnostic behavior; it does not replace the PostgreSQL checks.

Migration `20261112_resume_evidence_review.sql` adds `resume_facts` and `resume_conflicts`, composite owner/resume foreign keys, uniqueness, review/confidence/page checks and indexes. It adds only the `(id, user_id)` unique key on existing resumes required by the composite references. Migration `20261113_skill_gap_analysis.sql` adds `skill_gap_analyses`, a latest-per-owner/resume/job snapshot with JSONB skill results, an owner-scoped composite resume foreign key, uniqueness and status/count checks. Both migrations are additive and do not rewrite existing resume/profile data. The full ordered chain was run against a fresh, isolated PostgreSQL 16 container with tmpfs storage; migration and ownership/uniqueness assertions passed, including skill-gap cross-owner rejection. The existing project database container and named volume were not accessed for writes.

Local commands and a separate disposable-container procedure are in [Docker PostgreSQL development](DOCKER_POSTGRESQL_DEVELOPMENT.md). Never point the verifier at a persistent developer, staging or production database.

## Backup and recovery

Before any existing-database schema operation, take a PostgreSQL-consistent backup, verify that the backup can be restored to an isolated database, compare the exact schema and migration history, and review a recovery or forward-fix plan. This repository does not currently automate production backup/restore or supply down migrations; production recovery remains unverified.
