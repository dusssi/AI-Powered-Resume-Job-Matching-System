# Resume AI architecture and remaining implementation

## Implemented boundary (2026-11-24)

The existing OpenRouter suggestions service edits source-grounded sections. It supports bounded wording changes, complete independent summary-statement composition and complete section permutations. It is **not** the requested unrestricted semantic resume generator. The UI identifies it as AI editorial review. No deterministic result is labelled AI-generated.

Malformed, empty or truncated structured output receives at most one retry, increasing the output budget from 4096 to 8192 tokens. HTTP failures and timeouts are surfaced rather than retried indefinitely. Both attempts use the same original evidence, low reasoning effort and JSON response format. Partial JSON is never repaired into an accepted result. Returned suggestions still pass the original wording/composition validator. Diagnostics exclude provider text, personal data, credentials and hidden reasoning.

The configured automatic free-model route can change upstream models. A successful browser run proves that request, not future availability or every model's reliability.

## Evidence and approval

Original uploaded documents remain read-only. Candidate-confirmed facts have explicit user-confirmation provenance. Generated text and prior unsupported saved text never become source evidence merely by being saved. Save, preview, re-review and approval revalidate against the original source/profile plus explicit confirmed facts. Unsupported drafts cannot be approved or exported; hidden content is still validated. Approved versions remain immutable.

The new requirement-analysis endpoint uses the same owner-scoped source resolution and draft validation. An unsupported draft cannot inflate its supported coverage. Hiding a section removes its terms from current visible coverage while retaining its source evidence and stored content.

## Job terminology analysis

`POST /resume-versions/requirements` accepts the existing draft-preview request schema, including design visibility and explicit confirmed facts. It returns detected vocabulary terms, required/preferred/unspecified cues, original excerpts, source provenance and four conservative states: present, supported but absent from the draft, ambiguous/qualified mention, and not evidenced.

Explicit aliases include REST endpoints/REST APIs and Postgres/PostgreSQL. Generic SQL does not imply PostgreSQL. A lack of evidence does not establish that a candidate lacks a skill. Negative and learning qualifiers are excluded from coverage. Repeated terms do not improve the score.

Coverage = 100 * unique supported detected terms / unique detected job terms. An empty denominator returns null. Original and current visible coverage are separate. This is a documented terminology indicator, not employer ATS scoring or full semantic requirement extraction. Years, education, certification validity, responsibilities, nuanced proficiency and mixed requirement clauses still require manual review. The UI invalidates results when the source context, content or design changes.

## Editor history and rendering

Content, template and design share one bounded 50-step history. Template selection and its associated style changes form one action. Entry movement retains the complete entry and evidence. Reset-to-template-defaults changes presentation only. Draft loading clears undo/redo history. Explicit approval remains separate from autosave.

Existing studio-v1 PDF/DOCX rendering and saved template identifiers were preserved. Six synthetic PDF samples were rendered and visually inspected; all six currently use single-column content. Real two-column/sidebar structures are unfinished. No supplied reference image files were present in the attachment directory. No Word/LibreOffice executable was discovered on PATH, so application-level DOCX visual parity remains unverified.

## Required continuation

1. Full generative structured resume and section-level synthesis with claim-level source validation and explicit review for genuinely new user-confirmed facts.
2. Full semantic JD extraction and requirement confirmation/regeneration without losing unrelated edits.
3. Three structurally distinct layouts, versioned to preserve approved artifacts; inspect the missing reference images when supplied.
4. Complete structured personal/contact/entry editing, conflict-safe autosave and automatic authoritative preview refresh.
5. Complete synthetic browser journey through the new generation workflow, then document measured performance and every remaining external gate.

These are implementation tasks, not claims of completion or external blockers. Missing reference images block visual comparison only; missing Word/LibreOffice blocks that specific desktop rendering check. Production remains NOT READY.
