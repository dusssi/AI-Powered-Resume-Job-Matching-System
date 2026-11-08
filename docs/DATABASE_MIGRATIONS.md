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

Local commands and a separate disposable-container procedure are in [Docker PostgreSQL development](DOCKER_POSTGRESQL_DEVELOPMENT.md). Never point the verifier at a persistent developer, staging or production database.

## Backup and recovery

Before any existing-database schema operation, take a PostgreSQL-consistent backup, verify that the backup can be restored to an isolated database, compare the exact schema and migration history, and review a recovery or forward-fix plan. This repository does not currently automate production backup/restore or supply down migrations; production recovery remains unverified.
