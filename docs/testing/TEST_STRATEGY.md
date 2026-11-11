# CareerMatch AI test strategy

**Reviewed:** 2026-11-11  
**CI baseline:** [Run #167](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42873129286), code head `7a90d38319fdb530e465c70dafb27fb151f72193`.

## Testing principles

1. Test behavior at the narrowest useful layer, then verify integration across boundaries.
2. Keep unit tests deterministic and isolated from external providers.
3. Use disposable PostgreSQL databases for migration and browser integration.
4. Preserve real assertions; do not skip failing tests or weaken expected outcomes.
5. Separate mocked provider tests from live provider integration.
6. Treat a green workflow as evidence for that workflow's scope and commit only.
7. Never run destructive test setup against the populated project database, Supabase or production.

## Test layers

| Layer | Target | Evidence |
|---|---|---|
| Backend unit/API | FastAPI routes, services, schemas, auth and business rules | `backend/tests`, CI Backend tests job |
| Frontend unit/component | React pages, components, state and API contracts | Vitest suite under `frontend/src`, CI Frontend job |
| Database integration | Ordered migrations, constraints, schema audit and data-integrity audit | `backend/scripts/verify_saved_opportunities_postgres.py` and read-only audit scripts |
| Browser E2E | Candidate upload/review/version/application and recruiter status update | `tests/e2e/test_careermatch_browser.py` |
| Build/security | Vite production build, container image builds and dependency audit | `.github/workflows/ci.yml` |
| Manual acceptance | Responsive behavior, accessibility, live integrations, staging and product review | Separate owner/operator evidence; not inferred from automated CI |

## Current CI commands

The workflow uses Python 3.12 and Node.js 22.22.2. Principal commands:

```bash
python -m pytest backend/tests -q
cd frontend
npm ci
npm run lint
npm test -- --passWithNoTests
npm run build
```

The PostgreSQL job uses a disposable PostgreSQL 16 service and explicitly named test database. It applies the intended fresh-database chain, then runs read-only schema and aggregate integrity checks. The browser job provisions a separate disposable PostgreSQL database, applies migrations, starts FastAPI and a production frontend preview, then runs Playwright Chromium.

## Required negative and boundary coverage

Maintain or add automated tests for:

- Invalid, expired and revoked sessions.
- Candidate-to-candidate resource isolation.
- Recruiter-to-recruiter posting and applicant isolation.
- Resume export ownership and approved-version constraints.
- Consent-required and revoked-consent behavior.
- Blind-hiring redaction of candidate identifiers and authored labels.
- Duplicate applications and invalid status transitions.
- Invalid, corrupt, oversized and unsupported resume uploads.
- Password-reset single-use, expiry and cooldown.
- Copilot tool allowlisting, server-derived identity and read-only execution.

Existing backend tests may cover some of these cases. Each must be traced to a concrete test and latest passing run before being marked PASS in the acceptance register.

## External integration tests

Keep live tests separate and opt-in for:
- SMTP delivery.
- Adzuna requests.
- Career Copilot provider requests.

Never fabricate credentials. A mocked provider test verifies adapter logic, not provider availability.

## Current verified result

Run #167 passed backend, frontend, PostgreSQL integration/audits, dependency audit, both container image builds and one browser happy-path workflow. It does not establish every negative scenario, live provider behavior, staging Compose runtime, accessibility, responsive acceptance or performance.

## Test data safety

- Use generated synthetic accounts and documents.
- Use unique test identities.
- Use disposable databases with explicit expected database names.
- Do not clean up by deleting or resetting a shared database.
- Do not log secrets, resume contents or private candidate information.
