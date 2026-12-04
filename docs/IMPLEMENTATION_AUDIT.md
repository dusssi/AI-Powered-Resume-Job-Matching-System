# CareerMatch AI — Implementation Audit

Baseline: develop at f56e9ce6973617a9256c11766128e7b16320fd03 (3 November 2026).
Requirements: PRD v4, including the v3 requirements baseline.
Scope: source-level audit of inspected GitHub files; not a runtime, cloud database, or deployment verification.

## Status definitions
- Complete and verified: implementation and relevant automated checks have been observed.
- Partially implemented: meaningful code exists, but acceptance criteria are not met.
- Not implemented: no implementation was found in the inspected baseline.
- Blocked: verification needs credentials, a target environment, or evidence not available here.

## Findings

| Area | Status | Evidence / gap |
|---|---|---|
| Authentication | Partial | Supabase auth integration and legacy compatibility tests exist; live Supabase auth is not verified. |
| Resume upload and parsing | Partial | PDF upload, PyMuPDF extraction, skills extraction and ownership-scoped resume APIs exist; file/storage and malformed/large-file acceptance remains. |
| Resume history | Partial | GET /resumes/my and frontend helper exist. PR #23 remains an open draft; live request success and stale-state handling need verification. |
| Job matching | Partial | Adzuna, Sentence-BERT, FAISS and match snapshots exist. Preserve 0.70 semantic + 0.30 skill formula; live provider verification remains. |
| Candidate profile | Partial | Profile API and UI exist; provenance and extraction conflict review are not established. |
| Skill-gap analysis | Partial | Authenticated resume ownership, profile-skill preference and resume-skill fallback exist. Underrepresented skills and resource evidence need acceptance review. |
| Learning | Partial | Learning catalog and progress routers/models are registered; verified resource provenance and gap-to-resource mapping need verification. |
| Career Copilot | Partial / pending integration | Runtime PR #25 merged. PR #27 contains product read tools, orchestration, provider adapter, conversations, UI and migration; still open and unmerged. |
| Resume AI Lab | Not implemented in audited develop | No resume generation/version workflow or /resume-ai route found in inspected baseline. |
| Resume variants and export | Not implemented in audited develop | No persisted role-specific version workflow or verified DOCX/PDF export found. |
| Applications tracker | Not implemented in audited develop | No candidate application table/Kanban workflow found in inspected route set. |
| Recruiter workspace | Partial | Dashboard, candidate directory, job workspace and candidate detail routes exist; requisition CRUD, consent, notes and decision history need audit. |
| Analytics | Blocked / unverified | No evidence that candidate/recruiter analytics are computed from complete persisted cohorts with documented definitions. |
| Design system and responsive UX | Partial | React/Tailwind foundation exists; Stitch token coverage and 1440/1280/768/390 accessibility checks are not verified. |
| Security | Partial | Backend authentication/ownership checks exist; rate limits, protected file delivery, dependency audit and full RBAC matrix need completion. |
| Deployment | Blocked / unverified | No verified staging/production deploy, Supabase migration execution, backup/restore test or post-deploy smoke test. |

## Source observations
- Repository is private; default branch is develop.
- README describes an academic MVP with PDF upload, Adzuna, Sentence-BERT, FAISS and 70/30 hybrid ranking.
- backend/app/main.py registers resume, matching, auth, Supabase auth, profile, skill-gap, learning, learning-progress and recruiter routers.
- frontend/src/routes.jsx on the audited baseline contains upload, dashboard, profile, learning, job detail and recruiter routes; Resume AI Lab, applications and Copilot are absent there.
- The skill-gap endpoint scopes resume lookup to the authenticated user and falls back to selected-resume skills when profile skills are absent.
- Copilot conversation migration exists on PR #27, not on the audited develop baseline.

## Verification limitations
This audit does not claim that Supabase credentials work, migrations have run, providers are reachable, files are safely stored in production, or the application is deployed. Those require environment-backed checks and a recoverable staging database.