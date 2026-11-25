# Project Completion Roadmap

## Immediate P0

1. Independently review and approve the live database reconciliation plan.
2. Create a fresh backup and isolated restore verification.
3. Decide whether JSON-to-JSONB conversion is approved.
4. Re-run live read-only status/plan and reconcile only in a maintenance window.

## P1

1. Verify live Adzuna resume-match workflow.
2. Run browser E2E candidate registration, upload, matching and application.
3. Run browser E2E recruiter login, job creation, application review and blind mode.

## P2

1. Verify live OpenRouter Copilot responses and tool-call accounting.
2. Verify live Sentence-BERT model download/cache behavior.
3. Add production provider health checks.

## P3/P4

1. Address npm picomatch/tinyglobby/Vite tooling advisories with a compatible
   tested dependency upgrade.
2. Add Dockerfiles if containerized backend/frontend images are required.
3. Run CI on a real branch/runner and verify PostgreSQL and frontend jobs.
4. Add production CORS origins and secret validation to deployment automation.
