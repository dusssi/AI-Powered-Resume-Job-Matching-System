# Resume AI Lab — as-built contract

**Status:** implemented and verified on this branch (see §9). This document records what the code actually
does; it is not a wish list. Resolved and remaining audit findings are tracked in
[`audit-resume-ai-lab-copilot.md`](audit-resume-ai-lab-copilot.md).

**Authoritative PRD:** [`PRD_v3_ATS_Resume_SkillGap_Fixes.md`](PRD_v3_ATS_Resume_SkillGap_Fixes.md), section
*"New feature: automatic ATS-oriented resume generation"* and defects BUG-05 / BUG-06.

**What this feature is not.** It is **not** an LLM rewriter. It assembles and reorders **exact lines from the
candidate's own uploaded resume** and never creates new candidate claims. That is a deliberate, disclosure-first
baseline permitted by the PRD ("clearly labelled deterministic template baseline"); see §6.

---

## 1. Candidate experience

Route `/resume-ai` (candidate-only; role checks are UX-only, the API authorises every request).

1. **Choose a source resume.** Only the signed-in candidate's resumes are listed.
2. **Review the source.** Extracted text is shown read-only with detected skills and an explicit warning that
   parser output is not proof of proficiency.
3. **Analyse the job description (optional but recommended).** The candidate pastes a job description and clicks
   *Analyse job description*. `POST /resume-versions/analyze-jd` returns deterministic, structured output —
   detected title, company, location, experience level and minimum years, responsibilities, education
   requirements, technical keywords and every detected skill classified as `required` / `preferred` /
   `contextual` (by the section it appears in; if the document has no requirement-like sections, all detected
   skills are treated as required and a confidence note says so). Nothing is sent to an LLM.
4. **Review and edit the skill lists.** All three lists are editable textareas. The candidate's edited lists —
   not the raw analysis — are what `POST /resume-versions/skill-gap` uses, and the response reports
   `requirement_source: candidate_reviewed`. A one-click *Reset to detected lists* is provided.
5. **Check evidence against the job.** The skill-gap report compares each job skill with the candidate's verified
   evidence (profile skills, project skill tags, experience/leadership/project descriptions, certifications and
   the resume text) and splits results into three categories: `verified_matching`, `missing_required`,
   `preferred_not_established` (plus informational `contextual_skills`). Every item carries its evidence excerpts
   or a suggested learning action referencing first-party resources. Parser silence is never reported as absence:
   every missing item says it can be closed via the profile.
6. **Inspect the evidence inventory (optional).** *Show evidence inventory* calls
   `GET /resume-versions/evidence` and lists per-source counts, required-but-missing information,
   reported-but-not-resolved conflicts (within the saved profile record — no resume↔profile comparison is attempted), and whether the evidence supports a professional summary yet.
7. **Preview the draft.** Three input modes: `source_resume` (reorder exact resume lines; a job description of at
   least 30 characters is required), `profile` (assemble from saved profile records) and `target_role` /
   `target_domain` (profile records tailored to a target). Draft headings use the canonical template vocabulary —
   `EDUCATION`, `PROFESSIONAL SUMMARY`, `WORK EXPERIENCE`, `LEADERSHIP`, `SKILLS & INTERESTS`, `CERTIFICATIONS`,
   `PROJECTS` — and items carry `priority` (`high`/`normal`/`low`, ≥2 / 1 / 0 target-term overlaps; summary items
   are always `high`) and a human-readable `why`. Exact-duplicate bullet lines in experience/leadership/projects
   are collapsed only with disclosure in `dedup_report`; protected sections are never touched.
8. **Edit and save.** Every item is an editable textarea with the same source-match / factual-warning labeling as
   before, plus the priority/reasoning line. Approving requires an explicit `confirm_reviewed_statements: true`;
   without it the API returns `422 {status: "needs_confirmation"}` (AL-06).
