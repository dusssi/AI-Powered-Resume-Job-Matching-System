-- Migration 001: roles, recruiter domain, learning progress,
-- matched-job snapshots.
--
-- The application uses Base.metadata.create_all() for fresh
-- databases. This script is for EXISTING deployments that
-- already have data and need the new tables/columns added
-- without losing data. Run it against your PostgreSQL
-- database before starting the updated backend:
--
--   psql "$DATABASE_URL" -f backend/migrations/001_recruiter_learning_snapshots.sql
--
-- It is idempotent where PostgreSQL allows it.

-- 1. Add the role column to existing users.
--    Existing users become candidates by default.
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'candidate';

-- 2. Matched-job snapshots (FR-19).
CREATE TABLE IF NOT EXISTS matched_jobs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_id INTEGER NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    external_id VARCHAR(100) NOT NULL,
    title VARCHAR(255) NOT NULL,
    company VARCHAR(255) NOT NULL,
    location VARCHAR(255) NOT NULL,
    url VARCHAR(1000) NOT NULL,
    category VARCHAR(255),
    contract_time VARCHAR(60),
    description TEXT NOT NULL,
    semantic_score DOUBLE PRECISION NOT NULL,
    skill_match DOUBLE PRECISION NOT NULL,
    hybrid_score DOUBLE PRECISION NOT NULL,
    matched_skills JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    CONSTRAINT uq_matched_jobs_resume_external UNIQUE (resume_id, external_id)
);
CREATE INDEX IF NOT EXISTS ix_matched_jobs_resume_id ON matched_jobs (resume_id);
CREATE INDEX IF NOT EXISTS ix_matched_jobs_user_id ON matched_jobs (user_id);

-- 3. Recruiter job postings.
CREATE TABLE IF NOT EXISTS job_postings (
    id SERIAL PRIMARY KEY,
    recruiter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    required_skills JSONB NOT NULL DEFAULT '[]',
    company VARCHAR(200),
    location VARCHAR(200),
    work_mode VARCHAR(30),
    employment_type VARCHAR(30),
    is_blind BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_job_postings_recruiter_id ON job_postings (recruiter_id);

-- 4. Shortlists.
CREATE TABLE IF NOT EXISTS shortlists (
    id SERIAL PRIMARY KEY,
    job_posting_id INTEGER NOT NULL REFERENCES job_postings(id) ON DELETE CASCADE,
    candidate_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    note TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'new',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    CONSTRAINT uq_shortlists_job_candidate UNIQUE (job_posting_id, candidate_user_id)
);
CREATE INDEX IF NOT EXISTS ix_shortlists_job_posting_id ON shortlists (job_posting_id);
CREATE INDEX IF NOT EXISTS ix_shortlists_candidate_user_id ON shortlists (candidate_user_id);

-- 5. Learning progress (FR-11).
CREATE TABLE IF NOT EXISTS learning_items (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    skill VARCHAR(80) NOT NULL,
    normalized_skill VARCHAR(80) NOT NULL,
    resource_key VARCHAR(80) NOT NULL,
    resource_title VARCHAR(200) NOT NULL,
    resource_provider VARCHAR(200) NOT NULL,
    resource_url VARCHAR(500) NOT NULL,
    resource_type VARCHAR(30),  -- nullable: older rows may have no resource type
    status VARCHAR(20) NOT NULL DEFAULT 'saved',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    CONSTRAINT uq_learning_items_user_skill_resource UNIQUE (user_id, normalized_skill, resource_key)
);
CREATE INDEX IF NOT EXISTS ix_learning_items_user_id ON learning_items (user_id);
