# Account deletion and retention lifecycle

## Status

Design and dependency audit only. This document does not implement deletion, change schema, or authorize data removal. The current branch is based on the open PR #47 stack.

## Product decision

Use a two-stage account lifecycle:

1. **Deactivation / deletion request:** immediately revoke access, block new authentication, hide the account from normal product surfaces, and record the request timestamp.
2. **Finalization:** after a configured, disclosed grace/retention period and a fresh dependency check, remove or irreversibly anonymize data according to the retention policy below.

Do not implement a blanket `ON DELETE CASCADE` from `users`. It would destroy submitted application history and may delete recruiter-owned job postings that other candidates' applications reference.

### Submitted application history

Recommended default: retain only the minimum submitted-application record needed for the recruiter's legitimate workflow and audit trail, but detach it from the deleted candidate and remove direct/indirect identifiers and candidate-authored content. The anonymized record must not retain resume content, resume-version references, contact/profile fields, candidate notes, follow-up metadata, candidate IDs, blind-reference mappings, or free-text status-history actor IDs. Keep only a narrowly allow-listed job snapshot, status transitions, and coarse timestamps if the approved retention policy permits them.

Saved-only opportunities are not submitted applications and should be deleted with the candidate's personal workspace data.

The retention duration and any legal/contractual exceptions must be configured and disclosed before enabling finalization. No duration is assumed by this design.

## Current repository findings

