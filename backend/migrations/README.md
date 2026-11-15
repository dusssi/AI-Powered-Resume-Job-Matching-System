# Database migrations

Apply SQL migrations to the configured PostgreSQL database in a controlled maintenance window.

Authentication uses the existing `users.id`, email, password hash, and role. No authentication-specific migration is required.

The former optional external-identity mapping migration has been removed. Existing databases are not altered automatically; inspect any legacy identity-mapping column and its data before planning a separately approved cleanup migration.

## Career Copilot

`20261020_copilot_conversations.sql` adds the conversation and message tables. It is additive and uses the existing local `users.id` for ownership. Review and apply it only through the project's approved PostgreSQL migration process after validating it against an isolated test database. The application does not run PostgreSQL migrations or create PostgreSQL tables at startup; SQLite test databases still create their schema from SQLAlchemy metadata.

`20261117_resume_versions.sql` adds candidate-owned immutable resume draft versions. It references existing `users` and `resumes` rows and does not change or replace original resumes. Validate on an isolated PostgreSQL test database before any approved production rollout.

`20261118_applications.sql` adds candidate-owned saved jobs and application lifecycle records. Recruiter access is limited to applications for postings owned by the authenticated recruiter. It references existing users, resumes, and postings and does not alter existing rows. Validate on an isolated PostgreSQL test database before any approved production rollout.
