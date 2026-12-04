# CareerMatch AI — Technical Debt and Risks

## High priority
1. Resume AI workflow is absent from audited develop: no generation, provenance review, variant persistence or verified export.
2. Applications entity and table/Kanban workflow are absent from the inspected route set.
3. Copilot PR #27 is not yet integrated into develop; synchronize its branch, run fresh CI and validate migration.
4. Supabase environment is unverified. Do not run production migrations without target verification and tested backup/restore.
5. Resume history reliability remains under review; PR #23 is open/draft. Verify API base URL, auth and stale-state clearing.
6. Recruiter permission boundaries need endpoint-level verification; frontend route guards are not authorization.
7. Learning resource provenance must be real; do not invent URLs, providers, durations, prices or progress.

## Medium priority
- Establish disposable PostgreSQL integration tests and authoritative migration workflow; create_all does not alter existing tables.
- Validate upload size, MIME/content, storage path, access control and retention.
- Add rate limits to authentication, uploads, provider-backed matching and Copilot.
- Redact logs; never log tokens, provider credentials or resume contents.
- Define analytics cohorts, windows, null handling and minimum data sufficiency.
- Test keyboard navigation, focus, contrast, reduced motion and mobile states.

## Guardrails
Keep PostgreSQL/Supabase, FastAPI, React/Vite/Tailwind, PyMuPDF, spaCy, Sentence-BERT and FAISS. Preserve the 0.70 semantic + 0.30 skill formula. Never fabricate candidate/job/course facts or bypass CI/security policies.