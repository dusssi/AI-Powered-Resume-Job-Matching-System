## Resume-only continuation - 2026-11-24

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

Open product work: free-form semantic rewriting with stronger factual verification; design-setting undo history (current history covers content/section order); full in-place structured personal-detail editing; independent Word/LibreOffice visual inspection and broader multilingual font support. Refer to the latest test-results entry for exact verified suites and remaining failures.
