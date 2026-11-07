-- Draft additive migration for job-specific resume versions and applications.
-- REVIEW REQUIRED. Do not run against Supabase until the live schema and
-- migration adoption plan have been reviewed and explicitly approved.
-- Existing tables referenced here must already exist:
-- users, resumes, and job_postings.

BEGIN;

CREATE TABLE IF NOT EXISTS resume_versions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source_resume_id INTEGER NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    job_posting_id INTEGER REFERENCES job_postings(id) ON DELETE RESTRICT,
    external_job_id VARCHAR(100),
    job_target_key VARCHAR(120) NOT NULL,
    job_title VARCHAR(255) NOT NULL,
    job_company VARCHAR(255),
    job_url VARCHAR(1000),
    job_description TEXT NOT NULL,
    version_number INTEGER NOT NULL CHECK (version_number > 0),
    variant_name VARCHAR(100) NOT NULL,
    content JSONB NOT NULL,
    analysis JSONB NOT NULL,
    approval_status VARCHAR(20) NOT NULL DEFAULT 'draft'
        CHECK (approval_status IN ('draft', 'approved')),
    review_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    approved_at TIMESTAMP WITHOUT TIME ZONE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_resume_versions_exactly_one_job_target
        CHECK ((job_posting_id IS NOT NULL) <> (external_job_id IS NOT NULL)),
    CONSTRAINT ck_resume_versions_target_key_matches_target
        CHECK (
            (job_posting_id IS NOT NULL AND job_target_key = 'posting:' || CAST(job_posting_id AS VARCHAR)) OR
            (external_job_id IS NOT NULL AND job_target_key = 'external:' || external_job_id)
        ),
    CONSTRAINT uq_resume_versions_id_owner_target
        UNIQUE (id, user_id, job_target_key)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_resume_versions_owner_source_external_number
    ON resume_versions (user_id, source_resume_id, external_job_id, version_number)
    WHERE external_job_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_resume_versions_owner_source_posting_number
    ON resume_versions (user_id, source_resume_id, job_posting_id, version_number)
    WHERE job_posting_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_resume_versions_user_id ON resume_versions(user_id);
CREATE INDEX IF NOT EXISTS ix_resume_versions_source_resume_id ON resume_versions(source_resume_id);
CREATE INDEX IF NOT EXISTS ix_resume_versions_job_posting_id ON resume_versions(job_posting_id);
CREATE INDEX IF NOT EXISTS ix_resume_versions_external_job_id ON resume_versions(external_job_id);

CREATE TABLE IF NOT EXISTS applications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_version_id INTEGER NOT NULL,
    job_target_key VARCHAR(120) NOT NULL,
    job_posting_id INTEGER REFERENCES job_postings(id) ON DELETE RESTRICT,
    external_job_id VARCHAR(100),
    job_title VARCHAR(255) NOT NULL,
    job_company VARCHAR(255),
    job_url VARCHAR(1000),
    notes TEXT NOT NULL DEFAULT '',
    follow_up_at TIMESTAMP WITHOUT TIME ZONE,
    archived_at TIMESTAMP WITHOUT TIME ZONE,
    status_history JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(20) NOT NULL DEFAULT 'submitted'
        CHECK (status IN ('saved', 'applied', 'assessment', 'submitted', 'in_review', 'interview', 'rejected', 'offer', 'withdrawn')),
    submitted_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_activity_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_applications_exactly_one_job_target
        CHECK ((job_posting_id IS NOT NULL) <> (external_job_id IS NOT NULL)),
    CONSTRAINT ck_applications_target_key_matches_target
        CHECK (
            (job_posting_id IS NOT NULL AND job_target_key = 'posting:' || CAST(job_posting_id AS VARCHAR)) OR
            (external_job_id IS NOT NULL AND job_target_key = 'external:' || external_job_id)
        ),
    CONSTRAINT fk_applications_approved_version_owner_target
        FOREIGN KEY (resume_version_id, user_id, job_target_key)
        REFERENCES resume_versions(id, user_id, job_target_key)
        ON DELETE RESTRICT
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_applications_candidate_job_posting
    ON applications (user_id, job_posting_id)
    WHERE job_posting_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_applications_candidate_external_job
    ON applications (user_id, external_job_id)
    WHERE external_job_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_applications_user_id ON applications(user_id);
CREATE INDEX IF NOT EXISTS ix_applications_job_posting_id ON applications(job_posting_id);
CREATE INDEX IF NOT EXISTS ix_applications_resume_version_id ON applications(resume_version_id);
CREATE INDEX IF NOT EXISTS ix_applications_user_status ON applications(user_id, status);
CREATE INDEX IF NOT EXISTS ix_applications_user_follow_up ON applications(user_id, follow_up_at);

COMMIT;
