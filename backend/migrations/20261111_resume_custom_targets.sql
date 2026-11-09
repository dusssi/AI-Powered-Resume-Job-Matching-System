-- Add candidate-selected role and pasted-description targets to resume versions.
-- Existing external-job and recruiter-posting snapshots retain their targets.
-- This migration must be applied only through the reviewed migration runner.
BEGIN;

ALTER TABLE resume_versions
    ADD COLUMN IF NOT EXISTS target_mode VARCHAR(24);
ALTER TABLE resume_versions
    ADD COLUMN IF NOT EXISTS target_role VARCHAR(255);

UPDATE resume_versions
SET target_mode = CASE
    WHEN external_job_id IS NOT NULL THEN 'external_job'
    ELSE 'job_posting'
END
WHERE target_mode IS NULL;

ALTER TABLE resume_versions
    ALTER COLUMN target_mode SET DEFAULT 'job_posting';
ALTER TABLE resume_versions
    ALTER COLUMN target_mode SET NOT NULL;

ALTER TABLE resume_versions
    DROP CONSTRAINT IF EXISTS ck_resume_versions_exactly_one_job_target;
ALTER TABLE resume_versions
    DROP CONSTRAINT IF EXISTS ck_resume_versions_target_key_matches_target;
ALTER TABLE resume_versions
    ADD CONSTRAINT ck_resume_versions_target_key_matches_target CHECK (
        (target_mode = 'job_posting'
            AND job_posting_id IS NOT NULL
            AND external_job_id IS NULL
            AND job_target_key = 'posting:' || CAST(job_posting_id AS VARCHAR))
        OR
        (target_mode = 'external_job'
            AND job_posting_id IS NULL
            AND external_job_id IS NOT NULL
            AND job_target_key = 'external:' || external_job_id)
        OR
        (target_mode = 'role'
            AND job_posting_id IS NULL
            AND external_job_id IS NULL
            AND target_role IS NOT NULL
            AND length(trim(target_role)) BETWEEN 1 AND 120
            AND job_description = ''
            AND job_target_key LIKE 'custom:%')
        OR
        (target_mode = 'description'
            AND job_posting_id IS NULL
            AND external_job_id IS NULL
            AND target_role IS NOT NULL
            AND length(trim(target_role)) BETWEEN 1 AND 120
            AND length(job_description) BETWEEN 30 AND 20000
            AND job_target_key LIKE 'custom:%')
    );

CREATE UNIQUE INDEX IF NOT EXISTS uq_resume_versions_owner_source_target_number
    ON resume_versions (user_id, source_resume_id, job_target_key, version_number);

COMMIT;
