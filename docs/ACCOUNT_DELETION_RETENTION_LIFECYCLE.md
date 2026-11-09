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
- Resume files are stored outside the relational database (the application stores a file path); database deletion alone would leave orphaned files.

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
