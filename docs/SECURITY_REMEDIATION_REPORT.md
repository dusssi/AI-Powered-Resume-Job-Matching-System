# Security remediation — 2026-11-22

## Implemented

- Resume approval requires a present, strict boolean `true`. False, null, strings and numbers fail validation without mutating the draft. The UI requests explicit confirmation; unsupported statements remain blocked.
- Login, registration and Copilot use atomic database counters shared across processes. Login adds an account-specific limit across client addresses. Keys are HMAC digests, expired counters are cleaned up, and storage failure returns 503. Trusted proxy configuration remains an operator responsibility.
- New browser logins use `/auth/session`, an opaque HttpOnly session cookie and a session-bound CSRF token. Server-side session hashes support expiry and logout revocation. Secure cookies default on; SameSite=Lax and origin validation protect unsafe requests. CSRF checks cover cookie-authenticated writes including logout.
- Frontend stores only `cookie-session`, a non-secret restoration marker, for new logins. Every API service and binary export uses the cookie/CSRF transport. Same-origin hosting is required.
- `/auth/login` remains a bearer API for compatibility. Preexisting browser bearer sessions continue until expiry or next login; these legacy tokens are not individually revocable. JWTs must now contain both subject and expiration.
- Recruiter registration requires a signed invitation bound to the normalized email, with a separate JWT audience and expiry. No existing role is changed. The administrator utility writes invitations to an exclusively created file and never prints them.

## Invitation operations

Run `python -m backend.scripts.invite_recruiter --email recruiter@example.com --output <private-path>` in a trusted backend environment. Invitations expire after 24 hours. Secure the output path with user-only filesystem permissions, transfer privately, and remove it after use. Do not commit it. Unique account email prevents duplicate registration; deleted-account/reissue policy and per-invitation early revocation remain operational limitations.

## Migration and rollback

The shared-limit and browser-session tables are additive migrations. Published baseline SQL is unchanged. The baseline generator excludes tables introduced by these later migrations. Existing-schema reconciliation applies the new migrations and records their checksums. Do not run reconciliation against a user-owned database without explicit approval and a verified backup.

Roll back application code before considering schema removal; retain the added tables during rollback. Rolling back cookie support signs browser users out. Do not weaken CSRF, role or ownership checks as a workaround.

## Verification and remaining risk

See [exact test evidence](END_TO_END_TEST_RESULTS.md). Production TLS, trusted proxies, host routing, secure cookie behavior behind the actual proxy, penetration testing and full browser coverage are not verified. Bearer compatibility is deliberately retained and its retirement needs a deployment migration plan. No complete security clearance is claimed.
