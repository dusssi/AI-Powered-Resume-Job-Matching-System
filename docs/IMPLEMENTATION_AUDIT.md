# CareerMatch AI implementation audit

**Date:** 2026-11-08
**Repository:** `dusssi/AI-Powered-Resume-Job-Matching-System`
**Implementation branch:** `implementation/careermatch-end-to-end-2026-11-08`
**Base:** `feature/sprint-3-saved-opportunities` at `6df179831846a07c6cde6564a1018049b10034a5`
**PR:** [#40](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/pull/40), open draft

This is a source, Git, requirements and CI configuration audit. Runtime and acceptance statements below are marked as unverified unless backed by a current command or CI result.

## Requirements source

The approved PRD v4 document is not present in the checked-out repository. The repository contains a PRD v3 addendum and secondary audit/roadmap material that references PRD v4, but those are not a substitute for the approved source. This audit uses the user-supplied execution brief and inspected implementation. Exact requirements that depend on PRD v4 remain **BLOCKED pending the source document**; no requirements have been inferred from its absence.

## Git and delivery state

- The worktree was clean before switching branches; no pre-existing user edits were found.
- The starting checkout was `feature/sprint-3-saved-opportunities` at `6df1798`.
- The requested implementation branch already existed on `origin`; it is now checked out locally and tracks that remote branch.
- `origin` points to the stated GitHub repository. PR #40 is open and draft, targets the existing delivery flow, and describes the pending implementation and its verification limits.
- The recent history includes PostgreSQL migration work and saved-opportunity security. No reset, merge, branch deletion, database reset or database migration was run during this audit.

## Feature inventory

| Area | Audit finding | Evidence and remaining verification |
|---|---|---|
| Candidate authentication | Implemented in source; runtime acceptance not established | FastAPI auth routes, Argon2 security service, DB-derived identity/role and frontend auth provider. Rate limits, recovery, refresh/revocation and production secret operations remain gaps. |
| Recruiter/admin authorization | Partial | Recruiter APIs and operator role provisioning exist; no admin UI/API. Provisioning depends on restricted DB/CLI access. |
| Resume management | Partial | PDF upload, ownership, PyMuPDF extraction, skills and limits exist. Secure storage lifecycle, retention/deletion, scanned PDFs and abuse limits need operational verification. |
| Job discovery and matching | Partial | Adzuna/live search, Sentence-BERT, FAISS and explicit 0.70 semantic + 0.30 skill formula exist. Live provider credentials and relevance/runtime behavior are not verified here. |
| Saved opportunities/applications | Implemented in source | Save without resume, archive, exact-target approved-version conversion, status history and uniqueness constraints exist. PostgreSQL verification is configured; current runtime suite remains to run. |
| Resume AI Lab | Partial | Source-grounded drafts, claim support checks, immutable versions, approval and export exist. Current PR adds history/compare UI and explicit export approval. Browser acceptance and edge cases remain. |
| ATS analysis | Partial | Job/resume keyword and skill analysis exists with methodology documentation. Metrics are estimates and need UI acceptance; no selection guarantee is made. |
| Career Copilot | Partial | Authenticated persisted conversations and bounded allowlisted tools exist. Provider-backed operation and hostile prompt/content tests remain. |
| Skill gap/learning | Partial | Skill gap APIs and learning catalog/progress exist. Resource provenance, links and mapping need verification; provider unavailability must stay explicit. |
| Recruiter workflows | Partial | Posting CRUD, application review, eligibility-limited candidate discovery, blind masking and shortlisting exist. PR #40 adds persisted operational analytics. Complete pipeline and all response-field privacy cases remain. |
| Candidate/recruiter dashboards | Partial | Candidate, application and recruiter pages use APIs and include loading/error/empty-state patterns. Complete workflow and responsive browser review remain. |
| Database/migrations | Partial | PostgreSQL 16 Compose mapping is `5433:5432`; migrations are explicit/checksummed; startup does not call `create_all`. Fresh DB CI verifier exists. Existing DB adoption is intentionally unsupported without inventory/rehearsal. |
| CI/CD | Partial | GitHub Actions has backend tests, PostgreSQL migration integration, frontend lint/tests/build. No dependency vulnerability job or configured static-analysis job was found in the inspected workflow. Current branch CI must be observed. |
| Deployment | Blocked/unverified | Local Docker PostgreSQL guidance exists. No production hosting, backup/restore rehearsal, monitoring or deployment smoke test is configured. |
| Browser E2E | Missing | Component/API tests exist; no full browser journey suite was found in the tracked source. |

## Backend issues and risks

- The service is organized around FastAPI routers, SQLAlchemy models, services and explicit PostgreSQL SQL migrations.
- The active app uses JWT/Argon2; DB state is authoritative for the user's role. Public registration creates candidate accounts only.
- Upload size/page/text caps are configured. The upload storage and retention lifecycle still needs a production policy and verification.
- Saved application conversion checks candidate ownership, exact job target and explicit version approval. Database constraints back up important uniqueness and ownership rules.
- No rate limiting or complete password recovery flow was found. JWT revocation/rotation policy remains undefined.
- Existing databases must not be passed to the fresh-database migration runner without a reviewed adoption plan and restored-copy rehearsal.

## Frontend issues and risks

- React/Vite/Tailwind contains pages for authentication, candidate workflows, Resume AI Lab, Copilot, learning, applications and recruiter workflows.
- Existing unit/component tests cover many routes, services and forms. Full cross-page browser E2E is not present.
- PR #40 records a base-branch React Hooks lint failure in `AuthProvider.jsx` and a fix on the implementation branch. It needs current CI/local confirmation.
- Responsive/accessibility/console validation has not been performed as part of this source audit.

## AI/ML and data integrity

- Matching code defines `SEMANTIC_WEIGHT = 0.70` and `SKILL_WEIGHT = 0.30`; the formula is unchanged.
- Provider results are live/external; job matching must not silently fabricate jobs or scores when providers fail.
- Resume tailoring and Copilot process untrusted resume/job text. The Copilot tool layer is allowlisted and bounded; adversarial prompt-injection coverage and provider smoke tests remain.
- Learning resource provenance and recommendation quality require verification before claiming complete coverage.

## Security findings

Controls observed include Argon2 hashes, JWT verification, database-derived roles, owner-scoped resume/version/application queries, recruiter access tied to eligible exact-posting applications, blind-review masking, no-store response headers on sensitive paths, and bounded read-only Copilot tools.

Open or unverified risks include API rate limiting, password recovery, token revocation, secure file retention/deletion, secret history/log review, dependency vulnerability scanning, complete blind-hiring response-field coverage, and production CORS/TLS/header policy. This source review is not a penetration test, DAST, secret scan or dependency audit.

## Test and deployment gaps

- Historical CI on base `6df1798`: backend and PostgreSQL migration jobs passed; frontend lint/tests/build job failed on the AuthProvider Hooks rule. These historical results are not current-branch results.
- PR #40's existing testing report explicitly marks implementation-head suites, Docker, browser E2E and provider-backed checks as pending.
- Existing-database migration/adoption and backup/restore have not been verified and must not be attempted against persistent user data.
- Production deployment, monitoring, TLS, backups, and post-deployment checks are not configured.

## Exact implementation plan

1. Run the backend suite and frontend lint/tests/build on this implementation branch; capture full failures and address root causes with regression coverage.
2. Run the PostgreSQL 16 migration verifier only on a disposable database; do not touch persistent Docker volumes or developer databases.
3. Review and improve backend authorization, upload, export approval, Copilot bounds and frontend workflow coverage where evidence shows defects.
4. Verify the PR #40 additions for recruiter analytics, Resume AI Lab history/comparison, export-quality diagnostics and explicit export approval.
5. Add CI security/dependency checks that can run without paid services or secrets; document provider and browser checks that remain externally blocked.
6. Update the requested setup, architecture, API, migrations, security, testing, deployment, known-issues and final-report documents against observed behavior only.
7. Re-run local checks, review the full diff and secret exposure, commit logical changes, push only the implementation branch, and update PR #40 while it remains draft.
8. Treat approved PRD v4-specific mapping, provider-backed checks and production acceptance as blocked until the source and required environment are available.

## Status key

**Implemented** means source exists. **Verified** requires observed test/runtime evidence. **Blocked** means an external source, service or credential is required. **Unverified** must not be reported as passed.
