# Production readiness — NOT READY

## Continuation ? 2026-11-23

Resume AI requests now use owner authorization, no-store responses, shared rate limits, bounded payloads, provider timeouts, safe errors and source validation. Focused backend: 38 passed; full frontend: 305 passed; Chromium: eight passed; lint/build passed. Browser coverage now includes recruiter tablet accessibility. Prior PostgreSQL and dependency-audit evidence below was not rerun; no schema or dependency changes were introduced.

An opt-in live AI browser test uses `E2E_LIVE_AI=1` with only model credentials and a fresh synthetic SQLite fixture. Ordinary CI leaves provider credentials disabled. Never use real candidate data in these external smoke tests.

## Phase 2 verification — 2026-11-23

- [x] Learning catalog, independent cost filters, personalization, persistent roadmap and ownership regressions.
- [x] Edited resume PDF, evidence controls and immutable approved export regressions.
- [x] Seven Chromium journeys, including mobile/reduced motion and recruiter application review.
- [x] Automated WCAG A/AA scans on seven candidate page states; contrast failures corrected.
- [x] Isolated PostgreSQL included in the 641-test backend pass; container stopped afterward.
- [x] Route splitting: main JS 302.03 kB; oversized-chunk warning eliminated.
- [x] Node and Python requirements audits report no known vulnerabilities.
- [x] Live Copilot tool grounding checked with synthetic data and a disposable database.

Exact scopes and follow-up tests are in [test results](END_TO_END_TEST_RESULTS.md). These checks do not authorize deployment or close operational gates below.

## Reproducible preparation

1. Install Python 3.12; create a virtual environment and install `backend/requirements.txt` and `backend/requirements-dev.txt`. Install the spaCy English model. Run `npm.cmd ci` in the frontend.
2. Provision a **new isolated PostgreSQL 16 test instance**. Set `POSTGRES_TEST_URL` to that instance and run the schema tests. Never point this variable at a user database: tests create and remove disposable databases.
3. For a fresh deployment database, inspect `python -m backend.scripts.migrate --status` and `--plan`; apply the reviewed migration set through the existing migration guide. Existing databases require a separately approved backup, restore rehearsal and reconciliation plan. Do not use schema-autocreation or validation bypasses.
4. Configure a strong JWT signing secret and backend-only provider credentials. Set `SESSION_COOKIE_SECURE=true`, exact `CORS_ALLOW_ORIGINS`, and the intended database URL. Do not expose secrets through Vite variables.
5. Serve the frontend and `/api` on **one HTTPS origin**, strip `/api` at the reverse proxy, and forward only trusted proxy headers to Uvicorn. Serve frontend history routes through the SPA entry point. Cross-origin cookie hosting is not supported by this implementation.
6. Run backend tests, frontend tests/lint/build, dependency scans and browser tests. Browser setup: `npx.cmd playwright install chromium`, then `npm.cmd run test:e2e` from the frontend. The harness creates fresh local fixture data and starts its own API/UI servers; ports 8018 and 5178 must be free.
7. Configure logs without credentials or resume text, database backups and restore drills, error monitoring, process supervision, provider timeouts and connection-pool limits appropriate to the deployment.
8. Verify actual TLS cookies, CSRF, session restoration, logout, recruiter invitation issuance, model availability, provider failures and all candidate/recruiter/Copilot workflows in staging.

## Release gates still open

- [ ] Complete browser journey coverage, including uploads, matching, ATS, skill gaps, recruiter application review and Copilot grounded answers.
- [ ] Complete live-provider integration: Adzuna/OpenRouter/embedding smoke evidence exists, but full matching-to-application coverage and Greenhouse credentials remain outstanding.
- [ ] Production HTTPS/proxy/cookie and host configuration validation.
- [ ] Production database approval, backup and recovery rehearsal.
- [ ] Manual accessibility and mobile/tablet review across every workflow/state; automated candidate scans and learning mobile checks pass.
- [ ] Load/performance evaluation; route splitting is complete (main JS 302.03 kB).
- [ ] Operational health/readiness and monitoring acceptance.
- [ ] Legacy bearer retirement/revocation and invitation early-revocation policy.

No deployment, push or merge was performed. These are preparation instructions, not evidence of a deployed system.


## Local-running continuation

Implemented `/health` (process liveness) and `/ready` (database query; sanitized 503 and no-store). Two health tests passed. Original configured database remains untouched because schema drift was detected; all nine existing migrations succeeded against a new local development PostgreSQL database. Live registration/authentication/upload/matching were verified there. Dependency audits were rerun successfully. Standard Chromium passed eight journeys including automated accessibility scans. These checks do not close staging TLS, backups/restore, production migration approval, manual accessibility or load-test gates.

Not implemented: unrestricted semantic resume synthesis and complete bespoke redesign of every page. Implemented but incompletely verified: full provider-to-employer application flow and all profile/ATS/Copilot states within one continuous candidate journey. External operational blockers: staging/production infrastructure and release authorization. See the latest test report for live-AI reliability results.


## Current local verification - 2026-11-24

- Full backend suite: 699 passed, including 11 isolated PostgreSQL tests. Existing development data was not used as a destructive test target.
- Full frontend suite: 315 passed. Lint and production build passed. Main JavaScript is 303.94 kB / 93.06 kB gzip; this is a bundle measurement, not a load-test result.
- Node audit (including development dependencies): zero known vulnerabilities. Python runtime requirements audit: no known vulnerabilities. CI now runs both audits; hosted CI has not been triggered.
- CI YAML parses locally. No push, commit, merge or deployment occurred.
- Studio and AI regression details, including final browser reruns, are recorded in END_TO_END_TEST_RESULTS.md.
- Local frontend, backend readiness and API docs returned HTTP 200. PostgreSQL remains in the existing loopback-only development container, with existing records preserved.

Production remains NOT READY. Operational gates still require staging HTTPS/proxy/cookie verification, approved production database/backup/restore procedures, monitored load tests and manual assistive-technology review. Greenhouse/employer-side application integration is not verified. Product limitations remain: unrestricted semantic rewriting, full personal-details editing inside the studio, design-setting history, multilingual font coverage and independent Word/LibreOffice visual parity. These are product gaps, not external authorization blockers.


## Resume-only continuation - 2026-11-24

- Full backend regression: 706 passed, including configured PostgreSQL integration; 439 existing datetime deprecation warnings. A subsequent six-test requirements run passed after adding hidden-content coverage protection.
- Frontend: 320 passed across 50 files; lint and production build passed after correcting the newly added component/tests.
- Standard Chromium: 10 passed; one opt-in live test skipped in the standard command. A separate enabled live-provider run passed.
- No migration, reset, commit, push, merge or deployment in this continuation. Persistent development database remains isolated from original database records.
- Production remains NOT READY. Full semantic resume generation, complete JD intelligence, structurally distinct multi-column rendering, visual DOCX application checks, hosted CI/staging, backup restoration, load testing and manual assistive-technology validation are not complete.

See the latest [test results](END_TO_END_TEST_RESULTS.md) for final repeated browser and audit outcomes; do not substitute these counts for those later outcomes.