9. **Export, or restore.** Saved versions start as `draft`. `POST /resume-versions/{id}/restore` copies any
   version — draft or approved — into a NEW draft with the next version number and a
   `content.restored_from` audit trail; the stored version is never mutated. Approved versions export DOCX/PDF.

Keyboard/accessibility: labelled controls, `role="status"` / `role="alert"` regions, the document preview carries
issuable `aria-expanded` toggles for the evidence inventory, all interactive targets ≥ 44 px.

## 2. API contract

Router `backend/app/api/resume_versions.py`, prefix `/resume-versions`, tag `Resume Versions`.
All routes require a bearer JWT via `require_candidate` (recruiters are denied) and set `Cache-Control: no-store`.

| Method | Path | Body / query | Success | Errors |
| --- | --- | --- | --- | --- |
| POST | `/resume-versions/preview` | `ResumeDraftRequest` | `200` draft | `404` source resume / matched job not owned · `422` no extracted text / needs-input |
| POST | `/resume-versions/preview.pdf` | same | `200` `application/pdf` (+`X-Resume-*` headers) | same |
| GET | `/resume-versions/{id}/preview.pdf` | — | `200` PDF for a saved version | `404` |
| GET | `/resume-versions` | `?source_resume_id=N` | `200 list[ResumeVersionOut]`, newest first | `404` source resume not owned |
| POST | `/resume-versions` | `ResumeVersionCreate` | `201 ResumeVersionOut` | `404`, `422` (bad sections / unsupported headings / size caps) |
| PUT | `/resume-versions/{id}` | draft content patch | `200 ResumeVersionOut` | `404`, `409` already approved, `422` |
| DELETE | `/resume-versions/{id}` | — | `204` | `404`, `409` already approved |
| POST | `/resume-versions/{id}/approve` | `{"confirm_reviewed_statements": bool}` | `200 ResumeVersionOut` | `404` · `409` already approved · `422` unsupported statements **or missing explicit confirmation** (`{status: "needs_confirmation"}`) |
| POST | `/resume-versions/{id}/restore` | — | `201 ResumeVersionOut` (new draft; `content.restored_from` records the source version) | `404` |
| GET | `/resume-versions/{id}/export/{docx\|pdf}` | — | file stream | `404` version or format, `409` not approved, `422` unexportable content |
| POST | `/resume-versions/analyze-jd` | `JobAnalysisRequest` (`source_resume_id` + exactly one of `job_description` / `external_job_id`) | `200` structured analysis (`required_skills` / `preferred_skills` / `contextual_skills`, `requirement_classification`, `responsibilities`, `education_requirements`, `technical_keywords`, `competencies`, `confidence_notes`, `input_mode`, `job`, `editable: true`) | `404` not owned · `422` (JD shorter than 30 chars / invalid) |
| POST | `/resume-versions/skill-gap` | `SkillGapAnalysisRequest` | `200` three-category gap (`verified_matching` / `missing_required` / `preferred_not_established` / `contextual_skills`, `counts`, `requirement_source`, per-item `candidate_evidence` (each entry carries `source_type`, `source_id` of the originating profile row or resume, `field`, `excerpt`, `source_label`) + `suggested_learning_action` + `verification_available`, `verification_note`) | `404` not owned · `422` (both or neither requirement source) |
| GET | `/resume-versions/evidence` | `?source_resume_id=N` | `200` unified evidence model (`resumes`, `profile`, `items` with provenance — the selected resume's skills plus every other caller-owned resume's detected skills, and the profile), `counts`, `missing`, `conflicts` (profile-internal only), `summary_ready`) | `404` not owned |

`ResumeDraftRequest` (`schemas/resume_version.py`) is `extra="forbid"` and requires **exactly one** job source:
either `job_description` or `external_job_id` (a `MatchedJob.external_id` owned by the caller for that resume).

`ResumeVersionCreate` adds `variant_name` (1–80 chars), `sections` (1–20 sections × 1–100 items × 1–5 000 chars)
and `template_id` ∈ `classic_professional` | `modern_minimal` | `tech_developer` (default `classic_professional`).

