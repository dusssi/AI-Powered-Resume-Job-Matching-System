# CareerMatch AI implementation backlog

**Reviewed:** 2026-11-11  
**Continuation:** PR #59, branch `test/browser-e2e-and-frontend-integration-2026-11-10`  
**Code validation baseline:** commit `7a90d38319fdb530e465c70dafb27fb151f72193`, CI run [#167](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42873129286).

This is a verification backlog, not a claim that every listed item is a code defect. Items marked BLOCKED require external evidence, owner decisions or an authorized environment. Do not mark an item PASS until its evidence is attached.

## Priority 0 — release blockers

| ID | Work item | Status | Required evidence / exit condition |
|---|---|---|---|
| DB-01 | Reconcile the populated legacy PostgreSQL database against current models and migration chain | BLOCKED | Authorized backup provenance, isolated restore, full schema comparison, data-integrity audit and reviewed migration/adoption plan |
| DB-02 | Rehearse the exact approved legacy adoption plan on a disposable restored copy | BLOCKED | Repeatable before/after schema and data invariants; no production or original database writes |
| OPS-01 | Run backend and frontend images together in isolated Docker Compose staging | NOT TESTED | Container startup, health checks, database connectivity, frontend-to-API proxy, auth smoke test, restart behavior and secret-safe logs |
| SEC-01 | Complete negative cross-user and cross-recruiter access review across all APIs, exports and files | PARTIAL | Existing backend tests cover recruiter role gates, owned-posting checks, foreign-posting rejection, resume-history/export ownership, blind-review redaction and recruiter privacy; complete route-by-route residual matrix and deployed storage checks |
| CONSENT-01 | Verify consent-required and revoked-consent recruiter flows | NOT TESTED | Automated and manual evidence that prohibited candidate data is not returned or actionable |
| RELEASE-01 | Complete owner-controlled manual acceptance | BLOCKED | Candidate and recruiter sign-off on the intended environment; no production deployment implied |

## Priority 1 — external integrations and product acceptance

| ID | Work item | Status | Required evidence / exit condition |
|---|---|---|---|
| AI-01 | Verify live Career Copilot provider integration | BLOCKED | Real configured provider credentials and a separately identified live integration test; mocked tests do not count |
| MAIL-01 | Verify real SMTP password-reset delivery | NOT TESTED | Controlled mailbox receipt, expiry, single-use and cooldown checks |
| JOB-01 | Verify live Adzuna integration | NOT TESTED | Configured provider credentials, request/response behavior, error and quota handling |
| OCR-01 | Validate extraction quality across a representative synthetic resume corpus | PARTIAL | Text PDF, scanned, mixed, rotated, multi-page, low-quality, empty, corrupt, large and Unicode cases with reviewed expected text |
| A11Y-01 | Complete keyboard, focus, semantic and screen-reader acceptance | NOT TESTED | Executed accessibility checks and recorded findings/fixes |
| UI-01 | Complete responsive acceptance at 1440, 1280, 768 and 390 CSS pixels | NOT TESTED | Screenshots or test evidence showing no overflow, overlap, clipping or unusable controls |
| PERF-01 | Measure API, query, embedding, OCR and dashboard performance | NOT TESTED | Reproducible workload, measured baseline and documented results; do not invent thresholds or metrics |

## Priority 2 — documentation and release hygiene

| ID | Work item | Status | Required evidence / exit condition |
|---|---|---|---|
| DOC-01 | Reconcile PRD v3/v4 and original PSM108 SOP requirements to code and tests | PARTIAL | Source documents located and every requirement assigned an evidence-backed status |
| DOC-02 | Maintain a requirement-to-code-to-test acceptance matrix | PARTIAL | Requirement ID, source, implementation path, endpoint, test, evidence, status and commit |
| DOC-03 | Keep security, deployment and test reports synchronized with current code | PARTIAL | Review date and tested commit recorded in each report |
| GH-01 | Review stacked PR ancestry and obtain owner merge authorization | BLOCKED | Explicit owner approval; preserve order #53 → #54 → #58 → #59 |

## Verified baseline

CI run #167 passed backend tests, frontend lint/tests/build, disposable PostgreSQL migration and read-only audits, dependency audit, backend/frontend image builds, and the synthetic Playwright candidate-to-recruiter happy path. This is strong automated evidence, but it does not close the independent gates above.

## Safety constraints

- Never reset, overwrite, truncate or migrate the existing populated database.
- Use disposable PostgreSQL instances for integration and migration rehearsal.
- Do not delete Docker volumes.
- Do not enable irreversible account/resume/application deletion without approved retention policy.
- Do not merge or deploy without explicit owner authorization.
- Do not skip failing tests or weaken assertions to obtain a green workflow.


## Greenhouse ATS integration — premium addendum scope

| ID | Work item | Status | Required evidence / exit condition |
|---|---|---|---|
| GH-01 | Greenhouse Harvest v3 OAuth client, trusted cursor pagination and read-only job/candidate/application sync | IMPLEMENTED — CURRENT BRANCH CI PENDING | Mocked client/API tests, unique external-ID mappings, sanitized sync-run audit, recruiter-only Integration Center; current branch CI must pass |
| GH-02 | Live Greenhouse authorization and read-scope verification | BLOCKED | Authorized OAuth client, Site Admin authorizing user and live sandbox sync for jobs, candidates and applications |
| GH-03 | Candidate-specific consent for Greenhouse export | NOT IMPLEMENTED | Separate application-scoped consent and append-only consent events; ordinary recruiter profile-sharing consent is not sufficient |
| GH-04 | Recruiter-confirmed export of approved resume/application to Greenhouse | NOT IMPLEMENTED | Explicit recruiter confirmation, approved resume version, mapped Greenhouse job, attachment upload and external write audit |
| GH-05 | Export idempotency and uncertain-outcome reconciliation | NOT IMPLEMENTED | Unique local-application export attempt, no blind POST retries, duplicate/existing-application handling and needs-reconciliation state |

The Greenhouse sync flow deliberately performs GET requests only. It does not import candidate names/emails/resumes and does not write to Greenhouse. See [Greenhouse Harvest v3 integration](../integrations/GREENHOUSE_HARVEST_V3.md).
