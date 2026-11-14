-- Persist a minimal, user-visible summary of the read-only context used for
-- each Copilot assistant reply. This stores no raw resume text or provider secrets.
ALTER TABLE copilot_messages
    ADD COLUMN IF NOT EXISTS context_sources JSON NOT NULL DEFAULT '[]'::json;
