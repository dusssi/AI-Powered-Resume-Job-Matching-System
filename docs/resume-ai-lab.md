# Resume AI Lab — as-built contract

**Status:** implemented and verified on this branch (see §9). This document records what the code actually
does; it is not a wish list. Known requirement gaps are listed in §10 and tracked in
[`audit-resume-ai-lab-copilot.md`](audit-resume-ai-lab-copilot.md).

**Authoritative PRD:** [`PRD_v3_ATS_Resume_SkillGap_Fixes.md`](PRD_v3_ATS_Resume_SkillGap_Fixes.md), section
*"New feature: automatic ATS-oriented resume generation"* and defects BUG-05 / BUG-06.

**What this feature is not.** It is **not** an LLM rewriter. It assembles and reorders **exact lines from the
candidate's own uploaded resume** and never creates new candidate claims. That is a deliberate, disclosure-first
baseline permitted by the PRD ("clearly labelled deterministic template baseline"); see §6.

---

## 1. Candidate experience

Route `/resume-ai` (candidate-only; role checks are UX-only, the API authorises every request).

1. **Choose a source resume.** Only the signed-in candidate's resumes are listed (`GET /resumes/my`).
   States: loading, empty library (with an upload link), library error, source-review loading, source-review error.
2. **Review the source.** Extracted text is shown read-only with detected skills and an explicit warning that
   parser output is not proof of proficiency.
3. **Tailor.** The candidate pastes a job description (≥ 30, ≤ 20 000 characters) and requests a preview.
   The preview returns a factual warning, the ATS comparison score (labelled as *not* a hiring prediction),
   a named-version field, a template selector, an A4 document preview, and a side-by-side
   **original (read-only) vs proposed (editable)** comparison.
4. **Edit and save.** Every item is an editable textarea. Each edit is labelled either
   "Source excerpt matched; candidate verification still required." or
   "Factual warning: this edit no longer exactly matches the source excerpt."
5. **Approve, then export.** Saved versions start as `draft`; the candidate approves, then exports DOCX or PDF.

Keyboard/accessibility: labelled controls, `role="status"` / `role="alert"` regions, the document preview is a
`role="region"` with page navigation, zoom, reset and fit-to-viewport controls, all ≥ 44 px targets.

## 2. API contract

Router `backend/app/api/resume_versions.py`, prefix `/resume-versions`, tag `Resume Versions`.
All routes require a bearer JWT via `require_candidate` (recruiters are denied) and set `Cache-Control: no-store`.

| Method | Path | Body / query | Success | Errors |
| --- | --- | --- | --- | --- |
| POST | `/resume-versions/preview` | `ResumeDraftRequest` | `200` draft | `404` source resume / matched job not owned · `422` no extracted text |
| GET | `/resume-versions` | `?source_resume_id=N` | `200 list[ResumeVersionOut]`, newest first | `404` source resume not owned |
| POST | `/resume-versions` | `ResumeVersionCreate` | `201 ResumeVersionOut` | `404`, `422` (bad sections / unsupported headings / size caps) |
| POST | `/resume-versions/{id}/approve` | `{"confirm_reviewed_statements": bool}` | `200 ResumeVersionOut` | `404`, `409` already approved, `422` unsupported statements |
| GET | `/resume-versions/{id}/export/{docx\|pdf}` | — | file stream | `404` version or format, `409` not approved, `422` unexportable content |

`ResumeDraftRequest` (`schemas/resume_version.py`) is `extra="forbid"` and requires **exactly one** job source:
either `job_description` or `external_job_id` (a `MatchedJob.external_id` owned by the caller for that resume).

`ResumeVersionCreate` adds `variant_name` (1–80 chars), `sections` (1–20 sections × 1–100 items × 1–5 000 chars)
and `template_id` ∈ `classic_professional` | `modern_minimal` | `tech_developer` (default `classic_professional`).

`ResumeVersionOut` returns `id, user_id, source_resume_id, version_number, variant_name, job_title, content,
approval_status, review_confirmed, created_at, approved_at`. Legacy rows without `template_metadata` are
back-filled with the classic default on read.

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

Section headings are constrained to the source document's headings (`Summary`, `Experience`, `Education`,
`Skills`, `Projects`, `Certifications`, or `Original Content`). Sections are ordered by keyword overlap with the
target description. On save, `validate_draft_sections()` re-checks every submitted item against the source,
recomputes `support_status`, and stores `unsupported_count`. Caps: 300 items / 200 000 characters.

**Invariants (tested):**

* the uploaded resume row is never written — versions are separate rows with
  `source_resume_id` `ON DELETE RESTRICT`;
* no invented skills, employers, degrees, dates, certifications, achievements or metrics can reach an approved
  file: text that does not match a source excerpt is marked `unsupported` and blocks approval;
* missing target skills are never added as possessed skills — nothing is added at all.

## 4. Version lifecycle

```
preview (nothing stored)
   └─> save  ──> draft  ──approve──> approved ──> export DOCX/PDF
                    │
                    └─ unsupported_count > 0  ⇒  approve returns 422
                                                 export returns 409
```

Versions are numbered `1..n` per `(user, source_resume)` with a DB unique constraint, allocated under a
row lock on the source resume (`SELECT … FOR UPDATE`; a no-op under SQLite, which serialises writes).

