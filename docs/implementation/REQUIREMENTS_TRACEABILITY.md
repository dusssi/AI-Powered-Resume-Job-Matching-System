# CareerMatch AI — current requirements traceability

**Review date:** 2026-11-11  
**Feature branch:** `feat/greenhouse-harvest-v3-sync-export-2026-11-11`  
**Base:** PR #59 candidate/recruiter integration branch  
**Source requirements:** Original PSM108 Product Requirements Document (FR-01–FR-20), PRD v3 addendum, PRD v4 and the premium career-platform addendum.

## Status definitions

- **Implemented and verified:** Source implementation and relevant automated tests have passed on a recorded CI run.
- **Partially implemented:** Core behavior exists, but an acceptance element, data source, manual review or environment gate remains.
- **Implemented but unverified:** Code exists, but current-branch CI, live provider credentials or environment acceptance has not passed.
- **Missing:** Required capability is not implemented.
- **Blocked:** Work cannot be safely verified without owner authorization, target environment, credentials or a policy decision.

This matrix does not convert mocked tests into live-provider proof. It also does not treat a fresh disposable database as evidence that the legacy populated database is safe to migrate.

## Requirement matrix

| ID | Requirement | Status | Current implementation evidence | Remaining gap |
|---|---|---|---|---|
| PSM108-FR-01 | Authentication | **Implemented and verified** | Argon2/JWT authentication, logout/session invalidation, password-reset token tests; backend suite run #185. | Live SMTP delivery and production key lifecycle remain unverified. |
| PSM108-FR-02 | Role-based access | **Implemented and verified** | Server-side role resolution, recruiter route gates, candidate/recruiter API authorization tests; run #185. | Complete production route-by-route authorization review remains separate. |
| PSM108-FR-03 | Resume upload | **Partially implemented** | PDF type/size/page limits, upload flow, scanned-PDF OCR smoke test. | Representative corrupt/large/rotated/mixed-format corpus and malware scanning are not complete. |
| PSM108-FR-04 | Resume parsing | **Partially implemented** | PyMuPDF extraction, Tesseract OCR, spaCy skill/fact extraction and candidate evidence review. | Extraction accuracy across a representative corpus is not measured; uncertainty still needs manual review. |
| PSM108-FR-05 | Candidate profile | **Implemented and verified** | Profile CRUD, education/experience/skills/certifications and frontend/backend tests; run #185. | Manual product acceptance remains. |
| PSM108-FR-06 | Job discovery | **Implemented but unverified** | Adzuna adapter and normalized job discovery paths exist. | Live credentials, quota/error behavior and provider freshness are not verified. |
| PSM108-FR-07 | Job matching | **Implemented and verified** | Locked 70% semantic + 30% skill compatibility formula and ranking tests. | Live provider corpus and production-scale relevance evaluation remain. |
| PSM108-FR-08 | Match explanation | **Implemented and verified** | Match evidence and matched/missing skill explanations are covered by backend/frontend tests. | Human review of explanation quality on real, consented data remains. |
| PSM108-FR-09 | Skill-gap analysis | **Implemented and verified** | Selected-job snapshot analysis, profile-skill preference, resume fallback, matched/missing/underrepresented outputs and regression tests. | Live learning-provider quality is not guaranteed. |
| PSM108-FR-10 | Course/certification recommendations | **Partially implemented** | Curated catalogue of official documentation and selected course resources; learning recommendation tests. | Catalogue is mostly documentation rather than courses/certifications; URL freshness and outcomes are not live-verified. |
| PSM108-FR-11 | Learning action/progress | **Implemented and verified** | Persisted learning items, status/progress actions and API/UI tests. | No external course completion provider is integrated. |
| PSM108-FR-12 | Recruiter dashboard | **Implemented and verified** | Recruiter workspace, owned postings, applicant review and frontend/backend tests. | Manual acceptance on realistic recruiter data remains. |
| PSM108-FR-13 | Shortlisting | **Implemented and verified** | Recruiter-owned shortlist/status persistence and authorization tests. | Manual acceptance remains. |
| PSM108-FR-14 | Blind-hiring view | **Implemented and verified** | Backend tests cover masked identifiers, redacted authored labels, raw resume withholding and blind directory behavior. | Full browser/manual review of every export/search/error surface remains. |
| PSM108-FR-15 | Explainable candidate ranking | **Implemented and verified** | Ranking explanation and evidence tests; human review remains the decision-maker. | Fairness/bias evaluation on a representative dataset is not complete. |
| PSM108-FR-16 | Search and filters | **Implemented and verified** | Recruiter candidate search/filter tests and frontend interaction tests. | Manual empty/error-state acceptance remains. |
| PSM108-FR-17 | Dashboard status | **Partially implemented** | Candidate/recruiter dashboards use persisted application, profile and activity records. | Full real-world KPI validation and manual acceptance remain. |
| PSM108-FR-18 | Error handling | **Partially implemented** | API validation, sanitized provider errors, frontend loading/empty/error states and tests. | Network outage, provider outage and recovery behavior are not exhaustively verified across every screen. |
| PSM108-FR-19 | Persistence | **Partially implemented** | PostgreSQL migrations, constraints, read-only schema/data audits and disposable CI integration pass. | Legacy populated database adoption and restore/recovery rehearsal remain blocked. |
| PSM108-FR-20 | ATS interoperability | **Partially implemented** | Greenhouse Harvest v3 client, bounded cursor pagination, read-only job/candidate/application sync, mappings and recruiter Integration Center are added on this feature branch. | Greenhouse live credentials/scope verification and candidate-consented recruiter-approved export are not complete. |
| PRD-V3-01 | Automatic ATS-oriented resume draft | **Partially implemented** | Deterministic template baseline uses uploaded resume/profile and selected role/job/description without retyping source facts. | No live LLM semantic rewriting is configured; UI must continue to label deterministic behavior honestly. |
| PRD-V3-02 | Multi-domain resume variants | **Implemented and verified** | Separate named target variants, immutable source resume and version lifecycle tests. | Manual cross-domain quality review remains. |
| PRD-V3-03 | Truthfulness and provenance | **Partially implemented** | Evidence facts, conflict warnings, candidate review and explicit approval. | Heuristic extraction cannot guarantee factual correctness; human approval remains mandatory. |
| PRD-V3-04 | Preview, comparison and approval | **Implemented and verified** | Original/proposed review, editable sections and explicit version approval covered by tests and browser journey. | Manual usability review remains. |
| PRD-V3-05 | DOCX/PDF export | **Partially implemented** | PDF/DOCX generation and structural/export tests exist. | Cross-reader visual fidelity, ATS parsing and accessibility are not fully validated. |
| PRD-V3-06 | Skill-gap fallback | **Implemented and verified** | Uses confirmed profile skills when available and selected resume extraction when profile skills are absent; negative cases tested. | Live resource catalogue quality remains partial. |
| PRD-V3-07 | Resume history reliability | **Implemented and verified** | GET /resumes/my response contract corrected; Resume AI Lab tests and candidate-to-recruiter browser E2E passed in run #185. | Current branch CI must pass after Greenhouse changes. |
| PRD-V3-08 | Multi-domain job discovery | **Implemented but unverified** | Role/domain search and Adzuna normalization are implemented. | Live Adzuna provider verification and quota/error testing remain. |
| PRD-V3-BUG-03 | Supabase URL parsing and cloud connection | **Implemented but unverified** | URL parsing uses SQLAlchemy URL handling and database migration/audit utilities exist. | Live Supabase read/write and backup/restore verification require authorized credentials and target. |
| PRD-V3-BUG-04 | Full database integrity comparison | **Partially implemented** | Read-only schema comparison and aggregate integrity audit scripts exist and pass against disposable CI PostgreSQL. | Legacy restored target requires full authorized data audit and migration rehearsal. |
| PRD-V4-01 | Candidate overview dashboard | **Partially implemented** | Candidate dashboard displays profile, resume, matching and application state. | Manual responsive/accessibility acceptance remains. |
| PRD-V4-02 | Resume AI Lab | **Partially implemented** | Resume versions, evidence review, target context, preview/approval and export flows exist. | Live semantic LLM rewriting is not configured; export visual acceptance remains. |
| PRD-V4-03 | Skill-gap and learning workspace | **Partially implemented** | Skill-gap analysis and curated learning resources/progress are implemented and tested. | External course verification and catalogue freshness remain. |
| PRD-V4-04 | Career Copilot | **Implemented but unverified** | Read-only allowlisted tools, server-derived actor and mocked/provider adapter tests exist. | Live provider credentials, prompt-injection evaluation and external provider acceptance remain blocked. |
| PRD-V4-05 | Application tracker table/pipeline | **Partially implemented** | Persisted candidate application records, status history and recruiter status updates are covered by tests/E2E. | Full manual acceptance of all tracker views and edge cases remains. |
| PRD-V4-06 | Recruiter workspace | **Implemented and verified** | Owned job postings, applications, shortlist, candidate discovery and recruiter UI tests pass. | Manual recruiter acceptance remains. |
| PRD-V4-07 | Recruiter analytics | **Partially implemented** | Analytics derive from persisted owned records and have backend/frontend tests. | Production dataset accuracy and KPI sign-off remain. |
| PRD-V4-08 | Integration Center | **Partially implemented** | Recruiter Integration Center exposes Greenhouse configuration state, mapping counts and read-only sync actions on this feature branch. | Current branch CI and live Greenhouse verification pending; export workflow missing. |
| PRD-V4-09 | Greenhouse ATS sync | **Implemented but unverified** | Harvest v3 client, trusted pagination, ID mappings, sanitized audit runs and read-only sync endpoints are implemented. | New branch tests must pass; live OAuth/Site Admin scopes are not configured. |
| PRD-V4-10 | Greenhouse candidate/application export | **Missing** | No external write is enabled. | Implement candidate-specific consent, recruiter confirmation, approved resume attachment, idempotency and needs-reconciliation handling. |
| PRD-V4-11 | Responsive and accessibility acceptance | **Implemented but unverified** | Responsive layouts, semantic controls and focus styles exist in the frontend. | Complete 1440/1280/768/390 viewport, keyboard, screen-reader and contrast acceptance is not recorded. |
| PRD-V4-12 | Responsible AI and human control | **Partially implemented** | No fabricated skill claims, explicit candidate review/approval, blind-hiring controls and human-driven recruiter status/ranking decisions. | Fairness evaluation, broader extraction accuracy and live Copilot adversarial evaluation remain. |

