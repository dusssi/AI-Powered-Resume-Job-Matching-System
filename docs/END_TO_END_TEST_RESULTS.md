# Resume AI Lab verification - 2026-11-25

## Current execution

- Deterministic Resume Studio/generation/requirements tests: **35 passed, 8 deselected**, 72.52s. The deselected tests require Starlette TestClient sockets; see the blocker below.
- Renderer-specific PDF/DOCX run: **11 passed** across all studio template IDs, the three new template layouts, multi-page content, actual column placement, DOCX tables and preserved text.
- Full frontend Vitest: **327 passed**, 51 files, 228.87s.
- Final focused Resume AI Lab UI tests: **15 passed** for `ResumeAILab`/requirements and **10 passed** for studio/requirements components.
- Python backend compilation, ESLint and production Vite build: **passed**.
- OpenRouter configuration: **not available**. No live-provider test was run.

## Current blockers and limitations

- The requested all-inclusive backend command stalls at the first API integration test before route execution. The faulthandler stack is in Windows asyncio's fallback `socketpair`/`socket.accept` while AnyIO starts the Starlette TestClient portal. The deterministic unit/service tests pass; eight TestClient cases were excluded, and no PostgreSQL integration suite is claimed.
- Playwright test discovery lists 12 journeys. The studio journey did not complete: initial start failed with a proxy Host mismatch; after loopback proxy bypass the Vite log reported ready, but direct requests from a separate sandbox shell could not connect to `127.0.0.1:5178`. The backend fixture server was also unreachable. Local test processes were stopped.
- The mandatory full generation browser journey and real OpenRouter verification remain unverified because provider credentials are absent. The real-provider test is opt-in and must be run separately once configured.
- No npm/Python dependency audits, manual assistive-technology test, Word/LibreOffice rendering comparison, full API/browser journey, or production-readiness review was performed in this execution.
- `git status`, `git diff --stat` and `git diff --check` could not run because the sandbox could not launch Git (`Access is denied`). No branch cleanliness or complete worktree inventory is claimed.

The expanded implementation details, test commands, manual checklist and local start commands are in [Resume AI Lab completion](RESUME_AI_LAB_COMPLETION.md).

---

# Resume-only regression results - 2026-11-24

- Full backend: **706 passed**, 439 existing datetime deprecation warnings, 648.17s. `POSTGRES_TEST_URL` enabled the 11 PostgreSQL integration checks against disposable test databases; the persistent development database was preserved.
- Subsequent requirements regression: **6 passed**, 27.33s, including the added hidden-section coverage test. This is an overlapping focused run, not a claim of 712 distinct tests.
- Full frontend: **320 passed**, 50 files, 149.90s. Earlier new-test failures used unavailable Jest DOM assertions; corrected assertions passed without weakening behavior checks. An earlier React ref-during-render lint failure was fixed by synchronizing the request snapshot in an effect.
- Standard Chromium: **10 passed, 1 opt-in live test skipped**, 4.0m. Includes real requirements API/UI, candidate/recruiter journeys, Studio persistence/export and existing automated accessibility coverage.
- Real OpenRouter browser: **passed twice after the retry implementation**, 49.6s and 32.9s for the live test bodies. The first run exercised invalid-output retry; both verified suggestion generation, explicit acceptance, undo/redo, named save, approval and PDF/DOCX downloads. These prove editorial generation, not the still-unimplemented full semantic resume generator.
- Studio repeated browser: **3 passed** before stricter WCAG 2.2 tags, including all eight requested viewport widths and design undo/redo. The later WCAG 2.2 scan exposed undersized Source evidence disclosures. Controls were enlarged. The initial broad sizing rule disturbed drag-test scrolling; the fix was scoped to evidence disclosures and the test scrolls the real outline into view before native dragging. Final repeated run: **3 passed**, 1.4m, including WCAG 2.0/2.1/2.2 A/AA tags, all eight viewports, drag ordering, design history, autosave/reload, approval and both exports.
- Final ESLint and production build passed. Main JS: **304.38 kB / 93.09 kB gzip**; Resume Lab chunk approximately **45.84 kB / 12.20 kB gzip**. `git diff --check` passed with line-ending notices only.
- npm dependency audit: **0 vulnerabilities**. Python runtime requirements audit: **No known vulnerabilities found**. These are dependency database checks, not a security certification.
- Six current templates: synthetic single-page PDFs rendered and visually inspected; no clipping observed in these samples. Existing automated text/layout/DOCX checks passed in the backend suite. Current templates are all single-column; the requested structurally distinct two-column/sidebar designs remain unfinished.
- Warm five-run synthetic service medians: structured text extraction **0.12ms**, controlled-vocabulary JD comparison **9.41ms**, PDF rendering **107.08ms**, DOCX rendering **35.59ms**. These exclude upload parsing, network and cold startup; they are not load-test results or AI generation latency.
- Verified local HTTP 200: frontend `/`, `/resume-ai`, backend `/`, `/docs`, `/ready`. Vite and Uvicorn reload processes and the isolated persistent PostgreSQL container remain running.

