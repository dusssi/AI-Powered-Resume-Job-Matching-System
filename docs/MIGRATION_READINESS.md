# Database migration inventory and readiness

This is a review inventory, not an executable migration. No database connection or schema change was performed while preparing it. The configured Supabase PostgreSQL endpoint rejected authentication during the prior read-only connectivity check, so the live schema and applied-migration history remain unverified.

## Current SQLAlchemy schema

`backend/app/models/__init__.py` registered 15 tables before Phase F. Phase F
adds `resume_versions` and `applications` in the ORM, for 17 current tables.
The new tables are covered only by the unexecuted draft
`backend/migrations/20261107_ats_resume_applications.sql`:

| Table | Model | Migration coverage |
| --- | --- | --- |
| `users` | `User` | Existing table assumed; `001` adds `role`; `20261024` adds `supabase_user_id` and a unique index. No baseline DDL. |
| `resumes` | `Resume` | Existing table assumed. No baseline DDL. |
| `jobs` | `Job` | Existing table assumed. No baseline DDL. |
| `matched_jobs` | `MatchedJob` | `001_recruiter_learning_snapshots.sql` |
| `job_postings` | `JobPosting` | `001_recruiter_learning_snapshots.sql` |
| `shortlists` | `Shortlist` | `001_recruiter_learning_snapshots.sql` |
| `learning_items` | `LearningItem` | `001_recruiter_learning_snapshots.sql` |
| `candidate_profiles` | `CandidateProfile` | **Missing** |
| `profile_education` | `ProfileEducation` | **Missing** |
| `profile_experience` | `ProfileExperience` | **Missing** |
| `profile_skills` | `ProfileSkill` | **Missing** |
| `profile_projects` | `ProfileProject` | **Missing** |
| `profile_certifications` | `ProfileCertification` | **Missing** |
| `copilot_conversations` | `CopilotConversation` | `20261030_copilot_conversations.sql` |
| `copilot_messages` | `CopilotMessage` | `20261030_copilot_conversations.sql` |
| `resume_versions` | `ResumeVersion` | `20261107_ats_resume_applications.sql` (**draft, not executed**) |
| `applications` | `Application` | `20261107_ats_resume_applications.sql` (**draft, not executed**) |

The existing migrations also define `greenhouse_record_mappings` and `greenhouse_application_mappings` in `002_greenhouse_mappings.sql`. That migration is explicitly marked draft, and these tables have no SQLAlchemy model or current application persistence call site; keep it optional until that integration is activated and reviewed.

## Discrepancies and checks

1. **No complete baseline:** the current migration set assumes `users`, `resumes`, and `jobs` already exist. It cannot build the full current application schema from an empty database. The model metadata has no migration-version table or migration runner.
2. **Profile CRUD schema is absent:** all six profile tables are missing from SQL migrations. A new migration must include the profile-to-user unique constraint, cascading child foreign keys, the skill-to-resume `ON DELETE SET NULL` foreign key, child/profile indexes, the normalized-skill unique constraint, and the model columns/defaults.
3. **JSON type mismatch:** migration `001` declares `matched_jobs.matched_skills` and `job_postings.required_skills` as `JSONB`; the ORM models declare generic SQLAlchemy `JSON`. PostgreSQL can store either, but schema verification should choose one type and reconcile it deliberately.
4. **Database defaults differ from ORM defaults:** migrations `001` and `20261030` provide server defaults for several JSON, boolean, status, and tool-call fields while models primarily specify Python-side defaults. These are compatible for ORM writes but differ for direct SQL inserts. Decide whether to retain those server defaults as an intentional database guarantee.
5. **Missing lookup indexes in migration DDL:** model metadata requests indexes for several integer primary-key columns (for example, `ix_matched_jobs_id`). The SQL migrations use primary keys, which already provide equivalent lookup indexes; creating extra indexes would be redundant. This is not a functional gap.
6. **Auth column/index naming:** `20261024_supabase_auth.sql` creates a partial unique index named `uq_users_supabase_user_id`; the ORM metadata describes the nullable UUID as unique and indexed under its generated name. Both express uniqueness for non-null identities in PostgreSQL, but exact-name/schema-diff tooling may report drift.
7. **Existing-table assumptions are unverified:** `001` uses `IF NOT EXISTS`, which does not validate the type, nullability, defaults, foreign keys, or indexes of an already-existing object. The live schema could not be inspected because authentication failed.
8. **Application-level enum rules:** profile experience, skill, proficiency, and source values are validated in Pydantic, not constrained in PostgreSQL by design. The migration should preserve that current contract unless a separate constraint change is approved.

The migrations do not enumerate every primary-key index because the primary-key constraints create those indexes. Foreign-key indexes and unique constraints that are explicitly present in the model metadata must still be included for the profile migration.

### Missing profile table definitions

The following are the exact SQLAlchemy column names that the profile migration must cover:

