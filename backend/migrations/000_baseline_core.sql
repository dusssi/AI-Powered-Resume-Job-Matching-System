-- 000_baseline_core.sql - complete baseline schema for CareerMatch AI.
--
-- GENERATED from SQLAlchemy metadata by backend/scripts/generate_baseline_sql.py.
-- Do not hand-edit: change the models, regenerate, and review the diff.
--
-- Why this file exists: the earlier migrations assumed a database that had been
-- created by Base.metadata.create_all(), so nine of the seventeen tables had no
-- migration at all and a migrations-only PostgreSQL database failed at runtime.
-- This baseline creates every table, constraint and index in dependency order.
--
-- Idempotent: every statement uses IF NOT EXISTS. Applying it to an existing
-- database creates only what is missing and never drops or rewrites data.

CREATE TABLE IF NOT EXISTS users (
	id SERIAL NOT NULL,
	name VARCHAR(100) NOT NULL,
	email VARCHAR(255) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	role VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email);
CREATE INDEX IF NOT EXISTS ix_users_id ON users (id);

CREATE TABLE IF NOT EXISTS job_postings (
	id SERIAL NOT NULL,
	recruiter_id INTEGER NOT NULL,
	title VARCHAR(200) NOT NULL,
	description TEXT NOT NULL,
	required_skills JSONB NOT NULL,
	company VARCHAR(200),
	location VARCHAR(200),
	work_mode VARCHAR(30),
	employment_type VARCHAR(30),
	is_blind BOOLEAN NOT NULL,
	is_active BOOLEAN NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(recruiter_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_job_postings_id ON job_postings (id);
CREATE INDEX IF NOT EXISTS ix_job_postings_recruiter_id ON job_postings (recruiter_id);

CREATE TABLE IF NOT EXISTS resumes (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	filename VARCHAR(255) NOT NULL,
	file_path VARCHAR(500) NOT NULL,
	extracted_text TEXT,
	skills JSONB,
	uploaded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX IF NOT EXISTS ix_resumes_id ON resumes (id);
CREATE INDEX IF NOT EXISTS ix_resumes_user_id ON resumes (user_id);

CREATE TABLE IF NOT EXISTS applications (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	job_posting_id INTEGER,
	external_job_id VARCHAR(100),
	resume_id INTEGER,
	job_target_key VARCHAR(120) NOT NULL,
	job_title VARCHAR(255) NOT NULL,
	job_company VARCHAR(255),
	job_url VARCHAR(1000),
	status VARCHAR(20) NOT NULL,
	notes TEXT NOT NULL,
	status_history JSONB NOT NULL,
	saved_at TIMESTAMP WITHOUT TIME ZONE,
	submitted_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_application_user_target UNIQUE (user_id, job_target_key),
	CONSTRAINT ck_application_exactly_one_target CHECK ((job_posting_id IS NOT NULL) <> (external_job_id IS NOT NULL)),
	CONSTRAINT ck_application_status CHECK (status IN ('saved', 'submitted', 'in_review', 'assessment', 'interview', 'rejected', 'offer', 'withdrawn')),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
	FOREIGN KEY(job_posting_id) REFERENCES job_postings (id) ON DELETE RESTRICT,
	FOREIGN KEY(resume_id) REFERENCES resumes (id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS ix_applications_id ON applications (id);
CREATE INDEX IF NOT EXISTS ix_applications_user_id ON applications (user_id);
CREATE INDEX IF NOT EXISTS ix_applications_user_status ON applications (user_id, status);

CREATE TABLE IF NOT EXISTS candidate_profiles (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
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
	preferred_domains JSONB NOT NULL,
	preferred_roles JSONB NOT NULL,
	preferred_locations JSONB NOT NULL,
	preferred_work_modes JSONB NOT NULL,
	open_to_relocation BOOLEAN NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (user_id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_candidate_profiles_id ON candidate_profiles (id);

CREATE TABLE IF NOT EXISTS copilot_conversations (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	title VARCHAR(120) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_copilot_conversations_id ON copilot_conversations (id);
CREATE INDEX IF NOT EXISTS ix_copilot_conversations_user_id ON copilot_conversations (user_id);
CREATE INDEX IF NOT EXISTS ix_copilot_conversations_user_updated ON copilot_conversations (user_id, updated_at);

CREATE TABLE IF NOT EXISTS copilot_messages (
	id SERIAL NOT NULL,
	conversation_id INTEGER NOT NULL,
	role VARCHAR(16) NOT NULL,
	content TEXT NOT NULL,
	tool_calls_used INTEGER NOT NULL,
	context_sources JSONB NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(conversation_id) REFERENCES copilot_conversations (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_copilot_messages_conversation_created ON copilot_messages (conversation_id, created_at);
CREATE INDEX IF NOT EXISTS ix_copilot_messages_conversation_id ON copilot_messages (conversation_id);
CREATE INDEX IF NOT EXISTS ix_copilot_messages_id ON copilot_messages (id);

CREATE TABLE IF NOT EXISTS jobs (
	id SERIAL NOT NULL,
	title VARCHAR(255) NOT NULL,
	description TEXT NOT NULL,
	required_skills JSONB,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);
CREATE INDEX IF NOT EXISTS ix_jobs_id ON jobs (id);

CREATE TABLE IF NOT EXISTS learning_items (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	skill VARCHAR(80) NOT NULL,
	normalized_skill VARCHAR(80) NOT NULL,
	resource_key VARCHAR(80) NOT NULL,
	resource_title VARCHAR(200) NOT NULL,
	resource_provider VARCHAR(200) NOT NULL,
	resource_url VARCHAR(500) NOT NULL,
	resource_type VARCHAR(30),
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_learning_items_user_skill_resource UNIQUE (user_id, normalized_skill, resource_key),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_learning_items_id ON learning_items (id);
CREATE INDEX IF NOT EXISTS ix_learning_items_user_id ON learning_items (user_id);

CREATE TABLE IF NOT EXISTS matched_jobs (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	resume_id INTEGER NOT NULL,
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
	matched_skills JSONB NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_matched_jobs_resume_external UNIQUE (resume_id, external_id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
	FOREIGN KEY(resume_id) REFERENCES resumes (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_matched_jobs_id ON matched_jobs (id);
CREATE INDEX IF NOT EXISTS ix_matched_jobs_resume_id ON matched_jobs (resume_id);
CREATE INDEX IF NOT EXISTS ix_matched_jobs_user_id ON matched_jobs (user_id);

CREATE TABLE IF NOT EXISTS profile_certifications (
	id SERIAL NOT NULL,
	profile_id INTEGER NOT NULL,
	name VARCHAR(200) NOT NULL,
	issuing_organization VARCHAR(200),
	issue_date DATE,
	expiry_date DATE,
	credential_id VARCHAR(100),
	credential_url VARCHAR(500),
	PRIMARY KEY (id),
	FOREIGN KEY(profile_id) REFERENCES candidate_profiles (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_profile_certifications_profile_id ON profile_certifications (profile_id);

CREATE TABLE IF NOT EXISTS profile_education (
	id SERIAL NOT NULL,
	profile_id INTEGER NOT NULL,
	institution VARCHAR(200) NOT NULL,
	degree VARCHAR(150),
	field_of_study VARCHAR(150),
	start_date DATE,
	end_date DATE,
	is_ongoing BOOLEAN NOT NULL,
	grade VARCHAR(50),
	description TEXT,
	sort_order INTEGER NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(profile_id) REFERENCES candidate_profiles (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_profile_education_profile_id ON profile_education (profile_id);

CREATE TABLE IF NOT EXISTS profile_experience (
	id SERIAL NOT NULL,
	profile_id INTEGER NOT NULL,
	employment_type VARCHAR(20) NOT NULL,
	company VARCHAR(200) NOT NULL,
	title VARCHAR(200) NOT NULL,
	location VARCHAR(200),
	work_mode VARCHAR(20),
	start_date DATE NOT NULL,
	end_date DATE,
	is_current BOOLEAN NOT NULL,
	description TEXT,
	sort_order INTEGER NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(profile_id) REFERENCES candidate_profiles (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_profile_experience_profile_id ON profile_experience (profile_id);

CREATE TABLE IF NOT EXISTS profile_languages (
	id SERIAL NOT NULL,
	profile_id INTEGER NOT NULL,
	language VARCHAR(80) NOT NULL,
	normalized_name VARCHAR(80) NOT NULL,
	proficiency VARCHAR(20) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_profile_languages_profile_normalized_name UNIQUE (profile_id, normalized_name),
	FOREIGN KEY(profile_id) REFERENCES candidate_profiles (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_profile_languages_profile_id ON profile_languages (profile_id);

CREATE TABLE IF NOT EXISTS profile_leadership (
	id SERIAL NOT NULL,
	profile_id INTEGER NOT NULL,
	title VARCHAR(200) NOT NULL,
	organization VARCHAR(200),
	start_date DATE,
	end_date DATE,
	is_current BOOLEAN NOT NULL,
	description TEXT,
	sort_order INTEGER NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(profile_id) REFERENCES candidate_profiles (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_profile_leadership_profile_id ON profile_leadership (profile_id);

CREATE TABLE IF NOT EXISTS profile_projects (
	id SERIAL NOT NULL,
	profile_id INTEGER NOT NULL,
	name VARCHAR(200) NOT NULL,
	role VARCHAR(150),
	description TEXT,
	url VARCHAR(500),
	start_date DATE,
	end_date DATE,
	skills JSONB NOT NULL,
	sort_order INTEGER NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(profile_id) REFERENCES candidate_profiles (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_profile_projects_profile_id ON profile_projects (profile_id);

CREATE TABLE IF NOT EXISTS profile_skills (
	id SERIAL NOT NULL,
	profile_id INTEGER NOT NULL,
	name VARCHAR(80) NOT NULL,
	normalized_name VARCHAR(80) NOT NULL,
	category VARCHAR(20) NOT NULL,
	proficiency VARCHAR(20),
	source VARCHAR(20) NOT NULL,
	source_resume_id INTEGER,
	PRIMARY KEY (id),
	CONSTRAINT uq_profile_skills_profile_normalized_name UNIQUE (profile_id, normalized_name),
	FOREIGN KEY(profile_id) REFERENCES candidate_profiles (id) ON DELETE CASCADE,
	FOREIGN KEY(source_resume_id) REFERENCES resumes (id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS ix_profile_skills_profile_id ON profile_skills (profile_id);
CREATE INDEX IF NOT EXISTS ix_profile_skills_source_resume_id ON profile_skills (source_resume_id);

CREATE TABLE IF NOT EXISTS resume_versions (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	source_resume_id INTEGER NOT NULL,
	version_number INTEGER NOT NULL,
	variant_name VARCHAR(80) NOT NULL,
	job_title VARCHAR(255) NOT NULL,
	job_description TEXT NOT NULL,
	content JSONB NOT NULL,
	approval_status VARCHAR(16) NOT NULL,
	review_confirmed BOOLEAN NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	approved_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	CONSTRAINT uq_resume_version_owner_source_number UNIQUE (user_id, source_resume_id, version_number),
	CONSTRAINT ck_resume_version_approval_status CHECK (approval_status IN ('draft', 'approved')),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
	FOREIGN KEY(source_resume_id) REFERENCES resumes (id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS ix_resume_versions_id ON resume_versions (id);
CREATE INDEX IF NOT EXISTS ix_resume_versions_source_resume_id ON resume_versions (source_resume_id);
CREATE INDEX IF NOT EXISTS ix_resume_versions_user_id ON resume_versions (user_id);

CREATE TABLE IF NOT EXISTS shortlists (
	id SERIAL NOT NULL,
	job_posting_id INTEGER NOT NULL,
	candidate_user_id INTEGER NOT NULL,
	note TEXT,
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_shortlists_job_candidate UNIQUE (job_posting_id, candidate_user_id),
	FOREIGN KEY(job_posting_id) REFERENCES job_postings (id) ON DELETE CASCADE,
	FOREIGN KEY(candidate_user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_shortlists_candidate_user_id ON shortlists (candidate_user_id);
CREATE INDEX IF NOT EXISTS ix_shortlists_id ON shortlists (id);
CREATE INDEX IF NOT EXISTS ix_shortlists_job_posting_id ON shortlists (job_posting_id);
