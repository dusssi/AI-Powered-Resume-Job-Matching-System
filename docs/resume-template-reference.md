# Single-page reference resume template — specification and acceptance criteria

**Source of the specification:** the candidate-supplied reference PDF
(file name withheld; 1 page, 202,288 bytes, PDF 1.7, WPS Docs), measured with PyMuPDF on 2026-11-15.
This document records **geometry and structure only**: no name, phone number, e-mail address, employer,
institution or project from that file is reproduced here, and the file itself is **not committed to the
repository** (personal data). Rendered content is always the signed-in candidate's own.

**Status:** specification **approved and updated** with the owner's decisions of 2026-11-15 (§0).
**Implementation has not started.** No template, export, preview, schema or test code has been changed; T-A…T-E
(§10) await explicit approval.

---

## 0. Approved decisions (2026-11-15)

| # | Decision | Effect on this specification |
| --- | --- | --- |
| D1 | **A4 is mandatory.** Preserve the reference's proportions, structure, typography scale and spacing while adapting to A4. | §3 geometry is final; §1 values are reference-only. |
| D2 | **Use embedded Caladea** if licensing permits redistribution and embedding; do not compromise readability. | §6: licence verified — **permitted**; Caladea accepted; obligations and embedding technique specified. |
| D3 | **Server-rendered PDF** is the preview *and* the download; both must show the exact same document. | §5: byte-identity requirement + API contract; the JS preview engine is retired for this template. |
| D4 | **Controlled, priority-based content optimisation with explicit disclosure**; never silently discard information; never omit the five protected categories; shorten verbose text; omission requires disclosure and approval; **storage keeps everything**. | §4 rewritten: six-step ladder, protected-content list, condensation rules, disclosure artefact, retention rule. |
| D5 | **Single page enforced by actual PDF page-count validation**, not preview dimensions. | §4.4 + AC-1/AC-19; preview and export both validated. |
| D6 | **Preserve the exact section order and visual structure** of the reference; no different template, no multi-column design. | §2 is normative; AC-3/AC-4/AC-6/AC-7 enforce it. |

Consequence recorded from D6: the reference has **no Summary/Profile paragraph**, so this template has **no
Summary section**. (PRD v3 asks for a tailored summary; the owner's requirement 4/6 section list takes
precedence here. This is the only content-level deviation and is flagged for confirmation in §11.)

---

## 1. Reference measurement (input to the design)

| Property | Measured value |
| --- | --- |
| Page count | **1** |
| Page size | **612 × 792 pt = US Letter** (215.9 × 279.4 mm) — *reference only; the product renders A4 (D1)* |
| Layout | Single column, symmetrical type area |
| Text colour | Pure black (`0`) for all text and rules |
| Serif family | Cambria (regular / **bold** / *italic*) |
| Bullet glyph | Symbol `U+F0B7`, 10.34 pt, hanging indent |
| Contact icons | Segoe UI Emoji / MS UI Gothic glyphs (phone, envelope) |
| Rules | 6 filled black rules, **0.48 pt** thick, full type-area width |
| Type area | x 70.55 → 541.50 pt (470.95 pt wide); first text top 55.0 pt; last text bottom 736.1 pt |

### 1.1 Type scale and rhythm

| Role | Font | Size | Notes |
| --- | --- | --- | --- |
| Candidate name | serif bold, uppercase | **24.0 pt** | centred on the page |
| Contact block | serif regular | **11.05 pt** | centred, 2 lines, separator `\|` |
| Section heading | serif bold, uppercase | **10.45 pt** | left-aligned, rule immediately below |
| Entry primary line | serif bold | 10.45 pt | organisation left, date right, same baseline |
| Entry secondary line | serif italic | 10.45 pt | degree / role / stack |
| Body & bullets | serif regular | 10.45 pt | leading ≈ **12.9 pt** (1.235 ×) |
| Inline labels | serif italic | 10.45 pt | e.g. `Computer:` in the skills block |

