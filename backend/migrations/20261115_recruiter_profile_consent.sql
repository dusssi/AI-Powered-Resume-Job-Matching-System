-- Candidate controlled profile sharing for one exact recruiter application.
-- The application row holds current state; the event table preserves every
-- actual grant/revocation for an audit trail.

ALTER TABLE applications
    ADD COLUMN IF NOT EXISTS profile_sharing_enabled BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE applications
    ADD COLUMN IF NOT EXISTS profile_sharing_updated_at TIMESTAMP NULL;

CREATE TABLE IF NOT EXISTS application_profile_consent_events (
    id SERIAL PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    candidate_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_posting_id INTEGER NOT NULL REFERENCES job_postings(id) ON DELETE CASCADE,
    enabled BOOLEAN NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_application_profile_consent_events_application_id
    ON application_profile_consent_events(application_id);
CREATE INDEX IF NOT EXISTS ix_application_profile_consent_events_candidate_user_id
    ON application_profile_consent_events(candidate_user_id);
CREATE INDEX IF NOT EXISTS ix_application_profile_consent_events_job_posting_id
    ON application_profile_consent_events(job_posting_id);
