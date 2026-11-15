# Database migrations

Apply SQL migrations to the configured PostgreSQL database in a controlled maintenance window.

Authentication uses the existing `users.id`, email, password hash, and role. No authentication-specific migration is required.

The former optional external-identity mapping migration has been removed. Existing databases are not altered automatically; inspect any legacy identity-mapping column and its data before planning a separately approved cleanup migration.

## Career Copilot

`20261020_copilot_conversations.sql` adds the conversation and message tables. It is additive and uses the existing local `users.id` for ownership. Review and apply it only through the project's approved PostgreSQL migration process after validating it against an isolated test database. The application does not run PostgreSQL migrations or create PostgreSQL tables at startup; SQLite test databases still create their schema from SQLAlchemy metadata.

`20261117_resume_versions.sql` adds candidate-owned immutable resume draft versions. It references existing `users` and `resumes` rows and does not change or replace original resumes. Validate on an isolated PostgreSQL test database before any approved production rollout.

`20261118_applications.sql` adds candidate-owned saved jobs and application lifecycle records. Recruiter access is limited to applications for postings owned by the authenticated recruiter. It references existing users, resumes, and postings and does not alter existing rows. Validate on an isolated PostgreSQL test database before any approved production rollout.

`20261115_profile_leadership_languages.sql` adds the candidate profile's leadership experience and languages collections. It is additive (two new tables plus indexes), references `candidate_profiles` with `ON DELETE CASCADE`, and touches no existing rows. The regenerated baseline already contains these tables for fresh databases; the dated file brings existing databases forward.

## Order, ledger and the baseline (current policy)

`schema_migrations` is the record of what has been applied. Use the runner, never
raw `psql`, so every file is recorded with its SHA-256 checksum:

```bash
python -m backend.scripts.migrate --status                    # read-only
python -m backend.scripts.migrate --apply --allow-non-test    # maintenance window
```

Order is filename order:

1. `000_baseline_core.sql` - every table, constraint and index, generated from the
   SQLAlchemy models by `backend/scripts/generate_baseline_sql.py`. It is
   idempotent, so it can be applied to a database that `create_all` already
   populated.
2. `001_recruiter_learning_snapshots.sql` - recruiter learning snapshots.
3. `002_greenhouse_mappings.sql` - review-only draft; apply only when Greenhouse
   import is enabled.
4. `20261020_copilot_conversations.sql`, `20261115_profile_leadership_languages.sql`,
   `20261117_resume_versions.sql`, `20261118_applications.sql` - dated increments.
   All statements are `IF NOT EXISTS`, so re-running is a no-op.

Rules: JSON columns use `json_type()` so PostgreSQL stores `JSONB`; never edit an
applied file (the runner aborts on a checksum change) - add a dated migration;
regenerate the baseline after any model change and commit the diff (CI fails if it
drifts). Full runbook, backups and recovery: `docs/postgresql-provisioning.md`.
