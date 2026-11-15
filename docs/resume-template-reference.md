# Single-page reference resume template — measured specification

**Source of the specification:** the candidate-supplied reference PDF
(`dushyant-resume.pdf`, 1 page, 202,288 bytes, PDF 1.7, produced by WPS Docs), measured with PyMuPDF on
2026-11-15. This document records **geometry and structure only**: no name, phone number, e-mail address,
employer, institution or project from that file is reproduced here, and the file itself is **not committed to
the repository** (it contains personal data). Real content is always the signed-in candidate's own.

**Status:** specification + gap analysis. **No product code, template, export or test has been changed.**
Implementation awaits explicit approval (see §10), consistent with the standing instruction not to start
product work before the audit and plan are approved.

---

## 1. What the reference actually is

| Property | Measured value |
| --- | --- |
| Page count | **1** |
| Page size | **612 × 792 pt = US Letter** (215.9 × 279.4 mm) |
| Layout | Single column, symmetrical type area |
| Text colour | Pure black (`0`) for all text and rules |
| Serif family | Cambria (regular / **bold** / *italic*) |
| Bullet glyph | Symbol font `U+F0B7` at 10.34 pt, hanging indent |
| Contact icons | Segoe UI Emoji / MS UI Gothic glyphs (phone, envelope) |
| Rules | 6 filled black rules, 0.48 pt thick, full type-area width |
| Type area | x 70.55 → 541.50 pt (470.95 pt wide); first text top 55.0 pt; last text bottom 736.1 pt |

### 1.1 Type scale and rhythm

| Role | Font | Size | Notes |
| --- | --- | --- | --- |
| Candidate name | Cambria-Bold, uppercase | **24.0 pt** | centred on the page |
| Contact block | Cambria | **11.05 pt** | centred, 2 lines, separator `\|` |
| Section heading | Cambria-Bold, uppercase | **10.45 pt** | left-aligned, rule immediately below |
| Entry primary line | Cambria-Bold | 10.45 pt | organisation left, date right, same baseline |
| Entry secondary line | Cambria-Italic | 10.45 pt | degree / role / stack |
| Body & bullets | Cambria | 10.45 pt | leading ≈ **12.9 pt** (1.235 ×) |
| Inline labels | Cambria-Italic | 10.45 pt | e.g. `Computer:` in the skills block |

Measured vertical relationships:

| Relationship | Value |
| --- | --- |
| Name top → name baseline | 25.1 pt |
| Name baseline → contact line 1 baseline | 17.5 pt |
| Contact line 1 → line 2 baseline | 13.2 pt |
| Heading baseline → rule centre | **3.35 pt** |
| Rule → first entry baseline | **10.35 pt** |
| Entry primary → secondary baseline | 12.3 pt |
| Secondary → next entry primary | 24.6 pt |
| Previous section's last baseline → next heading baseline | ≈ 24.9 pt |
| Bullet glyph x | margin + **18 pt** |
| Bullet text x | margin + **36 pt** |
| Right-aligned dates end at | type-area right edge (trailing space accounts for ≤ 4 pt) |

### 1.2 Rule positions in the reference

Six rules, i.e. **one under each of the six section headings** (the name/contact block has no rule):

```text
y = 151.05, 238.60, 391.55, 480.85, 580.55, 687.80   (0.48 pt thick, x 70.55 → 541.50)
```

## 2. Required structure (fixed, non-negotiable)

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

Section labels are **exactly** `EDUCATION`, `WORK EXPERIENCE`, `LEADERSHIP`, `SKILLS & INTERESTS`,
`CERTIFICATIONS`, `PROJECTS` — same wording, same order, uppercase. Contents are omitted only when the
candidate has no verified content for that section (never invented, never re-ordered).

Entry patterns per section:

