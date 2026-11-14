-- Migration 002: Greenhouse record/application mappings.
--
-- Additive mapping tables for the approved Greenhouse integration scope.
-- The guarded migration runner still requires exact target confirmation.

-- Greenhouse remains the source of truth for imported jobs. These tables track
-- identity/synchronization only; they do not overwrite job_postings or shortlist
-- decisions. OAuth tokens and candidate payloads are deliberately not stored.
--
-- A Greenhouse candidate/job can remain unmapped while sync_status='pending'.
-- Application rows also remain valid when their local records are not mapped yet;
-- external IDs are retained so imports can be retried without matching by name/email.
--
-- updated_at is application-managed: every UPDATE must set it explicitly.
--
-- Rollback (only after confirming these tables contain no data needed for audit):
--   DROP TABLE IF EXISTS greenhouse_application_mappings;
--   DROP TABLE IF EXISTS greenhouse_record_mappings;
--
-- This migration follows migration 001 and precedes the sync metadata migration.

BEGIN;

CREATE TABLE IF NOT EXISTS greenhouse_record_mappings (
    id BIGSERIAL PRIMARY KEY,
    object_type VARCHAR(20) NOT NULL,
    greenhouse_id VARCHAR(100) NOT NULL,
    local_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    local_job_posting_id INTEGER REFERENCES job_postings(id) ON DELETE SET NULL,
    sync_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    last_synced_at TIMESTAMP WITHOUT TIME ZONE,
    last_error TEXT,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_greenhouse_record_type_external
        UNIQUE (object_type, greenhouse_id),
    CONSTRAINT ck_greenhouse_record_object_type
        CHECK (object_type IN ('candidate', 'job')),
    CONSTRAINT ck_greenhouse_record_sync_status
        CHECK (sync_status IN ('pending', 'synced', 'failed')),
    CONSTRAINT ck_greenhouse_record_local_target
        CHECK (
            (object_type = 'candidate' AND local_job_posting_id IS NULL)
            OR
            (object_type = 'job' AND local_user_id IS NULL)
        )
);

-- Prevent two external records of the same kind from silently mapping to one
-- local target. NULL targets are allowed for records awaiting explicit mapping.
CREATE UNIQUE INDEX IF NOT EXISTS uq_greenhouse_record_local_user
    ON greenhouse_record_mappings (local_user_id)
    WHERE object_type = 'candidate' AND local_user_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_greenhouse_record_local_job
    ON greenhouse_record_mappings (local_job_posting_id)
    WHERE object_type = 'job' AND local_job_posting_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS ix_greenhouse_record_sync_status
    ON greenhouse_record_mappings (sync_status);

CREATE TABLE IF NOT EXISTS greenhouse_application_mappings (
    id BIGSERIAL PRIMARY KEY,
    greenhouse_application_id VARCHAR(100) NOT NULL UNIQUE,
    greenhouse_candidate_id VARCHAR(100) NOT NULL,
    greenhouse_job_id VARCHAR(100) NOT NULL,
    local_candidate_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    local_job_posting_id INTEGER REFERENCES job_postings(id) ON DELETE SET NULL,
    greenhouse_status VARCHAR(100),
    sync_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    last_synced_at TIMESTAMP WITHOUT TIME ZONE,
    last_error TEXT,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_greenhouse_application_sync_status
        CHECK (sync_status IN ('pending', 'synced', 'failed'))
);

CREATE INDEX IF NOT EXISTS ix_greenhouse_application_candidate_id
    ON greenhouse_application_mappings (greenhouse_candidate_id);
CREATE INDEX IF NOT EXISTS ix_greenhouse_application_job_id
    ON greenhouse_application_mappings (greenhouse_job_id);
CREATE INDEX IF NOT EXISTS ix_greenhouse_application_local_candidate
    ON greenhouse_application_mappings (local_candidate_user_id);
CREATE INDEX IF NOT EXISTS ix_greenhouse_application_local_job
    ON greenhouse_application_mappings (local_job_posting_id);
CREATE INDEX IF NOT EXISTS ix_greenhouse_application_sync_status
    ON greenhouse_application_mappings (sync_status);

COMMIT;
