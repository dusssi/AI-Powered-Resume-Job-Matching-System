-- High-risk rewrite migration. The runner requires explicit approval before it
-- executes any JSON-to-JSONB conversion on a populated existing database.

DO $jsonb_reconciliation$
DECLARE
    item RECORD;
BEGIN
    FOR item IN
        SELECT * FROM (VALUES
            ('candidate_profiles', 'preferred_domains'),
            ('candidate_profiles', 'preferred_roles'),
            ('candidate_profiles', 'preferred_locations'),
            ('candidate_profiles', 'preferred_work_modes'),
            ('job_postings', 'required_skills'),
            ('jobs', 'required_skills'),
            ('matched_jobs', 'matched_skills'),
            ('profile_projects', 'skills'),
            ('resume_versions', 'content'),
            ('resumes', 'skills')
        ) AS json_columns(table_name, column_name)
    LOOP
        IF EXISTS (
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND information_schema.columns.table_name = item.table_name
              AND information_schema.columns.column_name = item.column_name
              AND information_schema.columns.data_type = 'json'
        ) THEN
            EXECUTE format(
                'ALTER TABLE public.%I ALTER COLUMN %I TYPE jsonb USING %I::jsonb',
                item.table_name,
                item.column_name,
                item.column_name
            );
        END IF;
    END LOOP;
END
$jsonb_reconciliation$;

ALTER TABLE job_postings
    ALTER COLUMN required_skills SET DEFAULT '[]'::jsonb;
ALTER TABLE matched_jobs
    ALTER COLUMN matched_skills SET DEFAULT '[]'::jsonb;
