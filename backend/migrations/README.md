# Database migrations

Apply SQL migrations to the configured PostgreSQL database in a controlled maintenance window.

For Supabase Auth, apply `20261024_supabase_auth.sql` before deploying the backend code. It only adds a nullable identity mapping and a partial unique index; it does not delete or rewrite existing user, resume, job, or matching data. Back up the database first. Verify the migration in staging before production.

Existing users are linked lazily after Supabase verifies the JWT and the email is confirmed. The backend retains the existing integer `users.id` as the application identity so existing foreign keys and ownership checks continue to work. Database `users.role` remains authoritative; client metadata and JWT role claims are not used for authorization.