| Section | Primary line (bold, left) | Right | Secondary / body |
| --- | --- | --- | --- |
| EDUCATION | institution, location | date / expected date | *degree programme* |
| WORK EXPERIENCE | role, employer | date range | bullets |
| LEADERSHIP | title / activity | date range | bullets |
| SKILLS & INTERESTS | — | — | labelled lines: *label:* values (no bullets) |
| CERTIFICATIONS | **organisation:** | — | certification name, *(grade)* italic |
| PROJECTS | **project name** \| stack | — | bullets |

## 3. A4 adaptation (the one deliberate deviation)

The reference is **US Letter**; the requirement is **A4 (210 × 297 mm)**. Proportions are preserved rather
than copied, keeping the same type scale so the printed look matches:

| Property | Reference (Letter) | Proposed (A4) |
| --- | --- | --- |
| Page | 612 × 792 pt | **595.28 × 841.89 pt** |
| Side margin | 70.55 pt (24.9 mm) | **68.62 pt (24.2 mm)** — same 11.53 % of width |
| Type-area width | 470.95 pt | **458.04 pt** |
| Top margin (name top) | 55.0 pt | **58.46 pt (20.6 mm)** — same 6.94 % |
| Bottom margin (last text) | 55.9 pt | **59.42 pt (21.0 mm)** — same 7.06 % |
| Usable height | 681.1 pt | **723.99 pt** (+42.9 pt) |
| Type sizes / leading | as §1.1 | **identical** |

A4 is ~12.9 pt narrower but ~42.9 pt taller of usable area: fewer characters per line, more lines per page.
The one-page fit must therefore be *measured*, not assumed.

## 4. One-page policy (requirement 2, 9, 10)

**Target:** exactly one A4 page, always — never a second page, never a footer "Page 1 of 1".

**Fit ladder** (applied in order, each step bounded, every step deterministic):

1. **Natural layout** at the reference type scale (10.45 pt body / 12.9 pt leading).
2. **Ink-preserving compression:** reduce leading 12.9 → 12.0 pt and inter-entry/section gaps by up to 20 %.
   Type size does **not** change. Floor: body ≥ 10.45 pt, leading ≥ 12.0 pt (0.93 × reference).
3. **Priority-based omission** using the existing deterministic ATS relevance signal
   (`services/ats_analysis.py`): drop the lowest-relevance *bullets* first, then the lowest-relevance
   certifications, then project bullets.
4. **Never omitted:** name, contact block, all six section headings for sections that have content, every
   entry primary line (organisation/role/institution + dates), education degrees, and any skill the candidate
   has confirmed on their profile.

Body type is **never** reduced below the reference size to force a fit (requirement 10), and step 3 is
**disclosed**: the approval screen lists what was omitted ("3 experience bullets omitted to fit one page"),
and the exported PDF must be approvable only after the candidate accepts that summary. Nothing is silently
deleted, and the saved version keeps the full content so a different target can be generated later.

**Hard assertion (requirement 12):** the export path re-opens the produced PDF and asserts
`page_count == 1`; a template flagged `single_page: true` that produces more pages fails the request with
`422` rather than returning a two-page file. The same assertion is a test, not just a runtime guard.

## 5. Preview / download parity (requirement 11)

Today's preview is a **second, independent layout engine** and cannot match the PDF:

| | Preview (`frontend/`) | PDF (`backend/`) |
| --- | --- | --- |
| Page | A4 210 × 297 mm | A4 595.28 × 841.89 pt |
| Margins | 16 mm top / 18 mm side (CSS) | 16 mm top / 18 mm side |
| Body type | Georgia 10 pt, line-height 4.8 mm | Times-Roman 10 pt, leading 12 pt |
| Wrapping | **character count** (`BODY_LINE_WIDTH = 40`) | real font metrics (`_pdf_measure`) |
| Pagination | `PAGE_CONTENT_HEIGHT_MM = 263`, unit heights | `_pdf_paginate` over measured units |
| Footer | none | "Page X of Y" |

