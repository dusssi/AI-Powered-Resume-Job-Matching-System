-- Keep one private, latest skill-gap snapshot per candidate/resume/job.
-- Do not retain resume text or the full provider job description here.
CREATE TABLE skill_gap_analyses (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_id INTEGER NOT NULL,
    requested_external_id VARCHAR(200) NOT NULL,
    status VARCHAR(24) NOT NULL,
    job JSONB,
    requirement_source VARCHAR(40),
    methodology TEXT,
    priority_methodology TEXT,
    matched_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    underrepresented_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    candidate_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    skill_assessments JSONB NOT NULL DEFAULT '[]'::jsonb,
    candidate_skill_count INTEGER NOT NULL DEFAULT 0,
    job_skill_count INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_skill_gap_analyses_owner_resume
        FOREIGN KEY (resume_id, user_id) REFERENCES resumes(id, user_id) ON DELETE CASCADE,
    CONSTRAINT uq_skill_gap_analyses_owner_resume_job
        UNIQUE (user_id, resume_id, requested_external_id),
    CONSTRAINT ck_skill_gap_analyses_status
        CHECK (status IN ('ok', 'no_requirements')),
    CONSTRAINT ck_skill_gap_analyses_counts
        CHECK (candidate_skill_count >= 0 AND job_skill_count >= 0)
);
CREATE INDEX ix_skill_gap_analyses_owner_resume_updated
    ON skill_gap_analyses(user_id, resume_id, updated_at DESC);
