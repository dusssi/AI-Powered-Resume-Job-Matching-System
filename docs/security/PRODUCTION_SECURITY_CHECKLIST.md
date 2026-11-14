# Production security acceptance checklist

**Reviewed:** 2026-11-11  
**Current source-level review:** [SECURITY_AUDIT.md](../SECURITY_AUDIT.md)  
**Status:** Not production-approved.

Only mark a control PASS after collecting evidence from the actual target environment.

## Identity and sessions

- [ ] Unique high-entropy production JWT signing secret/key injected from a secret manager.
- [ ] Token expiry, token-version invalidation, logout and password-reset revocation verified.
- [ ] Key rotation and compromised-session response documented and rehearsed.
- [ ] Public registration cannot create recruiter/admin roles.
- [ ] Recruiter/admin provisioning is restricted to audited operator access.
- [ ] Password reset uses real SMTP delivery, hashed single-use tokens, expiry and cooldown.
- [ ] No reset token appears in browser history, referrer headers or logs.

## Authorization and privacy

- [ ] Candidate-to-candidate resource isolation tested across APIs, exports and files.
- [ ] Recruiter-to-recruiter posting and applicant isolation tested.
- [ ] Consent defaults off, is application-scoped, auditable and revocable.
- [ ] Missing/revoked consent blocks restricted recruiter profile access.
- [ ] Blind-hiring routes, search results, errors, exports and labels are redacted.
- [ ] Approved resume-version requirement is enforced for application and export.
- [ ] Candidate private notes and follow-up metadata are not exposed to recruiters.

## API and abuse controls

- [ ] Exact production CORS origins configured.
- [ ] TLS termination and secure transport verified.
- [ ] CSP, HSTS, Referrer-Policy and other security headers reviewed on deployed origin.
- [ ] Shared rate limiting configured at gateway/WAF or Redis for multi-worker deployments.
- [ ] Upload size, file signature, page, character and OCR limits configured.
- [ ] Copilot tools remain allowlisted, schema-validated, read-only and server-authorized.
- [ ] Prompt-injection tests cover hostile resume/job content and provider output.

## Data and infrastructure

- [ ] Resume files stored privately with authenticated access and non-public object paths.
- [ ] Database credentials are least-privilege and not embedded in images.
- [ ] Production secrets are not present in source, frontend bundles, build args or logs.
- [ ] Backups are encrypted, access-controlled and restore-tested.
- [ ] Existing database schema/data adoption has a reviewed, rehearsed and approved runbook.
- [ ] Retention, export, deactivation, deletion and backup-expiry policy is approved.
- [ ] No irreversible deletion is enabled without approved policy.
- [ ] Audit and operational logs redact tokens, resume contents and sensitive personal data.
- [ ] Monitoring, alerting and incident response are configured.

## Supply chain and operations

- [ ] Backend and frontend dependency audits rerun on the release commit.
- [ ] Container images built from reviewed source and scanned.
- [ ] Runtime containers use non-root users where supported.
- [ ] Health checks, restart behavior and resource limits verified.
- [ ] Docker Compose or target orchestration smoke tests pass.
- [ ] Deployment environment has protected approvals and rollback/recovery procedure.
- [ ] Independent security assessment completed if required by the deployment risk profile.

## Current known state

CI run #167 passed the dependency audit and both image builds, but those results do not check every item above. Process-local rate limits are insufficient for multi-worker production. Legacy database adoption, production hosting, file-storage lifecycle, TLS/headers, live SMTP and external security assessment remain unverified or blocked.

**Release rule:** Any unchecked mandatory control is a release blocker. A successful GitHub Actions workflow alone does not satisfy this checklist.
