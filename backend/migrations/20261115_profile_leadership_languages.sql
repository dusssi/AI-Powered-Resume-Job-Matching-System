BEGIN;

-- Additive migration: candidate profile leadership experience and languages.
-- Creates two new collections; no existing table is altered and no rows are
-- touched. Safe to apply before or after the updated baseline
-- (000_baseline_core.sql already contains these tables for fresh databases).

CREATE TABLE IF NOT EXISTS profile_leadership (
    id SERIAL NOT NULL PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL,
    organization VARCHAR(200),
    start_date DATE,
    end_date DATE,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    description TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS ix_profile_leadership_profile_id
    ON profile_leadership (profile_id);

CREATE TABLE IF NOT EXISTS profile_languages (
    id SERIAL NOT NULL PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    language VARCHAR(80) NOT NULL,
    normalized_name VARCHAR(80) NOT NULL,
    proficiency VARCHAR(20) NOT NULL,
    CONSTRAINT uq_profile_languages_profile_normalized_name
        UNIQUE (profile_id, normalized_name)
);

CREATE INDEX IF NOT EXISTS ix_profile_languages_profile_id
    ON profile_languages (profile_id);

COMMIT;
