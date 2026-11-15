# Audit — Resume AI Lab & Career Copilot (against the repository's actual PRDs)

**Date:** 2026-11-15
**Branch:** `arena/da06e582-ai-powered-resume-job-matching`
**Base commit:** `f4b955884403fa5b77f17d2396208855e2525e20` (`develop`, "fix: finalize responsive layouts across devices")
**Working tree at audit start:** clean (`git status` → nothing to commit)
**Nature of this change:** documentation only. No product, API, schema or test code was modified in this audit.

> **Architecture constraint (added 2026-11-15).** Supabase and Vercel are **not approved** technologies
> for this project and are not used anywhere. The database is a standalone PostgreSQL instance;
> see [`architecture-deployment.md`](architecture-deployment.md) (ADR-001). Finding **X-02** below is
> superseded by the measured results in that ADR.
>
> **Why this document exists.** The request referenced "Resume AI Lab" and "Copilot" but did not restate
> their requirements. This audit is grounded in the PRDs that actually exist in the repository, not in the
> request text. Where no PRD exists, that is reported as a finding rather than invented.

---

## 0. Status update — 2026-11-15 (this branch)

Findings resolved on `arena/53b51ab7-ai-powered-resume-job-matching` (details and evidence:
[`resume-ai-lab.md`](resume-ai-lab.md) §8–§10; tests: `backend/tests/test_resume_lab_completion.py`,
`frontend/src/pages/ResumeAILab.test.jsx`):

* **AL-01 / AL-04** — profile-grounded draft exists (`input_mode="profile"`): the document is assembled from
  saved profile records, including a merged languages line and a verified-skills line; per-item `why` discloses
  which evidence was used.
* **AL-02** — all three input modes are reachable in the UI (`source_resume`, `profile`, `target_role`/`target_domain`);
  matched jobs work server-side via `external_job_id`.
* **AL-03** — the target role/domain is persisted on the version (`content.target`).
* **AL-05** — `PUT`/`DELETE /resume-versions/{id}` for drafts; `POST /resume-versions/{id}/restore` copies any
  version into a new draft (immutable history preserved).
* **AL-06** — approval confirmation is enforced server-side: `confirm_reviewed_statements` must be `true`,
  otherwise `422 {status: "needs_confirmation"}`.
* **Skill-gap (PRD §skill-gap)** — new `POST /resume-versions/analyze-jd` (structured, editable JD analysis) and
  `POST /resume-versions/skill-gap` (three categories with candidate evidence, suggested actions, `requirement_source`).
* **Evidence model** — new `GET /resume-versions/evidence` (unified, provenance-carrying; required-missing flags;
  conflicts reported, never resolved). Leaderships and languages are now first-class profile collections
  (models, migration `20261115_profile_leadership_languages.sql`, API, UI).
* **AL-07, AL-08, AL-09, X-01** — unchanged, still open (see §4).

## 1. Baseline (measured, not assumed)

### 1.1 Repository state

| Item | Value |
| --- | --- |
| Branch | `arena/da06e582-ai-powered-resume-job-matching` |
| Base | `f4b9558` on `develop` |
| Divergence | branch is at the base commit; single-commit history in this checkout (`git log --all` → 1 commit) |
| Tracked files | 253 |
| Uncommitted changes before audit | none |

Because history is squashed, the authoritative requirements are the six documents in `docs/`:

| Document | Covers | Authoritative for this audit? |
| --- | --- | --- |
| `docs/PRD_v3_ATS_Resume_SkillGap_Fixes.md` | ATS resume generation + versioning, skill-gap, resume history, multi-domain discovery, defect register | **Yes** — the only PRD covering Resume AI Lab |
| `docs/phase4-skill-gap-learning.md` | Skill-gap + learning recommendations (implemented) | Yes (adjacent feature) |
| `docs/phase3-profile-frontend.md` | Candidate Profile frontend | Reference |
| `docs/stage2-pr2a-api.md`, `docs/stage2-pr2b-api.md` | Profile API/skills contracts | Reference |
| `docs/job-description-retrieval.md` | Provider excerpt provenance | Reference |
| *(none)* | **Career Copilot** | **No PRD exists** — see CP-01 |

### 1.2 Verification commands and actual results

