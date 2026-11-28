-- Additive job metadata and immutable submitted-resume references.
-- Existing jobs and applications are preserved; new resume references are
-- nullable so historical applications remain valid.
ALTER TABLE public.job_postings
    ADD COLUMN IF NOT EXISTS details JSONB NOT NULL DEFAULT '{}'::jsonb;

UPDATE public.job_postings
SET details = '{}'::jsonb
WHERE details IS NULL;

ALTER TABLE public.job_postings
    ALTER COLUMN details SET DEFAULT '{}'::jsonb,
    ALTER COLUMN details SET NOT NULL;

ALTER TABLE public.applications
    ADD COLUMN IF NOT EXISTS resume_version_id INTEGER;

DO $candidate_application_workflow$
DECLARE
    application_column SMALLINT;
    version_id_column SMALLINT;
    matching_constraints INTEGER;
    conflicting_constraints INTEGER;
BEGIN
    SELECT attnum INTO application_column
    FROM pg_attribute
    WHERE attrelid = 'public.applications'::regclass
      AND attname = 'resume_version_id'
      AND NOT attisdropped;

    SELECT attnum INTO version_id_column
    FROM pg_attribute
    WHERE attrelid = 'public.resume_versions'::regclass
      AND attname = 'id'
      AND NOT attisdropped;

    IF EXISTS (
        SELECT 1
        FROM public.applications AS application
        LEFT JOIN public.resume_versions AS version
          ON version.id = application.resume_version_id
        WHERE application.resume_version_id IS NOT NULL
          AND version.id IS NULL
    ) THEN
        RAISE EXCEPTION
            'Cannot add applications.resume_version_id foreign key: orphaned resume version references exist';
    END IF;

    SELECT count(*) INTO matching_constraints
    FROM pg_constraint
    WHERE conrelid = 'public.applications'::regclass
      AND contype = 'f'
      AND conkey = ARRAY[application_column]::SMALLINT[]
      AND confrelid = 'public.resume_versions'::regclass
      AND confkey = ARRAY[version_id_column]::SMALLINT[]
      AND confdeltype = 'r';

    SELECT count(*) INTO conflicting_constraints
    FROM pg_constraint
    WHERE conrelid = 'public.applications'::regclass
      AND contype = 'f'
      AND application_column = ANY(conkey)
      AND NOT (
          conkey = ARRAY[application_column]::SMALLINT[]
          AND confrelid = 'public.resume_versions'::regclass
          AND confkey = ARRAY[version_id_column]::SMALLINT[]
          AND confdeltype = 'r'
      );

    IF conflicting_constraints > 0 THEN
        RAISE EXCEPTION
            'Cannot add the reviewed resume-version foreign key: a conflicting foreign key already uses applications.resume_version_id';
    END IF;

    IF matching_constraints = 0 THEN
        ALTER TABLE public.applications
            ADD CONSTRAINT fk_applications_resume_version_id_resume_versions
            FOREIGN KEY (resume_version_id)
            REFERENCES public.resume_versions(id)
            ON DELETE RESTRICT;
    END IF;
END
$candidate_application_workflow$;

CREATE INDEX IF NOT EXISTS ix_applications_resume_version_id
    ON public.applications (resume_version_id);
