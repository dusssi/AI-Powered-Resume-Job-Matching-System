# CareerMatch AI acceptance evidence register

**Reviewed:** 2026-11-11  
**Repository:** `dusssi/AI-Powered-Resume-Job-Matching-System`  
**Current implementation stack:** #53 → #54 → #58 → #59  
**Automated validation baseline:** PR #59 code head `7a90d38319fdb530e465c70dafb27fb151f72193`, run [#167](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42873129286).

## Evidence register

| Area | Evidence | Status | Limitation |
|---|---|---|---|
| Backend automated tests | CI run #167, Backend tests job | PASS | Does not replace manual environment acceptance |
| Frontend lint | CI run #167, ESLint step | PASS | Does not prove accessibility or responsive acceptance |
| Frontend tests | CI run #167, Vitest step | PASS | Test count is not restated here without a run-log count |
| Frontend production build | CI run #167, Build frontend step | PASS | Does not prove production hosting/domain configuration |
| PostgreSQL migrations | CI run #167, disposable PostgreSQL 16 integration job | PASS | Fresh disposable database only |
| Read-only schema audit | CI run #167, PostgreSQL integration job | PASS | Same CI database; not the legacy restored database |
| Read-only schema comparison | CI run #167, PostgreSQL integration job | PASS | Same-catalog equality check is not legacy compatibility evidence |
| Aggregate data-integrity audit | CI run #167, PostgreSQL integration job | PASS | Fresh CI data only |
| Dependency security audit | CI run #167, dependency audit job | PASS | Not a penetration test or complete application security assessment |
| Backend Docker image | CI run #167, container build job | PASS | Image build only; runtime Compose staging not established |
| Frontend Docker image | CI run #167, container build job | PASS | Image build only; runtime Compose staging not established |
| Candidate/recruiter browser happy path | CI run #167, browser E2E job | PASS | Synthetic accounts and disposable database; does not cover every negative scenario |
| Ownership, consent and blind-review API regressions | Backend tests including recruiter ownership, foreign posting rejection, consent audit/revocation, blind response redaction, resume-history/export owner scoping | PARTIAL | These API tests are included in the passing backend suite; the complete route/export/file negative matrix and deployed-environment acceptance remain open |
| Password reset and session revocation | Backend tests for hashed reset tokens, single-use reset, session revocation and SMTP-not-configured behavior | PASS | Automated unit/API coverage; live SMTP delivery remains unverified |
| Scanned-PDF OCR smoke test | Backend Tesseract integration test in CI run #167 | PASS | Synthetic scanned PDF only; broad OCR quality corpus and layout accuracy remain PARTIAL |
| Legacy database adoption | `docs/database/MIGRATION_READINESS.md` | BLOCKED | Existing restored database is documented NOT READY; no adoption rehearsal evidenced |
| Docker Compose runtime | No evidence recorded | NOT TESTED | Requires isolated staging runtime |
| Live Copilot provider | No live provider evidence recorded | BLOCKED | Requires real provider configuration |
| Live SMTP delivery | No mailbox delivery evidence recorded | NOT TESTED | Requires controlled mailbox and SMTP configuration |
| Live Adzuna integration | No live provider evidence recorded | NOT TESTED | Requires provider credentials and integration test |
| Responsive UI matrix | No complete manual matrix recorded | NOT TESTED | Requires 1440/1280/768/390 viewport checks |
| Accessibility acceptance | No complete assistive-technology report recorded | NOT TESTED | Requires keyboard/focus/semantic/screen-reader checks |
| Retention/deletion policy | Owner policy unresolved | BLOCKED | Do not implement irreversible deletion behavior |

## Workflow evidence

- [Run #167 — full CI including browser E2E](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42873129286)
- [Run #161 — backend, frontend, PostgreSQL, dependency and Docker checks](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42861085823)
- [PR #59 — browser E2E and frontend integration](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/pull/59)

## Interpretation

PASS applies only to the named automated check and tested commit. It must not be generalized to untested environments or neighboring requirements. A green CI run does not authorize production deployment, legacy database migration, PR merge or destructive data operations.

## Release verdict

**NOT RELEASE READY** based on the evidence currently recorded. The automated CI baseline is green, but legacy database adoption, runtime staging, manual acceptance, live integrations and policy decisions remain open.


## Greenhouse integration evidence (feature branch pending CI)

- Client credential handling and token caching exist in `backend/app/integrations/greenhouse.py`.
- Cursor pagination now validates the next-link origin/path and enforces bounded page/item counts.
- Recruiter-only API exposes status, sync-run history and read-only jobs/candidate-ID/application sync.
- Job import strips HTML, imports only public/live/non-internal posts and upserts by Greenhouse job ID.
- Candidate sync stores external IDs only; it does not persist names, emails or resume content.
- Application sync stores external IDs and status metadata only.
- A recruiter Integration Center UI is added at `/recruiter/integrations`.
- New tests cover pagination validation, recruiter-only access, sync idempotency, HTML sanitization and PII minimization. **These tests are not marked PASS until the new feature branch CI completes.**
- Live Greenhouse OAuth/scope verification is BLOCKED until authorized credentials are configured.
- External candidate export is NOT IMPLEMENTED; candidate-specific consent and recruiter-confirmed idempotent writes remain release gaps.