| OPS-DB-01 | Legacy populated database adoption | **Blocked** | Read-only audit found a populated restored database with no migration ledger and material schema drift. | Requires authorized backup provenance, full data audit, reviewed adoption design and repeatable isolated rehearsal. |
| OPS-COMP-01 | Full Docker Compose runtime | **Implemented but unverified** | Compose stack and CI runtime smoke exist; first smoke attempt did not complete successfully and health/startup wait was extended. | Fresh CI run must prove migrations, API health, Nginx proxy, browser reachability and stack teardown. |
| NFR-PERF-01 | Performance benchmarking | **Implemented but unverified** | Query, embedding, OCR and frontend paths exist with bounded inputs. | No reproducible load benchmark or measured latency baseline is recorded. |
| NFR-SEC-01 | Production security configuration | **Partially implemented** | Argon2/JWT, owner scoping, consent, blind-review controls, dependency audit and read-only Copilot tools are implemented. | Shared rate limiting, production secret rotation, TLS/headers, storage lifecycle and independent security assessment remain. |

## Status counts

- **Implemented and verified:** 17
- **Partially implemented:** 19
- **Implemented but unverified:** 8
- **Missing:** 1
- **Total traced requirements:** 46

## Current automated evidence baseline

PR #59 run #185 (tested code head before this Greenhouse feature branch) reported:
- Backend: 615 tests passed.
- Frontend: 253 tests passed across 42 test files.
- Browser: 1 Playwright candidate-to-recruiter journey passed.
- PostgreSQL migration/integrity checks, dependency audit and both Docker image builds passed.
- Full Docker Compose runtime smoke did not pass on its first attempt; its health/startup wait window was extended on PR #59 and requires a fresh completed run.

