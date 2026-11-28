## Resume AI Lab continuation - 2026-11-25

### Reviewed generated-content application repair

The apply button was gated by the existing evidence safeguard: at least one proposal had to be selected, and every selected proposal marked `requires_confirmation` had to have `confirmed === true`. Semantic proposals commonly carry that flag, but the UI gave no actionable explanation or bulk review path. The safeguard remains; candidates can now inspect the exact selected rewrites and confirm them individually or as a group. Excluded proposals are ignored, source-equivalent edits do not create new confirmation requirements, and semantic edits clear any earlier confirmation.

Applying now submits the selected draft and explicit confirmation facts to the owner-scoped requirements/evidence validator before changing editor state. On success it refreshes current coverage and the authoritative PDF preview, updates summary text/warnings in the same undoable history entry, preserves design settings, and focuses Resume Studio. Validation failures retain the prior draft and reviewed proposal and surface the server error.

Focused verification: ResumeGenerator **9 passed**, Resume AI Lab page workflow **14 passed**, draft history **4 passed**, requirements component **4 passed**; deterministic backend generation tests **13 passed, 2 API/TestClient cases deselected**. Frontend lint, production build and backend Python compilation passed. The page workflow test uses synthetic data and mocked network responses; it verifies the application/preflight/preview wiring, not a live-provider or browser-server journey.