`ResumeVersionOut` returns `id, user_id, source_resume_id, version_number, variant_name, job_title, content,
approval_status, review_confirmed, created_at, approved_at`. Legacy rows without `template_metadata` are
back-filled with the classic default on read.

**Skill-gap semantics.** `required_skills` / `preferred_skills` / `contextual_skills` are optional editable
lists; when any is supplied, they win and `requirement_source` is `candidate_reviewed` (preferred/contextual are
additionally de-duplicated against required). Otherwise the job description (or the owned matched job) is
re-analysed and `requirement_source` is `job_description`. Job skills are never written into the candidate's
profile or resume.

## 3. Provenance model

`preview_resume_draft()` (`services/resume_tailoring.py`) returns:

| Field | Meaning |
| --- | --- |
| `source_resume_id`, `source_filename` | the immutable source |
| `job_title`, `sections[]` | target label and ordered sections |
| `sections[].items[].support_status` | `source_match` (exact source line) or, after editing, `unsupported` |
| `sections[].items[].evidence[]` | `{source_type: "source_resume", source_id, field: "extracted_text", excerpt}` |
| `sections[].items[].editable` | always `true` |
| `generated_claims` | always `false` |
| `source_preserved` | always `true` |
| `factual_warning` | fixed disclosure shown in the UI |
| `analysis` | deterministic ATS comparison of source text vs. target description |

Section headings use the canonical template vocabulary (`EDUCATION`, `PROFESSIONAL SUMMARY`, `WORK EXPERIENCE`,
`LEADERSHIP`, `SKILLS & INTERESTS`, `CERTIFICATIONS`, `PROJECTS`) for profile/target modes and the source
document's headings for source-resume mode; `canonical_key` maps aliases in both directions. Sections are emitted
in canonical order. Draft items produced from profile records carry `priority` and a `why` reason, and
`dedup_report` discloses any collapsed exact-duplicate bullet lines (see §1 step 7). On save,
`validate_draft_sections()` re-checks every submitted item against the source, recomputes `support_status`, and
stores `unsupported_count`. Caps: 300 items / 200 000 characters.

**Invariants (tested):**

* the uploaded resume row is never written — versions are separate rows with
  `source_resume_id` `ON DELETE RESTRICT`;
* no invented skills, employers, degrees, dates, certifications, achievements or metrics can reach an approved
  file: text that does not match a source excerpt is marked `unsupported` and blocks approval;
* missing target skills are never added as possessed skills — nothing is added at all.

## 4. Version lifecycle

```
preview (nothing stored)
   └─> save ──> draft ──approve──> approved ──> export DOCX/PDF
                  │                    │
                  │                    └─ restore ──> NEW draft (audit trail in content.restored_from)
                  │
                  └─ edit/delete (drafts only);  PUT/DELETE return 409 once approved
```

Versions are numbered `1..n` per `(user, source_resume)` with a DB unique constraint, allocated under a
row lock on the source resume (`SELECT … FOR UPDATE`; a no-op under SQLite, which serialises writes).

* **Approval is a real gate (AL-06, fixed 2026-11-15).** `POST /resume-versions/{id}/approve` requires
  `confirm_reviewed_statements: true` in the body; anything else returns `422 {status: "needs_confirmation"}`.
  Unsupported statements still block approval with `422`, and exports of unapproved versions return `409`.
* **Drafts are editable and deletable; approved versions are immutable.** `PUT /resume-versions/{id}` updates a
  draft's content/variant name; `DELETE /resume-versions/{id}` removes a draft. Both return `409` for approved
  versions.
* **Restore is a copy, never a mutation.** `POST /resume-versions/{id}/restore` allocates the next version number
  under the same row lock and writes a new `draft` whose `content.restored_from` records
  `{version_id, version_number, variant_name, restored_at}`. The stored version is untouched; the restored draft
  goes through the normal review → approve → export lifecycle.

