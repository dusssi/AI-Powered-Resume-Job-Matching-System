# Restored PostgreSQL schema reconciliation

## Scope and evidence

This reconciles repository SQLAlchemy models and ordered migrations against the metadata-only report from isolated restored database careermatch_audit (PostgreSQL 16.15). The audit confirmed transaction_read_only=on. It reported 13 tables, 137 columns, 32 constraints (13 primary keys, 14 foreign keys, 5 unique constraints) and 39 indexes. No application rows were queried; no DDL/DML or migrations were executed.

This evidence applies only to the restored resume_match_fixed.dump snapshot. It does not establish the schema of a current developer, staging, or production database. Catalog visibility depends on the audit role's privileges.

## Executive finding

The restored database contains the core candidate/recruiter schema and objects associated with the early recruiter/learning migration, but has no public.schema_migrations ledger. Later Copilot, application/resume-version, resume-evidence, skill-gap, role-audit, preferred-skill and recruiter-consent objects are absent.

The observed shape is consistent with an older pre-ATS database. It is not proof of which SQL files were executed or in what order. Migration history must not be inferred from table names.

## Observed tables

| Table | Columns | Finding |
|---|---:|---|
| users | 6 | Core schema; role exists |
| resumes | 7 | Core schema; composite owner unique key absent |
| jobs | 5 | Shared job catalogue |
| candidate_profiles | 21 | Core profile |
| profile_education | 11 | Core profile child |
| profile_experience | 12 | Core profile child |
| profile_skills | 8 | Core profile child |
| profile_projects | 10 | Core profile child |
| profile_certifications | 8 | Core profile child |
| job_postings | 13 | Recruiter posting; preferred_skills absent |
| matched_jobs | 17 | Match snapshot |
| learning_items | 12 | Learning progress |
| shortlists | 7 | Recruiter shortlist |

Absent tables: applications, resume_versions, copilot_conversations, copilot_messages, resume_facts, resume_conflicts, skill_gap_analyses, user_role_audit and application_profile_consent_events.

## Material differences

### JSON versus JSONB

The restored snapshot reports JSON for job_postings.required_skills and matched_jobs.matched_skills. Migration 001_recruiter_learning_snapshots.sql declares these columns as JSONB. Current SQLAlchemy models use generic JSON for these fields. This is a migration/model/snapshot divergence. Do not mark migration 001 applied merely because related tables exist.

### Missing composite resume owner key

The current Resume model declares unique constraint uq_resumes_id_user on (id, user_id). Later resume-evidence and skill-gap migrations rely on that composite target for owner-scoped foreign keys. The unique constraint is absent from the restored snapshot. Verify existing data and rehearse creation before applying dependent migrations.

### Missing later application/privacy schema

The snapshot has no applications or resume_versions, no blind_reference column, no preferred_skills on job_postings, no profile_sharing_enabled state or consent-event table, and no user_role_audit table/trigger/function. These features cannot be validated against this backup.

### Server-default drift

The baseline SQL declares server defaults for several timestamp and JSON/boolean columns. The snapshot reports many defaults as null, while models often use Python-side defaults. This is schema drift. Do not bulk-change defaults without checking existing write paths and data.

### Foreign-key delete behavior

Observed:
- resumes.user_id -> users.id with default NO ACTION.
- job_postings.recruiter_id -> users.id ON DELETE CASCADE.
- candidate_profiles.user_id and learning_items.user_id -> users.id ON DELETE CASCADE.
- matched_jobs.user_id/resume_id -> users/resumes ON DELETE CASCADE.
- Profile child rows cascade from candidate_profiles.
- profile_skills.source_resume_id -> resumes.id ON DELETE SET NULL.
- shortlists cascade from both job_postings and candidate users.

Candidate deletion may be blocked by the resumes FK. Recruiter deletion may cascade to postings and shortlists, affecting other candidates' workflow records. These observations are not an approved deletion policy.

## Migration-by-migration evidence

| Migration | Snapshot evidence | Status |
|---|---|---|
| 000_core_schema.sql | Core user, resume, job, candidate profile and child tables exist; defaults differ | Structural overlap only; execution unknown |
| 001_recruiter_learning_snapshots.sql | job_postings, matched_jobs, learning_items, shortlists exist; JSON/JSONB differs | Structural overlap only; execution unknown |
| 20261030_copilot_conversations.sql | Copilot tables absent | Not present |
| 20261107_ats_resume_applications.sql | resume_versions and applications absent | Not present |
| 20261107_resume_applications_lifecycle.sql | applications absent | Not present |
| 20261108_saved_opportunities_without_resume.sql | applications absent | Not present |
| 20261109_blind_candidate_references.sql | applications/blind_reference absent | Not present |
| 20261110_user_role_audit.sql | user_role_audit absent | Not present |
| 20261111_resume_custom_targets.sql | resume_versions absent | Not present |
| 20261112_resume_evidence_review.sql | resume_facts/resume_conflicts absent; composite resume key absent | Not present |
| 20261113_skill_gap_analysis.sql | skill_gap_analyses absent; composite resume key absent | Not present |
| 20261114_job_preferred_skills.sql | preferred_skills absent | Not present |
| 20261115_recruiter_profile_consent.sql | consent columns/table absent | Not present |

The ledger does not exist and has zero rows. All 13 files therefore appear missing from the ledger, but this is not evidence that all 13 are safe to execute. No migration can be conclusively labelled applied from this snapshot alone.

## Adoption plan

