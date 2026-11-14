# Repository consolidation and repair report (2026-11-14)

Scope: audit of every remote branch and open pull request, consolidation of the
active PR stack onto `develop`, targeted repairs, and verification. Only results
that were actually executed are reported as passed. Environment limits are
listed in [Not verified](#not-verified-in-this-run).

- Base: `develop` @ `9691745`
- Working branch: `arena/6c5a63ff-ai-powered-resume-job-matching`
  (the requested name `chore/arena-ai-repair` could not be used because the
  hosted session is bound to a fixed branch name)
- No remote branch was deleted, no history was rewritten, nothing was force-pushed.

## 1. Key finding

`develop` still ships **Supabase Auth** (merged through #21/#22). The active PR
stack is the line that restores the intended architecture
(FastAPI + PostgreSQL + JWT + Argon2) and removes the Supabase client, verifier
and frontend SDK usage. Integrating the stack is therefore what *removes*
Supabase Auth from `develop`; nothing in this branch reintroduces it.

The open PRs form one linear chain, not seven independent changes:

```
develop ... feature/sprint-3-saved-opportunities
  <- #40 <- #41 <- #42 <- #43 <- #44 <- #45 <- #46 <- #47 <- #48 <- #49
  <- #50 <- #51 <- #52 <- #53 <- #54 <- #58 <- #59 <- #60 <- #61 <- #62
```

Every head in that chain is an ancestor of the #62 head
(`feat/integration-hardening-brevo-greenhouse-migrations` @ `6d0c03e`), verified
with `git merge-base --is-ancestor`. #53 cannot be integrated without #40-#52.
The chain was integrated with one `--no-ff` merge of the #62 head, which
preserves every original commit.

## 2. Branch audit (55 remote branches)

| Group | Branches | Status |
|---|---|---|
| Already merged into `develop` (squash) | `feature/greenhouse-schema-migration-draft`, `feat/premium-ui-foundation`, `feat/public-role-registration`, `fix/register-test-matcher`, `fix/skill-gap-resume-skill-fallback`, `feat/copilot-safe-tool-runtime`, `feat/copilot-product-read-tools-v2` | Nothing to integrate |
| Supabase Auth (merged as #21/#22) | `feat/supabase-auth`, `fix/supabase-auth-test-regressions` | Not merged again; their effect on `develop` is removed by the stack |
| Active stack, contained in #62 head | `checkpoint/careermatch-phase-f-2026-11-07`, `feat/copilot-product-read-tools`, `feature/sprint-3-saved-opportunities`, `implementation/careermatch-end-to-end-2026-11-08`, `feat/mobile-navigation-accessibility`, `feat/application-dialog-accessibility`, `fix/blind-review-filter-state`, `fix/shortlist-eligibility-guard`, `fix/recruiter-application-private-field-leak`, `fix/blind-review-resume-label-redaction`, `test/resume-export-owner-isolation`, `feat/account-deletion-retention-lifecycle`, `fix/migration-runner-explicit-target-safety`, `feat/read-only-postgres-schema-audit`, `fix/untracked-schema-migration-guard`, `docs/database-legacy-schema-reconciliation`, `feat/read-only-postgres-data-integrity-audit`, `implementation/complete-remaining-work-2026-11-10`, `fix/auth-ocr-reset-security-2026-11-10`, `test/browser-e2e-and-frontend-integration-2026-11-10`, `feat/greenhouse-harvest-v3-sync-export-2026-11-11`, `feat/openrouter-career-copilot-provider`, `feat/integration-hardening-brevo-greenhouse-migrations` | **Integrated** |
| Old resume versioning / export stack (#29-#37) | `feat/resume-ai-lab-source-review`, `feat/resume-versioning`, `feat/resume-ai-lab-version-ui`, `feat/resume-ai-lab-version-workspace`, `feat/source-grounded-resume-drafting`, `feat/resume-version-export`, `feat/resume-export-roundtrip-validation`, `feat/resume-export-layout-quality`, `feat/resume-export-visual-rendering`, `feat/resume-export-quality-review-ui` | **Excluded - superseded and migration-incompatible** (see section 4) |
| Duplicate Career Copilot | `feat/copilot-product-read-tools` (#27, conflicting with `develop`) | Its commits are already inside the stack; the PR itself is redundant. `-v2` is already in `develop` |
| Experimental UI | `ui/jobright-inspired-homepage` (#26) | Excluded |
| Abandoned duplicates of #58/#59 (closed #55-#57) | `fix/frontend-ci-test-matchers-2026-11-10`, `fix/reset-token-and-remaining-ui-regressions-2026-11-10`, `test/full-browser-e2e-and-recruiter-workspace-2026-11-10` | Excluded - superseded |
| Supabase-era test/CI fixes | `fix/ci-run-pytest-from-repository-root` (#38), `fix/backend-tests-supabase-and-skill-gap` (#39) | Excluded - obsolete |
| Docs only | `docs/career-copilot-agent-architecture` (#24), `chore/prd-v4-implementation-audit` (#28), `feat/browser-e2e-acceptance` | Excluded - superseded by docs in the stack |
| Small bug fix | `fix/resume-history-error-state` (#23) | **Ported** by hand (two-line fix + assertion) |

## 3. PR integration table

CI status is the last recorded status on each PR head at audit time.

| PR | Head | CI on head | Decision |
|---|---|---|---|
| #40-#52 | prerequisites of #53 | all green (4 jobs each) | Integrated (ancestors of #62 head) |
| #53 | `feat/read-only-postgres-data-integrity-audit` | all green | Integrated |
| #54 | `implementation/complete-remaining-work-2026-11-10` | **Backend tests FAILED** on this head | Integrated via descendants; failure is fixed later in the chain (#58 onward are green) and the backend suite passes on the consolidated branch |
| #58 | `fix/auth-ocr-reset-security-2026-11-10` | all green | Integrated |
| #59 | `test/browser-e2e-and-frontend-integration-2026-11-10` | Compose smoke job FAILED on this head, others green | Integrated via descendants; the Compose smoke job is green on #60-#62 |
| #60 | `feat/greenhouse-harvest-v3-sync-export-2026-11-11` | all green | Integrated |
| #61 | `feat/openrouter-career-copilot-provider` | all green | Integrated |
| #62 | `feat/integration-hardening-brevo-greenhouse-migrations` | all green (7 jobs) | Integrated (merge tip) |
| #23 | `fix/resume-history-error-state` | clean | Ported manually |
| #24, #26, #27, #28, #29-#37, #38, #39 | see section 4 | - | Excluded |

## 4. Exclusions and reasons

- **#29-#37 old resume versioning/export.** Adds `20261103_resume_versions.sql`,
  which creates `resume_versions` with a different shape from the
  `resume_versions` table created by `20261107_ats_resume_applications.sql` in
  the integrated chain. Both use `CREATE TABLE IF NOT EXISTS`, so applying the
  old file first would silently leave a table missing the target/approval
  columns and constraints. The stack already contains newer implementations of
  versioning, drafting, PDF/DOCX export, round-trip validation, layout
  diagnostics and the review UI.
- **`feat/supabase-auth`, `fix/supabase-auth-test-regressions`, #38, #39.**
  Supabase-era code or tests; contrary to the required architecture.
  `20261024_supabase_auth.sql` remains in the repository as a historical file
  only and is not part of the applied migration chain.
- **#27.** Conflicts with `develop`; its commits are already ancestors of the stack.
- **#26.** Experimental homepage/navigation variant against a `Navbar`/`Home`
  that the stack has since replaced with the accessible app shell.
- **Closed #55-#57 branches.** Earlier attempts at #58/#59; the same fixes
  (reset token handling, nginx headers, OCR fixture) are in the stack in their
  final form.
- **#24, #28, `feat/browser-e2e-acceptance`.** Proposal/audit documents that
  pre-date the implemented Copilot runtime, traceability docs and browser E2E job.

## 5. Conflicts resolved

One conflict: `.github/workflows/ci.yml` (add/add). The stack's workflow is a
superset of the `develop` workflow (adds PostgreSQL migration integration,
dependency audit, container build, Compose smoke and browser E2E jobs), so it
was taken. Its `push` trigger was retargeted from
`feature/sprint-3-saved-opportunities` to `develop`, and `workflow_dispatch`
from the `develop` version was kept. No unresolved conflicts remain.

## 6. Repairs made on top of the merge

| Change | Why |
|---|---|
| `backend/app/api/ats.py` | **Bug:** `POST /ats/analyze` accepted `role` / `description` targets in its schema but never forwarded them, so a valid pasted job description always returned `404 Selected job not found`. Found by the live API run; fixed and covered by a new regression test. |
| `backend/tests/test_auth_roles.py` | **Flaky test:** three rate-limit tests assert an exact `Retry-After` computed from wall-clock time and fail when the preceding Argon2 requests take one second or longer (reproduced under load). The limiter clock is now frozen in those tests; assertions are unchanged. |
| `frontend/src/pages/CandidateDashboard.jsx` (+ test) | Port of #23: clear resume history when a reload fails so stale rows are not shown as current. |
| `frontend/package.json`, `package-lock.json` | Removed the unused `@supabase/supabase-js` dependency (no import remained). |
| `frontend/package.json` scripts | `--configLoader runner` so Vite/Vitest never write `node_modules/.vite-temp` (Windows `EPERM`). |
| `backend/app/services/resume_export.py` | `import fitz` (deprecated alias, emits `FutureWarning`) replaced by `import pymupdf`, matching the rest of the code base. |
| `docs/TESTING_GUIDE.md`, `.gitignore` | Windows notes, corrected stale "no browser E2E" statement, ignore local pytest artefacts. |

## 7. Verification evidence

All commands were run on the consolidated branch in a Linux sandbox
(Python 3.11.2, Node 22.22.3).

| Check | Command | Result |
|---|---|---|
| Backend suite | `PYTHONPATH=backend python -m pytest backend/tests -q` | **654 passed, 1 skipped**, 0 failed |
| Frontend tests | `npm test` | **43 files, 258 tests passed** |
| ESLint | `npm run lint` | exit 0, no findings |
| Production build | `npm run build` | exit 0 (chunk-size warning only) |
| PostgreSQL migrations | `verify_saved_opportunities_postgres.py` on PostgreSQL 16.2 | **ALL CHECKS PASSED** (17 migrations, constraint checks) |
| Schema audit (read-only) | `audit_postgres_schema_readonly.py` | 27 tables, 105 constraints, 37 foreign keys |
| Schema comparison | `compare_postgres_schemas_readonly.py` | `schema_equal: true` |
| Data-integrity audit | `audit_postgres_data_integrity_readonly.py` | 0 orphans, 0 unvalidated constraints, 0 invalid indexes |
| Dependency audit | `pip-audit -r backend/requirements.txt`, `npm audit --audit-level=high` | no known vulnerabilities / 0 vulnerabilities |
| Live API workflow | `uvicorn app.main:app` against migrated PostgreSQL 16.2, scripted HTTP run | 43 asserted checks passed (summary below) |

Live API workflow checks (real server, real PostgreSQL, no mocks): register,
wrong-password rejection, login, `/auth/me`, Argon2id hash stored in `users`,
candidate blocked from recruiter API (403), PDF upload and skill extraction,
non-PDF rejection, owner-only resume access, ATS analysis for a pasted
description, learning recommendations, evidence facts, Resume AI Lab preview,
registration rate limit (429), audited role provisioning and refusal of a
non-admin actor, recruiter job creation, version save, export blocked before
approval (409), evidence review, approval, PDF and DOCX export, export quality
review, cross-user export denied (404), application submit, duplicate rejected
(409), blind recruiter view without candidate name/email, recruiter status
change visible to candidate, Greenhouse status `not_configured`, recruiter
analytics, logout and token revocation (401), password reset failing closed
without SMTP (503), Copilot failing closed without a provider (503).

### GitHub Actions on the consolidation PR (#63, commit `3135e0c`)

All seven jobs passed: Backend tests (with the real spaCy model and Tesseract),
PostgreSQL migration integration, Frontend lint/tests/build, Dependency security
audit, Container builds and Compose runtime smoke, Docker Compose application
runtime smoke test, and the real-browser candidate and recruiter E2E workflow.
This closes the first four rows of the table below, which could not be run in
the sandbox itself.

### Not verified in the sandbox run

| Item | Reason |
|---|---|
| Browser E2E (`tests/e2e`) | Chromium could not be downloaded in the sandbox. Last green on the #62 head in CI; must be re-run by CI on this PR. |
| Docker image builds and Compose smoke | No Docker daemon in the sandbox. Last green on the #62 head in CI. |
| Tesseract OCR integration test | The 1 skipped backend test; `tesseract` is not installed here. CI installs it. |
| spaCy `en_core_web_sm` | The model wheel host was unreachable. A blank English pipeline registered under the same name was used locally. `extract_skills` only reads `doc.text`, so results are unaffected, but the real model was not loaded here. |
| Live semantic matching, skill-gap against live jobs | Needs the Hugging Face model download and Adzuna credentials; covered only by automated tests with stubs. |
| OpenRouter, Greenhouse, Brevo/SMTP live calls | No credentials. Unconfigured/fail-closed behaviour was verified live; provider behaviour only through mocked tests. |
| Windows-specific errors | No Windows host. See `docs/TESTING_GUIDE.md`. |
| Existing-database migration | Only fresh-database migration was tested. The runner refuses populated, untracked databases by design. |

## 8. PRD 4 completion matrix

"Automated" = covered by the passing suites above. "Live" = exercised against
the running API on PostgreSQL in this run.

| Area | Implemented | Automated | Live | Open items |
|---|---|---|---|---|
| Authentication and authorization (JWT + Argon2, token revocation, rate limits) | Yes | Yes | Yes | Rate limiter is per-process; needs a shared store or edge limit for multi-worker deployments |
| Candidate dashboard | Yes | Yes | No (browser) | Browser E2E pending in CI |
| Recruiter dashboard / workspace | Yes | Yes | API only | Browser E2E pending in CI |
| Resume upload and parsing | Yes | Yes | Yes | OCR path not run here |
| Semantic job matching | Yes | Stubbed model | No | Needs model + Adzuna credentials |
| ATS analysis | Yes (bug fixed) | Yes | Yes | No frontend caller for `/ats/analyze`; UI uses the preview analysis |
| Skill-gap analysis | Yes | Yes | No | Depends on matched live jobs |
| Learning recommendations | Yes | Yes | Yes | - |
| Resume AI Lab | Yes | Yes | API only | - |
| Resume versioning | Yes | Yes | Yes | - |
| PDF and DOCX export | Yes | Yes | Yes | DOCX diagnostics are structural only |
| Career Copilot | Yes | Mocked provider | Fail-closed only | Needs OpenRouter key for live check |
| Applications lifecycle | Yes | Yes | Yes | - |
| Greenhouse integration | Yes | Mocked client | Status only | Needs Harvest v3 credentials |
| SMTP / Brevo | Yes | Mocked SMTP | Fail-closed only | Needs SMTP credentials |
| OpenRouter | Yes | Mocked | No | Needs key |
| Database migrations | Yes | Yes | Yes (PG 16.2) | Existing-database adoption plan |
| Deployment and Docker | Yes | Config tests | No | Compose/image build pending in CI; hosting, TLS, backups, monitoring remain open |

## 9. Remaining blockers

1. CI is green on PR #63; a maintainer review and manual merge are still required.
2. After merge, the stacked PRs #40-#62 become redundant and should be closed
   by a maintainer; #23 is ported; #24, #26-#39 should be closed as superseded.
   Branches were intentionally left in place.
3. Any deployed database that was running the Supabase-era `develop` needs a
   reviewed adoption plan; the migration runner will refuse it.
4. Live provider acceptance (Adzuna, OpenRouter, Greenhouse, SMTP) requires credentials.
5. The Windows pytest `PermissionError` was not reproduced; a traceback is needed.
