# Database migrations

Apply SQL migrations to the configured PostgreSQL database in a controlled maintenance window.

For Supabase Auth, apply `20261024_supabase_auth.sql` before deploying the backend code. It only adds a nullable identity mapping and a partial unique index; it does not delete or rewrite existing user, resume, job, or matching data. Back up the database first. Verify the migration in staging before production.

Existing users are linked lazily after Supabase verifies the JWT and the email is confirmed. The backend retains the existing integer `users.id` as the application identity so existing foreign keys and ownership checks continue to work. Database `users.role` remains authoritative; client metadata and JWT role claims are not used for authorization.

## ATS resume versions and applications (draft only)

`20261107_ats_resume_applications.sql` is an additive draft for candidate-owned
job-specific resume snapshots and application tracking. It assumes the
existing `users`, `resumes`, and `job_postings` tables. It preserves the
uploaded resume, uses a durable job snapshot, enforces a single job target per
version/application, and stores the exact version referenced by an
application. Partial unique indexes prevent duplicate target versions and
duplicate applications per candidate/job.

The repository documentation says the migration has **not** been executed, but
the live schema and migration history remain unverified. The lifecycle additions
are also captured in `20261107_resume_applications_lifecycle.sql` for
databases where the original draft was already created. Review the migration
ledger and live catalog, then apply the appropriate migration sequence only
after explicit approval.
The production app still has import-time `Base.metadata.create_all()`; adding
these models means a backend startup can create the new tables if absent.
Do not deploy this code to a database until the owner has reviewed the
migration/adoption plan and explicitly authorized the database change.


## Sprint 3 saved opportunities (draft only)

`20261108_saved_opportunities_without_resume.sql` makes the resume version
nullable for saved-only opportunities and adds `saved_at`. A database check
requires every non-saved application to reference a resume version. The
existing composite owner/target foreign key is retained. Review the live schema
and migration ledger, back up the database, and obtain explicit approval before
applying this migration. It is not executed by this code change.

## PostgreSQL migration verification in CI

The CI workflow includes a separate PostgreSQL 16 service job that creates an
ephemeral database, applies the ATS, application-lifecycle, and saved-opportunity
SQL migrations in order, and checks the saved-without-resume rule, in-place
conversion, saved timestamp preservation, candidate/job uniqueness, and
composite resume-version ownership. The job uses only its disposable CI
database; it does not connect to Supabase or any developer database.

Run the same check locally from the repository root after starting a disposable
PostgreSQL database:

```powershell
python -m pip install "psycopg[binary]>=3.1,<4.0"
$env:POSTGRES_TEST_URL = "postgresql://postgres:postgres@localhost:5432/careermatch_test"
python backend/scripts/verify_saved_opportunities_postgres.py
```

Use a fresh, empty database. The script creates the minimal pre-existing
`users`, `resumes`, and `job_postings` tables needed to exercise the additive
migration chain. Never point this command at Supabase, staging, or production.
