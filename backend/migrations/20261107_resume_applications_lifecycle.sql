-- Additive lifecycle fields and statuses for existing application tables.
-- Apply only after reviewing the deployment's migration history and schema.

BEGIN;

ALTER TABLE applications
    ADD COLUMN IF NOT EXISTS notes TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS follow_up_at TIMESTAMP WITHOUT TIME ZONE,
    ADD COLUMN IF NOT EXISTS archived_at TIMESTAMP WITHOUT TIME ZONE,
    ADD COLUMN IF NOT EXISTS last_activity_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN IF NOT EXISTS status_history JSONB NOT NULL DEFAULT '[]'::jsonb;

ALTER TABLE applications DROP CONSTRAINT IF EXISTS ck_applications_status;
ALTER TABLE applications ADD CONSTRAINT ck_applications_status
    CHECK (status IN ('saved', 'applied', 'assessment', 'submitted', 'in_review', 'interview', 'rejected', 'offer', 'withdrawn'));

CREATE INDEX IF NOT EXISTS ix_applications_user_status ON applications(user_id, status);
CREATE INDEX IF NOT EXISTS ix_applications_user_follow_up ON applications(user_id, follow_up_at);

COMMIT;