## Limitations and reproducibility

`npm run test:e2e` uses synthetic fixtures and isolated SQLite at ports 5178/8018. It does not modify the persistent PostgreSQL development records. The backend suite separately exercised PostgreSQL integration. Live tests require `E2E_LIVE_AI=1` and configured provider credentials; their source data is synthetic.

Full semantic JD analysis/generation, every new workflow requested in the attachment, exhaustive template-content combinations, manual assistive-technology checks, real Word/LibreOffice rendering and hosted deployment validation are not complete. No reference image files were available, so reference comparison was not performed.

---

# Live development verification ? 2026-11-23

- Persistent Vite 5173 and Uvicorn 8000 started; PostgreSQL development database on loopback 55439 created separately from original data. Nine migrations applied, schema ready with no differences.
- Real-browser synthetic registration, login, protected dashboard/reload and PDF upload passed. Real external job discovery returned five matches; skill-gap panel showed matched Python/SQL and missing Flask. No application was submitted to a real employer.
- Resume API/mode/evidence regressions: **47 passed**, 67 deprecation warnings. Includes manual negation/summary fabrication rejection and structural summary/skills preservation.
- Health/readiness regressions: **2 passed**; readiness returns sanitized 503 for database failures.
- Dashboard and Resume Lab component checks: **33 passed**. Prior full frontend 305-test result remains historical.
- Standard Chromium: **8 passed, 1 opt-in live test skipped**, 2.1 minutes. Candidate/recruiter axe and responsive/reduced-motion checks included.
- Lint/build passed. Main JS **303.57 kB / 92.98 kB gzip**.
- npm production audit: **0 vulnerabilities**. Python requirements audit: **No known vulnerabilities found**.
- Five-request local medians: health **8.4 ms**, database readiness **26.5 ms**, proxied readiness **23.8 ms**, frontend **9.2 ms**. These are smoke measurements, not concurrency/load evidence.
- Live-AI rerun initially failed safely with **502 invalid response format**; synthetic service diagnostic returned two validated suggestions. Prompt now explicitly requires JSON string fields and bounds proposals to six. Follow-up browser outcome is recorded below.

No commit, push, merge or deployment. Both development servers and the local PostgreSQL container are intentionally left running. Full staging, operational performance and complete real-provider journey coverage remain unverified.

---

# End-to-end test results

## Latest continuation ? 2026-11-23

- Resume suggestions/API/mode regressions: **38 passed**, 67 existing datetime deprecation warnings, 27.55 seconds.
- Full frontend: **305 passed**, 46 files, 153.02 seconds. Later targeted additions are recorded below rather than added to this snapshot.
- Chromium: **8 passed**, 2.3 minutes. Adds real missing-provider handling and undo/redo in the saved/approved resume journey, plus tablet/reduced-motion/axe checks across recruiter overview, directory and application pages.
- ESLint and production build passed; main JS **303.61 kB / 93.00 kB gzip**.
- Live model service check with synthetic resume text: **2 validated improvements**, zero rejected outputs.
- Opt-in live AI Chromium journey: **1 passed**, 1.4 minutes, including actual model generation, explicit acceptance, undo/redo, save, approval and PDF/DOCX downloads. Run with `E2E_LIVE_AI=1 npm run test:e2e -- --grep "live synthetic AI"` (use PowerShell environment syntax on Windows). Default CI skips this credential-dependent test.
- Final suggestion/history unit checks: **4 passed**, including two tests added after the full frontend run, covering rejection and provider errors.
- Earlier full backend/PostgreSQL and dependency results below are historical; not rerun or claimed current for this continuation. No schema/dependency changes were required.