The Greenhouse feature branch adds new backend client/sync/API tests and a frontend Integration Center test. **Those new tests are pending CI and are not counted as verified in this matrix.**

## Explicit Greenhouse scope decision

The premium career-platform addendum explicitly requires Greenhouse integration. The implementation in this branch covers server-side OAuth client setup, cursor pagination, public/live job import, candidate-ID synchronization, application-ID/status synchronization, idempotent mappings, audit runs and a recruiter Integration Center.

External candidate export is still missing. It must not be enabled until candidate-specific consent, recruiter confirmation, approved resume attachment handling, duplicate checks and uncertain-outcome reconciliation are implemented. The sync endpoints remain read-only.

## Release blockers

1. Complete Greenhouse candidate consent and recruiter-confirmed export, then validate with an authorized sandbox account.
2. Pass the current feature-branch backend/frontend/PostgreSQL/browser/Compose CI.
3. Complete legacy database backup/restore reconciliation and an isolated adoption rehearsal.
4. Verify live Adzuna, SMTP and Career Copilot providers where authorized credentials exist.
5. Complete responsive/accessibility and manual product acceptance.
6. Obtain approved retention/deletion policy and production operational/security sign-off.

## Safety boundary

No PR was merged, no production deployment was performed, no populated database was migrated and no Docker volume was deleted during this implementation. Keep the PR stack unmerged until all required gates have evidence and the owner authorizes the merge.
