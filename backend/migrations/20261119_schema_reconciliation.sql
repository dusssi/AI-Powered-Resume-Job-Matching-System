-- Additive reconciliation effects shared by fresh and pre-existing schemas.
-- JSON-to-JSONB rewrites are intentionally isolated in 20261120.

CREATE TABLE IF NOT EXISTS schema_migration_verifications (
    version VARCHAR(255) NOT NULL,
    checksum VARCHAR(64) NOT NULL,
    schema_fingerprint VARCHAR(64) NOT NULL,
    verified_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verified_by VARCHAR(255) NOT NULL,
    PRIMARY KEY (version, checksum, schema_fingerprint)
);

ALTER TABLE users ALTER COLUMN role SET DEFAULT 'candidate';
ALTER TABLE job_postings ALTER COLUMN required_skills SET DEFAULT '[]';
ALTER TABLE job_postings ALTER COLUMN is_blind SET DEFAULT FALSE;
ALTER TABLE job_postings ALTER COLUMN is_active SET DEFAULT TRUE;
ALTER TABLE matched_jobs ALTER COLUMN matched_skills SET DEFAULT '[]';
ALTER TABLE shortlists ALTER COLUMN status SET DEFAULT 'new';
ALTER TABLE learning_items ALTER COLUMN status SET DEFAULT 'saved';
ALTER TABLE learning_items ALTER COLUMN resource_type DROP NOT NULL;

ALTER TABLE copilot_messages ALTER COLUMN tool_calls_used SET DEFAULT 0;
ALTER TABLE copilot_messages ALTER COLUMN context_sources SET DEFAULT '[]';
DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.copilot_messages'::regclass
          AND conname = 'ck_copilot_messages_role'
    ) THEN
        ALTER TABLE copilot_messages
            ADD CONSTRAINT ck_copilot_messages_role
            CHECK (role IN ('user', 'assistant')) NOT VALID;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.copilot_messages'::regclass
          AND conname = 'ck_copilot_messages_tool_calls_nonnegative'
    ) THEN
        ALTER TABLE copilot_messages
            ADD CONSTRAINT ck_copilot_messages_tool_calls_nonnegative
            CHECK (tool_calls_used >= 0) NOT VALID;
    END IF;
END
$migration$;
ALTER TABLE copilot_messages
    VALIDATE CONSTRAINT ck_copilot_messages_role;
ALTER TABLE copilot_messages
    VALIDATE CONSTRAINT ck_copilot_messages_tool_calls_nonnegative;

ALTER TABLE resume_versions ALTER COLUMN approval_status SET DEFAULT 'draft';
ALTER TABLE resume_versions ALTER COLUMN review_confirmed SET DEFAULT FALSE;
ALTER TABLE resume_versions ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;
DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.resume_versions'::regclass
          AND conname = 'ck_resume_versions_positive'
    ) THEN
        ALTER TABLE resume_versions
            ADD CONSTRAINT ck_resume_versions_positive
            CHECK (version_number > 0) NOT VALID;
    END IF;
END
$migration$;
ALTER TABLE resume_versions
    VALIDATE CONSTRAINT ck_resume_versions_positive;

ALTER TABLE applications ALTER COLUMN status SET DEFAULT 'submitted';
ALTER TABLE applications ALTER COLUMN notes SET DEFAULT '';
ALTER TABLE applications ALTER COLUMN status_history SET DEFAULT '[]';
ALTER TABLE applications ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE applications ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP;
