-- Baseline schema for a new PostgreSQL database.
-- Subsequent migrations add recruiter, learning, Copilot, ATS and audit data.
BEGIN;

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'candidate',
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email);
CREATE INDEX IF NOT EXISTS ix_users_id ON users (id);

CREATE TABLE IF NOT EXISTS resumes (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    filename VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    extracted_text TEXT,
    skills JSON,
    uploaded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_resumes_id ON resumes (id);
CREATE INDEX IF NOT EXISTS ix_resumes_user_id ON resumes (user_id);

CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    required_skills JSON,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_jobs_id ON jobs (id);

CREATE TABLE IF NOT EXISTS candidate_profiles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    headline VARCHAR(150),
    professional_summary TEXT,
    current_city VARCHAR(100),
    current_state VARCHAR(100),
    current_country VARCHAR(100),
    phone VARCHAR(30),
    linkedin_url VARCHAR(500),
    portfolio_url VARCHAR(500),
    github_url VARCHAR(500),
    experience_level VARCHAR(20),
    total_experience_years NUMERIC(4, 1),
    career_goals TEXT,
    preferred_domains JSON NOT NULL DEFAULT '[]'::json,
    preferred_roles JSON NOT NULL DEFAULT '[]'::json,
    preferred_locations JSON NOT NULL DEFAULT '[]'::json,
    preferred_work_modes JSON NOT NULL DEFAULT '[]'::json,
    open_to_relocation BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_candidate_profiles_id ON candidate_profiles (id);

CREATE TABLE IF NOT EXISTS profile_certifications (
    id SERIAL PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    issuing_organization VARCHAR(200),
    issue_date DATE,
    expiry_date DATE,
    credential_id VARCHAR(100),
    credential_url VARCHAR(500)
);
CREATE INDEX IF NOT EXISTS ix_profile_certifications_profile_id
    ON profile_certifications (profile_id);

CREATE TABLE IF NOT EXISTS profile_education (
    id SERIAL PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    institution VARCHAR(200) NOT NULL,
    degree VARCHAR(150),
    field_of_study VARCHAR(150),
    start_date DATE,
    end_date DATE,
    is_ongoing BOOLEAN NOT NULL DEFAULT FALSE,
    grade VARCHAR(50),
    description TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_profile_education_profile_id
    ON profile_education (profile_id);

CREATE TABLE IF NOT EXISTS profile_experience (
    id SERIAL PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    employment_type VARCHAR(20) NOT NULL,
    company VARCHAR(200) NOT NULL,
    title VARCHAR(200) NOT NULL,
    location VARCHAR(200),
    work_mode VARCHAR(20),
    start_date DATE NOT NULL,
    end_date DATE,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    description TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_profile_experience_profile_id
    ON profile_experience (profile_id);

CREATE TABLE IF NOT EXISTS profile_projects (
    id SERIAL PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    role VARCHAR(150),
    description TEXT,
    url VARCHAR(500),
    start_date DATE,
    end_date DATE,
    skills JSON NOT NULL DEFAULT '[]'::json,
    sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_profile_projects_profile_id
    ON profile_projects (profile_id);

CREATE TABLE IF NOT EXISTS profile_skills (
    id SERIAL PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    name VARCHAR(80) NOT NULL,
    normalized_name VARCHAR(80) NOT NULL,
    category VARCHAR(20) NOT NULL,
    proficiency VARCHAR(20),
    source VARCHAR(20) NOT NULL DEFAULT 'candidate',
    source_resume_id INTEGER REFERENCES resumes(id) ON DELETE SET NULL,
    CONSTRAINT uq_profile_skills_profile_normalized_name
        UNIQUE (profile_id, normalized_name)
);
CREATE INDEX IF NOT EXISTS ix_profile_skills_source_resume_id
    ON profile_skills (source_resume_id);
CREATE INDEX IF NOT EXISTS ix_profile_skills_profile_id
    ON profile_skills (profile_id);

COMMIT;
