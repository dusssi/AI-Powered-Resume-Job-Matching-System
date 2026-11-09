-- Add candidate-controlled resume fact review and conflict resolution.
-- Existing resumes, extracted text, and immutable resume versions are retained.

ALTER TABLE resumes
    ADD CONSTRAINT uq_resumes_id_user UNIQUE (id, user_id);

CREATE TABLE resume_facts (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source_resume_id INTEGER NOT NULL,
    fact_key VARCHAR(64) NOT NULL,
    group_key VARCHAR(80),
    category VARCHAR(40) NOT NULL,
    field_name VARCHAR(60) NOT NULL,
    extracted_value TEXT NOT NULL,
    page_number INTEGER,
    evidence_excerpt TEXT,
    extraction_status VARCHAR(24) NOT NULL DEFAULT 'detected',
    extraction_method VARCHAR(60) NOT NULL,
    confidence DOUBLE PRECISION,
    review_status VARCHAR(20) NOT NULL DEFAULT 'unreviewed',
    corrected_value TEXT,
    review_note TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    reviewed_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_resume_facts_owner_resume
        FOREIGN KEY (source_resume_id, user_id)
        REFERENCES resumes(id, user_id) ON DELETE CASCADE,
    CONSTRAINT uq_resume_facts_source_key UNIQUE (source_resume_id, fact_key),
    CONSTRAINT ck_resume_facts_review_status
        CHECK (review_status IN ('unreviewed','confirmed','corrected','rejected','uncertain')),
    CONSTRAINT ck_resume_facts_extraction_status
        CHECK (extraction_status IN ('detected','evidence_missing','uncertain')),
    CONSTRAINT ck_resume_facts_confidence
        CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    CONSTRAINT ck_resume_facts_page_number
        CHECK (page_number IS NULL OR page_number > 0),
    CONSTRAINT ck_resume_facts_revision CHECK (revision > 0)
);
CREATE INDEX ix_resume_facts_owner_resume ON resume_facts(user_id, source_resume_id);

CREATE TABLE resume_conflicts (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source_resume_id INTEGER NOT NULL,
    conflict_key VARCHAR(64) NOT NULL,
    conflict_type VARCHAR(40) NOT NULL,
    title VARCHAR(180) NOT NULL,
    competing_values JSONB NOT NULL,
    resolution_status VARCHAR(20) NOT NULL DEFAULT 'unresolved',
    resolution JSONB,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_resume_conflicts_owner_resume
        FOREIGN KEY (source_resume_id, user_id)
        REFERENCES resumes(id, user_id) ON DELETE CASCADE,
    CONSTRAINT uq_resume_conflicts_source_key UNIQUE (source_resume_id, conflict_key),
    CONSTRAINT ck_resume_conflicts_resolution_status
        CHECK (resolution_status IN ('unresolved','resolved')),
    CONSTRAINT ck_resume_conflicts_revision CHECK (revision > 0)
);
CREATE INDEX ix_resume_conflicts_owner_resume
    ON resume_conflicts(user_id, source_resume_id, resolution_status);
