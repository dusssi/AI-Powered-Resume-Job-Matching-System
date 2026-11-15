# Independent Final Audit — PR #67 (Resume AI Lab completion)

**Date:** 2026-11-15 · **Auditor role:** independent Senior Staff Engineer / Security Reviewer / QA Lead / DB Migration Auditor · **Scope:** PR #67 only (`arena/53b51ab7-ai-powered-resume-job-matching` → `develop`).

This audit does not trust the PR description, the implementation docs, or prior audit summaries; every finding below was re-derived from the code at the audited commit and, where marked, re-executed.

---

## 1. Executive verdict

**APPROVE WITH CONDITIONS** — the PR is technically sound to merge once the merge owner is satisfied on the items in §10. It must **not** be merged by the author of this branch; the repository owner reviews local synchronization, final testing and merge approval separately.

- No Critical findings. No security vulnerabilities confirmed.
- Two confirmed Medium defects (AUD-01, AUD-03) that the implementation's own docstrings over-claim, and several Low/informational items.
- All mandatory gates pass at `9fa913d`: backend `625 passed, 6 skipped` (1 warning), frontend `311 passed (42 files)`, `npm run lint` clean, `npm run build` OK; CI on the PR is green (Backend 3m54s · Frontend 1m18s · PostgreSQL migrations 2m53s).
- No `APPROVE` because two confirmed findings contradict documented behaviour; no `REQUEST CHANGES` because nothing confirmed is functionally broken, data-destroying, or security-relevant, and the fix is small and additive.

**Do not merge from this branch/session.** Merge decision remains with the repository owner.

---

## 2. PR and branch verification (Phase 1)