Character-count wrapping alone guarantees disagreements (e.g. wide glyphs, bold date columns, long tokens).
**Recommendation:** make the server-rendered PDF the single source of truth for both — the preview renders the
*actual* PDF bytes (browser PDF viewer or pdf.js), and the download returns the identical deterministic bytes.
Parity then holds by construction rather than by two engines agreeing. The alternative (keep a JS engine and
prove parity with golden-line-break tests) is cheaper in bundle size but weaker, and must still be tested
against the reference metric table.

## 6. Font strategy

The reference uses **Cambria**, a Microsoft font that may not be redistributed, and the current PDF writer
emits **Standard-14 Type 1 fonts by name** (no embedding) with `WinAnsiEncoding`. Options:

| Option | Look vs reference | Risk / cost |
| --- | --- | --- |
| **A. Times-Roman / Times-Bold / Times-Italic** (Standard-14) | Close serif; different letterforms and metrics | Zero new dependency, no embedding, ATS-safe, already implemented |
| **B. Embed Caladea** (metric-compatible with Cambria, Apache-2.0) | **Visually closest** | Adds a ~300 KB font file, licence notice, and a PDF font-object rewrite (Type0/TrueType + `Widths` + `ToUnicode`) |
| **C. Liberation Serif** (metric-compatible with Times) | Times look, embeds cleanly | Same embedding work as B, no visual gain over A |

Recommendation: **A** for this phase (smallest diff, no licensing questions, keeps text extraction trivial),
with B offered as a follow-up if the exact Cambria look is required. Either way the **preview must use the same
font as the PDF** — today the preview declares `Georgia` while the PDF uses Times, which is itself a parity bug.

## 7. DOCX parity requirements

The current DOCX writer (`_docx_bytes`) emits a title paragraph, heading paragraphs and plain body lines only:
**no page size, no margins, no bullet list, no rules, no right-aligned dates**, and 10/12/16 pt sizes. To match
the reference it must set:

* `w:sectPr` with A4 `w:pgSz` (11906 × 16838 twips) and the §3 margins;
* a hanging-indent bullet style (`w:numPr` or explicit `w:ind` with `w:left`/`w:hanging`) at 18/36 pt;
* right-aligned tab stop at the type-area right edge for date columns;
* a bottom border on heading paragraphs (0.48 pt) instead of a rule;
* Cambria (or the chosen family) with the real type scale: name 24 pt, body 10.45 pt.

## 8. Gap analysis against the current implementation

| ID | Gap | Evidence |
| --- | --- | --- |
| **T-01** | **No single-page guarantee.** The PDF writer paginates to N pages and always prints "Page X of Y"; the frontend preview also paginates. | `api/resume_versions.py:573-586` (`_pdf_paginate`, `/Count`), `:715-730` (footer), `ResumeAILab.jsx` pagination |
| **T-02** | **Section vocabulary and order do not match.** Current headings are Summary/Experience/Education/Skills/Projects/Certifications, ordered by keyword overlap; `LEADERSHIP` and the exact labels `WORK EXPERIENCE` / `SKILLS & INTERESTS` do not exist. | `services/resume_tailoring.py:8-20` (`_HEADINGS`), `:70-82` (relevance sort) |
| **T-03** | **Geometry deviates from the reference**: 16 mm top / 18 mm side / 44 pt bottom, 12 pt headings, 10 pt body, versus 24.2 mm sides, 10.45 pt headings and body, 0.48 pt rules under headings. | `api/resume_versions.py:269-287` |
| **T-04** | **Preview ≠ PDF** (two engines, character-count wrapping, different fonts). | `ResumeAILab.jsx:15-27`, `ResumeAILab.css:95-97`, `api/resume_versions.py:317-370` |
| **T-05** | **Font mismatch inside the product**: preview declares Georgia, PDF emits Times. | `ResumeAILab.css:95`, `resume_templates.py` `pdf_fonts` |
| **T-06** | **No overflow policy**: content either fits or spills to page 2; there is no priority-based omission and no disclosure. | absence in `resume_tailoring.py` / `_pdf_layout_units` |
| **T-07** | **DOCX is a different document** (no A4 geometry, no bullets, no rules, no date alignment). | `_docx_bytes` (`api/resume_versions.py:199-265`) |
| **T-08** | **No page-count validation** anywhere: `_validate_export` checks text presence only. | `api/resume_versions.py:757-787` |
| **T-09** | **No ATS-extractability assertions** (text order, no clipped glyphs, no text outside the type area). | absence in `backend/tests/test_resume_pdf_layout.py` |
| **T-10** | **`SKILLS & INTERESTS` content model missing**: the profile has categorised skills but no "interests"/labelled-group rendering, and the draft content has no representation for it. | `models/profile.py` (skills categories), draft schema in `schemas/resume_version.py` |
| **T-11** | **No `LEADERSHIP` source**: the extractor recognises no leadership heading, so section content would always be empty. | `services/resume_tailoring.py:8-20` |

