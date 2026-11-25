# Project Security Audit

**Status:** No confirmed critical application vulnerability remains unresolved
in the reviewed code. Live external and infrastructure verification remains
required.

## Authentication and authorization

- Password hashing: Argon2 through `pwdlib.PasswordHash.recommended`.
- JWT: HS256 through `PyJWT`, 60-minute expiry.
- Authoritative role: re-read from the database for every guarded request.
- Candidate/recruiter route separation: candidate and recruiter dependencies
  used across protected routers.
- Login and registration: process-local sliding-window throttling added.
- IDOR: resume, profile, skill-gap, application and Copilot ownership checks
  are enforced in the tested workflows.

## Secrets and configuration

- Database URL and JWT/provider credentials are environment-based.
- `.env` remains untracked as designed.
- Job-provider credentials are excluded from provider request exception logs.
- CORS origins are environment-configurable; localhost remains the default.

## Upload and data handling

- Resume uploads are candidate-only and capped at 5 MB.
- Uploaded filenames are UUID-based; client filenames are display-only.
- PDF magic and DOCX archive bounds are validated.
- Failed uploads remove the written file.
- Recruiter blind-hiring responses mask direct identifiers and raw resume text.

## Dependency findings

- Python: `pip-audit` reports no known vulnerabilities after replacing
  `python-jose`/`ecdsa` with `PyJWT`.
- npm: 4 high ReDoS advisories in the picomatch/fdir/tinyglobby/Vite chain.
  The reported automatic fix proposes a breaking Vite downgrade; it was not
  applied without compatibility verification.

## Remaining security verification

- Deploy behind TLS and verify production CORS.
- Use a long random JWT secret; never use the example value.
- Run authentication throttling behind a multi-process load balancer (the
  current limiter is process-local).
- Add a production dependency scan to CI.
- Perform production penetration testing and live provider secret checks.
