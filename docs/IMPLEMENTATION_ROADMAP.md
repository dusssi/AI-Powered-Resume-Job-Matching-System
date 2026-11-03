# CareerMatch AI — Implementation Roadmap

Baseline: PRD v4 and audited develop commit f56e9ce6973617a9256c11766128e7b16320fd03.

## Delivery order
1. Stabilize baseline: resolve resume-history errors, verify Supabase auth/configuration, confirm migration order, and establish a disposable PostgreSQL integration database.
2. Resume AI Lab: select an owned resume/profile, review extracted facts and provenance, choose a role or job description, generate a deterministic ATS-oriented first draft, edit, and explicitly approve.
3. Resume versioning/export: persist independent role-specific variants, compare/restore revisions, keep source immutable, and validate selectable-text DOCX/PDF exports.
4. Skill-gap/learning: normalize aliases and duplicates; show matched, missing, underrepresented and not-detected evidence; link only verified learning resources.
5. Applications: implement one persistent application entity, status history, notes, follow-up dates, timeline, filters and search; table and Kanban must share records.
6. Recruiter workspace: requisition management, consent-aware candidate discovery, evidence-based review, shortlist, notes and human-reviewed pipeline.
7. Analytics and release: compute metrics from real records with cohort/window definitions; complete accessibility, security, integration and E2E tests; deploy staging before production.

## Release gates
Every feature needs working UI, API, persistence, authorization, validation, failure states, tests and documentation. No synthetic metrics, fabricated candidate facts, automatic job submissions or unverified provider claims.