## Phase 2 — 2026-11-23

| Verification | Actual result |
| --- | --- |
| Full backend `python -m pytest backend/tests -q`, isolated PostgreSQL enabled | **641 passed**, 408 deprecation warnings, 627.43 seconds; includes all 11 PostgreSQL schema tests |
| Final catalog/Copilot discovery/provider regressions | **18 passed**, including owned-job filters and private roadmap context |
| Resume API and mode regressions | **26 passed**, including edited PDF contents and unsupported-preview rejection |
| Full frontend `npm.cmd test -- --run` | **302 passed**, 44 files, 155.26 seconds |
| Final editor and explorer component regressions | **13 passed**, including one subsequently added PDF invalidation regression |
| Full Playwright Chromium | **7 passed**, 2.3 minutes |
| Resume Chromium follow-up after final editor safeguards | **1 passed**, 35.7 seconds |
| ESLint / production build | **Passed**; main JS **302.03 kB / 92.60 kB gzip**, no oversized-chunk warning |
| npm production audit and subsequent dependency installation audit | **0 vulnerabilities** |
| `python -m pip_audit -r backend/requirements.txt` | **No known vulnerabilities found** for resolved requirement packages |
| Live Copilot, synthetic candidate in disposable SQLite | **Passed**; 1 real tool call, 2 model rounds; catalog link and saved-progress assertions passed |
| `git diff --check` | Passed; Windows line-ending notices only |

Full-suite counts are snapshots of those runs. Follow-up counts overlap the suites and must not be added together. Two backend tests and one frontend test were added after full-suite collection; follow-up suites include them. No existing database was altered. The isolated PostgreSQL container was stopped after verification.

### Browser coverage

1. Personalized learning, separate free-course/free-certificate filters, known-duration filtering, official links, saved course, completion and reload persistence; paid professional exam results.
2. Candidate cookie session, resume generation, editing/live text, refreshed PDF, named save, approval cancellation and confirmation, PDF/DOCX downloads, immutable reload and logout.
3. Mobile learning at 390px without horizontal overflow and with reduced motion.
4. Recruiter posting, candidate application, recruiter review and candidate-visible persisted status.
5. Axe WCAG 2 A/AA and 2.1 A/AA checks on learning results, Resume AI Lab, ATS, Copilot, applications, profile and dashboard: no violations in scanned states.
6. Copilot conversation persistence and safe missing-provider response.
7. Candidate registration, PDF upload and ATS analysis.

Initial checks found low-contrast secondary text, a missing main landmark and an invalid skill category in the browser fixture; all were corrected. One run affected by source reload was repeated with stable files. The final complete browser run passed.

This is not full WCAG conformance. Browser provider credentials remain intentionally cleared; live tool grounding was checked separately with synthetic data. Live matching through application submission, staging TLS, load testing, Firefox/WebKit and remote CI remain unverified.

## Prior verification — 2026-11-22

Historical audits are not used as current evidence. Commands ran locally on Windows, Python 3.12.10.

| Verification | Command / method | Final observed result |
| --- | --- | --- |
| Full backend, including PostgreSQL | Set `POSTGRES_TEST_URL=postgresql+psycopg://postgres@127.0.0.1:55439/postgres`; `.\.venv\Scripts\python.exe -m pytest -q` | **PASSED: 634 passed, 0 failed, 0 skipped**, 401 warnings, 662.88 s |
| Frontend | `npm.cmd test -- --run` in frontend (two workers configured) | **PASSED: 300 passed, 0 failed, 43 files**, 108.43 s |
| Browser | `npm.cmd run test:e2e` in frontend | **PASSED: 4 passed, 0 failed**, Chromium, 1.3 min |
| Lint | `npm.cmd run lint` | **PASSED**, exit 0 |
| Build | `npm.cmd run build` | **PASSED**, exit 0; JS 507.17 kB / 138.45 kB gzip; chunk-size warning remains |
| Python dependencies | `.\.venv\Scripts\python.exe -m pip_audit --progress-spinner off` | **PASSED for auditable packages**, no known vulnerabilities; en-core-web-sm 3.8.0 not on PyPI and not audited |
| Node dependencies | `npm.cmd audit --json`; subsequent Playwright install audit | **PASSED**, zero advisories reported |
| Secret patterns | Scanned 320 tracked/nonignored files for OpenRouter keys, GitHub classic tokens and private-key headers; output limited to counts/paths | **PASSED for these patterns**, zero findings; not an exhaustive secret audit |
| Live Adzuna | Generic Python developer search, one result requested, 20 s timeout | **PASSED smoke**, HTTP 200, 1 result; no resume/user data sent |
| Live OpenRouter | Generic Python interview advice, max 80 tokens, 50 s timeout | **PASSED smoke**, HTTP 200, valid choices; no private context sent |
| Real embeddings / FAISS | Cached `all-MiniLM-L6-v2`, offline loading; encode identical input twice, normalized vectors, FAISS inner product | **PASSED**, 384 dimensions, normalized, deterministic, self-match 1 |
| Greenhouse live | Credential availability only | **BLOCKED**, credential not configured |
| Hosted CI and production operations | Not executed | **NOT VERIFIED** |

