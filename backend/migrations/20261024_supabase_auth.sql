-- Supabase Auth identity mapping. Apply once to the existing PostgreSQL database
-- BEFORE enabling the new backend verifier. This is additive and preserves all
-- existing integer user IDs, roles, resumes, matches, and related foreign keys.
BEGIN;
ALTER TABLE users ADD COLUMN IF NOT EXISTS supabase_user_id UUID NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_users_supabase_user_id
  ON users (supabase_user_id) WHERE supabase_user_id IS NOT NULL;
COMMIT;

-- Existing accounts are linked lazily on their first verified Supabase sign-in
-- by matching normalized email, after confirming the Supabase JWT's email is
-- verified. Do not bulk-link rows based on unverified email addresses.
