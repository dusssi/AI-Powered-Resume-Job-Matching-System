# CareerMatch AI security audit — current implementation snapshot

**Reviewed:** 2026-11-11  
**Implementation baseline:** PR #59 branch `test/browser-e2e-and-frontend-integration-2026-11-10`  
**Automated evidence:** [CI run #167](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42873129286), code head `7a90d38319fdb530e465c70dafb27fb151f72193`.

## Scope and limits

This is a source/documentation-level security status update based on the current PR descriptions, implementation documentation, CI workflow and passing automated checks. It is **not** a penetration test, DAST assessment, external security audit, production certification or proof that every route has been reviewed. The historical review in `docs/SECURITY_REVIEW.md` predates the latest auth and reset implementation and must not be treated as current status without revalidation.

## Controls currently documented in the implementation

- Passwords are hashed with Argon2; current user identity and role are resolved server-side.
- Public registration creates candidate accounts; recruiter/admin provisioning is a separate operator workflow.
- Resume, resume-version, profile, application and Copilot access is intended to be owner-scoped.
- Resume versions require explicit candidate approval before use in applications or export.
- Candidate evidence review is revision-aware; unresolved conflicts require explicit handling.
- Recruiter discovery is scoped to eligible applicants for owned postings. Blind-review responses apply identity masking in reviewed routes.
- Candidate profile sharing is explicit and application-scoped; consent changes are persisted as audit events. Blind mode takes precedence over profile sharing in documented recruiter flows.
- Copilot tools are allowlisted, schema-validated, bounded and read-only; actor identity is server-derived.
- Password reset uses single-use hashed tokens, a 30-minute expiry and per-account cooldown. SMTP is an integration boundary; live delivery still requires environment verification.
- JWT token-version checks support session invalidation after logout and successful password reset.
- Process-local sliding-window rate limits cover registration, login, password reset, resume upload and Copilot requests.
- Logout responses preserve `Cache-Control: no-store`; password-reset frontend handling removes the token from browser URL/history and uses `Referrer-Policy: no-referrer`.
- PostgreSQL migration execution is explicit, checksum-tracked and guarded against accidental use on an untracked populated schema.
- Read-only PostgreSQL schema and aggregate data-integrity audit utilities are present.
- Run #167 passed the dependency security audit and automated backend/frontend/DB/browser checks.

## Residual risks and required actions

| Area | Current status | Required action |
|---|---|---|
| Distributed rate limiting | PARTIAL | Current limits are process-local. Add shared gateway/WAF or Redis-backed limits before multi-worker production. |
| JWT lifecycle | PARTIAL | Confirm token lifetime, key rotation, refresh/revocation policy, compromise response and secret rotation operationally. |
| Password recovery | PARTIAL | Test real SMTP delivery, reset-link expiry/single-use/cooldown and mailbox handling in a controlled environment. |
| Resume file storage | UNVERIFIED | Verify private storage, path isolation, access permissions, malware/content handling, backup encryption, retention and deletion propagation. |
| Candidate ownership | PARTIAL | Preserve and expand negative cross-candidate and cross-recruiter tests across every route, export and error path. |
| Consent and blind hiring | PARTIAL | Verify consent missing/revoked, all blind/non-blind response fields, search, exports and status transitions with negative tests. |
| Copilot prompt injection | PARTIAL | Keep read-only allowlisted tools; test malicious resume/job instructions, output sanitization, provider errors and resource limits. |
| Secrets and logging | UNVERIFIED | Scan repository history and CI artifacts; verify deployment secret store and ensure no tokens, resume text or credentials enter logs. |
| Web protections | UNVERIFIED | Verify production TLS, exact CORS origins, CSP, HSTS, cookie/token storage and XSS defenses in the actual hosting environment. |
| Database and backups | BLOCKED | Legacy restored database is documented NOT READY for migration. Complete authorized restore, integrity checks, adoption rehearsal and recovery rehearsal before any change. |
| Retention/deletion | BLOCKED | Obtain approved retention, deletion, backup and recruiter-posting ownership policy before irreversible behavior. |
| External assessment | NOT TESTED | No penetration test or independent security certification is claimed. |

## Required negative security tests

Keep concrete automated tests for:
- Unauthenticated and invalid/expired session requests.
- Candidate-to-candidate resume, evidence, export and application access.
- Recruiter-to-unowned-posting and cross-recruiter applicant access.
- Candidate-to-recruiter role escalation and public privileged registration.
- Missing/revoked consent and blind-review field redaction.
- Unapproved resume version submission/export.
- Invalid, oversized, corrupt and unsupported uploads.
- Password-reset token reuse, expiry and cooldown.
- Copilot unknown tools, invalid arguments, actor spoofing and write attempts.

The successful Playwright workflow in run #167 covers a synthetic candidate/recruiter happy path. It does not by itself prove the complete negative security matrix above.

## Non-negotiable product safeguards

- Never fabricate candidate facts or credentials.
- Never overwrite the original uploaded resume.
- Never silently approve a resume version.
- Never automatically submit applications to external employers.
- Never expose another candidate's private data.
- Never use match scores as automatic hiring/rejection decisions.
- Never expose recruiter provisioning as public registration.
- Never grant Copilot unrestricted shell, SQL, filesystem or network access.

## Release decision

**Security release gate: PARTIAL / NOT RELEASE READY.** Automated dependency audit and selected security regressions pass, but production security configuration, storage lifecycle, distributed rate limiting, complete negative authorization/consent review, live provider handling and independent assessment remain open.


## Greenhouse integration security boundary (feature branch)

- OAuth client ID/secret and access tokens are server-side only.
- Read-only sync uses trusted Harvest v3 cursor pagination with bounded pages/items.
- Public/live/non-internal job posts only are imported; description HTML is converted to bounded plain text.
- Candidate sync persists external IDs only; application sync persists IDs/status metadata only.
- Recruiter role is required for all integration routes.
- External writes are disabled. Candidate export requires application-specific candidate consent, recruiter confirmation, approved resume attachment handling and idempotent reconciliation before it can be enabled.
- Live OAuth/scope configuration and independent provider security verification remain untested until authorized credentials are supplied.
