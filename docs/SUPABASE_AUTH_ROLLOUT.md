# Supabase Auth rollout

## Environment

Set these values in the project-root `.env` (backend only) and `frontend/.env` (Vite client):

- `SUPABASE_URL` / `VITE_SUPABASE_URL`: the Supabase project URL.
- `SUPABASE_PUBLISHABLE_KEY` / `VITE_SUPABASE_PUBLISHABLE_KEY`: the project's publishable key. It is designed for browser use; never put a `service_role` key in the frontend.
- `JWT_SECRET_KEY`: retain the existing random secret while legacy JWTs may exist.
- `ALLOW_LEGACY_AUTH=false`: leaves old endpoints returning 410 so email/password authentication cannot bypass Supabase verification. Only enable temporarily for a reviewed rollback.

## Safe migration order

1. Back up the PostgreSQL database and validate the backup.
2. Apply `backend/migrations/20261024_supabase_auth.sql` to the same database used by FastAPI. SQLAlchemy `create_all` does not add columns to an existing table.
3. Configure Supabase Auth email confirmation and allow-list the deployed app's `/login`, `/reset-password` and local development callback URLs.
4. Configure the two environment files; restart FastAPI and Vite. Do not commit local env files.
5. Existing users must establish/confirm a Supabase Auth identity using the same verified email. On first successful sign-in, bootstrap links the Supabase UUID to the existing `users` row, preserving the integer ID, stored role, resumes, matches and related ownership records. No bulk email-based linking is run.
6. New users start as candidates. Recruiter role remains database-authoritative and may only be granted by an authorized administrator through an approved out-of-band provisioning workflow. The repository has no public role-grant endpoint; the specific provisioning tool is an operational decision. Record the administrator, target user, approval, and change time. Public registration rejects every client-supplied role, including while legacy auth is enabled, and client-side metadata is never trusted.
7. Test candidate and recruiter authorization, expired tokens, refresh, sign-out, reset links, and resume ownership in staging before deployment.

## Tests

Run from the repository root in an environment with backend dependencies installed:

```bash
cd backend
pytest -q tests/test_supabase_auth.py
```

Frontend checks:

```bash
cd frontend
npm install
npm test
npm run lint
npm run build
```

The PR is intentionally draft until these checks and a real Supabase staging sign-up/verification flow are run. A publishable key alone does not prove the project settings or email delivery are configured.