Commands used for this repair:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
npm.cmd test -- --run src\components\ResumeGenerator.test.jsx
npm.cmd test -- --run src\pages\ResumeAILab.test.jsx
npm.cmd test -- --run src\hooks\useDraftHistory.test.jsx
npm.cmd test -- --run src\components\ResumeRequirements.test.jsx
npm.cmd run lint
npm.cmd run build
cd ..
.\.venv\Scripts\python.exe -m compileall -q backend\app
.\.venv\Scripts\python.exe -m pytest backend\tests\test_resume_generation.py -q --tb=short -k "not owner_scope_and_generated_claims_do_not_self_validate and not confirmed_semantic_rewrite_persists_as_user_confirmation"
```

### Implemented

- Added three additive studio templates without changing legacy IDs: Executive Two-Column, Professional Single-Column ATS, and Elegant Professional Sidebar.
- Executive and elegant layouts now place content into separate columns in PDF; editable DOCX uses two-cell tables. The elegant sidebar includes contact information, skills, education and certifications, with summary, experience and projects in the main column. The single-column ATS layout has section rules.
- Layout settings support sidebar color/width and per-section left/right assignment. Section ordering, hidden sections, A4/Letter, wrapping, PDF pagination, and one-page overflow checks remain server-rendered. No migration or existing-version rewrite was needed; design remains version content.
- Added candidate actions for supported/project/education evidence, learning, missing and skipped JD requirements. Missing/skipped states persist in version confirmation metadata but are not inserted into candidate evidence, generated content, or coverage. Supported facts carry explicit candidate-confirmed provenance.
- Semantic and deterministic requirement rows expose evidence/status and confirmation actions. Candidate confirmations are added to an existing matching section when possible so that section-level regeneration remains available.
- AI generation now keeps original source items inside generated sections when the model omits them. Missing facts and job-description text are not generation evidence.

### Verification actually run

- `.\.venv\Scripts\python.exe -m pytest backend\tests\test_resume_studio.py backend\tests\test_resume_generation.py backend\tests\test_resume_requirements.py -k "not template_settings_persist and not draft_resave and not confirmed_facts_have_distinct and not unsupported_claim_stays_blocked and not owner_scope_and_generated_claims and not confirmed_semantic_rewrite_persists and not requirement_api and not hidden_content" -q --tb=short -o faulthandler_timeout=90`: **35 passed, 8 deselected**, 72.52s. Deselects are TestClient-based API integration checks.
- Renderer-specific run (all template PDF/DOCX coverage plus actual columns and multipage): **11 passed**.
- Full frontend Vitest: **327 passed**, 51 files.
- Final focused Resume Lab page/requirements UI run: **15 passed**; focused studio/requirements component run: **10 passed**.
- `npm.cmd run lint`: passed. `npm.cmd run build`: passed.
- `.\.venv\Scripts\python.exe -m compileall -q backend\app`: passed.
- Live OpenRouter configuration check: **not configured**; no credentials were printed or exposed.

### Verification blocked / remaining

- The complete requested backend command was attempted, but the first TestClient API request stalled before entering the route. The faulthandler stack was in Windows asyncio's fallback `socketpair`/`socket.accept` while AnyIO created the TestClient portal. API tests are consequently excluded from the passing deterministic run; no real provider call is the cause. Deterministic API tests mock semantic extraction.
- Playwright test listing works, but the studio E2E did not complete. The initial runner encountered a proxy/Host mismatch; with loopback proxy bypass the Vite process reported ready, but `curl` from another sandbox shell could not connect to `127.0.0.1:5178`. The backend E2E server likewise did not become reachable. No browser journey is claimed as passed, and local processes were stopped.
- The opt-in live-provider generation journey remains unrun because `COPILOT_API_KEY`/`COPILOT_MODEL` are not configured. The full generation → confirmation → save → approval browser flow is therefore not verified end-to-end.
- PostgreSQL integration, dependency audit, manual accessibility review, and visual inspection in Word/LibreOffice were not run in this continuation. PDF coordinates/text, DOCX table structure, multipage preservation and wrapping were checked programmatically; desktop rendering parity is not claimed.
- Git inspection and `git diff --check` were blocked because the sandbox could not launch Git (`Access is denied`). The branch reference was readable as `feature/resume-ai-lab-completion`; the complete worktree inventory is not established.

### Relevant implementation files

`backend/app/api/resume_versions.py`, `backend/app/schemas/resume_version.py`, `backend/app/services/resume_generation.py`, `backend/app/services/resume_requirements.py`, `backend/app/services/resume_studio.py`, `backend/app/services/resume_templates.py`, `frontend/src/pages/ResumeAILab.jsx`, `frontend/src/hooks/useDraftHistory.js`, `frontend/src/components/ExtractedResumeReview.jsx`, `frontend/src/components/ResumeGenerator.jsx`, `frontend/src/components/ResumeRequirements.jsx`, `frontend/src/components/ResumeTemplateStudio.jsx`, `frontend/src/utils/resumeTemplates.js`, and their focused tests plus `frontend/e2e/studio.spec.js`.

### Manual browser checklist

1. Sign in as a synthetic candidate and upload a synthetic PDF/DOCX with Python, FastAPI, SQL and REST APIs.
2. Paste a JD requiring Python, FastAPI, REST APIs, PostgreSQL, Docker, Kubernetes and CI/CD. Run terminology and semantic analysis; verify SQL does not imply PostgreSQL.
3. Add a factual synthetic PostgreSQL project statement and explicitly confirm it. Mark Docker/Kubernetes/CI/CD missing or skipped; verify those responses do not appear in resume claims or supported coverage.
4. Generate the complete resume with a configured provider; review cited evidence, reject/edit proposals, and regenerate a section. Verify omitted original items remain available.
5. Select each new layout; customize sidebar, font, margins, page size and section columns/order/visibility. Inspect the authoritative PDF preview and downloaded PDF/DOCX.
6. Save a named draft, refresh, reopen it, verify confirmed-fact provenance, then approve and confirm approved versions cannot be edited.

Start locally in separate PowerShell terminals (the root `.env` must point to a safe local development database; do not reset it):

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Expected URLs after startup: frontend `http://127.0.0.1:5173`, Resume Lab `http://127.0.0.1:5173/resume-ai`, backend `http://127.0.0.1:8000`, API docs `http://127.0.0.1:8000/docs`. These URLs were not reachable from the sandbox during this run.

**Status: materially improved and deterministic tests pass, but not ready to call the complete acceptance journey verified.** Do not treat this report as production readiness.

### Structured resume header editing continuation

The Resume Studio now edits the resume name and up to three contact lines as structured draft data. Header edits participate in unified undo/redo, trigger a fresh authoritative PDF preview, and persist when a named draft is saved or autosaved. Loading an existing version restores its stored header. The API validates header lengths and normalizes whitespace; the profile-derived header remains the fallback for older clients and versions. These are candidate-provided identity/contact details, not evidence for experience or skill claims; resume claim validation and approval gates are unchanged.

Verification for this continuation:

- Extracted-contact, ResumeGenerator and page workflow regression tests: **28 passed across 3 files**.
- Resume API serialization tests: **17 passed**, including preview/save/update header payloads.
- Full frontend suite: **344 passed across 51 files**.
- Frontend lint and production build: **passed**.
- Backend header schema tests: **5 passed**.
- Deterministic backend studio/generation/requirements/header suite: **40 passed, 8 deselected**; Python compilation passed.
- Added API integration coverage for preview/save/update and rendered PDF header text. It was not run because this Windows sandbox's Starlette `TestClient` socketpair/portal startup restriction is already known; no attempt was made to rerun that blocked integration path.

