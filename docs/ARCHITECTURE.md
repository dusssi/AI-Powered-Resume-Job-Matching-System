# CareerMatch AI architecture

## Runtime components

- **Web client:** React 19, Vite, Tailwind CSS and React Router in `frontend/`.
- **API:** FastAPI routers and Pydantic schemas in `backend/app/api` and `backend/app/schemas`.
- **Persistence:** SQLAlchemy models and sessions backed by PostgreSQL 16. Local Compose maps host port 5433 to container port 5432.
- **Schema management:** Ordered SQL files in `backend/migrations`, applied by the explicit SHA-256 checked runner in `backend/scripts/apply_migrations.py`.
- **AI and providers:** PyMuPDF PDF text extraction, spaCy controlled-vocabulary skill extraction, Sentence-BERT embeddings, FAISS similarity search and Adzuna live job discovery.

## Request and data flows

1. The frontend sends REST requests to FastAPI. The development Vite proxy forwards `/api` requests to the backend.
2. Registration hashes passwords with Argon2. Login returns a time-limited JWT. Protected API routes resolve the current user from the token and reload role data from PostgreSQL.
3. Resume upload validates PDF constraints, extracts text and skills, and persists candidate-owned resume metadata and content. Resume records are not replaced when a tailored version is created.
4. Job discovery uses configured external data. Matching combines semantic similarity and skill compatibility using the fixed formula `0.70 × semantic + 0.30 × skills`.
5. Saved opportunities and applications are persisted in the same candidate-owned application lifecycle. Applying to a saved record requires an approved resume version for that exact job target. It never submits to the employer.
6. Resume Lab drafts use source resume/profile evidence. Versions are immutable snapshots; approval is an explicit candidate action. Export endpoints require approval and return generated PDF/DOCX data.
7. New uploads are parsed into candidate-owned resume facts with excerpt/page provenance and unknown confidence. Candidates review facts and conflicts in the Resume Evidence screen before a draft can be approved. Profile and resume sources remain labeled separately; corrections and conflict choices are recorded as review state and never rewrite the uploaded source.
8. Recruiter APIs scope postings to the authenticated recruiter. Candidate visibility is based on eligible applications for that posting; blind postings mask identity fields. Analytics aggregate persisted recruiter-owned records.
9. Copilot uses a bounded, allowlisted tool registry with server-derived actor context. It does not provide arbitrary shell, SQL or filesystem access.
10. Skill-gap analysis compares detected job requirements with the candidate's confirmed profile skills (or owned-resume fallback), explains matched/missing/underrepresented states, and labels priority as an explicit job-text signal. The persisted latest snapshot is owner/resume/job scoped; the compatibility GET remains read-only and the history API returns only the caller's rows. Resume text and full job descriptions are not copied into this snapshot.

## Trust boundaries

- Browser-supplied user IDs, roles and ownership claims are untrusted. The backend derives identity from JWT and database state.
- Uploaded resumes, external job descriptions and model/provider output are untrusted input. API schemas, ownership checks and bounded tool execution constrain their use.
- Resume extraction is deterministic and does not assign a probability score. Evidence excerpts are traceability aids, not independent proof that a claim is true; candidates must review them before approval.
- Provider credentials belong in backend environment configuration. `VITE_*` values are public to the browser.
- PostgreSQL schema changes are made through reviewed migrations. Application startup does not call `Base.metadata.create_all()`.

## External dependencies and limits

Adzuna and configured Copilot providers may be unavailable; provider failures must remain visible and cannot be replaced with fabricated listings, scores or resources. FAISS/Sentence-BERT behavior requires the configured model environment. Production file storage, retention, backups, deployment hosting and monitoring have not been configured or verified.

See [API documentation](API_DOCUMENTATION.md), [database migrations](DATABASE_MIGRATIONS.md) and [deployment guide](DEPLOYMENT_GUIDE.md).
