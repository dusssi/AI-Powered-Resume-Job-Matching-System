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

The migration has **not** been executed. The live schema and migration history
remain unverified from Phase C, so this file is not ready for production.
Review the DDL and live catalog against the current ORM before any execution.
The production app still has import-time `Base.metadata.create_all()`; adding
these models means a backend startup can create the new tables if absent.
Do not deploy this code to a database until the owner has reviewed the
migration/adoption plan and explicitly authorized the database change.
