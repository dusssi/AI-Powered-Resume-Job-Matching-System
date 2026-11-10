# Password recovery and session revocation

CareerMatch AI supports password recovery through a one-time email link. The backend intentionally fails closed when SMTP delivery is not configured; it does not print reset tokens to logs or return them in API responses.

## Required server configuration

Configure these environment variables through the deployment secret manager:

- `EMAIL_SMTP_HOST`: SMTP server hostname.
- `EMAIL_SMTP_PORT`: SMTP port (587 is the default).
- `EMAIL_SMTP_USERNAME`: SMTP account username.
- `EMAIL_SMTP_PASSWORD`: SMTP account password or app password.
- `EMAIL_FROM_ADDRESS`: verified sender address.
- `FRONTEND_BASE_URL`: public frontend origin; HTTPS is required outside localhost.
- `EMAIL_SMTP_STARTTLS`: defaults to `true`; use for a STARTTLS SMTP connection.
- `EMAIL_SMTP_SSL`: defaults to `false`; set to `true` only when the provider requires implicit TLS.

Do not enable both SMTP SSL and STARTTLS. Do not commit real credentials, reset links, or tokens. Ensure email provider and reverse-proxy logs do not capture query-string reset tokens.

## Flow and safety properties

1. The request endpoint returns the same accepted response for known and unknown email addresses.
2. The API does not return a reset token. It sends the raw token only to the configured recipient.
3. Only a SHA-256 token hash is stored in PostgreSQL.
4. Tokens expire after 30 minutes and can be used once.
5. A per-account 60-second cooldown reduces repeated email delivery.
6. Successful password reset increments the account's `token_version`, revoking previously issued access tokens.
7. The authenticated logout endpoint also increments `token_version`; it revokes all sessions for that account, not just the current browser.

## Database migration

The fresh-database migration chain includes `20261117_auth_security_lifecycle.sql`, which adds `users.token_version` and `password_reset_tokens`.

Do not apply the fresh-database migration chain to a populated database with missing migration history. Existing database adoption remains a separately reviewed process requiring a restored copy, schema comparison, rehearsal and explicit approval.

## Local development

Without SMTP variables, the request endpoint returns HTTP 503 with a configuration message. This is intentional: the UI must not claim an email was sent when delivery is unavailable. Automated tests mock the delivery boundary and verify token storage, expiry/use semantics and session revocation without sending real email.

## Authentication request throttling

The API applies process-local sliding-window limits by client address:

- Login: 10 attempts per 5 minutes.
- Registration: 5 attempts per hour.
- Password-reset requests: 5 attempts per 15 minutes, plus the 60-second per-account email cooldown.
- Resume uploads: 10 attempts per hour.
- Copilot chat: 20 requests per minute.
- Copilot read-only tool execution: 30 requests per minute.

The response is HTTP 429 with a `Retry-After` header when a window is exceeded. This limiter protects a single application process. Multi-worker or horizontally scaled production deployments must also configure a shared Redis/API-gateway/WAF rate limit; do not treat the in-memory limiter as a distributed security boundary. Configure proxy-header trust narrowly so client addresses cannot be spoofed by arbitrary forwarded headers.