Verified on `test/resume-export-owner-isolation` (PR #47 stack):

- `backend/app/api/auth.py` exposes register, login, and `/me`; there is no account deletion/deactivation endpoint.
- `User` currently stores name, email, password hash, role, and created timestamp. It has no lifecycle state.
- `Resume.user_id` references `users.id` without `ON DELETE`; resume rows can block user deletion. Resume records also store local `file_path`, extracted text, and skills.
- `ResumeVersion.user_id` and `source_resume_id` use cascading ownership links, while applications reference a specific resume version with a composite `RESTRICT` foreign key.
- `Application.user_id` currently cascades from users, but the composite approved-version reference is `RESTRICT`. Application rows include candidate-authored notes, follow-up/archive fields, status history, job snapshots, resume-version linkage, consent state, and timestamps.
- `ApplicationProfileConsentEvent` links to application, candidate user, and job posting with cascading foreign keys.
- `JobPosting.recruiter_id` cascades from users. Deleting a recruiter can therefore affect postings that other candidates' applications reference.
- `Shortlist` links both recruiter posting and candidate user. Its notes are recruiter-authored review content and require a separate retention decision.
- The migration runner is checksum-tracked and explicitly ordered. Its README says it is intended for a new database; existing deployments require schema/data inventory, reviewed baseline adoption, backup, and rehearsal. There are no automatic rollbacks.
- The core migration defines `resumes.user_id REFERENCES users(id)` without an explicit delete action.
- Resume files are stored outside the relational database (the application stores a file path); database deletion alone would leave orphaned files. The filesystem and compose findings are detailed below.


## Expanded model-level dependency audit (PR #47 branch)

The following model files were inspected directly on `feat/account-deletion-retention-lifecycle`: `models/__init__.py`, `user.py`, `resume.py`, `profile.py`, `learning.py`, `recruiter.py`, `matched_job.py`, `copilot.py`, `resume_version.py`, `resume_evidence.py`, `skill_gap_analysis.py`, `application.py`, and `job.py`. This is a verified inventory of the registered ORM model code, not a substitute for querying the actual deployed PostgreSQL catalog (the database may have drifted from ORM definitions or contain legacy/migration-only tables).

| Model/table | Ownership / dependency | Deletion implication |
|---|---|---|
| `users` | Root account | No lifecycle state currently; auth loads by user ID and does not check active/deletion state. |
| `resumes` | `user_id -> users.id` with no explicit delete action | Restricts or blocks user deletion; stores a local PDF path, extracted text, and skills. |
| `candidate_profiles` | `user_id -> users.id ON DELETE CASCADE` | Candidate profile and personal fields are deleted with the account. |
| `profile_education`, `profile_experience`, `profile_skills`, `profile_projects`, `profile_certifications` | Children of candidate profile with cascade | Candidate personal history is removed with profile. `profile_skills.source_resume_id` uses SET NULL. |
| `learning_items` | `user_id -> users.id ON DELETE CASCADE` | Saved learning progress is candidate workspace data. |
| `matched_jobs` | User and resume ownership both cascade | Job snapshots and descriptions are removed with candidate/resume. |
| `copilot_conversations` | `user_id -> users.id ON DELETE CASCADE` | Conversation rows cascade; `copilot_messages` cascade from conversation. Messages may contain personal data and must be included in the data inventory. |
| `resume_versions` | User and source resume cascade; recruiter job posting uses RESTRICT | Resume snapshots contain JSON content/analysis and job snapshots; applications can RESTRICT their deletion through composite owner/target FK. |
| `resume_facts`, `resume_conflicts` | Direct user cascade plus composite `(source_resume_id, user_id) -> resumes(id, user_id)` cascade | Extracted values, evidence excerpts, corrections, review notes, competing values and resolutions are candidate data; delete with the source resume and verify both FK paths in the real DB. |
| `skill_gap_analyses` | Direct user cascade plus composite `(resume_id, user_id) -> resumes(id, user_id)` cascade | Stores skill assessments, labels, job metadata and methodology; candidate-owned analysis history must be included in erasure. |
| `jobs` | No user FK in the inspected ORM model | Appears to be a shared catalogue table, not user-owned; do not delete it as part of candidate erasure. Confirm whether it contains imported/provider data subject to separate retention. |
| `applications` | Candidate user cascade; exact approved resume-version composite FK uses RESTRICT; job posting uses RESTRICT | Current cascade is not an anonymization workflow and can conflict with version references. Application contains candidate notes, follow-up/archive fields, status history and resume link. |
| `application_profile_consent_events` | Application, candidate user and job posting cascade | Consent history is identity-linked; retention/anonymization policy must explicitly handle it. |
| `job_postings` | `recruiter_id -> users.id ON DELETE CASCADE` | Recruiter deletion can delete postings; other candidates' applications and resume versions can RESTRICT that deletion. |
| `shortlists` | Posting and candidate user both cascade | Contains recruiter-authored notes and candidate-linked review state; needs explicit retention policy. |

### Authentication finding

`get_current_user` decodes the JWT and fetches the user by ID. It currently rejects missing users but does not check a lifecycle/status field. A future deletion-request state must be enforced centrally here (or in an equivalent shared dependency) so previously issued bearer tokens stop working immediately after the request.

### File-storage finding

Resume upload code writes PDFs below `backend/uploads/resumes` using generated UUID filenames and stores the absolute file path on the resume row. A DB-only delete will leave files behind. Cleanup must validate paths against this exact configured root and use a retryable outbox; never trust a DB path without containment checks.

### Migration-level audit (ordered runner chain)

The ordered filenames below were read from `backend/scripts/apply_migrations.py`, and the listed SQL files were inspected on this branch. This confirms migration source text, not the effective constraints of any deployed database.

| Migration | Tables / data affected | Account-retention implication |
|---|---|---|
| `000_core_schema.sql` | Core users, resumes, jobs, candidate profile and profile-child tables | `resumes.user_id` has no explicit delete action; profile children cascade through the profile; `profile_skills.source_resume_id` uses SET NULL. |
| `001_recruiter_learning_snapshots.sql` | `matched_jobs`, `job_postings`, `shortlists`, `learning_items` | Matched jobs and learning items cascade from users/resumes; recruiter postings cascade from recruiter users; shortlist rows cascade from posting and candidate. |
| `20261030_copilot_conversations.sql` | `copilot_conversations`, `copilot_messages` | Conversations cascade from users and messages cascade from conversations; conversation content must be erased or retained under a separate policy. |
| `20261107_ats_resume_applications.sql` | `resume_versions`, `applications` | Resume versions cascade from users/resumes but restrict deletion when referenced by applications; job posting references are RESTRICT. The file header labels this migration **REVIEW REQUIRED** and says not to run against Supabase until schema/adoption review. |
| `20261107_resume_applications_lifecycle.sql` | Adds application notes, follow-up/archive fields and status history | Adds candidate-authored/free-text and activity fields that must be scrubbed or removed if application history is retained. |
| `20261108_saved_opportunities_without_resume.sql` | Alters `applications` | Saved-only opportunities are application rows with `status='saved'`; they are not a separate ORM table in the inspected model registry. |
| `20261109_blind_candidate_references.sql` | Adds `applications.blind_reference` UUID | Blind references are candidate-correlatable application identifiers; remove or rotate them during anonymization. |
| `20261110_user_role_audit.sql` | `user_role_audit` and role-change trigger | `target_user_id` and nullable `actor_user_id` are plain integers with **no FK**. User deletion will not cascade them; the audit trail can retain identifiers and labels unless a specific anonymization/retention rule is implemented. |
| `20261111_resume_custom_targets.sql` | Alters `resume_versions` | Adds candidate-selected target role/description fields, increasing the resume snapshot data that must be erased. |
| `20261112_resume_evidence_review.sql` | `resume_facts`, `resume_conflicts`; adds resume owner uniqueness | Facts, excerpts, corrections, review notes, competing values and conflict resolutions are linked to both user and source resume with cascade constraints. |
| `20261113_skill_gap_analysis.sql` | `skill_gap_analyses` | User and composite resume ownership cascades; analysis snapshots contain candidate skill labels and job metadata. |
| `20261114_job_preferred_skills.sql` | Adds preferred skills to recruiter job postings | Job posting data is recruiter-owned and must not be deleted merely because one candidate requests account deletion. |
| `20261115_recruiter_profile_consent.sql` | `application_profile_consent_events`; adds consent state | Consent events cascade from application, candidate user and posting. This currently deletes event history on user deletion rather than preserving an anonymized consent audit. |

#### Migration-chain review blocker

There is a material source-level inconsistency: the runner's explicit `MIGRATION_FILES` tuple includes `20261107_ats_resume_applications.sql`, while that SQL file's own header says **REVIEW REQUIRED** and explicitly warns not to run against Supabase before schema/adoption review. The runner also applies every listed file to whichever PostgreSQL URL is supplied; it does not distinguish disposable, staging, or production targets. The README warns that the chain is intended for a new database and that existing deployments require a reviewed baseline/adoption process.

Treat this as a release blocker. Before any use of the runner on a non-disposable database, reconcile the target's migration ledger and actual schema, decide whether the flagged migration is approved for that environment, and rehearse against a restored copy. Do not resolve this by silently editing an already-applied migration or by running the chain against the configured project database.

The `001_recruiter_learning_snapshots.sql` header also contains older instructions referring to `Base.metadata.create_all()` for fresh databases, which conflict with the current migration README's statement that startup does not create/alter schema. Documentation needs a single authoritative migration workflow.

### Filesystem and export/storage audit

The resume upload route and storage-related repository references were inspected:

- `backend/app/api/resume.py` defines `UPLOAD_DIR` as `backend/uploads/resumes` relative to the source file, creates that directory at import time, and writes each accepted PDF under a generated UUID filename.
- `resumes.file_path` stores the absolute local path; `filename` stores the client filename for display. Upload validation and failed-upload cleanup are present, but the inspected resume API exposes upload/list/detail routes only; no candidate resume-delete endpoint or centralized storage/deletion service was found in that module.
- The root `.gitignore` excludes `backend/uploads/`, so the uploaded PDFs are not expected to be committed to Git.
- The inspected root `docker-compose.yml` defines only the PostgreSQL service and a named PostgreSQL data volume; it does not define a backend upload volume. This compose file therefore does not establish durable backup/restore behavior for uploaded PDFs.
- The inspected resume-version API imports an export service, but this audit has not yet established every export/temp-file behavior or whether any deployment stores exports outside the repository's resume upload directory.

Consequences: account finalization must not assume relational deletion removes PDF bytes. Before implementation, enumerate every configured upload/export/temp directory and any external object-storage bucket, verify whether production uses local disk or object storage, document backup coverage and deletion propagation, and test cleanup on the actual deployment filesystem. Keep cleanup path-confined to an explicitly configured root; do not trust arbitrary absolute paths stored in rows. No physical files were deleted during this audit.

### Remaining inventory limitations

The following still require a complete pass and/or database-catalog inspection before a destructive implementation:
- SQL source files in the ordered runner list have now been inspected for declared tables and foreign-key behavior. The effective constraints, migration ledger, migration-only/legacy tables and actual PostgreSQL catalog still require verification against a restored target database; source review is not proof of deployed schema.
- The inspected model registry (`backend/app/models/__init__.py`) includes `ResumeFact`, `ResumeConflict`, and `SkillGapAnalysis`; their ownership paths are now documented above. No standalone `SavedOpportunity` model is registered in that file; saved-only opportunities are represented by `Application` rows with status `saved` in the inspected model. Verify this against all API/service code and the target database before treating it as exhaustive.
- No audit-event model was exported by the inspected model registry, but migration-only or legacy tables may still exist and must be discovered from PostgreSQL catalogs.
- Every migration's effective constraints versus ORM definitions on the target database.
- All file/object storage locations and any backups/exports containing resume data.
- Actual production/staging schema drift and row-level dependency counts.
- Retention requirements applicable to the deployment jurisdiction and customer contracts.

No destructive implementation should begin until this inventory is reconciled against a verified database backup and the retention policy is approved.

## Required implementation work

### 1. Inventory and ownership map

Before writing the destructive migration, enumerate every FK referencing `users.id`, every indirect owner FK, every table containing candidate identifiers or resume content, and every filesystem/object-storage path. Include Copilot conversations, learning progress, skill-gap analysis, profile children, resume facts/conflicts, matched jobs, shortlist rows, consent events, and recruiter-owned postings.

Generate a migration-time dependency report against a disposable PostgreSQL 16 database and assert the expected FK graph in tests.

### 2. Schema and state machine

Add explicit user lifecycle fields (for example, active/deletion-requested/deleted state and timestamps) with constraints and indexes. Authentication must reject non-active accounts. All protected routes must use the same active-user dependency so an existing JWT cannot continue accessing data after a deletion request.

A deletion request must be idempotent, authenticated, CSRF-safe if cookie auth is introduced, and require recent re-authentication. Do not return sensitive account data after the request.

### 3. Finalization transaction

Use a dedicated service with an explicit ordered plan, row locks, a single database transaction for relational changes, and an idempotency key/request record. Re-check retention eligibility and dependencies inside the transaction.

- Delete saved-only opportunities and candidate workspace data.
- Delete candidate resume versions, resume facts/conflicts, extracted text, embeddings, and resume files.
- Remove candidate profile and personal learning/AI data.
- For submitted applications, detach the candidate and resume version, scrub all candidate-identifying/free-text fields, remove consent events that identify the candidate, and retain only the approved allow-list.
- Preserve recruiter-owned postings that have applications from other candidates; transfer ownership to a retained organization/system owner or deactivate and detach ownership through a reviewed schema change. Never cascade-delete another candidate's application.
- Remove candidate shortlist links or anonymize them only if the retention policy explicitly permits it. Do not retain recruiter notes that identify the candidate.
- Replace the account email with a non-reversible, non-contactable tombstone value only if required for uniqueness/audit; clear name and password hash and mark the account finalized. Prefer deleting the user row only after all FK references have been safely handled.

### 4. File cleanup

Use a durable deletion outbox so DB finalization and filesystem cleanup cannot silently diverge. Resolve and validate every stored path under the configured resume-upload root; reject traversal and symlink escapes. Delete files idempotently, retry failures, and record completion without storing original file contents or personal paths in logs.

### 5. Recruiter deletion

Treat recruiter deletion as a separate workflow. Deactivate postings that have applications; preserve application/job snapshots; detach posting ownership only after an approved organization/system-owner model exists. Remove recruiter-only notes and shortlist data according to the separate retention rule. Never allow recruiter account deletion to cascade through candidate applications.

### 6. API and UI

Add authenticated deletion-request and status endpoints, a confirmation UX explaining what is deleted versus retained, a clear grace/retention period, export guidance, and a cancellation path during the grace period. Do not claim that anonymization is immediate until DB and file cleanup have both completed.

### 7. Tests and verification

Required tests include:
- active login succeeds; deletion-requested/finalized login fails;
- existing JWT is rejected after request;
- request is idempotent and can be cancelled only during the disclosed grace period;
- candidate can only request deletion of their own account;
- no cross-user data leakage during pending deletion;
- saved-only records and all candidate resume files are removed;
- submitted applications remain without candidate identifiers or resume references;
- status history is scrubbed of actor IDs and candidate-authored text;
- recruiter posting and other candidates' applications survive recruiter deletion;
- retries after partial filesystem failure complete safely;
- duplicate finalization requests do not duplicate or corrupt work;
- migration works on a fresh PostgreSQL database and an explicitly adopted copy of the current schema;
- backup/restore rehearsal succeeds before any production rollout.

## Release gates

Do not enable finalization until all of the following are true:

- retention duration and exceptions are approved and documented;
- full FK/table/file inventory is complete;
- recruiter posting ownership after recruiter deletion is resolved;
- migration adoption is rehearsed against a restored copy of the actual database;
- backups and restore are verified;
- backend, frontend, PostgreSQL integration, authorization, and file-cleanup tests pass;
- privacy notice and confirmation UX accurately describe retained application history.

## Safety constraints

- No destructive operation against a developer, staging, or production database during development.
- No blanket cascade migration.
- No hard-coded retention duration invented by implementation.
- No deletion of recruiter postings that would destroy other candidates' submitted applications.
- No merge or deployment without explicit approval.