The parallel attempt to run all frontend checks exhausted sandbox memory; rerunning serially succeeded. No browser journey or live-provider generation is claimed.

The workspace now exposes five linked stages—Source resume, Job target, Generate & review, Edit & style, and Approve & export—with current/completed states and unavailable destinations visibly locked. The generator review keeps the editable proposal visible and collapses original supporting text until requested. In extraction review, contact suggestions are editable, require explicit confirmation, and lose confirmation after a subsequent edit; confirmed lines are passed into the next draft without changing claim-evidence rules.

Manual header/contact check: confirm or edit extracted contact lines, create a draft, edit the name/contact details under **Personal details**, refresh the server PDF, save the named draft, reload it with **Edit draft**, and confirm the values persist in the preview and exported documents. Use the workflow navigator to move between all five stages.

Exact commands for this continuation:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
npm.cmd test -- --run src\components\ExtractedResumeReview.test.jsx src\pages\ResumeAILab.test.jsx src\components\ResumeGenerator.test.jsx
npm.cmd test -- --run src\services\api.test.js
npm.cmd test -- --run
npm.cmd run lint
npm.cmd run build
cd ..
.\.venv\Scripts\python.exe -m pytest backend\tests\test_resume_header_schema.py -q --tb=short
.\.venv\Scripts\python.exe -m pytest backend\tests\test_resume_header_schema.py backend\tests\test_resume_studio.py backend\tests\test_resume_generation.py backend\tests\test_resume_requirements.py -q --tb=short -k "not template_settings_persist and not draft_resave and not confirmed_facts_have_distinct and not unsupported_claim_stays_blocked and not owner_scope_and_generated_claims and not confirmed_semantic_rewrite_persists and not requirement_api and not hidden_content"
.\.venv\Scripts\python.exe -m compileall -q backend\app
```

# Resume-only continuation - 2026-11-24

Implemented bounded structured-response retry without relaxing evidence validation; unified content/design undo and redo; template-default reset; keyboard entry reordering that preserves evidence; owner-scoped JD terminology/evidence comparison with explicit aliases, qualified-mention handling, original/current visible coverage and stale-result invalidation.

The live OpenRouter Chromium editorial journey passed after the first invalid response triggered the bounded retry. After fixing WCAG 2.2 disclosure target sizes and ensuring the reorder outline is visible before dragging, Studio passed three consecutive runs including template undo/redo, drag ordering, autosave/reload, eight viewport widths, automated accessibility, approval and both downloads. Six current PDF templates were rendered and visually inspected with synthetic content; they remain single-column layouts. See the [architecture and remaining implementation](RESUME_AI_GENERATION_ARCHITECTURE.md) and [test results](END_TO_END_TEST_RESULTS.md).

**The expanded advanced-generator request is not complete.** Full semantic generation, full JD intelligence, confirmation-driven selective regeneration and genuine two-column/sidebar layouts remain implementation work. The three reference images were not attached; only text files were available. No commit, push, merge, deployment or database reset occurred.

---

# Resume AI Lab implementation

Phase 2, 2026-11-23.

The existing source-grounded generation, comparison editor, saved versions, explicit approval and immutable PDF/DOCX exports are retained.

Implemented in this phase:

- PDF draft rendering accepts edited sections and validates them against original evidence. Unsupported statements receive 422 rather than silently entering the PDF.
- The editor shows live text, source evidence per item and an action to restore source wording. Guidance is labelled deterministic, not presented as an LLM result.
- Editing invalidates the previous PDF. Refresh renders current sections; stale PDF responses are ignored.
- Saved versions have an owner-authorized PDF preview, including immutable approved versions.
- Changing source resumes clears the draft and previews. Editing an existing version restores its generation mode and target context.
- Matched job detail links into tailoring with the owned resume and persisted job description.

The PDF preview is explicitly refreshed; the text preview is live. Approval still requires the candidate's explicit confirmation and server-side evidence checks. The initial phase did not add a generative provider; the continuation below adds an explicitly requested AI editorial review.

Focused backend regression: 26 tests passed, including edited PDF extraction and unsupported-content rejection. Browser and frontend results are maintained in [END_TO_END_TEST_RESULTS.md](END_TO_END_TEST_RESULTS.md).


## AI editorial review continuation ? 2026-11-23

- Added owner-scoped, no-store `POST /resume-versions/suggestions`, using the existing configured model provider and a shared database limit of 10 requests/minute. No provider produces an explicit 503, never simulated suggestions.
- Sends the selected grounded draft and target context only on request. The model proposes edits across summary, experience, projects and skills. Responses are filtered against the source; unsupported proposals are discarded.
- Editorial equivalence is deliberately narrow: built/developed/created, used/utilized, improved/enhanced, capitalization and ordinary punctuation. Other tokens, ordering, negation, numbers, mathematical signs, qualifications and skills must remain intact. This is not general semantic entailment or unrestricted AI summary generation. Missing ATS keywords are not inserted as qualifications.
- Side-by-side original/improved text, source evidence, explicit accept/reject, bounded 50-edit undo/redo, and stale-preview invalidation are implemented. Existing source-based ATS comparison and job-specific ordering remain available.
- The same editorial validation runs through PDF preview, named save and approval. Approved documents remain immutable; no database migration was needed.
- Provider failures are sanitized and leave drafts unchanged. Synthetic live-provider service verification returned two validated suggestions, zero rejected.
- Focused backend regression: **38 passed**, including fabricated metrics/qualifications, negation, mathematical signs, ownership, safe provider failures, PDF rendering, save, approval and export. The opt-in real-provider Chromium test also passed suggestion acceptance, undo/redo, named save, approval and PDF/DOCX downloads. Browser results are recorded in the test report.

Remaining product limitation: extensive AI synthesis/restructuring of summaries and bullets is not implemented. The supported review is bounded wording improvement, not a claim that unrestricted AI tailoring is complete. Each candidate must still review their statements.


## Structural review and validation hardening

AI proposals may now reorder complete independent summary sentences and unqualified flat skill entries for job relevance. The server verifies a multiset of complete statement/skill signatures; no statement or skill may be added or dropped. Pronoun-linked summaries and qualified skill lists do not permit reordering. This expands organization, not unrestricted semantic paraphrasing.

Manual edits now require complete supported facts too: substring matching could previously drop negation, and summary capitalization checks could miss invented lowercase accomplishments. Both acceptance paths are closed. Existing draft-edit regression now uses a fact-preserving punctuation change; new adversarial tests cover the removed bypasses. Focused resume regressions: **47 passed**.


Provider reliability: the configured reasoning model exhausted the prior 2,200-token limit before returning JSON for a full draft. Requests now use low reasoning effort and a 4,096-token ceiling, with explicit truncation rejection. Invalid responses never mutate a draft or become fallback AI suggestions.


## Template Studio continuation ? 2026-11-24

Implemented six original single-column templates: Modern Professional, Classic ATS, Developer ATS, Executive Blue, Minimal Elegant and Creative Modern. Legacy template IDs keep their existing renderer. New designs persist inside version content; no schema migration or existing-record rewrite was needed.

The responsive studio includes content-based thumbnails, template selection, font/accent/size/spacing/margin controls, A4/Letter, section visibility/order, keyboard reordering and native drag handles. The right panel now contains the exact server PDF preview, with an optional approximate instant text layout. Draft-only autosave is opt-in after a named version exists; explicit save is still required before approval. Content undo/redo, saved-version review and immutable approved export remain.

Extraction now preserves source lines, groups common resume sections and exposes literal date mentions and contact fields without inferring graduation dates or qualifications. C++/C# do not imply C; actual separately present C, C++, Kotlin and SQL render as separate chips. Ambiguous concatenated source text is not guessed. Edited/new facts require individual user confirmation, reset that confirmation after edits, and retain `user_confirmation` provenance distinct from source excerpts. Original uploads remain read-only.

Studio PDF rendering embeds fonts, measures wrapping, preserves all visible text across pages, reports one-page overflow rather than truncating, and includes contact hyperlinks. DOCX shares measured lines, page geometry, section order and explicit page breaks. Word font substitution and decorative differences can still affect visual parity; DOCX is not claimed pixel-identical to PDF. Unsupported font glyphs produce an explicit error rather than silent loss.

Evidence validation now regenerates original source/profile facts on every update. A previously saved unsupported claim cannot validate itself. Hidden sections, template switching and autosave cannot bypass approval. Summary synthesis can select and combine complete independent source statements, and AI can propose whole-section ordering. All accepted output is revalidated at preview/save/re-review. This is controlled composition, not unrestricted semantic paraphrasing. Extensive experience/project rewriting remains bounded to validated editorial equivalence.

Open product work: free-form semantic rewriting with stronger factual verification; proposal-level edit/regenerate and rejection controls; conflict-safe autosave; structured candidate-profile correction beyond the resume name/contact header; independent Word/LibreOffice visual inspection and broader multilingual font support. Content, design and structured header edits are covered by unified draft history. Refer to the latest test-results entry for exact verified suites and remaining failures.