1. Obtain the newest backup for the database intended for adoption. Preserve the current dump and audit container.
2. Verify checksum and restore into a newly created disposable database.
3. Re-run metadata audit with a least-privilege role and confirm catalog visibility.
4. Compare all columns, types, nullability, defaults, constraints, indexes, triggers, functions, extensions, sequences and ownership.
5. Inspect row-level integrity only on the isolated copy: duplicates, orphan references, conflicting nulls and backfill requirements.
6. Build migration-by-migration preconditions and postconditions. Stop on unexpected schema or data.
7. Rehearse from the same backup twice. Compare row counts and invariants; verify startup and representative APIs.
8. Only after review, create an adoption baseline recording what exists and apply forward migrations. Never fabricate historical timestamps or checksums.
9. Preserve the original backup and recovery plan until post-migration verification completes.

## Decision

**Database adoption: BLOCKED.** The restored snapshot is behind current models/migrations and has no ledger. Continue only with isolated reconciliation and rehearsal. Do not run the fresh-database migration runner against this populated snapshot.


## Read-only reference-versus-restore schema comparison

A catalog comparator is available at backend/scripts/compare_postgres_schemas_readonly.py. It compares tables, columns, PostgreSQL types, nullability, server defaults, identity/generated attributes, constraints and indexes. It reads no application rows and opens a read-only transaction on each connection.

For the existing isolated audit container, first provide the audit-container password through a local environment variable (do not commit or share it), then create a new uniquely named reference database only after confirming that the name does not already exist:

~~~powershell
if ([string]::IsNullOrWhiteSpace($env:CAREERMATCH_AUDIT_DB_PASSWORD)) { throw "Set CAREERMATCH_AUDIT_DB_PASSWORD in this PowerShell session first." }
$encodedAuditPassword = [System.Uri]::EscapeDataString($env:CAREERMATCH_AUDIT_DB_PASSWORD)
~~~

~~~powershell
docker exec careermatch-audit-postgres createdb -U postgres careermatch_reference_20261110
~~~

Apply the current migration chain only to this newly created empty reference database. The command is explicitly scoped by the exact expected database name:

~~~powershell
$env:DATABASE_URL = "postgresql://postgres:$encodedAuditPassword@localhost:5545/careermatch_reference_20261110"
$env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY = "1"
$env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE = "careermatch_reference_20261110"

try {
    .\backend\.venv-py312\Scripts\python.exe backend\scripts\apply_migrations.py
}
finally {
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    Remove-Item Env:CAREERMATCH_MIGRATIONS_ALLOW_APPLY -ErrorAction SilentlyContinue
    Remove-Item Env:CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE -ErrorAction SilentlyContinue
}
~~~

Then compare the migrated reference (source) against the restored legacy audit copy (target):

~~~powershell
$env:POSTGRES_SCHEMA_COMPARE_SOURCE_URL = "postgresql://postgres:$encodedAuditPassword@localhost:5545/careermatch_reference_20261110"
$env:POSTGRES_SCHEMA_COMPARE_SOURCE_EXPECTED_DATABASE = "careermatch_reference_20261110"
$env:POSTGRES_SCHEMA_COMPARE_TARGET_URL = "postgresql://postgres:$encodedAuditPassword@localhost:5545/careermatch_audit"
$env:POSTGRES_SCHEMA_COMPARE_TARGET_EXPECTED_DATABASE = "careermatch_audit"

try {
    .\backend\.venv-py312\Scripts\python.exe backend\scripts\compare_postgres_schemas_readonly.py --output .\postgres-schema-comparison.json
}
finally {
    Remove-Item Env:POSTGRES_SCHEMA_COMPARE_SOURCE_URL -ErrorAction SilentlyContinue
    Remove-Item Env:POSTGRES_SCHEMA_COMPARE_SOURCE_EXPECTED_DATABASE -ErrorAction SilentlyContinue
    Remove-Item Env:POSTGRES_SCHEMA_COMPARE_TARGET_URL -ErrorAction SilentlyContinue
    Remove-Item Env:POSTGRES_SCHEMA_COMPARE_TARGET_EXPECTED_DATABASE -ErrorAction SilentlyContinue
}
~~~

An exit code of 1 means schema differences were found and the JSON report was still written; it is not a migration failure. Review the report before proposing any legacy adoption steps. This process creates schema objects only in the new reference database; it does not modify careermatch_audit or the project database volume. Never use an existing populated database as the reference target.

The comparator does not establish data compatibility or migration semantics. After schema differences are reviewed, row-level integrity and application behavior still require separate testing on disposable copies.

## Migration-chain snapshot note

The 13-file list and missing-ledger finding above describe the original audit snapshot. The implementation branch subsequently added 20261116_copilot_context_sources.sql and 20261117_auth_security_lifecycle.sql. The chain at that historical checkpoint contained 15 files. The current fresh-install chain now contains 17 files after adding the Greenhouse mapping and sync-metadata migrations; none of those Greenhouse migrations has been applied to the restored legacy audit copy. Use the new read-only comparator and a fresh disposable reference database to review the complete current chain.


## Greenhouse tables added to the current fresh-install chain

- `greenhouse_record_mappings`: unique external candidate/job identifiers with optional local target references.
- `greenhouse_application_mappings`: unique external application identifiers and status metadata.
- `greenhouse_sync_runs`: actor, entity, direction, outcome and aggregate item counts.
- `source_url` and `external_updated_at` on record mappings.

The sync layer does not automatically link candidates by name/email and does not store Greenhouse candidate profile payloads. Candidate export remains disabled until a separate consent and recruiter-confirmation workflow is implemented.
