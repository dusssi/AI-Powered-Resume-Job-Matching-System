# CareerMatch AI — Testing Strategy

## Backend unit tests
- Skill normalization, aliases, deduplication and gap partitions.
- 70/30 matching component calculation and score consistency.
- Resume parsing: valid, malformed, empty, scanned and oversized PDFs.
- Factuality: generated output cannot add unsupported skills, employers, degrees, dates, metrics or achievements.
- Version diff, approval, restoration and source immutability.
- Application status transitions and activity creation.

## API and security tests
- Candidate access only to own resumes, variants, applications and learning records.
- Cross-user access returns the endpoint's non-disclosing 404/403 contract.
- Recruiter access only to authorized requisitions and consent-permitted candidate fields.
- Expired tokens, invalid IDs, malformed payloads, provider timeouts and DB failures.
- No secrets or sensitive resume text in responses or logs.

## PostgreSQL integration
- Use a disposable PostgreSQL database, not SQLite alone.
- Apply migrations from empty and supported prior schemas.
- Verify foreign keys, unique constraints, indexes, rollback and cascade behavior.
- Verify backup restore before destructive migration tests.

## Frontend and E2E
- ESLint, component/Vitest tests and production build.
- Loading, empty, error, retry, validation, success and disabled states.
- Candidate flow: login, upload, review extraction, match, skill gap, learning, generate/edit/approve/export, track application.
- Recruiter flow: requisition, authorized candidate review, shortlist, human decision and evidence-backed analytics.
- Copilot flow: configured provider, authenticated context, allowlisted read tool and persisted conversation; explicit provider-unavailable path.

## Environment and release gate
Use isolated temp storage on a drive with sufficient free space. A SQLite 'database or disk is full' failure is not an application assertion failure until filesystem and DB paths are checked. Record exact commit, command, environment, counts and failures. Separate CI success from local full-suite success and live cloud verification.