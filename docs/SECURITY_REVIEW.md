# CareerMatch AI — Security Review (Source-Level, In Progress)

## Scope

Reviewed active Sprint 3 source at `6df1798` and the implementation branch changes available through GitHub. This is a source-level review, not a penetration test, DAST, dependency audit or production certification.

## Controls observed

- Passwords are hashed using Argon2 via the security service.
- JWTs are verified by the backend; current user identity is loaded from the database.
- Authorization uses the current database role rather than trusting a client-supplied role.
- Public registration creates candidate accounts only.
- Recruiter provisioning uses a separate operator CLI; do not expose it publicly.
- Resume and resume-version APIs scope queries to the authenticated candidate.
- Resume evidence facts and conflict review are candidate-owned; composite owner/resume foreign keys and API filters enforce ownership. The deterministic extractor records excerpts/page references and leaves confidence unknown. Review operations use expected revisions; approval requires all facts to leave `unreviewed` and explicit acknowledgement for any unresolved conflicts.
- Persisted skill-gap snapshots are owner/resume/job scoped by API filters and composite foreign key. They store skill labels and bounded job evidence, not the full resume or job-description text. The priority label is a transparent heuristic, not a competency claim.
- Application conversion requires an approved version for the exact job target.
- Recruiter candidate discovery is tied to applications for the exact posting and approved submitted versions.
- Blind-review paths mask candidate identifiers and withhold resume text.
- Copilot tools are allowlisted, schema-validated, bounded and read-only; actor identity is server-derived.
- Personal resume/application/Copilot responses use no-store headers in inspected routes.
- PostgreSQL migrations use explicit order and checksum tracking.

## Gaps / residual risks

| Risk | Status | Required action |
|---|---|---|
| Auth, upload and provider API rate limiting | OPEN | Add bounded per-IP/per-account limits with safe shared-store strategy before production. |
| Password reset and verified account recovery | OPEN | Design email delivery, single-use expiring tokens, rate limits and audit; do not implement insecure ad hoc reset. |
| JWT revocation/session management | PARTIAL | Define refresh/revocation strategy, key rotation and incident response. |
| Resume file storage and access lifecycle | UNVERIFIED | Verify path isolation, non-public storage, deletion, retention and backup encryption. |
| Secret management | UNVERIFIED | Keep secrets server-side; use deployment secret store; scan git history and CI logs. |
| Recruiter provisioning | PARTIAL | Restrict DB/CLI access; require approved operator process and audit evidence. |
| Blind hiring privacy | PARTIAL | Audit every recruiter response field, error, export and search path; test blind and non-blind posting paths. |
| Copilot provider and prompt injection | PARTIAL | Maintain read-only tools, server-derived actor, strict schemas, bounded calls and output sanitization; test malicious resume/job text. The new evidence parser treats embedded instructions as source data and does not execute them; LLM-level red-team evaluation remains open. |
| CORS and production headers | PARTIAL | Restrict exact production origins and review TLS, HSTS, CSP and cookie/token storage decisions. |
| Dependency vulnerabilities | PARTIAL | `pip-audit -r backend/requirements.txt` currently reports no known Python vulnerabilities. Re-run CI/npm audit and review deployment-image dependencies at release time. |
| Logging/PII | UNVERIFIED | Verify no tokens, resume text, contact details or provider credentials enter logs. |
| SQL injection | PARTIAL | ORM/query parameterization is used in inspected paths; run static and dynamic review. |
| XSS | UNVERIFIED | Audit rich text/rendering and untrusted job/resume content; add CSP and sanitization as required. |

## Non-negotiable product safety

- Never invent candidate facts or credentials.
- Never overwrite the original uploaded resume.
- Never silently approve a resume version.
- Never submit applications to employers automatically.
- Never expose another candidate's private data.
- Never use match scores as automatic hiring/rejection decisions.
- Never expose recruiter provisioning as public registration.
- Never let Copilot run arbitrary shell, SQL, filesystem or unrestricted network actions.

## Production security gate

Before production, complete rate limits, account recovery, secret/dependency scans, protected file storage, retention/deletion, TLS/headers, backup encryption, audit review, blind-hiring field tests, Copilot prompt-injection tests and a documented incident/revocation procedure.


## 2026-11-10 follow-up controls

The following implementation hardening is included in the follow-up authentication and resume-safety work:

- Logout returns HTTP 204 with an explicit \`Cache-Control: no-store\` response header after token-version revocation.
- The password-reset page captures the one-time token in component state and replaces the current URL without the query string before the user interacts with the form.
- The frontend response policy is \`Referrer-Policy: no-referrer\`, preventing reset-link query tokens from being propagated in Referer headers.
- The resume upload route resolves the authenticated user ID through the shared auth dependency. Scanned-page detection checks PDF image resources, image text blocks, content streams and vector drawings before bounded OCR.
- Login rate-limit tests use a syntactically valid but unknown email so validation does not short-circuit the authentication/rate-limit behavior.

These controls do not establish production readiness. The in-memory rate limiter remains process-local and must be paired with a shared gateway or distributed store for multi-worker deployments. Password-reset email delivery still requires environment-specific SMTP configuration and verification. OCR remains bounded and requires Tesseract on the runtime host; broad real-world extraction accuracy has not been independently measured. Production deployment, TLS, cloud storage, and existing-database migration adoption remain unapproved and unverified.
