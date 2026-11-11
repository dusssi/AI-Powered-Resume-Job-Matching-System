# CareerMatch AI threat model — preliminary

**Reviewed:** 2026-11-11  
**Status:** Preliminary source-informed threat model; not a completed security assessment.  
**Current security status:** [SECURITY_AUDIT.md](../SECURITY_AUDIT.md).

## System boundaries

The reviewed product boundary includes:
- React/Vite browser application.
- FastAPI backend and authenticated API routes.
- PostgreSQL persistence and ordered SQL migration runner.
- Resume upload, parsing, OCR, evidence review and version approval.
- Candidate applications and recruiter-owned job/application workflows.
- Career Copilot with bounded, authenticated, read-only tools.
- External dependencies such as SMTP, Adzuna and a configured Copilot provider.
- Deployment infrastructure, file storage, backups, secrets and network controls.

Production hosting, managed storage, live providers and production database controls are not verified by the current CI workflow.

## Assets requiring protection

| Asset | Security property |
|---|---|
| Candidate identity and profile | Confidentiality, integrity and owner-only access |
| Original resumes and parsed evidence | Confidentiality, integrity, provenance and immutability |
| Resume variants and approvals | Candidate control, version integrity and explicit approval |
| Applications and status history | Ownership, integrity, consent and auditability |
| Recruiter postings and applicant data | Recruiter ownership and least-privilege access |
| Consent and blind-hiring state | Correct enforcement, privacy and auditability |
| Credentials, JWTs and reset tokens | Confidentiality, expiry and revocation |
| Copilot conversation/context | Owner isolation and bounded tool execution |
| Database, backups and uploaded files | Confidentiality, integrity, recoverability and retention compliance |

## Trust boundaries and threats

| Boundary | Threat scenario | Existing/known mitigation | Residual work |
|---|---|---|---|
| Browser → API | Forged identity/role or replayed token | Backend validates JWT and resolves identity/role server-side; token-version lifecycle controls documented | Verify expiry, revocation and key rotation in deployed configuration |
| Candidate → another candidate's resources | IDOR against resumes, versions, evidence or applications | Owner-scoped APIs, composite ownership relationships and regression tests documented | Complete route-by-route negative matrix and exports |
| Recruiter → another recruiter's data | Access to unowned posting/applicants | Recruiter APIs scope to owned postings | Verify all endpoints, error paths and background operations |
| Recruiter → candidate private data | Contact/profile disclosure without consent or blind-review redaction failure | Application-scoped consent and blind-review masking documented | Test missing/revoked consent and every response field, search and export |
| Upload → parser/OCR | Malformed, oversized or adversarial document exhausts resources or injects instructions | Bounded upload/page/character/OCR controls and safe parser errors documented | Fuzz malformed files, validate real OCR quality and monitor resource limits |
| Resume/job text → Copilot | Prompt injection attempts to alter system behavior or invoke tools | Read-only allowlisted tool architecture and server-derived actor documented | Adversarial LLM/provider testing; no unrestricted tools |
| Password recovery → account | Token theft, replay, brute force or referer leakage | Hashed single-use tokens, expiry/cooldown, no-store and no-referrer controls documented | Live SMTP and end-to-end mailbox verification |
| API abuse → service | Credential stuffing, upload flooding or Copilot exhaustion | Process-local sliding-window limits for key endpoints | Shared gateway/WAF or Redis-backed limits required for multi-worker deployment |
| Backend → database | Migration or query damages/exposes populated data | Explicit database confirmation, checksums, read-only audit tools and legacy adoption gate | Complete authorized restored-copy rehearsal; do not run against production |
| Build/deploy → runtime | Secrets leak or weak TLS/CORS/header/storage configuration | Environment templates and deployment guidance | Secret-store, TLS, CSP/HSTS, storage and runtime verification |
| Logs/telemetry → privacy | Tokens, resume contents or PII written to logs | Redacted/error-safe patterns described in implementation docs | Inspect actual runtime logs and CI artifacts |

## Abuse cases that must remain tested

- Candidate guesses another candidate's resume or version ID.
- Recruiter guesses another recruiter's posting ID.
- Recruiter requests candidate profile data without consent or after revocation.
- Blind posting response leaks candidate name, authored labels or contact fields.
- Candidate applies using an unapproved or wrong-job resume version.
- Attacker reuses an expired or already-consumed password-reset token.
- Uploaded PDF/DOCX content attempts to inject instructions into Copilot.
- Copilot is asked to perform a write, shell, SQL or unrestricted network action.
- Repeated auth/upload/Copilot calls exceed rate limits.
- Migration runner is pointed at a populated database without explicit approval.

## Assumptions and out-of-scope evidence

This document does not establish production network topology, cloud IAM, database grants, object-storage policy, SMTP security, provider data handling, incident response, penetration-test results or legal retention compliance. Those require environment-specific evidence and owner decisions.

## Review outcome

The design has meaningful owner-scoping, approval, consent, read-only tool and migration-safety controls. The most material remaining risks are deployment controls, distributed rate limiting, storage/backup lifecycle, complete negative authorization/consent coverage, live-provider behavior and legacy database adoption. Treat this threat model as PARTIAL until those items are tested.