## Browser coverage actually exercised

1. Candidate unauthenticated route redirect; cookie login and HttpOnly flag; reload restoration;
   resume source selection; draft generation; named save; explicit approval dialog; PDF and DOCX
   downloads; approved-version reopening without edit controls; server logout and subsequent 401.
2. Recruiter login and restoration; candidate-only API rejection; job creation; candidate directory.
3. Copilot conversation creation/persistence; expected 503 without provider configuration; reload.
4. Candidate registration, login, PDF upload and ATS analysis against the uploaded resume.

Browser data is synthetic and isolated. No mock jobs were presented as live results. The fixture
server deliberately clears provider credentials. The separate live smoke calls do not prove grounded
Copilot tool use or the complete live matching journey.

API suites additionally exercise ownership/role boundaries, unsupported-statement rejection,
approved-version immutability, A4/embedded-font PDF rendering, preview/export parity, DOCX content,
matching/ATS/gap calculations and provider error paths. These are not substitutes for missing browser coverage.

## Failures investigated during implementation

- Initial unbounded frontend run: 295 passed, 4 failed (timeouts/late DOM lookup under concurrent load).
  Two-worker rerun passed all 299 baseline tests. Worker count is now bounded at two without increasing timeouts.
- Added logout behavior exposed a missing `logoutUser` test mock: 299 passed, 1 failed; fixed the mock.
- Initial PostgreSQL increment: 13 passed, 1 failed because reconciliation omitted the new migration's
  provenance; fixed reconciliation and verified the final full backend run.
- Initial browser selectors incorrectly required a native option to be visible and used a paragraph
  as a heading; corrected selectors. Expanded final browser run passes four workflows.

401 backend warnings originate from existing `datetime.utcnow()` model defaults on Python 3.12.
They were not suppressed. Build chunk-size and Playwright color-environment warnings remain recorded.

## PostgreSQL isolation

Created a dedicated local container with
`docker run --detach --name careermatch-verification-20261122 --publish 127.0.0.1:55439:5432 --env POSTGRES_HOST_AUTH_METHOD=trust postgres:16`.
Loopback-only trust authentication is strictly for this disposable verification instance. The test
suite creates uniquely named databases, applies real SQL migrations, checks repeatability/checksums,
reconciliation and ORM parity, and removes only its own databases. No existing database was migrated.
The verification container was stopped after testing; it was not deleted.

## Not verified

Complete browser matching/detail/gap and recruiter shortlist/application-status paths; DOCX upload in
a browser; all tailoring modes in a browser; live grounded Copilot tool rounds; Greenhouse; mobile and
accessibility audit; sustained load; production reverse proxy/TLS; backup restore; hosted CI execution.


### AI response truncation diagnosis

The initial live rerun and one prompt-only retry returned 502. A diagnostic using synthetic full-draft data confirmed HTTP 200 from the provider with `finish_reason: length` and null visible content: the reasoning model consumed the 2,200-token budget. The adapter now requests low reasoning effort, excludes reasoning text and caps total output at 4,096 tokens. A regression rejects truncated responses even when a partial body happens to parse. No evidence checks were relaxed. See [OpenRouter token-budget documentation](https://github.com/OpenRouterTeam/docs/blob/main/guides/best-practices/reasoning-tokens.mdx).