> **Update (2026-11-15, PR #67).** The current as-built verification baseline is **backend 628 passed / 6 skipped, frontend 311 passed (42 files)** (see [`implementation-status.md`](implementation-status.md)). The command outputs below are the dated snapshot from the original audit and are retained for historical accuracy.

Run in this environment (Python 3.11.2, Node v22.22.3) with the repository's documented harness
(SQLite test database, ML imports stubbed by the existing tests):

```sh
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt \
  fastapi sqlalchemy pydantic python-jose[cryptography] pwdlib[argon2] \
  email-validator python-multipart python-dotenv requests numpy pymupdf
.venv/bin/python -m pytest -q                 # 518 passed, 1 warning in 52.39s
cd frontend && npm ci && npm test             # 41 files / 288 tests passed
npm run lint                                  # clean
npm run build                                 # success (one >500 kB chunk warning)
```

**Interpretation:** the branch is green. Nothing in the findings below is a currently failing test — all
findings are requirement gaps, honesty/claim risks, or untested code paths.

**PostgreSQL follow-up (2026-11-15).** The suite and CI still run SQLite only, so these results are
unchanged. PostgreSQL behaviour was subsequently verified separately on a **standalone PostgreSQL 16.2**
instance (no Supabase, no Docker): all five migrations apply in order, but 9 of 17 tables have no
migration, three dated migrations cannot be re-run, and `create_all` vs migrations differ on JSON/JSONB.
Full evidence and proposals: [`architecture-deployment.md`](architecture-deployment.md) (ADR-001) and
findings D-01…D-09.

**Still not verified:** browser E2E, live Adzuna calls, any live OpenRouter/LLM call. The ML stack
(spaCy, sentence-transformers, FAISS) was not installed; the suite stubs it, as documented.

### 1.3 What already exists (so the audit does not re-plan finished work)

Both features are **substantially implemented**, not greenfield:

**Resume AI Lab** — `/resume-ai`, `frontend/src/pages/ResumeAILab.jsx` (590 lines, 10 frontend tests),
`backend/app/api/resume_versions.py` (832 lines, 5 API tests), `services/resume_tailoring.py`,
`services/resume_templates.py`, `models/resume_version.py`, `schemas/resume_version.py`,
`migrations/20261117_resume_versions.sql`.
Routes: `POST /resume-versions/preview`, `GET /resume-versions?source_resume_id=`,
`POST /resume-versions`, `POST /resume-versions/{id}/approve`, `GET /resume-versions/{id}/export/{docx|pdf}`.

**Career Copilot** — `/copilot`, `frontend/src/pages/CareerCopilot.jsx` (214 lines, 3 frontend tests),
`backend/app/api/career_copilot.py` (331 lines), bounded orchestrator (`copilot_orchestrator.py`),
fail-closed tool runtime (`copilot_runtime.py`), three owner-scoped read-only tools
(`copilot_product_tools.py`), OpenRouter adapter (`copilot_provider.py`), process-local rate limiting,
`models/copilot.py`, `migrations/20261020_copilot_conversations.sql`. 19 backend tests across four files.

---

## 2. Requirement matrix — Resume AI Lab vs PRD v3 §"automatic ATS-oriented resume generation"

| # | PRD requirement | Status | Evidence |
| --- | --- | --- | --- |
| R1 | Draft from an existing resume **and saved profile**, without retyping known information | **Not met** | `resume_tailoring.preview_resume_draft()` (`services/resume_tailoring.py:44`) accepts only `source_text`, `job_title`, `job_description`; `api/resume_versions.py` never queries `CandidateProfile` (`grep -n profile` → no hits) |
| R2 | Mode A: source resume + **chosen role/domain** | **Not met** | `ResumeDraftRequest` (`schemas/resume_version.py:13-26`) accepts exactly one of `job_description` / `external_job_id`; no role/domain field anywhere |
| R3 | Mode B: source resume + **selected job** | **API only, unreachable from UI** | `external_job_id` resolves an owned `MatchedJob` (`api/resume_versions.py:52-61`) but `previewResumeDraft`/`saveResumeVersion` (`services/api.js:158,176`) send only `job_description`; `ResumeAILab.jsx` has no job picker (`grep external_job_id` → only Applications/dashboard files) |
| R4 | Mode C: source resume + pasted job description | **Met** | `ResumeAILab.jsx:509-517`, `api.js:158` |
| R5 | Separate **named** versions per target domain/role (ML Engineer, Python Developer, …) | **Partial** | `variant_name` is free text (`ResumeVersionCreate.variant_name`); `job_title` becomes the literal `"Pasted job description"` in JD mode (`api/resume_versions.py:62`); no persisted target role/domain, no vocabulary |
| R6 | Never overwrite the source resume or other variants | **Met** | only `ResumeVersion` rows are written; no assignment to `Resume` fields in `api/resume_versions.py`; `ON DELETE RESTRICT` FK |
| R7 | Tailor **section order** to the target | **Met (deterministic)** | sections ranked by keyword overlap, `resume_tailoring.py:70-82` |
| R8 | Tailor **summary / verified skills / projects / experience wording** | **Partial / not met** | order only; no summary is generated, no verified-skills section from confirmed profile skills, wording is never rewritten |
| R9 | Never invent skills, employers, degrees, dates, certifications, achievements, metrics | **Met by construction** | draft re-uses exact source lines; edits re-checked against source (`validate_draft_sections`, `resume_tailoring.py:109+`); approval blocked when `unsupported_count > 0` (`api/resume_versions.py:177`) |
| R10 | Missing target skills stay gaps, never added as possessed | **Met (vacuously)** | no skill is ever added |
| R11 | Preview + original-vs-proposed comparison | **Met** | `ResumeAILab.jsx` side-by-side blocks (read-only source vs editable draft) |
| R12 | Factual-conflict warnings | **Met** | `factual_warning` from preview; per-item warning when an edit stops matching the source |
| R13 | Editable sections | **Met** | per-item textareas + re-save |
| R14 | User approval | **Met, but advisory flag** | `POST /{id}/approve`; see AL-06 — `confirm_reviewed_statements` defaults `false` and is not enforced |
| R15 | Valid DOCX/PDF export where supported | **Met** | hand-written DOCX/PDF with `_validate_export` round-trip check; export requires `approved` (409 otherwise) |
| R16 | Clean single-column ATS formatting, standard headings, selectable text, conventional bullets | **Implemented, weakly tested** | templates + hand-rolled PDF writer; tests assert text round-trip and page numbering, not column/structure (AL-09) |
| R17 | Do not guarantee ATS pass rates or job outcomes | **Met in copy** | Lab says the score "is not a hiring prediction"; `ATSAnalysis.jsx:59` disclaims employer ATS scoring; no "guarantee" strings anywhere (`grep -i guarantee` → only honest disclaimers) |
| R18 | If no LLM is configured, do not claim semantic AI rewriting; label a deterministic baseline or report the capability as unavailable | **Partial** | the UI does say "reorders exact source lines; it does not generate new candidate claims", but there is no capability state and the product name/labels ("Resume AI Lab", "Tailor using source evidence") imply AI (AL-08) |

---

## 3. Requirement matrix — Career Copilot

There is **no PRD, design note, or README section** for this feature (CP-01). The contract below is
reverse-engineered from the implementation and the PRD v3 principles (no fabrication, provenance,
ownership, no secrets). It is a *proposal for review*, not an established baseline.

| # | Observed contract | Verified? |
| --- | --- | --- |
| C1 | Candidate-only (`require_candidate`) for all routes; conversation ownership enforced with uniform 404 | Yes — `career_copilot.py:85`, test `test_candidate_can_create_list_load_and_delete_owned_conversation` (foreign id → 404) |
| C2 | Tools are an explicit allowlist, schema-validated, read-only; write tools must require approval; no shell/SQL/network | Yes — `copilot_runtime.py`, tests in `test_copilot_runtime.py` (6) |
| C3 | Server-derived identity only; `ActorContext` never from model output | Yes — `copilot_runtime.py`, `career_copilot.py` |
| C4 | Bounded reasoning: ≤4 model rounds, ≤4 tool calls/turn, ≤8 000 chars per message / assistant text, ≤20 000 chars history, ≤10 history messages | Yes — `copilot_orchestrator.py:10-16` |
| C5 | Provider errors never leak URLs/keys; missing config → 503 with a safe message | Yes — orchestrator wraps model exceptions (`copilot_orchestrator.py:88-92`); provider 503 test |
| C6 | Per-message provenance surfaced in the UI ("Sources used") and persisted (`context_sources`) | Yes — `_context_sources()`, `CopilotMessage.context_sources` |
| C7 | Honest scoring language passed to the model and enforced in tool payloads ("compatibility signal, not hiring probability") | Prompt-level only (CP-05) |
| C8 | Rate limiting on chat/tool calls | Implemented but per-IP/process-local and untested (CP-03) |

---

## 4. Findings register

Severity: **P0** blocker, **P1** required-by-PRD, **P2** correctness/UX defect or hardening gap, **P3** polish.

### Resume AI Lab

| ID | Sev | Finding | Evidence / impact |
| --- | --- | --- | --- |
| **AL-01** | P1 | **Saved profile is not used to build the draft.** PRD R1 requires resume **+ profile** so the candidate does not retype known information. The draft only reorders resume lines; confirmed profile skills, education, experience, projects and certifications are ignored. | `services/resume_tailoring.py:44`, no `CandidateProfile` query in `api/resume_versions.py` |
| **AL-02** | P1 | **Only 1 of 3 required input modes is reachable.** Mode B exists server-side but has no UI; Mode A (role/domain) does not exist at all. | `schemas/resume_version.py:13-26`, `api.js:158`, `ResumeAILab.jsx:356-370` |
| **AL-03** | P1 | **No persisted target role/domain.** Versions are distinguished by free-text `variant_name` only, and every JD-mode version is titled "Pasted job description". PRD R5 wants separate versions per target role/domain. | `api/resume_versions.py:62`, `resume_versions` migration (no role column) |
| **AL-04** | P2 | **No "verified skills" section.** PRD R8 asks for tailoring of verified skills; profile-confirmed skills never reach the document. Overlaps AL-01 but is separately testable. | same as AL-01 |
| **AL-05** | P2 | **Dead end after a flagged edit.** A saved version is immutable: `POST` only creates, and there is no `DELETE`/`PATCH` route. If a candidate edits text so it no longer matches the source, `unsupported_count > 0` blocks approval (422) and therefore export (409) **forever** for that row; the UI offers no delete, no "duplicate and edit", and no "restore source text" action. | routes listed at `api/resume_versions.py:78-789`; approval gate `:177`; export gate `:800` |
| **AL-06** | P2 | **Approval confirmation is not enforced.** `confirm_reviewed_statements` defaults to `False` and approval succeeds regardless; only `unsupported_count == 0` is checked. The PRD's "user approval" step is therefore not a real gate at the API level. | `api/resume_versions.py:161-186`; `schemas/resume_version.py` `ResumeVersionApprovalIn` |
| **AL-07** | P3 | **ATS score juxtaposed with the draft.** The preview shows `analysis.overall_score` ("Source text comparison score … not a hiring prediction") directly above the editable draft and the export flow. Copy is compliant, but the placement invites reading it as a quality/ATS score. | `ResumeAILab.jsx` preview block |
| **AL-08** | P3 | **No capability disclosure state.** PRD R18 wants an explicit "deterministic baseline vs. AI rewriting" statement. Honest microcopy exists, but nothing detects/reports whether an LLM is configured, and the feature name implies AI. | `ResumeAILab.jsx` header + preview copy |
| **AL-09** | P3 | **ATS formatting claims are weakly tested.** Template/PDF/DOCX structure is verified only by text round-trip and page count; no test asserts single-column layout, standard headings, or bullet conventions. | `backend/tests/test_resume_versions_api.py`, `test_resume_pdf_layout.py` |

### Career Copilot

| ID | Sev | Finding | Evidence / impact |
| --- | --- | --- | --- |
| **CP-01** | P0 | **No PRD or design document exists** for Copilot (docs/ has none; README never mentions it). Scope, acceptance criteria and "done" cannot be verified against a spec — only against the code. | `docs/` inventory; `grep -i copilot README.md` → 0 hits |
| **CP-02** | P1 | **README is stale.** It documents only the MVP flow; Resume AI Lab, ATS Analysis, Career Copilot, Applications and Recruiter features, their routes, env vars (`COPILOT_*`) and the three new migrations are undocumented. This contradicts PRD v3's "document actual results" gate. | `README.md` (1 218 lines, MVP scope); `.env.example` is the only `COPILOT_*` reference; `migrations/README.md` is current but unlinked |
| **CP-03** | P1 | **Rate limits are per-IP and process-local.** `SlidingWindowRateLimiter` keys on `request.client.host` only, so all users behind one NAT/proxy share a bucket, limits reset per worker and don't hold with multiple workers; **no test covers 429**. | `services/rate_limit.py:27-70`; `grep 429 backend/tests/test_copilot_api.py` → none |
| **CP-04** | P2 | **Unused public endpoint.** `POST /copilot/tools/execute` exposes the tool registry to any candidate; the frontend never calls it (`grep tools/execute frontend/` → 0 hits). Redundant attack surface and API surface. | `api/career_copilot.py:218-236` |
| **CP-05** | P2 | **Grounding is prompt-only.** Assistant text is persisted and shown verbatim; there is no output validation, no "personal-fact answer without a tool call" warning, and no claim-level citation. The "Sources used" panel is descriptive, not enforced. | `copilot_orchestrator.py` (returns model text unchanged); `_context_sources()` |
| **CP-06** | P2 | **Frontend coverage is thin and error UX is incomplete.** 3 tests cover send/loading/sources, wrapping, and provider-missing. Untested: delete, conversation switching, 404/429/502, 401 expiry, retry. The error banner has no retry control. | `pages/CareerCopilot.test.jsx` (81 lines) vs 19 backend tests |
| **CP-07** | P3 | **Synchronous provider call blocks a worker** (5 s connect / 45 s read), no streaming, no token/cost accounting. | `copilot_provider.py` `requests.post(..., timeout=(5,45))` |
| **CP-08** | P3 | **Conversation list is unpaginated**; the title is auto-truncated from the first message and cannot be renamed. | `api/career_copilot.py:128-170` |

### Cross-cutting

| ID | Sev | Finding | Evidence / impact |
| --- | --- | --- | --- |
| **X-01** | P1 | **Multi-domain job discovery (PRD v3 BUG-06) is not implemented.** The search query is derived from resume text by `build_job_query`; there is no role/domain parameter, and `CandidateProfile.preferred_domains` is unused for search. This is also what blocks AI Lab Mode A (AL-02). | `api/matching.py:31` (`/match/{resume_id}?top_k`), `jobs/query_builder.py:31`, `models/profile.py:70` |
| **X-02** | P2 | **PostgreSQL was unverified.** *Now measured on standalone PostgreSQL 16.2:* migrations apply, JSONB round-trips and DB constraints hold — but 9/17 tables have no migration, three dated migrations are not re-runnable, and `create_all` produces `json` where migrations produce `jsonb`. Tracked as D-01…D-09 in [`architecture-deployment.md`](architecture-deployment.md). | ADR-001 §3 |
| **X-03** | P3 | **No browser E2E, no live-provider or live-LLM smoke** anywhere in the repo; UI behaviour is asserted with jsdom only. | consistent with `docs/phase*.md` boundaries |

**Positive findings worth keeping:** source resume immutability, "no invented facts" enforcement at both
save and approve, provenance on every draft item, no-store on all private responses, fail-closed tool
runtime with a hard call budget, server-derived actor identity, uniform 404 for foreign resources, and
honest, non-guaranteeing copy on match/ATS scores. These are the invariants later phases must not break.

---

## 5. Proposed implementation phases

Sequenced so that no phase depends on an unapproved decision, and so each phase is independently reviewable.
Every phase ends with: backend suite, frontend suite, lint, production build, and an explicit
"verified / not verified" note.

### Phase 0 — Contract and baseline documentation (docs only, ~1 review)
- Write `docs/resume-ai-lab.md` (as-built contract: routes, schemas, provenance rules, version lifecycle)
  and `docs/career-copilot.md` (**proposed** contract for review — it does not exist today, CP-01).
- Bring `README.md` up to date: feature list, routes, `COPILOT_*` configuration, the three migrations,
  and this audit's baseline results (CP-02).
- No code, schema or test changes.
- **Exit criteria:** reviewer approves the Copilot contract; README matches reality; baseline table reproduced by CI.

### Phase 1 — AI Lab requirement gaps (P1)
- **1a (AL-01/AL-04):** profile-grounded draft. Build "verified skills", education, experience, projects and
  certifications sections from the saved profile, each item carrying `evidence: {source_type: "profile", source_id}`;
  merge with source-resume sections without duplicating lines; missing target skills remain gaps and are never added.
- **1b (AL-02/R3):** matched-job input mode in the UI (reuse the existing owned `MatchedJob` lookup; no new provider call).
- **1c (AL-03/R5):** persist a validated `target_role` (reuse the `ROLE_RULES` vocabulary in `jobs/query_builder.py`)
  plus a migration, and use it as the version title; keep `variant_name` free text.
- **1d (AL-02/R2):** resume + role/domain mode (depends on 1c; does **not** require X-01).
- **Tests:** profile-only candidate, resume-only candidate, profile+resume dedupe, no-target-skill-added,
  unmatched/foreign job id 404, role validation, version title/role persistence, SQLite + (if available) Postgres.
- **Exit criteria:** all three PRD input modes work end-to-end; no new claim can be approved without evidence.

### Phase 2 — AI Lab version lifecycle and honesty (P2)
- **(AL-05)** Add `DELETE /resume-versions/{id}` (drafts only) and either `PATCH` draft content or an explicit
  "save as new version" flow, so a flagged edit is recoverable; UI: delete, retry, "revert to source".
- **(AL-06)** Require `confirm_reviewed_statements: true` for approval (422 otherwise) with a UI checkbox.
- **(AL-07/AL-08)** Capability banner: state whether rewriting is deterministic or LLM-backed, and move/rename
  the ATS comparison score so it cannot be read as a pass prediction.
- **(AL-09)** Structural export assertions (single column, standard headings, selectable text, bullet glyphs).
- **Exit criteria:** no permanently un-approvable version can be created; approval gate is enforced server-side.

### Phase 3 — Copilot hardening (P1/P2)
- **(CP-03)** User-keyed (authenticated id) sliding window + explicit documentation of the single-process
  constraint, plus 429 tests (chat and tool scopes).
- **(CP-04)** Remove `POST /copilot/tools/execute` (or gate it to non-production and document it as diagnostic).
- **(CP-06)** Frontend tests for delete, switching, 404/429/502, 401 expiry; add retry to the error banner.
- **(CP-05)** Documented acceptance criteria for grounded answers + a "no tool was used for a personal-fact
  question" disclosure in `context_sources`.
- **Exit criteria:** contract in `docs/career-copilot.md` is met and tested; rate-limit tests fail without the fix.

### Phase 4 — Cross-cutting verification (P2/P3)
- **(X-02 → D-01…D-09)** Standalone PostgreSQL is now verified manually (ADR-001 §3). Remaining work: close
  the baseline-migration gap (D-01), add a migration ledger (D-02), fix JSONB parity (D-03), and add a
  PostgreSQL CI job (D-08). Each item needs its own approval — see ADR-001 §10.
- **(X-01)** Multi-domain job discovery (BUG-06) as its **own** PR: `/jobs/match/{resume_id}?role=` + UI selector
  + `preferred_domains` wiring. Deliberately separate because it changes the locked matching pipeline's inputs.

---

## 6. Decisions required before implementation

1. **Phase 0 now?** Docs-only; establishes the Copilot contract that everything else is measured against.
2. **Copilot PRD source:** accept the reverse-engineered contract in this audit as the baseline (then fix gaps),
   or supply the intended spec first.
3. **AI Lab drafting engine:** stay deterministic-only (fully PRD-compliant, no provider cost, keeps the
   "no invented facts" guarantee trivially true) or add an LLM rewriter behind the existing `COPILOT_*`
   provider with mandatory honest labelling and the same evidence checks. The second is materially larger
   and changes the truthfulness risk profile.
4. **X-01 (role/domain job discovery)** in scope for this branch, or deferred to its own PR?

## 7. Boundaries of this audit

Verified: source reading of every relevant module, route table, and migration; the full backend and frontend
suites; lint; production build; ownership/authorization tests as they exist.
Not verified at audit time: browser E2E (X-03), live Adzuna results, live LLM responses, and the full ML
dependency stack (`requirements.txt` not installed in this sandbox). PostgreSQL behaviour was verified
afterwards on a standalone instance — see ADR-001 §3.
No claim in this document asserts a test passed unless it was run here.
