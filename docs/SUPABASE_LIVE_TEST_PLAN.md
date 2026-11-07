# Supabase live integration verification plan

Use this plan only after the configuration checklist is complete and the owner
has supplied test accounts and approved use of those accounts and their test
records. The test process must not create a Supabase Auth user or write to an
existing candidate/recruiter account without that approval. Do not use a
service-role key in the frontend or expose tokens in test logs.

## Preconditions

- Backend root `.env`: `DATABASE_URL`, `JWT_SECRET_KEY` (random, at least 32
  characters), `SUPABASE_URL`, and `SUPABASE_PUBLISHABLE_KEY`.
- Frontend `frontend/.env.local`: `VITE_SUPABASE_URL` and
  `VITE_SUPABASE_PUBLISHABLE_KEY`; these must refer to the same Supabase
  project as the backend. `VITE_API_BASE_URL` is optional and defaults to
  `/api`.
- Use TLS for PostgreSQL (`sslmode=require` or stricter) and a least-privilege
  application role. Confirm connection limits against the deployment's
  Supabase pooler capacity before increasing SQLAlchemy pool settings.
- `ALLOW_LEGACY_AUTH` remains unset or `false`.
- Obtain a dedicated candidate test identity and an already-provisioned
  recruiter test identity. Record no passwords or bearer tokens in output.
- Prepare explicit disposable test records or a dedicated test account. Record
  IDs for cleanup only after the owner approves cleanup; do not delete data
  automatically.

## Repeatable verification sequence

1. **Configuration/startup:** run the backend config/JWT tests, start the API,
   and confirm readiness without printing environment values. Start the Vite
   frontend and confirm the Supabase client is non-null. Confirm both clients
   use the same project URL and publishable key fingerprint without logging
   the key itself.
2. **Candidate Auth:** with the owner-approved test candidate, verify login,
   email-confirmation behavior, session refresh, `/auth/supabase/bootstrap`,
   and `/auth/supabase/sync`. Candidate registration is a separate operation
   that creates a Supabase Auth identity and local user row; perform it only
   after explicit approval.
3. **Recruiter Auth:** login with the already-provisioned recruiter account.
   Confirm bootstrap resolves the existing database role. Do not use client
   metadata or token role claims to grant recruiter access.
4. **Tokens and protection:** check a valid token, a token with an invalid
   signature, a token with a different issuer/audience, a missing `exp`, and
   an expired token. Verify unauthenticated calls return 401, candidate-only
   endpoints reject recruiter identities, recruiter-only endpoints reject
   candidate identities with 403, and each role can use its permitted routes.
5. **Candidate workflows:** using only an approved test candidate, create,
   read, update, and delete a disposable profile fixture; upload a harmless
   sample PDF and verify parser limits/error paths; exercise job discovery,
   matching, and skill-gap analysis. Capture response codes and generated
   test-record IDs, never access tokens or personal resume content.
6. **Recruiter workflows:** with the provisioned recruiter account, create
   and update a disposable job fixture, inspect candidate discovery, and test
   ownership/authorization boundaries. Do not edit existing production jobs
   or candidate records.
7. **Career Copilot:** verify the configured provider health path and read-only
   tools first. If conversation persistence is enabled, use a disposable
   test conversation and confirm ownership isolation. Do not send real
   candidate personal data to an external model during verification.
8. **Database/schema:** run catalog-only queries in a transaction set to
   `READ ONLY`. Compare tables, columns, types, nullability, defaults, indexes,
   constraints, foreign keys, and migration-history rows with the SQLAlchemy
   metadata and migration files. Do not execute migration files.
9. **Report:** record test names, role, endpoint, status, and sanitized
   outcomes. Scrub email addresses, user IDs if identifying, resume data,
   database URLs, access/refresh tokens, publishable keys, and provider errors
   before sharing logs.

## Current blockers

The Phase C secret-safe audit found absent Supabase URL/publishable-key
configuration in both backend and frontend, and a configured JWT secret below
the application's startup minimum. The PostgreSQL read-only connection did
not succeed, so live SSL state/schema/migration history remain unverified.
Live test identities and permission to create disposable test records are
also not available. No live integration test should proceed until the owner
provides configuration through the deployment's secret manager or local
ignored environment files and approves the test data scope.
