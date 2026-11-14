# Browser E2E test report

**Review date:** 2026-11-11  
**Test:** `tests/e2e/test_careermatch_browser.py`  
**Workflow:** [CI run #167](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42873129286)  
**Code-tested commit:** `7a90d38319fdb530e465c70dafb27fb151f72193`  
**Result:** PASS for the implemented synthetic happy-path scenario.

## Environment

- GitHub Actions runner: Ubuntu 24.04.
- Browser: Playwright Chromium, pinned Playwright 1.56.0 in workflow.
- Database: disposable PostgreSQL 16 service, database `careermatch_e2e`.
- API: FastAPI started in the workflow against the disposable database.
- Frontend: production Vite build served using the preview server.
- Test identities: generated synthetic administrator, recruiter and candidate.
- Resume: generated synthetic PDF.
- Live SMTP, Adzuna and Copilot provider credentials are not required by this test.

## Executed scenario

1. Register synthetic admin, recruiter and candidate accounts.
2. Provision admin and recruiter roles through the audited role-provisioning command.
3. Create a recruiter-owned job posting through the API.
4. Log in as candidate in a browser.
5. Upload a generated PDF resume.
6. Review extracted resume facts through the authenticated evidence API.
7. Open Resume AI Lab and verify resume-list response normalization.
8. Generate, save and approve a job-targeted immutable resume version.
9. Submit an application through the candidate workflow.
10. Log in as recruiter in a separate browser context.
11. Open the job's Applications tab and move the application to Interview.
12. Refresh the candidate tracker and verify the updated status.

The browser E2E job completed successfully in run #167, including disposable database migration, API startup, frontend readiness, Playwright execution and artifact-upload step.

## Result interpretation

**PASS:** The specific end-to-end happy path above passed on the tested commit.

**Not established by this test:**
- Cross-candidate and cross-recruiter negative authorization matrix.
- Consent revocation and all blind-hiring edge cases.
- Invalid upload, corrupt/large document and network failure matrix.
- Full resume-version immutability under concurrent or malicious requests.
- Real SMTP delivery or reset-link receipt.
- Live Adzuna or Copilot provider behavior.
- Production hosting, TLS, domain routing or cloud storage.
- Docker Compose runtime and restart behavior.
- Manual responsive and accessibility acceptance.

These remain separate backlog items. Do not interpret one passing browser journey as full product acceptance.

## Reproduction

Follow [Browser end-to-end testing](../BROWSER_E2E_TESTING.md). Use a new disposable PostgreSQL database only. Never point the workflow at the populated project database, Supabase or production.