| Vertical relationship | Value |
| --- | --- |
| Name top → name baseline | 25.1 pt |
| Name baseline → contact line 1 baseline | 17.5 pt |
| Contact line 1 → line 2 baseline | 13.2 pt |
| Heading baseline → rule centre | **3.35 pt** |
| Rule → first entry baseline | **10.35 pt** |
| Entry primary → secondary baseline | 12.3 pt |
| Secondary → next entry primary | 24.6 pt |
| Previous section's last baseline → next heading baseline | ≈ 24.9 pt |
| Bullet glyph x / bullet text x | margin + **18 pt** / margin + **36 pt** |
| Right-aligned dates | flush to the type-area right edge |

### 1.2 Rule positions in the reference

Six rules, **one under each of the six section headings** (the name/contact block has no rule):
`y = 151.05, 238.60, 391.55, 480.85, 580.55, 687.80` — 0.48 pt thick, `x 70.55 → 541.50`.

## 2. Required structure (normative)

```text
NAME (centred, uppercase, 24 pt)
contact block (centred, 11 pt)
────────────────────────────────────────────────────────  ← no rule after the header
EDUCATION            [rule]
WORK EXPERIENCE      [rule]
LEADERSHIP           [rule]
SKILLS & INTERESTS   [rule]
CERTIFICATIONS       [rule]
PROJECTS             [rule]
```

Labels are **exactly** `EDUCATION`, `WORK EXPERIENCE`, `LEADERSHIP`, `SKILLS & INTERESTS`, `CERTIFICATIONS`,
`PROJECTS` — same wording, same order, uppercase. A section is omitted **only** when the candidate has no
verified content for it; order is never changed, and no section is invented.

| Section | Primary line (bold, left) | Right | Secondary / body |
| --- | --- | --- | --- |
| EDUCATION | institution, location | date / expected date | *degree programme* |
| WORK EXPERIENCE | role, employer | date range | bullets |
| LEADERSHIP | title / activity | date range | bullets |
| SKILLS & INTERESTS | — | — | labelled lines: *label:* values (no bullets) |
| CERTIFICATIONS | **organisation:** | — | certification name, *(grade)* italic |
| PROJECTS | **project name** \| stack | — | bullets |

## 3. A4 geometry (final, per D1)

Proportions preserved from the reference, type scale unchanged:

| Property | Reference (Letter) | **Product (A4)** |
| --- | --- | --- |
| Page | 612 × 792 pt | **595.276 × 841.890 pt (210 × 297 mm)** |
| Side margin | 70.55 pt (24.9 mm) | **68.62 pt (24.21 mm)** — same 11.53 % of width |
| Type-area width | 470.95 pt | **458.04 pt** |
| Top margin (name top) | 55.0 pt | **58.46 pt (20.62 mm)** — same 6.94 % |
| Bottom margin (last text) | 55.9 pt | **59.42 pt (20.96 mm)** — same 7.06 % |
| Usable height | 681.1 pt | **723.99 pt** |
| Type sizes / leading | as §1.1 | **identical** (10.45 / 12.9 pt), never reduced to force a fit |

A4 is ~12.9 pt narrower and ~42.9 pt taller of usable area than the reference, so line breaking changes:
the one-page fit is **measured**, never assumed.

## 4. One-page policy and content optimisation (per D4, D5)

### 4.1 Goal

Exactly **one A4 page** for every exported PDF. No second page, no "Page 1 of 1" footer (the reference has no
footer).

### 4.2 Protected content — never omitted, never truncated

1. Candidate name and contact information (phone, e-mail, LinkedIn/links).
2. Education and qualifications (every institution, degree, location and date).
3. Employment / internship entries (every role, employer, location and date range).
4. Verified core skills (all skills the candidate has confirmed on their profile, plus those stated in the
   source resume).
