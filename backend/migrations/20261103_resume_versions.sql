-- Immutable, explicitly saved resume draft snapshots.
-- Apply to the intended database after taking a verified backup.
BEGIN;

CREATE TABLE IF NOT EXISTS resume_versions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    source_resume_id INTEGER NOT NULL REFERENCES resumes(id),
    version_number INTEGER NOT NULL CHECK (version_number > 0),
    variant_name VARCHAR(80) NOT NULL,
    content JSON NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_resume_version_owner_source_number
        UNIQUE (user_id, source_resume_id, version_number)
);

CREATE INDEX IF NOT EXISTS ix_resume_versions_user_id
    ON resume_versions(user_id);
CREATE INDEX IF NOT EXISTS ix_resume_versions_source_resume_id
    ON resume_versions(source_resume_id);

COMMIT;