## 9. Test plan for the acceptance criteria

| Criterion | Test (automated) |
| --- | --- |
| Exactly one A4 page | Export a corpus of synthetic candidates (very short, typical, very long, 1 giant bullet, 300-char words, non-ASCII) and assert `pymupdf.open(bytes).page_count == 1` and `page.rect == (595.28 × 841.89)` |
| Same structural format | Assert extracted text order equals the fixed section sequence; assert exactly one rule per section heading and its y within ±0.6 pt of the heading baseline + 3.35 pt |
| No clipping/overlap | Assert every span `bbox` lies inside the type area, no span outside `[margin, margin]` horizontally, and no two same-column baselines closer than 8 pt |
| Readable type | Assert minimum span size ≥ 10.44 pt and leading ≥ 12.0 pt in the compressed step |
| ATS-extractable text | Assert the extracted text contains name, every entry line, every retained bullet exactly once; assert no `ToUnicode` gaps for ASCII; assert selectable text is non-empty |
| Preview == download | Assert the preview bytes and the export bytes are byte-identical (same template + same version) |
| No fabrication | Assert every exported bullet is a substring of the approved draft content (already covered by provenance rules) |
| Overflow disclosure | Assert the omission report lists exactly the bullets absent from the PDF, and that approval is refused until it is acknowledged |

## 10. Proposed implementation slices (each independently reviewable)

| Slice | Content | Approval |
| --- | --- | --- |
| **T-A** | Reference layout engine on the backend: A4 geometry, fixed section order, reference type scale, measured wrapping, rules per heading, bullets, right-aligned dates, **single-page fit ladder + hard page assertion** (`single_page` template flag). | product code |
| **T-B** | Preview parity: server-rendered preview PDF, identical bytes to the download; retire the char-count preview for this template. | product code + frontend dependency decision |
| **T-C** | Content model: `LEADERSHIP` + `SKILLS & INTERESTS` sections, labelled skill groups, section-order enforcement, omission report persisted with the version. | product code + schema |
| **T-D** | DOCX parity (§7). | product code |
| **T-E** | Test corpus + assertions (§9), including the golden reference fixture (sanitised, placeholder only). | tests |

## 11. Decisions required before T-A

1. **Approval to implement** this template spec (T-A first).
2. **Font:** Standard-14 Times (recommended, zero dependency) vs embedded Caladea (closest to Cambria).
3. **Preview:** server-rendered PDF (recommended, parity by construction) vs JS engine with parity tests.
4. **Overflow:** priority-based omission with disclosure (recommended) vs hard `422` asking the candidate to
   shorten content, vs omission only for bullets and hard refusal beyond that.

One further point for confirmation: the reference has **no Summary/Profile paragraph** — the requirement's
section list omits it, while PRD v3 asks for a tailored summary. This spec follows the reference and **drops**
the summary section for this template; say so if you would rather keep one line under the contact block.
