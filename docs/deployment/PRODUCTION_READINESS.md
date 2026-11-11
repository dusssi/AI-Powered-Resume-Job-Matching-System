# CareerMatch AI production readiness

**Reviewed:** 2026-11-11  
**Status:** NOT RELEASE READY  
**Automated baseline:** [CI run #167](https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/actions/runs/42873129286), code head `7a90d38319fdb530e465c70dafb27fb151f72193`.

## What is verified

- Backend test suite passed in CI.
- Frontend ESLint, Vitest and production build passed in CI.
- Fresh/disposable PostgreSQL migration integration and read-only schema/data audits passed.
- Backend and frontend container image builds passed.
- Synthetic Playwright candidate-to-recruiter happy path passed.
- Backend and frontend dependency audits passed.

See [CI_VERIFICATION.md](../testing/CI_VERIFICATION.md) and [ACCEPTANCE_EVIDENCE.md](../implementation/ACCEPTANCE_EVIDENCE.md).

## Production blockers

| Gate | Status | Required evidence |
|---|---|---|
| Legacy database readiness | BLOCKED | Reconciled restored copy, complete data-integrity audit, reviewed adoption plan and successful disposable rehearsal |
| Backup/restore | PARTIAL | Fresh target backup provenance, encrypted backup, repeatable restore and recovery timing evidence |
| Runtime staging | NOT TESTED | Docker Compose/target orchestrator startup, health checks, frontend/API communication and restart tests |
| Secrets and identity | PARTIAL | Production secret manager, JWT key lifecycle and SMTP configuration |
| Rate limiting | PARTIAL | Shared gateway/WAF or Redis-backed limits for multi-worker deployment |
| Resume storage | NOT TESTED | Private persistent storage, permissions, backup encryption, retention and deletion propagation |
| External providers | BLOCKED / NOT TESTED | Live Copilot, Adzuna and SMTP tests with authorized credentials |
| Privacy/consent | PARTIAL | Full negative consent/revocation and blind-hiring matrix |
| Accessibility/responsive | NOT TESTED | Keyboard, focus, semantic/screen-reader and 1440/1280/768/390 viewport acceptance |
| Performance | NOT TESTED | Reproducible workload and measured API/database/OCR/embedding/frontend baselines |
| Retention/deletion policy | BLOCKED | Approved retention duration, exceptions, account ownership and backup expiry policy |
| Operational security | NOT TESTED | TLS, CSP/HSTS, monitoring, alerting, redacted logs, incident response and independent security review |

## Deployment requirements

Before a production deployment:
1. Confirm target environment, owner and change window.
2. Restore and rehearse against an isolated copy of the exact target backup.
3. Approve a migration/adoption plan; do not infer readiness from fresh-database CI.
4. Verify private file storage and backup/restore lifecycle.
5. Configure production secrets, TLS, CORS, headers, shared rate limiting and monitoring.
6. Run manual candidate/recruiter acceptance and negative authorization/consent checks.
7. Run live external integration tests with authorized credentials.
8. Obtain explicit owner deployment authorization.

## Safety boundary

No production deployment is performed by this document. Do not merge the stacked PRs, modify the populated database, delete volumes or enable irreversible data deletion without explicit authorization and approved policy.


## Greenhouse release gate

Read-only Greenhouse Harvest v3 sync and the recruiter Integration Center are implemented in the current feature branch, but its automated tests are pending CI and live OAuth/scope verification is blocked without authorized credentials. External candidate export is not implemented; it remains a release gap until candidate-specific consent, recruiter confirmation, approved resume attachment and idempotent reconciliation are complete.
