-- Sprint 3: allow candidates to save opportunities before preparing a resume.
-- Review the live schema and migration ledger; apply only after approval.
BEGIN;
ALTER TABLE applications ALTER COLUMN resume_version_id DROP NOT NULL;
ALTER TABLE applications ADD COLUMN IF NOT EXISTS saved_at TIMESTAMP WITHOUT TIME ZONE;
UPDATE applications SET saved_at = created_at WHERE status = 'saved' AND saved_at IS NULL;
DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'ck_applications_non_saved_requires_resume_version'
          AND conrelid = 'applications'::regclass
    ) THEN
        ALTER TABLE applications
            ADD CONSTRAINT ck_applications_non_saved_requires_resume_version
            CHECK (status = 'saved' OR resume_version_id IS NOT NULL);
    END IF;
END
$migration$;
COMMIT;
