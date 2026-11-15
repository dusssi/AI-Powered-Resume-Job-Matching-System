# CareerMatch AI — PRD v3 Addendum
**Project:** PSM108 — AI-Powered Resume & Job Matching System  
**Status:** Requirements baseline; implementation must be verified by tests.  
**Compatibility:** Extends the existing PRD and premium career-platform addendum. Keeps React + Vite + Tailwind, FastAPI, PostgreSQL, PyMuPDF, spaCy, Sentence-BERT, FAISS, Adzuna, JWT and Argon2. Keeps the locked **70% semantic + 30% skill-compatibility** ranking formula.

## New feature: automatic ATS-oriented resume generation
- Generate a first draft from an existing uploaded resume and saved profile without asking the candidate to retype information already present.
- Support source resume + chosen role/domain, source resume + selected job, and source resume + pasted job description.
- Create separate, named versions for multiple target domains/roles (e.g., ML Engineer, Python Developer, Data Analyst, Backend Developer, AI Engineer); never overwrite the source resume or other variants.
- Tailor section order, summary, verified skills, projects and experience wording to the target. Do not invent skills, employers, degrees, dates, certifications, achievements or metrics. Missing target skills remain gaps and must not be added as possessed skills.
- Provide preview, original-vs-proposed comparison, factual-conflict warnings, editable sections, user approval and valid DOCX/PDF export where supported.
- Use clean single-column ATS-oriented formatting, standard headings, selectable text and conventional bullets. Do not guarantee ATS pass rates or job outcomes.
- If no LLM API is actually configured, do not claim semantic AI rewriting; use a clearly labelled deterministic template baseline or report the unavailable capability.

## Skill-gap analysis — must work end-to-end
- Compare the authenticated user's selected resume and/or confirmed profile skills with skills detected from the selected job description.
- Prefer confirmed profile skills when present; when the profile is absent or has no skills, use skills extracted from the selected resume rather than failing with a generic Profile not found.
- Normalize aliases/case and deduplicate. Return matched, missing and underrepresented skills, with clear provenance and honest empty states.
- Preserve authorization: only access resumes and job snapshots belonging to the authenticated user. Never trust a client-supplied user ID.
- Cover valid analysis, no profile, no resume text, no recognized job skills, unavailable job, invalid/foreign IDs, expired session, and learning-resource failure with API/UI regression tests.

## Resume history reliability
- Fix the observed Failed to fetch resumes UI error. Inspect browser Network response and trace frontend request through Vite API configuration, auth header, FastAPI route and cloud database.
- Ensure GET /resumes/my returns the authenticated user's persisted records; provide accurate loading/empty/error/retry states. Do not mask errors with stale state or hard-coded counts.

## Multi-domain job discovery
- Let candidates choose a role/domain and search using the existing configured provider integration.
- Normalize job title, description, skills, location, source and original URL; distinguish no results from provider/configuration failure; do not fabricate jobs.

## Defect register
| ID | Priority | Defect / requirement | Exit criteria |
|---|---|---|---|
| BUG-01 | P0 | Skill-gap flow reported broken; previous audit identified a possible missing-profile failure. | API and UI tests pass for resume fallback, profile skills, missing data and unauthorized IDs. |
| BUG-02 | P0 | Resume history UI displays Failed to fetch resumes despite stale/visible resume state. | Network request succeeds against configured DB; retry and empty/error states are accurate. |
| BUG-03 | P0 | `DATABASE_URL` previously parsed incorrectly because reserved characters (e.g. `@`) in the password were not percent-encoded. *(Amended 2026-11-15: the hosted-database assumption was removed — see [ADR-001](architecture-deployment.md). The defect is URL encoding, not any particular provider.)* | Validate `DATABASE_URL` at startup; document percent-encoding; verify backend reads the intended `.env`; successful read/write against the standalone PostgreSQL instance. |
| BUG-04 | P1 | Migration counts checked only for selected tables. | Compare all app table counts, key relationships, schema/indexes/sequences, and run app smoke tests before deleting local DB. |
| BUG-05 | P1 | Automated ATS resume generation and versioning are new scope. | Truthfulness, version isolation, preview/approval and export tests pass. |
| BUG-06 | P1 | Multi-domain target selection is new scope. | Multiple role variants persist independently and use provider-backed jobs. |

## Implementation order
1. Preserve local changes; inspect latest branch and tests; confirm .env is not tracked.
2. Fix resume history and skill-gap API/profile/resume linkage.
3. Verify the standalone PostgreSQL connection and migration integrity before removing any local PostgreSQL/Docker setup (see [ADR-001](architecture-deployment.md); no hosted database service is used).
4. Implement automatic draft generation, factual provenance and user approval.
5. Implement multiple role/domain variants and validated export.
6. Run backend tests, frontend tests, lint, production build, ownership/security checks and an end-to-end smoke test against standalone PostgreSQL; document actual results.

## Acceptance gates
- The original resume remains unchanged after generating variants.
- No unsupported skill or achievement is added as fact.
- Skill gaps use real selected-job data and show a truthful empty/unavailable state when evidence is missing.
- User-specific resume/profile/learning records are isolated at the backend.
- No secrets are committed or logged.
- Do not claim a feature or test passed unless it was actually run.