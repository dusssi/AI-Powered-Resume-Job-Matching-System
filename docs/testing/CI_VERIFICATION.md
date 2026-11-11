# CI verification record

**Review date:** 2026-11-11  
**Repository:** `dusssi/AI-Powered-Resume-Job-Matching-System`  
**Current PR #59 code-validation commit:** `7a90d38319fdb530e465c70dafb27fb151f72193`

## Latest full successful workflow

[GitHub Actions run #167](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42873129286) completed with conclusion **success**.

| Job | Result | Scope |
|---|---|---|
| Backend tests | PASS | Backend test suite on CI Python 3.12 with Tesseract and pinned spaCy model |
| Frontend lint, tests and build | PASS | ESLint, Vitest and Vite production build |
| PostgreSQL migration integration | PASS | Disposable PostgreSQL 16 migration chain, read-only schema audit/comparison and aggregate data-integrity audit |
| Dependency security audit | PASS | Backend pip-audit and frontend npm audit |
| Backend/frontend container builds | PASS | Both Dockerfiles built without publishing images |
| Browser E2E | PASS | Playwright Chromium candidate-to-recruiter workflow against disposable PostgreSQL |

The browser job applied the complete migration chain to the disposable `careermatch_e2e` database, started FastAPI and the production frontend preview, executed the browser workflow and completed artifact upload.

## Historical failures and fixes

| Run | Failure evidence | Follow-up |
|---|---|---|
| #157 | Login rate-limit test returned 422 due to invalid email fixture; scanned-PDF OCR fixture yielded no extractable text | Test email and OCR fixture corrected in subsequent changes |
| #158 | OCR integration fixture still failed; Resume AI Lab test expected numeric resume ID but received string | OCR fixture corrected in PR #58; numeric ID normalization in PR #59 |
| #160 | Resume evidence API received string `"7"` rather than numeric ID | Numeric conversion and regression test in PR #59 |
| #162 | Playwright runner was incompatible with Ubuntu 26.04 | Browser job pinned to Ubuntu 24.04 |
| #163–#165 | Browser text locators matched multiple visible elements | Locators/assertions made more specific |
| #166 | Earlier PR #59 head failed before final selector corrections | Superseded by successful run #167 |

## Important distinction

Run #167 verifies the PR #59 code head shown above. A later documentation-only update to the PR branch does not change the code tested by run #167. If code changes are added after that tested head, the affected checks must run again.

Docker image build success does not establish Docker Compose runtime behavior. The browser job uses the built frontend preview and a separately started FastAPI process, not a full Compose deployment.

## Reproduction commands

The workflow source is `.github/workflows/ci.yml`. Its principal commands include:

```bash
python -m pytest backend/tests -q
cd frontend && npm ci && npm run lint && npm test -- --passWithNoTests && npm run build
python backend/scripts/verify_saved_opportunities_postgres.py
python backend/scripts/audit_postgres_schema_readonly.py
python backend/scripts/compare_postgres_schemas_readonly.py
python backend/scripts/audit_postgres_data_integrity_readonly.py
python -m pytest tests/e2e -q
```

PostgreSQL commands require the explicit disposable test database variables defined in the workflow. Never substitute a populated user database, Supabase or production target.

## What this does not prove

- Legacy database compatibility or migration approval.
- Production deployment, TLS, domain routing or backup recovery.
- Docker Compose runtime health and inter-container communication.
- Live SMTP, Adzuna or Copilot provider behavior.
- Full negative authorization, consent-revocation or blind-hiring acceptance.
- Manual responsive, accessibility or performance acceptance.
- Penetration-test certification.