## 5. Templates and export

* Three templates (`services/resume_templates.py`); the template changes **styling only**, never evidence or
  review state, and is recorded in `content.template_metadata` so a later change cannot silently restyle an
  existing version.
* DOCX: Office Open XML written directly (no third-party writer) from the **same laid-out model** as the
  PDF: A4 page size and the §3 margins, Caladea at the reference type scale, bordered uppercase headings,
  hanging-indent bullets (18 pt glyph / 36 pt text), right-aligned date tabs at the type-area edge,
  selectable text. One page is enforced with the same fit ladder; an over-long document returns `422`
  `{status: "overflow", format: "docx"}`. Output is byte-deterministic.
* PDF: the reference A4 single-page renderer (`services/resume_layout.py`) with embedded Caladea and
  hard one-page validation — the same artifact is the preview and the download.
* Both exports are validated before streaming (`_validate_export`): the produced file is re-opened and its
  text compared with the stored content; filename is sanitised; `X-Content-Type-Options: nosniff` and
  `Cache-Control: no-store` are set.

## 6. Honesty rules

* The UI states that the draft "reorders exact source lines; it does not generate new candidate claims".
* The score shown with the draft is a **source-text comparison**, explicitly "not a hiring prediction".
* No ATS pass rate, hiring outcome, or "beat the ATS" claim exists anywhere in the product copy
  (`grep -ri "guarantee|pass rate|ats score"` → only disclaimers).
* Template selection is described as styling, not as an ATS optimisation.

**Known limitation (AL-08):** there is no explicit capability banner distinguishing "deterministic baseline"
from "LLM rewriting", and no detection of a configured LLM. The feature name implies AI; the microcopy is
accurate but the state is not surfaced.

## 7. Data model

`backend/app/models/resume_version.py` → table `resume_versions`
(`id, user_id → users.id ON DELETE CASCADE, source_resume_id → resumes.id ON DELETE RESTRICT,
version_number, variant_name, job_title, job_description, content JSON/JSONB, approval_status, review_confirmed,
created_at, approved_at`, unique `(user_id, source_resume_id, version_number)`).

PostgreSQL migration: `backend/migrations/20261117_resume_versions.sql` (additive; apply before enabling the
feature on PostgreSQL — the app does not create PostgreSQL tables at startup).
SQLite test databases create the schema from SQLAlchemy metadata.


## Implementation status — Phase 1 (rendering core)

Shipped in code (tests: `backend/tests/test_resume_layout.py`,
`test_professional_summary.py`, `test_resume_content.py`,
`test_resume_versions_api.py`):

* `backend/app/services/resume_layout.py` — the single reference renderer:
  A4 geometry, embedded Caladea (Regular/Bold/Italic subset with `ToUnicode`),
  canonical section order including the mandatory PROFESSIONAL SUMMARY, 0.48 pt
  heading rules, right-aligned dates, the four-step fit ladder and a per-item
  adjustment report. It refuses (HTTP 422 payload) rather than emitting a
  second page, and refuses characters the font cannot draw instead of printing
  empty boxes.
* `backend/app/services/professional_summary.py` — deterministic, fact-grounded
  summary generation with token-level traceability (`verify_summary_traceability`),
  a `needs_input` outcome when evidence is missing, a non-AI disclosure, and the
  same gate for optional LLM rewrites (`validate_llm_summary`).
* `backend/app/services/resume_content.py` — profile- and source-resume-to-canonical
  document mapping, including the "unmapped section" report so content is never
  silently dropped.
* `backend/app/services/resume_pdf.py` — one render path for preview and export,
  SHA-256 fingerprinting, overflow/needs-input exceptions.
* `GET /resume-versions/{id}/preview.pdf`, `POST /resume-versions/preview.pdf`,
  and `GET /resume-versions/{id}/export/pdf` all return the same bytes; exports
  carry `X-Resume-Sha256`, `X-Resume-Pages`, `X-Resume-Tier` and
  `X-Resume-Adjustments`.
