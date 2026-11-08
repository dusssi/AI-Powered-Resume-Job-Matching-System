# Security audit

**Scope:** source-level review of the implementation branch and its tests. This is not a penetration test, DAST, dependency scan or production certification.

## Controls observed

- Passwords use Argon2 hashing. JWTs are checked by the backend and current user/role are resolved from database state.
- Public registration creates candidate accounts. Recruiter provisioning is a separate operator CLI and must remain restricted.
- Resume, resume-version, profile, application and conversation data are scoped to the authenticated owner.
- Applying requires an explicitly approved resume version for the exact job target. Exports require approval.
- Recruiter discovery is limited to eligible applications for an owned posting. Blind-review APIs mask identity and withhold submitted resume content in the reviewed routes.
- Copilot tool names/arguments are allowlisted and schema-validated, actor identity is server-derived, and tools are bounded/read-only.
- Sensitive responses use `Cache-Control: no-store` in reviewed API routes. PostgreSQL migration checksums detect edits to applied migrations.

## Risks that remain open or unverified

| Area | Status and next action |
|---|---|
| Rate limiting | Not found; add bounded auth/upload/provider limits with a production-appropriate shared store before deployment. |
| Account recovery | No complete password reset/email verification flow; design single-use expiring recovery with rate limits and audit first. |
| JWT lifecycle | Expiration exists; revocation, refresh and key rotation policy remains open. |
| Resume storage | Uploads are locally stored; verify private access, retention, deletion, backup encryption and deployment storage policy. |
| Prompt injection | Resume/job text is untrusted and tools are bounded; expand adversarial tests and sanitize provider output. |
| Blind hiring | Reviewed routes mask identity; test every response, search, error and export path across blind/non-blind postings. |
| Secrets and logs | `.env` is ignored; history/log scan and production secret-store review are unverified. Never put secrets in frontend variables. |
| Dependencies | `backend/requirements.txt` uses `PyJWT>=2.15.1,<3.0`; `python-jose` and its transitive `ecdsa` dependency are removed. `python -m pip_audit -r backend/requirements.txt` completed with `No known vulnerabilities found`. Recheck GitHub Actions after the follow-up commit. |
| Web protections | Production TLS, CSP/HSTS, exact deployed CORS origins and XSS review remain unverified. |
| Database | Existing database adoption, backup restore and production access controls are unverified. |

## Required security tests

Current API tests cover roles, ownership, invalid versions, approval and recruiter privacy paths. The release suite should retain checks for unauthenticated requests, cross-candidate resume/application access, candidate-to-recruiter escalation, recruiter-to-unowned-posting access, unapproved resume submission/export, malformed upload rejection and invalid Copilot tool calls. Full browser E2E and production security checks are not yet complete.

Never automatically submit employer applications, fabricate resume claims, silently approve versions, expose another candidate's private data, or make automated hiring/rejection decisions.
