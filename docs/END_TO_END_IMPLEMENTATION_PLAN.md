# End-to-end implementation plan

Started 2026-11-22 on develop. Existing uncommitted authentication, dependency,
migration and audit work is retained. Historical audit counts are not current evidence.

| Priority / issue | Affected files | Acceptance / verification | Dependencies / status |
| --- | --- | --- | --- |
| A: explicit resume approval | backend/app/schemas/resume_version.py; backend/tests/test_resume_versions_api.py | Missing, false and coercible non-boolean confirmations return 422 without mutation; true succeeds; ownership and immutability hold | Implementing first |
| A: shared throttling | backend/app/services/rate_limit.py; database models/migrations | Atomic multi-worker login and Copilot limits; failure closed; concurrency tests | Persistent storage design; pending |
| A: recruiter trust | backend/app/api/auth.py; registration UI/tests | Privileged registration requires verified invitation; existing roles preserved | Current self-registration confirmed; pending |
| A: browser sessions | backend auth/security; frontend services/context | HttpOnly secure cookies, CSRF, logout revocation, restoration and expired-session tests | Same-origin deployment contract; pending |
| B: candidate and recruiter journeys | backend/api; frontend/pages; tests | Upload, match, ATS, gaps, drafts, exports, applications, shortlists and privacy tests | Current suites and browser fixture harness |
| C: AI/provider resilience | backend/ai, jobs, integrations, services/copilot* | Deterministic fixtures, bounded timeouts, malformed-response handling, owner-scoped tools | Live credentials/model availability to establish |
| D: database | backend/scripts/migrate.py; migrations; test_postgres_schema.py | Fresh isolated PostgreSQL apply, repeatability, checksums, ORM parity | Preserve existing reconciliation work; never use existing user database |
| D: browser E2E | frontend browser test configuration and fixtures | Candidate, recruiter, Copilot and security workflows pass in browser | Isolated API and deterministic provider fixtures |
| D: documents | resume_pdf/docx services and tests | A4, embedded fonts, preserved text, preview parity, overflow and immutable exports | Run existing document suites |
| E: quality and deployment | CI; README; architecture and completion reports | Backend/frontend tests, lint/build, dependency assessment; reproducible deployment and rollback | No push, merge or deployment authorized |

After each increment run focused checks, review the diff and record evidence.
Production readiness remains NOT READY until all required verification is complete.

## Progress

Stage A implementation now includes strict approval confirmation in API/UI, shared throttling,
email-bound recruiter invitations and revocable cookie sessions with CSRF. Additive migrations and
regressions cover these changes. No existing account role was changed.

Stages B–D: existing API/document suites exercised; browser coverage now includes candidate draft
approval and exports, recruiter sessions and job creation, and Copilot persistence/provider failure.
Registration/upload/ATS browser coverage passed. PostgreSQL ran on a new disposable
Docker instance. Live Adzuna and OpenRouter smoke calls succeeded. Cached real Sentence-BERT/FAISS
verification succeeded; Greenhouse live verification is blocked by missing credentials.

Stage E: dependency scans, lint/build, limited secret-pattern scan and deployment/security documentation
prepared. Full journey coverage, accessibility/mobile/performance evaluation, staging operations and
production approval remain open. See the completion report for final results; open implementation work
must not be confused with a credential or infrastructure blocker.