5. Essential project information (every project name and stack line; the project bullets are the lowest-risk
   content, and even those are only condensed/omitted per §4.3 with disclosure).

Section headings for every section that retains content are also protected.

### 4.3 Fit ladder (applied in this order, deterministic)

1. **Natural layout** at the reference type scale (10.45 pt body / 12.9 pt leading).
2. **Verbose-text condensation** (preferred over omission, per D4 "shorten verbose descriptions where
   possible"). Deterministic, meaning-preserving rules only:
   * collapse duplicate whitespace and repeated punctuation;
   * remove redundant leading connectives ("Additionally,", "Moreover,") and duplicated phrases;
   * for a bullet longer than **220 characters**, keep the leading complete sentence(s)/clause(s) that fit and
     record the removed tail verbatim in the disclosure artefact;
   * never cut inside a number, date, employer name, degree name, technology name or mid-word;
   * never alter numbers, dates, metrics, employers, institutions or technologies.
   Every shortened item is listed with before/after text in the disclosure (§4.5).
3. **Spacing compression**: leading 12.9 → **12.0 pt floor** (0.93 ×) and inter-entry/section gaps reduced by
   up to 20 %. Type size does **not** change.
4. **Priority-based omission**, only if 1–3 are insufficient: lowest-relevance *project* bullets first, then
   lowest-relevance *experience* bullets, then lowest-relevance *certifications*. Relevance uses the existing
   deterministic ATS signal (`services/ats_analysis.py`). Protected content (§4.2) is never eligible.
5. **Hard stop:** if the protected content alone cannot fit at the §4.3-3 floor, the export is **refused** with
   a `422` explaining which protected items exceed the page, and the candidate is asked to trim their source
   content. The product never silently produces a two-page or clipped document.
6. Type size is **never** reduced to force a fit (D2/D4 "do not compromise readability"); the floor is the
   reference scale.

### 4.4 Enforcement (D5)

* Generation measures the real laid-out height; the **PDF page count is read back** after rendering.
* `page_count must equal 1`. A template flagged `single_page: true` that yields more than one page **fails**
  the request (`422`) instead of returning a multi-page file.
* The same assertion runs for the **preview bytes** and for the **download bytes** — they are identical
  artefacts (§5), so one validation covers both.
* This is a runtime guard **and** a test assertion (AC-1, AC-19); it never relies on preview dimensions.

### 4.5 Disclosure and approval (D4)

* Every preview/export response carries an **omission/condensation report**: per item — section, index,
  original text, rendered text (or "omitted"), and the reason (`condensed` / `omitted_low_relevance`).
* The version stores the **complete** content; the rendered page is a *projection* of it. Nothing is lost from
  storage, so another target or a later edit can restore everything.
* The approval endpoint requires an explicit acknowledgement (`accept_content_adjustments: true`) whenever the
  report is non-empty; the UI lists what was changed before the candidate can approve. Approval without the
  acknowledgement returns `422`.

## 5. Preview = download (per D3)

**Accepted approach:** the server renders the document once; the preview displays those exact PDF bytes and the
download returns the same bytes. Parity holds by construction — there is no second layout engine to drift.

Contract:

| Surface | Behaviour |
| --- | --- |
| `POST /resume-versions/preview.pdf` | Returns `application/pdf`, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Resume-Sha256: <digest>`, and the `X-Resume-Adjustments` summary header. Same body as the export for the same inputs. |
| `GET /resume-versions/{id}/export/pdf` | Returns the identical bytes for the approved version. |
| `POST /resume-versions/preview` (JSON) | Retained for **editing** (sections/items text and the adjustment report), not for visual layout. |
| Frontend | Renders the PDF bytes in an embedded viewer (native `<iframe>`/`<object>` blob URL, or pdf.js if the environment cannot display PDFs inline). No HTML/CSS re-implementation of the page. |

Byte-identity test: render the preview twice and compare SHA-256; render preview and export from the same
version and compare SHA-256 (AC-12).

The current preview (`ResumeAILab.jsx`, character-count wrapping, Georgia 10 pt) is retired for this template;
it remains only for legacy versions created with the previous three templates.

## 6. Font: embedded Caladea (per D2)

### 6.1 Licensing — verified, redistribution and embedding are permitted

| Fact | Evidence |
| --- | --- |
| Current distribution is **SIL Open Font License 1.1** | Google Fonts `ofl/caladea/OFL.txt` and `METADATA.pb` (`license: "OFL"`), file listing includes `Caladea-Regular.ttf` (81 600 B), `Caladea-Bold.ttf` (84 492 B), `Caladea-Italic.ttf` (83 780 B), `Caladea-BoldItalic.ttf` (83 356 B) |
| Copyright | "Copyright 2012 The Caladea Project Authors (https://github.com/huertatipografica/Caladea)" |
| No Reserved Font Name is declared | the OFL text contains only the standard definition, no `Reserved Font Name: …` line |
| Earlier ChromeOS packaging used **Apache-2.0** | ChromeOS `google-crosextrafonts-caladea` packages; licence field Apache-2.0 |
| OFL permits embedding in documents and software, and redistribution | OFL 1.1 §1–§2; the only conditions we must honour are attribution and shipping the licence with the font files |
| Design intent | metric-compatible replacement for Cambria (designed by Carolina Giovagnoli & Andrés Torresi, Huerta Tipográfica, for Google/ChromeOS) |

**Verdict:** the condition in D2 is satisfied — redistribution and embedding are permitted, and the appearance
closely reproduces Cambria.

**Obligations (must be implemented with the font):**
1. Commit `frontend/public/fonts` or `backend/app/assets/fonts` containing the `.ttf` files **plus**
   `OFL.txt` verbatim, and a `NOTICE` naming the copyright holder and the upstream repository.
2. Do not rename the font when redistributing unmodified files; do not use the Caladea name as a product name.
3. Record the exact file hashes/version in the repository so a font swap cannot silently alter layout.
4. No fee, no network call at render time (fonts are served/read locally).

### 6.2 Honest limitation

Caladea is **metric-compatible**, not identical. Advance widths match, so line breaks, column widths and
vertical rhythm match the reference; individual letterforms differ slightly from Cambria. The specification
therefore claims *visual equivalence at the layout level*, never "the same typeface".

### 6.3 Embedding technique

The PDF must embed the font (not reference it by name) so it renders identically everywhere:

* TrueType embedding as `CIDFontType2` with `Identity-H` encoding, a `FontFile2` stream, a `Widths` array taken
  from the font's `hmtx`, and a **`ToUnicode` CMap** so text extraction (ATS reading, our `_validate_export`
  text check) returns real characters;
* Bold and Italic are embedded as separate faces (no synthetic bold/italic);
* full-font embedding is acceptable (~0.25 MB per document for Regular + Bold + Italic); subsetting is optional
  later and must not break `ToUnicode`;
* recommended implementation: use the **already-present PyMuPDF dependency** to embed and lay out, instead of
  hand-rolling TrueType font objects in the current writer. This introduces no new dependency and no new
  licence surface (PyMuPDF is already required for extraction and width tables).

### 6.4 Fallback

If a font file cannot be loaded, the request **fails with a clear error**; the product must never silently
substitute a different typeface (which would break AC-2/AC-12).

## 7. DOCX parity (dependent slice)

The DOCX writer currently emits a title, heading and body paragraphs only — no page size, no margins, no
bullets, no rules, no date alignment. To match this specification it must set:

* `w:sectPr` with A4 `w:pgSz` (11 906 × 16 838 twips) and the §3 margins;
* hanging-indent bullets at 18 pt / 36 pt (`w:ind` `left`/`hanging`);
* a right-aligned tab stop at the type-area right edge for dates;
* a 0.48 pt bottom border on heading paragraphs instead of a rule;
* Caladea (`w:rFonts` ascii/hAnsi/cs) at the real type scale (name 24 pt, body 10.45 pt).

DOCX page count is enforced the same way (one page) when the template is `single_page`.

## 8. Gap analysis against the current implementation

| ID | Gap | Evidence |
| --- | --- | --- |
| **T-01** | No single-page guarantee; the writer paginates to N pages and always prints "Page X of Y". | `api/resume_versions.py:573-586`, `:715-730`; `ResumeAILab.jsx` pagination |
| **T-02** | Section vocabulary/order do not match: no `LEADERSHIP`, no `WORK EXPERIENCE`, no `SKILLS & INTERESTS`; sections sorted by keyword overlap. | `services/resume_tailoring.py:8-20`, `:70-82` |
| **T-03** | Geometry deviates: 16 mm top / 18 mm side / 44 pt bottom, 12 pt headings, 10 pt body. | `api/resume_versions.py:269-287` |
| **T-04** | Preview ≠ PDF: two engines, character-count wrapping. | `ResumeAILab.jsx:15-27`, `ResumeAILab.css:95-97`, `api/resume_versions.py:317-370` |
| **T-05** | Font mismatch: preview Georgia, PDF Times. | `ResumeAILab.css:95`, `resume_templates.py` `pdf_fonts` |
| **T-06** | No overflow policy, no condensation, no disclosure. | absent in `resume_tailoring.py`, `_pdf_layout_units` |
| **T-07** | DOCX is a different document (no A4, bullets, rules, tabs). | `_docx_bytes`, `api/resume_versions.py:199-265` |
| **T-08** | No page-count validation; `_validate_export` checks text only. | `api/resume_versions.py:757-787` |
| **T-09** | No ATS-extractability or no-clipping assertions. | `backend/tests/test_resume_pdf_layout.py` |
| **T-10** | No `SKILLS & INTERESTS` content model (labelled groups / interests). | `models/profile.py`, `schemas/resume_version.py` |
| **T-11** | No `LEADERSHIP` source in the extractor. | `services/resume_tailoring.py:8-20` |
| **T-12** | No Caladea assets, no licence/NOTICE files, no font embedding (Standard-14 names only). | `resume_templates.py` `pdf_fonts`, `_pdf_bytes` |
| **T-13** | No stored omission/condensation report, and approval does not require acknowledging one. | `schemas/resume_version.py`, `approve_version` |

## 9. Acceptance criteria (testable)

Legend: **must** = build-blocking. Every criterion is an automated test in the backend suite unless stated.

| ID | Criterion | Pass condition | Requirement |
| --- | --- | --- | --- |
| **AC-1** | Exactly one A4 page | `pymupdf.open(bytes).page_count == 1` **and** `page.rect` = 595.276 × 841.890 pt (±0.01) for a corpus: minimal, typical, long, one 900-char bullet, 40 certifications, 6 experience entries, non-ASCII names, RTL-free/no-CJK | 2, 5, 12 |
| **AC-2** | Geometry matches §3 | Rules, margins, baselines within ±0.5 pt of the specified values on a fixture document | 1, 5, 6 |
| **AC-3** | Fixed section order and labels | Extracted text order equals §2 exactly; no extra/missing/renamed heading; empty sections absent | 4, 6 |
| **AC-4** | Single column | All text spans share one column; no span starts right of the type-area midpoint except date columns; no multi-column boxes | 3, 6 |
| **AC-5** | Header layout | Name centred (±1 pt) at 24 pt uppercase; contact lines centred beneath it; no rule after the header | 5 |
| **AC-6** | Headings | Uppercase, bold, 10.45 pt, left-aligned, each followed by a 0.48 pt rule at baseline + 3.35 pt | 5 |
| **AC-7** | Entry alignment | Primary line bold at left margin; date right-aligned to the type-area right edge on the same baseline (±1 pt); secondary line italic | 5 |
| **AC-8** | Bullets | Hanging indent: glyph at margin + 18 pt, text at margin + 36 pt, leading 12.9 pt (±0.4) | 5 |
| **AC-9** | Readability floors | No span < 10.44 pt; leading ≥ 12.0 pt; no synthetic bold/italic | 5, 10 |
| **AC-10** | No clipping/overlap | Every span bbox inside the type area; no vertical overlap between same-column lines; no glyph outside the page | acceptance |
| **AC-11** | ATS-extractable | Extracted text contains name, every entry line, every retained skill and every retained bullet exactly once; ASCII round-trips byte-exact (validates `ToUnicode`) | acceptance |
| **AC-12** | Preview == download | SHA-256(preview) == SHA-256(export) for identical inputs; repeat render is byte-stable | 11 |
| **AC-13** | No fabrication | Every exported bullet is a substring of the approved expanded content; no skill/employer/date absent from the source or profile | 8 |
| **AC-14** | Disclosure + approval | Non-empty adjustment report blocks approval until acknowledged (`422` → `200`); report lists exactly the condensed/omitted items | D4 |
| **AC-15** | Protected content | Name, contact, all education entries, all employment entries, all verified core skills, all project name/stack lines survive every corpus case | D4 |
| **AC-16** | Condensation integrity | Condensed items never alter digits, dates, employers, institutions or technology names (regex + token diff on a fixture set) | 9 |
| **AC-17** | No reference personal data | Test asserts no string from the reference PDF appears in any generated document for a synthetic candidate | 7 |
| **AC-18** | Font embedded | PDF `/FontFile2` present with `ToUnicode`; embedded font name is Caladea; rendering with the system font removed still extracts identical text | D2 |
| **AC-19** | Hard single-page enforcement | A forced-overflow fixture returns `422` with a protected-content explanation and **no** PDF body | 5 |
| **AC-20** | Determinism | Same version + template renders byte-identical output twice (no timestamps/UUIDs in the PDF) | 5, 11 |

## 10. Implementation slices (awaiting explicit approval)

| Slice | Content | Touches |
| --- | --- | --- |
| **T-A** | Reference layout engine on the backend: A4 geometry, Caladea embedding, fixed section order, type scale, measured wrapping, rules, bullets, right-aligned dates, six-step fit ladder, hard page assertion, adjustment report. | product code, font assets + OFL/NOTICE |
| **T-B** | Preview parity: `preview.pdf` endpoint, byte-identical export, PDF viewer in the Lab, retire the JS preview for this template. | backend + frontend |
| **T-C** | Content model: `LEADERSHIP`, `SKILLS & INTERESTS` (labelled groups), section-order enforcement, persisted adjustment report, `accept_content_adjustments` on approval. | product code + schema migration |
| **T-D** | DOCX parity (§7). | product code |
| **T-E** | Test corpus + AC-1…AC-20, sanitised golden fixture (placeholders only). | tests |

Each slice is independently reviewable, keeps the existing 518 backend / 288 frontend tests green, and adds its
own tests before the next starts.

## 11. Remaining confirmation

1. **Summary section:** per D6/§0 this template has none (reference has none). Confirm, or ask for a one-line
   professional summary directly under the contact block (which would be a deliberate deviation from the
   reference structure).
2. **Implementation approval:** T-A is not started and will not start without an explicit go-ahead.

## 12. Verification of this document

* Measurements re-derived from the attached PDF with PyMuPDF (page size, span sizes/origins, rule rectangles,
  bullet glyph codes, colour values).
* Caladea licence and file inventory verified against Google Fonts (`ofl/caladea`: `OFL.txt`, `METADATA.pb`,
  four `.ttf` files) on 2026-11-15; Apache-2.0 history noted from ChromeOS packaging.
* No personal data from the reference appears in this document; the reference PDF is not tracked by Git
  (`git ls-files` contains no `.pdf`).
* No product code, template, export, preview, schema, migration or test was modified.