* The browser no longer lays out pages: the Lab embeds the server PDF and
  discloses fit adjustments instead of shrinking type.

## 8. Tests

| Suite | Coverage |
| --- | --- |
| `backend/tests/test_resume_versions_api.py` | owner-scoped preview + disclosure; save→approve→export; pagination/numbering; template metadata; unsupported-claim approval block; recruiter denial |
| `backend/tests/test_resume_lab_modes.py` | profile / target_role / source_resume modes, needs-input gating, canonical section vocabulary |
| `backend/tests/test_resume_lab_completion.py` (new, 23) | structured JD analysis (classification, notes, ownership, input modes); three-category evidence-based skill gap (explicit reviewed lists win, JD re-analysis, ownership, learning actions); unified evidence model (provenance, required-missing flags, conflict reporting, ownership); leadership + languages CRUD and document rendering; draft annotation (priority/why, canonical order, disclosed de-duplication); restore-as-new-draft; enforced approval confirmation |
| `backend/tests/test_profile_api.py` | profile options now expose `language_proficiencies`, `max_leadership`, `max_languages`; leadership/languages CRUD |
| `backend/tests/test_app_integration.py` | real-app route contract: 30 profile operations / 19 paths; 13 resume-version operations |
| `frontend/src/pages/ResumeAILab.test.jsx` (14) | full preview→save→approve→export path; JD analysis → skill-gap report flow; evidence inventory; restore flow; per-item priority/why rendering; dedup-report disclosure; legacy template default |
| `frontend/src/components/profile/*.test.jsx` | leadership/languages collection editors with actual CRUD contracts |
| `frontend/src/services/api.test.js` | client paths for analyze-jd, skill-gap (reviewed lists vs. JD), evidence, restore |

## 9. Verification (measured, 2026-11-15)

```sh
python -m pytest            # 628 passed, 6 skipped, 1 warning (SQLite, real JWT)
cd frontend && npm test     # 42 files / 311 tests passed, jsdom
npm run lint                # clean
npm run build               # production build OK (one >500 kB chunk warning)
```

**PostgreSQL:** verified separately on a standalone PostgreSQL 16.2 instance — see
[`implementation-status.md`](implementation-status.md) and [ADR-001](architecture-deployment.md).
The leadership/languages tables ship in the additive migration
`backend/migrations/20261115_profile_leadership_languages.sql`; the regenerated `000_baseline_core.sql`
includes all 19 tables.

**Not verified:** real browser automation and live job-provider data.

## 10. Audit findings — resolved and remaining

Resolved on this branch (detail: [`audit-resume-ai-lab-copilot.md`](audit-resume-ai-lab-copilot.md)):

| ID | Resolution |
| --- | --- |
| AL-01 / AL-04 | Profile-grounded draft (`input_mode="profile"`) builds the document from saved profile records, including a verified skills line; per-item `why` says which evidence was used |
| AL-02 / AL-03 | All three input modes (`source_resume`, `profile`, `target_role`/`target_domain`) are reachable and the target is persisted with the version (`content.target`) |
| AL-05 | `PUT`/`DELETE /resume-versions/{id}` for drafts; `POST /resume-versions/{id}/restore` for immutable history |
| AL-06 | Approval confirmation enforced server-side (`422 needs_confirmation` without `confirm_reviewed_statements: true`) |

Remaining (unchanged):

| ID | Gap |
| --- | --- |
| AL-07 | ATS comparison score still sits next to the draft/export flow (copy is compliant; placement invites misreading) |
| AL-08 | No explicit deterministic-vs-LLM capability banner |
| AL-09 | ATS formatting verified only by text round-trip, not structural assertions |
| X-01 | Multi-domain job discovery (BUG-06) — separate PR |

See [`audit-resume-ai-lab-copilot.md`](audit-resume-ai-lab-copilot.md) for evidence and the phased plan.