| Table | Columns |
| --- | --- |
| `candidate_profiles` | `id`, `user_id`, `headline`, `professional_summary`, `current_city`, `current_state`, `current_country`, `phone`, `linkedin_url`, `portfolio_url`, `github_url`, `experience_level`, `total_experience_years`, `career_goals`, `preferred_domains`, `preferred_roles`, `preferred_locations`, `preferred_work_modes`, `open_to_relocation`, `created_at`, `updated_at` |
| `profile_education` | `id`, `profile_id`, `institution`, `degree`, `field_of_study`, `start_date`, `end_date`, `is_ongoing`, `grade`, `description`, `sort_order` |
| `profile_experience` | `id`, `profile_id`, `employment_type`, `company`, `title`, `location`, `work_mode`, `start_date`, `end_date`, `is_current`, `description`, `sort_order` |
| `profile_skills` | `id`, `profile_id`, `name`, `normalized_name`, `category`, `proficiency`, `source`, `source_resume_id` |
| `profile_projects` | `id`, `profile_id`, `name`, `role`, `description`, `url`, `start_date`, `end_date`, `skills`, `sort_order` |
| `profile_certifications` | `id`, `profile_id`, `name`, `issuing_organization`, `issue_date`, `expiry_date`, `credential_id`, `credential_url` |

In addition to the foreign keys listed above, preserve `uq_profile_skills_profile_normalized_name`; indexes `ix_profile_education_profile_id`, `ix_profile_experience_profile_id`, `ix_profile_skills_profile_id`, `ix_profile_skills_source_resume_id`, `ix_profile_projects_profile_id`, and `ix_profile_certifications_profile_id`; and the unique one-profile-per-user rule on `candidate_profiles.user_id`. Preserve the profile model's nullable versus non-nullable fields and Python defaults during the DDL design review.

## Proposed ordered migration plan

1. **Read-only inventory and adoption decision:** obtain a successful, credential-safe schema inventory in staging; identify which existing SQL files have already been applied; compare actual columns, types, defaults, indexes, and constraints. Establish backups and a migration history/adoption baseline before applying anything.
2. **Baseline for fresh installs:** add a versioned baseline for `users`, `resumes`, and `jobs`, with required role/auth identity fields placed in the subsequent additive steps. For an existing installation, mark the verified legacy schema as the baseline rather than recreating it.
3. **Identity and role compatibility:** apply the verified `users.role` change from `001` and Supabase identity mapping from `20261024` only after confirming their exact current state. Retain integer IDs and existing ownership foreign keys.
4. **Recruiter, matching, and learning tables:** reconcile and apply `matched_jobs`, `job_postings`, `shortlists`, and `learning_items` from `001`, including the JSON/JSONB choice and intended server defaults.
5. **Candidate profile tables:** add `candidate_profiles`, `profile_education`, `profile_experience`, `profile_skills`, `profile_projects`, and `profile_certifications`, preserving all declared foreign-key delete actions, unique constraints, indexes, and nullable fields.
6. **Copilot storage:** verify and apply `20261030_copilot_conversations.sql` after `users`; retain cascading ownership/message relationships and the conversation history indexes.
7. **Optional Greenhouse mappings:** review `002_greenhouse_mappings.sql` as a separate change only if the product activates persistent mapping workflows. It is currently a draft and outside the ORM schema.
8. **Schema validation:** compare the resulting PostgreSQL catalog to the current ORM metadata and application queries in staging; record the expected schema version before production rollout.
9. **ATS versions/applications:** after the earlier schema is verified, review `20261107_ats_resume_applications.sql`, especially partial unique indexes, the composite approved-version ownership/target foreign key, recruiter-job deletion restrictions, and check constraints. Apply only after separate owner approval; verify application/version target consistency and recruiter ownership in staging.

This sequence is a proposal only. No migration should run against Supabase until the live schema has been inventoried and the migration plan has been reviewed and approved.

**Phase F deployment warning:** `backend/app/main.py` still calls
`Base.metadata.create_all()` during import. The newly imported models will
therefore be created automatically if missing when the backend starts. Do not
start this application against Supabase before reviewing and approving the
new migration and the existing startup DDL behavior. No migration or live
database operation has been performed by this implementation.

## `create_all()` startup behavior

The production application call site is `backend/app/main.py`: importing `backend.app.main` imports all mapped models, then calls `Base.metadata.create_all(bind=engine)` before constructing the FastAPI app. SQLAlchemy checks for each table and creates missing tables and indexes; it does not evolve existing columns or constraints. It therefore performs database DDL during application import/startup, can create a partial schema without a migration record, and can fail startup on a database connection or permission problem.

The only other executable `create_all()` call is the autouse fixture in `backend/tests/conftest.py`, against a temporary SQLite test database. That fixture also calls `drop_all()` on that temporary test database; it is separate from the production call path. Other mentions are comments/documentation.

**Recommended steady state:** use a versioned migration runner in a dedicated deployment/release step with a single-writer lock; deploy additive migrations and verify the recorded schema version before serving traffic. Application startup should perform a read-only connectivity/schema-version check and fail closed on an incompatible version. Keep the current `create_all()` call until the baseline and adoption plan are reviewed and deployed; removing it prematurely would leave fresh installs without an initialization path.
