-- Preserve required skills for the locked skill-compatibility score while
-- storing optional qualifications as a distinct, non-mandatory signal.
ALTER TABLE job_postings
    ADD COLUMN preferred_skills JSONB NOT NULL DEFAULT '[]'::jsonb;
