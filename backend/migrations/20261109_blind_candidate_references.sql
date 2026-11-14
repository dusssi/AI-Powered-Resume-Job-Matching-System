-- Add durable posting-scoped blind-review references to applications.
-- The UUID is random per application, so a candidate's aliases cannot be
-- correlated across postings. Existing application history is retained.
BEGIN;

ALTER TABLE applications
    ADD COLUMN IF NOT EXISTS blind_reference UUID;

UPDATE applications
SET blind_reference = gen_random_uuid()
WHERE blind_reference IS NULL;

ALTER TABLE applications
    ALTER COLUMN blind_reference SET DEFAULT gen_random_uuid(),
    ALTER COLUMN blind_reference SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_applications_blind_reference
    ON applications (blind_reference);

COMMIT;