**Known limitation (AL-05):** versions are immutable and there is no `DELETE`/`PATCH` route. A candidate who
saves an edit that no longer matches the source creates a row that can never be approved or exported. The UI
offers no delete or "revert to source". Fix planned in Phase 2 of the audit.

**Known limitation (AL-06):** `confirm_reviewed_statements` defaults to `false` and approval succeeds
regardless; the server-side gate is `unsupported_count == 0`. The UI always sends `true`.

## 5. Templates and export

* Three templates (`services/resume_templates.py`); the template changes **styling only**, never evidence or
  review state, and is recorded in `content.template_metadata` so a later change cannot silently restyle an
  existing version.
* DOCX: Office Open XML written directly (no third-party writer) from the **same laid-out model** as the
  PDF: A4 page size and the §3 margins, Caladea at the reference type scale, bordered uppercase headings,
  hanging-indent bullets (18 pt glyph / 36 pt text), right-aligned date tabs at the type-area edge,
  selectable text. One page is enforced with the same fit ladder; an over-long document returns `422`
  `{status: "overflow", format: "docx"}`. Output is byte-deterministic.
* PDF: A4, multi-page with page numbering, Standard-14 width tables from PyMuPDF for wrapping/pagination.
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
| `backend/tests/test_resume_versions_api.py` (5) | owner-scoped source-grounded preview + disclosure; save→approve→export of an unchanged version; A4 pagination/page numbering for long resumes; template metadata persistence + legacy default; unsupported claim cannot be approved and a recruiter is denied |
| `backend/tests/test_resume_pdf_layout.py` | PDF layout/wrapping/pagination units |
| `frontend/src/pages/ResumeAILab.test.jsx` (10) | read-only source labelling, source error/clear, empty library, full preview→edit→save→approve→export path, pagination/zoom/reset/fit, oversized-page alignment, skill-category emphasis, legacy template default |

## 9. Verification (measured, 2026-11-15)

```sh
python -m pytest            # 518 passed (whole backend suite), SQLite, real JWT
cd frontend && npm test     # 41 files / 288 tests passed, jsdom
npm run lint                # clean
npm run build               # production build OK (one >500 kB chunk warning)
```

**PostgreSQL:** verified separately on a standalone PostgreSQL 16.2 instance — `resume_versions` is created
by `20261117_resume_versions.sql`, its JSONB content round-trips through the API, approval/export work,
and duplicate version numbers are rejected by the database. Note that the same column is `json` (not
`jsonb`) when the schema is built by `create_all`; see [ADR-001](architecture-deployment.md) D-03.

**Not verified:** real browser automation and live job-provider data.

## 10. Open requirement gaps

| ID | Gap | Phase |
| --- | --- | --- |
| AL-01 | Saved profile is not used to build the draft (PRD: resume **+ profile**) | 1 |
| AL-02 | Only the pasted-description input mode is reachable; matched-job mode is API-only; role/domain mode missing | 1 |
| AL-03 | No persisted target role/domain; versions are distinguished by free-text `variant_name` only | 1 |
| AL-04 | No "verified skills" section from confirmed profile skills | 1 |
| AL-05 | Immutable versions + no delete/edit → permanently un-approvable rows | 2 |
| AL-06 | Approval confirmation flag not enforced server-side | 2 |
| AL-07 | ATS comparison score placed next to the draft/export flow | 2 |
| AL-08 | No deterministic-vs-LLM capability disclosure | 2 |
| AL-09 | ATS formatting claimed but only text round-trip is tested | 2 |
| T-01 | No single-page guarantee; PDF paginates and always prints "Page X of Y" | T-A |
| T-02 | Section vocabulary/order does not match (`LEADERSHIP`, `WORK EXPERIENCE`, `SKILLS & INTERESTS`, fixed placement of the mandatory `PROFESSIONAL SUMMARY`) | T-A/T-C |
| T-03 | Page geometry deviates from the reference (margins, 12 pt headings, 0.48 pt rules) | T-A |
| T-04 | Preview and PDF are two independent layout engines and do not match | T-B |
| T-07 | ~~DOCX has no A4 geometry, bullets, rules or aligned dates~~ — fixed in `services/resume_docx.py` | T-D (done) |
| T-08 | No programmatic page-count validation | T-A/T-E |
| T-12 | No embedded font, no Caladea assets or licence/NOTICE files | T-A |
| T-13 | No stored omission/condensation report; approval does not require acknowledging one | T-C |

> **Approved target (2026-11-15):** single-page **A4** reference template with the mandated section order **EDUCATION → PROFESSIONAL SUMMARY → WORK EXPERIENCE → LEADERSHIP → SKILLS & INTERESTS → CERTIFICATIONS → PROJECTS**, embedded **Caladea** (OFL 1.1), **server-rendered PDF** used as both preview and download, priority-based content optimisation with disclosure, and hard page-count validation. Specification and acceptance criteria AC-1…AC-20: [`resume-template-reference.md`](resume-template-reference.md). **Not implemented — awaiting explicit approval of slice T-A.**

See [`audit-resume-ai-lab-copilot.md`](audit-resume-ai-lab-copilot.md) for evidence and the phased plan.