| Item | Value |
|---|---|
| Repository | `dusssi/AI-Powered-Resume-Job-Matching-System` |
| PR | https://github.com/dusssi/AI-Powered-Resume-Job-Matching-System/pull/67 — **OPEN**, base `develop`, head `arena/53b51ab7-ai-powered-resume-job-matching` |
| Head SHA audited | `9fa913d9b769f5afde6124ad41b049cad5a7a365` (local `HEAD` == `origin/arena/53b51ab7-…`) |
| Base | `develop` @ `1af7cccdf8d2467fafa85ef25f0636a7bb7084e0` (fetched and verified) |
| Commits on PR | 1 (`9fa913d` "Resume AI Lab completion: JD intelligence, evidence-based skill gap, unified evidence model") |
| Diff | 38 files, +3813/−190 |
| Mergeability | MERGEABLE; 0 comments, 0 reviews, no unresolved threads |
| CI (all COMPLETED, pass) | Backend tests **success** 3m54s · Frontend tests/lint/build **success** 1m18s · PostgreSQL migrations **success** 2m53s |
| Unrelated commits | None — single squashed commit on top of the base |
| Uncommitted changes at audit start | None (`git status` clean apart from this audit's scratch files, which live in `/tmp`) |

**Freshness check:** PR head == local HEAD == `9fa913d…`; nothing newer exists on the remote branch. All findings are against this SHA.

---

## 3. Feature-wise audit matrix

| Area | Verdict | Evidence |
|---|---|---|
| A. Unified evidence model (`candidate_evidence.py`) | **Partial / over-claimed** | AUD-01, AUD-02 confirmed |
| B. JD analysis (`jd_analysis.py`, `analyze-jd`) | Pass with notes | Deterministic, no LLM, honest `confidence_notes`; heuristics are best-effort by design; needs-input gating confirmed |
| C. Skill-gap analysis (`jd_skill_gap.py`, `skill-gap`) | Pass with notes | AUD-03 confirmed; never auto-inserts job skills; `verification_available` honesty rule verified in code |
| D. Resume tailoring / preview / save / immutability (`resume_versions.py`, `resume_tailoring.py`) | Pass | `with_for_update` allocator; approved versions refuse PUT/DELETE (409); unsupported counts block approval |
| E. Approval → export pipeline (approve → DOCX/PDF) | Pass | Export requires `approval_status == "approved"` (409); PDF validated 1-page A4 + Caladea embed; filename sanitized; `no-store` + `nosniff` headers |
| F. Restore flow (`POST /{id}/restore`) | Pass with minor notes | New draft, `content.restored_from` recorded, version-number allocator locked; component test coverage only via `ResumeAILab.test.jsx` |
| G. Profile completeness / Leadership / Languages (API, models, migration) | Pass | Uniform 404 ownership collapses; caps enforced; language dedupe = normalized unique constraint + pre-check + race-safe `_commit_or_language_conflict` → 409; additive migration matches ORM |
| H. Database / migration safety | Pass (CI-verified only) | Additive-only `20261115_…`; baseline regenerated in lock-step (CI asserts `git diff --exit-code` on baseline); checksums enforced by runner; see §7 limitations |
| I. Security (ownership, injection, headers, CORS, secrets) | Pass | Owner-scoped queries everywhere checked; no raw SQL string interpolation seen; JWT required; recruiter role denied (`require_candidate`); no secrets in diff |
| J. Frontend integration | Pass with notes | API client consistent; `JdAnalysisPanel` has no dedicated test file (covered indirectly via `ResumeAILab.test.jsx`); duplicate token logic in 2 places (minor) |

---

## 4. Findings by severity

### Critical
None.

### High
None.

### Medium

**AUD-01 — Only the selected source resume contributes evidence items; the rest of the caller's resume library appears only as metadata.**
- **Status:** Confirmed (reproduced).
- **Location:** `backend/app/services/candidate_evidence.py::_resume_items` (line ~128), consumed by `build_candidate_evidence(..., resumes=...)` (line 269) and surfaced by `GET /resume-versions/evidence` (`backend/app/api/resume_versions.py::candidate_evidence`).
- **Root cause:** `_resume_items(resume)` is called with the single selected resume; `resumes` (the caller's full library) is only serialized into the top-level `resumes: [{id, filename, uploaded_at}]` metadata array. No evidence `item` of `source_type: "source_resume"` is ever created for the other resumes — not their skills, not their text.
- **Reproduction (executed 2026-11-15):** seeded a user with two resumes (`a.pdf` skills `["Python"]`, `b.pdf` skills `["Kubernetes"]`) and a profile with the skill `Python`; called `build_candidate_evidence(resume=a, …, resumes=[a, b])`. Result: `resumes listed: ['a.pdf', 'b.pdf']`, `item sources: [('profile', 1), ('source_resume', 1)]` — **no evidence item from `b.pdf`** (its `Kubernetes` skill is carried nowhere), counts `{'skills': 2, 'summary': 1}`.
- **Why it matters:** the endpoint docstring and `docs/resume-ai-lab.md` describe a "resume library"-wide evidence model; the UI (`EvidenceInventory`) will truthfully show other resumes exist but will never attribute a single evidence item to them. Candidates curating multiple tailored resumes get a misleading picture of "what the AI Lab can see".
- **Recommended fix:** either (a) ingest each caller-owned resume in `build_candidate_evidence` as `source_type: "source_resume"` items with their `source_id` set per resume (all are owner-scoped by the caller query, so no tenancy risk), capping items per resume; or (b) narrow the docs/docstring to "selected source resume + profile; the library is listed for reference only". Option (a) is the honest implementation of the advertised contract.
- **Regression test required:** seed 2 resumes with distinct skills; assert items exist for **both** `source_resume` ids.
- **Severity:** Medium (functional gap vs. documented contract; no data loss, no tenancy leak).

**AUD-03 — Skill-gap evidence pointers lack stable source-record IDs.**
- **Status:** Confirmed (code inspection; no runtime defect produced).
- **Location:** `backend/app/services/jd_skill_gap.py::_candidate_evidence_for` (lines ~63–137) — every emitted evidence dict carries `source_type`, `field`, `excerpt`, `source_label` but **no `source_id`** (no profile skill id, project id, experience id, certification id, leadership id or resume id).
- **Root cause:** the function receives ORM rows but never reads `.id`.
- **Why it matters:** the UI renders evidence excerpts but cannot deep-link/highlight the originating record; audits and the "close this gap by recording the skill" workflow can't reference a stable record identity; the model is inconsistent with the sibling `candidate_evidence` items, which **do** carry `source_id`.
- **Recommended fix:** add `source_id=row.id` (and `source_id=None` for the `source_resume` text case, or the resume id if available — prefer passing `resume_id` into the function). Cheap, additive, no contract break (extra key).
- **Regression test required:** assert every `candidate_evidence` entry in a skill-gap report carries a `source_id` matching the seeded row.
- **Severity:** Medium (traceability/audit weakness in an "evidence-based" feature whose whole value proposition is provenance).

### Low

**AUD-02 — Conflict detection is limited to profile-internal duplicates; resume-vs-profile and cross-record contradictions are not detected.**
- **Status:** Confirmed (scope limitation, consistent with code).
- **Location:** `backend/app/services/candidate_evidence.py::_conflicts` (line 134) — only education/experience/project rows **within the profile** are compared. Nothing compares profile vs. the selected/other resume text (e.g. same employer with different dates, a certification named in the resume but absent from profile, years-of-experience contradictions).
- **Assessment:** this is a **design limitation, documented implicitly** ("Conflicts are reported, never resolved automatically") rather than a defect — but the docstring says "contradictory facts found between records", which a reasonable reader will read as cross-source. Reported as Low because detection quality is best-effort and the report never fabricates: absence of a reported conflict ≠ absence of contradiction.
- **Recommended fix:** (a) narrow the doc wording to "within the saved profile", and/or (b) add high-precision cross checks only (exact employer-name + different end-year; identical certification name on resume text vs. profile with different issuer/year). Do **not** attempt fuzzy NLP contradiction detection — false positives would erode the "verified" promise.
- **Regression test required (if (b)):** seeded contradiction fixtures + a no-false-positive fixture.
- **Severity:** Low.

**AUD-04 — Historical audit doc retains a stale verification baseline.**
- **Status:** Confirmed (documentation drift, mostly historical).
- **Location:** `docs/audit-resume-ai-lab-copilot.md` §1.2 still reports `518 passed` / `288 tests` / Python 3.11.2 and §1.3 describes the pre-completion state ("5 API tests"), while `docs/implementation-status.md` and `docs/resume-ai-lab.md` report the current `625/311` baseline. `README.md` and `docs/audit-resume-ai-lab-copilot.md` also still show `572 passed` in places (README line ~1394, implementation-status line ~19).
- **Assessment:** the audit doc is explicitly a dated snapshot (its "PostgreSQL follow-up" note says the suite results are unchanged), so staleness is partly intentional — but a reader cannot tell which numbers are authoritative without cross-checking three files.
- **Recommended fix:** add a dated "current as-built verification" box at the top of `docs/audit-resume-ai-lab-copilot.md` pointing to `docs/implementation-status.md` for the live baseline, or update README/implementation-status stale lines to 625/311.
- **Severity:** Low (docs only; no code path affected).

**Restore flow visibility (informational).** `POST /{version_id}/restore` is implemented and tested at the API level (`test_resume_lab_completion.py::test_restore_*`) and wired in `ResumeAILab.jsx`, but the restored copy's provenance (`content.restored_from`) is never rendered in the UI and has no dedicated frontend assertion beyond the mocked call. Not a defect; flagged for completeness.

**Component-test coverage gap (informational).** `frontend/src/components/resume/JdAnalysisPanel.jsx` has no dedicated `*.test.jsx`; it is exercised indirectly through `ResumeAILab.test.jsx` (analyze → gap → evidence inventory flows). Acceptable today; a component-level test would pin the edit-lists-win contract.

**Duplicated token logic (informational).** `_TARGET_TOKEN_RE`-style job-token matching appears both in `jd_analysis.py` (competency/skill matching) and `resume_tailoring.py` (`_target_terms`). Pure duplication, no divergence observed this release; consider extracting to a shared module on the next refactor.

**Dead helper (informational).** `backend/tests/test_resume_lab_completion.py::_get_profile_row` is defined but unused.

---

## 5. AUD-01 … AUD-04 independent reassessment

| ID | Re-derived status | Evidence |
|---|---|---|
| AUD-01 | **CONFIRMED — not fixed** | Runtime reproduction (above): other caller-owned resumes appear only in the `resumes` metadata list; zero evidence items are sourced from them. |
| AUD-02 | **CONFIRMED as scope limitation (not a correctness bug)** | `_conflicts(profile)` compares only intra-profile rows; no resume↔profile or cross-record checks exist. Doc wording overstates ("between records"). |
| AUD-03 | **CONFIRMED — not fixed** | `jd_skill_gap._candidate_evidence_for` never emits `source_id`; sibling evidence model does. Traceability gap in an evidence-provenance feature. |
| AUD-04 | **PARTIALLY FIXED** | The completion rewrite updated `docs/implementation-status.md`, `docs/resume-ai-lab.md` and `docs/phase3-profile-frontend.md` to the 625/311 baseline, but `README.md`, `docs/audit-resume-ai-lab-copilot.md` and one line of `docs/implementation-status.md` still cite `572`/`518`/`288`. Stale baselines persist. |

Priority order for remediation: AUD-01 → AUD-03 → AUD-04 → AUD-02 (docs wording).

---

## 6. Security assessment

- **Ownership / tenancy:** every new endpoint (`analyze-jd`, `skill-gap`, `evidence`, `restore`) resolves the caller's resume and matched job via `_owned_resume_and_job` (`Resume.user_id == user.id`, `MatchedJob.user_id == user.id AND MatchedJob.resume_id == resume.id`) and returns the uniform 404 otherwise; profile access goes through `_candidate_profile`/`_owned_item_or_404`; versions check `ResumeVersion.user_id == user.id`. Recruiter role is rejected by `require_candidate` on all new routes (verified in `test_app_integration.py` route matrix). **No IDOR found.**
- **Approval/export integrity:** approve requires explicit `confirm_reviewed_statements is True` (else 422 `needs_confirmation`), refuses double-approval (409), refuses when `unsupported_count` or non-grounded summary (422); export requires `approval_status == "approved"` (409); PDF is machine-validated (1 page, A4, Caladea embed) and export filenames are sanitized with `re.sub(r"[^A-Za-z0-9_-]+", "-", …)`; responses carry `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`.
- **Injection:** no raw SQL built from user input on the new paths (SQLAlchemy `select()` throughout); the only f-string SQL is the test harness's `CREATE DATABASE`/`DROP DATABASE` with a server-generated UUID name (`test_postgres_schema.py`), not reachable from the app.
- **Secrets:** the diff was scanned for key/token/password patterns — only test fixtures and `ci-only-not-for-production` CI values; **no credentials committed.**
- **Untrusted input:** JD text is bounded (`MIN_JD_CHARS`/`MAX_JD_CHARS` in `jd_analysis.py`); PDF export validation failures collapse to 422; uploaded-resume text is only read, never executed or rendered as HTML (excerpts are JSON; React escapes by default).
- **DoS surface:** skill-gap does O(skills × records) regex scans — bounded by JD size cap (60 keywords max, `_MAX_KEYWORDS`) and profile caps enforced at write time; acceptable.
- **Headers/CORS:** unchanged by this PR; preview endpoints set `no-store`. No `Access-Control-Allow-Origin: *` introduced.

**Result: no Critical/High security findings.** Residual risks are the shared ones the platform already carries (JWT storage in `localStorage`, etc.) and are out of scope for this PR.

---

## 7. Database / migration assessment

- `backend/migrations/20261115_profile_leadership_languages.sql` is **additive only**: two new tables (`profile_leadership`, `profile_languages`), two indexes, FK `ON DELETE CASCADE` to `candidate_profiles`, unique constraint on `(profile_id, normalized_name)` mirroring the ORM's `UniqueConstraint`. **No existing table, column, index or row is altered; no destructive statements.**
- `backend/migrations/000_baseline_core.sql` was regenerated in lock-step and **contains** both new tables; CI's "Verify the baseline matches the ORM metadata" step asserts `git diff --exit-code` on the baseline after regeneration — so baseline↔ORM drift is gated, not aspirational.
- `backend/app/database/startup.py::validate_schema` fail-fasts on a PostgreSQL deployment when tables are missing or `schema_migrations` ledger rows are unapplied; SQLite test path is intentionally skipped.
- Migration runner: SHA-256 checksums per file, drift → `SystemExit` (`test_postgres_schema.py::test_migrations_are_idempotent_and_detect_checksum_drift`); re-application on an applied database is a no-op.
- **Limitations (not executed here):** there is no live PostgreSQL in this workspace; the migration was verified only through the PR's green "PostgreSQL migrations" CI job (2m53s) and by reading the SQL. The user-mandated instruction stands: never reset/truncate/drop tables — none of the deliverable paths does so; the CI job applies to a throwaway `ci_migrate` database.
- ORM model definitions match the migration (`profile.py`: `ProfileLeadership`/`ProfileLanguage`, `normalized_name` auto-derived by validator + `before_insert`/`before_update` events; `uq_profile_languages_profile_normalized_name` present in both).

**Result: migration is safe and reversible-by-omission (tables can be dropped in a maintenance window without touching other data). No blocking findings.**

---

## 8. Test and verification audit (executed 2026-11-15, this workspace)

Commands and exact results at `9fa913d`:

| Command | Result |
|---|---|
| `.venv/bin/pip check` | No broken requirements (54 packages) |
| `cd backend && ../.venv/bin/python -m pytest -q` | **625 passed, 6 skipped** (PostgreSQL-only module), 1 warning (Starlette deprecation), 88.29s |
| `cd frontend && npm test` | **311 passed (42 files)**, 63.64s |
| `cd frontend && npm run lint` | clean (no output) |
| `cd frontend && npm run build` | ✓ built in ~0.5s (one >500 kB chunk advisory, pre-existing) |
| `npx vitest run src/pages/ResumeAILab.test.jsx src/services/api.test.js` | 2 files, 31 passed |
| `gh pr checks 67` (earlier this session) | Backend pass 3m54s · Frontend pass 1m18s · PostgreSQL migrations pass 2m53s |
| AUD-01 runtime reproduction (seeded SQLite via `build_candidate_evidence`) | reproduced, see §4 AUD-01 |

**Coverage highlights (read, not re-derived by tool):** `test_resume_lab_completion.py` (restore, analyze-jd, skill-gap, evidence, leadership/languages), `test_resume_versions_api.py` (approval gate, export parity, 422/409 paths), `test_resume_lab_modes.py` (draft immutability), `test_app_integration.py` (route×role matrix incl. new routes), `test_postgres_schema.py` (migration runner contract).

**Limitations — what was NOT verified:**
- **No browser/E2E automation was executed** (no Playwright run). Frontend correctness is at jsdom/unit level only.
- **No live Adzuna / OpenRouter / LLM call** was made; all provider paths remain mocked or deterministic as documented.
- **No live PostgreSQL** exists in this workspace; migration safety rests on the CI job and SQL/ORM cross-reading (§7).
- The ML stack (spaCy/sentence-transformers/FAISS) is not installed here; tests stub it, as documented.
- Coverage tooling was not run, so no coverage percentage is claimed.

---

## 9. Requirement traceability (what this PR set out to deliver)

| Requirement | Status | Evidence |
|---|---|---|
| JD intelligence: deterministic structured analysis, editable | **Met** | `jd_analysis.py::analyze_job_description`; exposed at `POST /resume-versions/analyze-jd`; editable lists in UI; `confidence_notes` honesty model |
| Evidence-based skill gap, 3 categories, never auto-inserts | **Met** | `jd_skill_gap.py`; `skill-gap` endpoint; `verification_available` + `suggested_learning_action` curated-only resources |
| Unified evidence model with provenance | **Partial** | Profile + selected resume evidence items and missing/conflict reporting present; **AUD-01** (library resumes not ingested) and **AUD-03** (no stable IDs in gap evidence) |
| Approval → immutable export pipeline | **Met** | 409 export gate, 422 approval gates, machine-validated PDF/DOCX parity tests |
| Restore without mutating history | **Met** | New draft + `restored_from`; version-number allocator under `with_for_update` |
| Profile: leadership + languages collections | **Met** | Models, schemas, API (caps, dedupe, 409 race-safe), additive migration, UI CRUD, tests |
| Nothing fabricated; no heavyweight ML dep; docs as-built | **Met** | Vocabulary matching only; no new ML dependency; docs updated (with residual stale lines, AUD-04) |
| CI green | **Met** | §2 |

---

## 10. Merge-readiness decision and remediation checklist

**Decision: APPROVE WITH CONDITIONS — mergeable only after the owner accepts the conditions below; this session will not merge.**

Conditions, in priority order:

1. **AUD-01** — ingest caller-owned resume library evidence items (or explicitly narrow the documented contract) + regression test.
2. **AUD-03** — add `source_id` to skill-gap evidence entries + regression test.
3. **AUD-04** — reconcile stale verification baselines (README, audit doc, one implementation-status line) or add a dated pointer to the authoritative baseline.
4. **AUD-02** — narrow the "between records" doc wording (optional; or implement high-precision cross checks with tests).
5. Owner to re-run the full suite locally on the merge candidate and confirm the PostgreSQL workflow once more after any push.
6. Repository owner performs the merge; do not auto-merge, do not push to `develop`.

**Recommended non-blocking follow-ups:** dedicated `JdAnalysisPanel` component test; render `restored_from` in the UI; extract the shared token-matching helper; remove the unused `_get_profile_row` helper.

**Out of scope / explicitly not claimed:** browser E2E, live provider integrations, live PostgreSQL in-workspace, coverage percentages, production performance.

**Verification limitations restated:** see §8. This audit's green signals are unit/integration tests, the PR's CI, and the executed commands listed — nothing more.

---

## Remediation addendum (2026-11-15, post-audit, same branch)

The audit was delivered first (as instructed); the confirmed findings were then fixed on
`arena/53b51ab7-ai-powered-resume-job-matching`. The original findings above are kept as the record
of what was found; this addendum records what changed.

| Finding | Resolution | Verification |
|---|---|---|
| AUD-01 (Medium) | **Fixed.** `build_candidate_evidence` now ingests every caller-owned resume's detected skills as `source_resume` evidence items (60-skill cap per resume, per-name de-duplication, `source_id` set per resume); the selected resume is ingested first. Foreign users' resumes are still excluded at query time. | New regression test `test_evidence_endpoint_ingests_every_caller_resume`; full backend suite re-run |
| AUD-03 (Medium) | **Fixed.** Every `candidate_evidence` entry emitted by `jd_skill_gap._candidate_evidence_for` now carries `source_id` (profile row id via `getattr(..., "id", None)`, resume id passed through as `resume_id` — `int \| None`, default keeps duck-typed/legacy callers safe). The `/skill-gap` endpoint passes `resume_id=resume.id`. | New tests `test_jd_skill_gap_evidence_carries_stable_source_ids` and `test_jd_skill_gap_endpoint_evidence_ids_match_stored_rows` |
| AUD-04 (Low) | **Fixed.** README.md and `docs/implementation-status.md` now cite the current baseline (625/311, as-built commands), README's branch/base reference updated to PR #67's branch, "six migrations" corrected to the seven files PR #67 ships; `docs/audit-resume-ai-lab-copilot.md` §1.2 carries a dated pointer to the authoritative baseline; `docs/resume-ai-lab.md` conflict-scope and `source_id` wording updated. Historical milestone rows were left untouched. | docs-only |
| AUD-02 (Low) | **Partially addressed as scoped.** The `_conflicts` and module docstrings now state precisely that conflict detection covers the saved profile only (no resume↔profile comparison is attempted); `docs/resume-ai-lab.md` says the same. Cross-record conflict detection itself is **not** implemented — it remains a design limitation, deliberately, to avoid false positives eroding the "verified" contract. | docs/docstring only, by design |

**Re-verified after the fix (2026-11-15):** `python -m pytest -q` → **628 passed, 6 skipped**
(+3 new regression tests), 1 warning, 82.86s · frontend `npm test` → **311 passed (42 files)** (frontend untouched) ·
`npm run lint` → clean (unchanged, frontend untouched).

**Still not verified (unchanged):** browser/E2E automation; live Adzuna/OpenRouter calls; live
PostgreSQL in this workspace (migration safety rests on the PR's green "PostgreSQL migrations" CI
job and SQL/ORM cross-reading); coverage percentages.

**Merge decision unchanged:** APPROVE WITH CONDITIONS; the repository owner merges. Nothing in this
addendum merges, rebases or force-pushes anything.
