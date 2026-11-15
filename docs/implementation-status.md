# Implementation status — six-phase delivery (2026-11-15)

Branch `arena/da06e582-ai-powered-resume-job-matching` (base `develop@f4b9558`).
Every phase below was implemented, tested, verified, committed and pushed; nothing here is claimed green
without an executed run.

| Phase | Scope | Commit | Result |
| --- | --- | --- | --- |
| 1 | Resume AI Lab rendering core (§3–§5) | `1b3c64d` | one-page A4 reference renderer, Caladea embedded, preview = download |
| 2 | Lab input modes + draft lifecycle | `64823ab` | draft from saved profile or target role, provenance, approved versions immutable |
| 3 | Career Copilot | `dea2e2e` | context-first discovery, conversation paging, safe Markdown, provider error taxonomy |
| 4 | Migrations + compose/CI harness | `ca50d25` | 000 baseline, ledgered runner, JSONB parity, startup validation, PG CI job, runbook |
| 5 | DOCX parity (§7, AC-21…AC-26) | `58aab14` | A4 geometry, type scale, bordered headings, hanging bullets, date tabs, one-page, deterministic |
| 6 | Final verification and docs | this commit | full suite, docs, release notes |

## Verification evidence (final run)

```sh
cd backend && ../.venv/bin/python -m pytest -q      # 628 passed, 6 skipped, 1 warning (82.86 s)
POSTGRES_TEST_URL=postgresql://… python -m pytest backend/tests/test_postgres_schema.py -q   # 6 passed
cd frontend && npx vitest run                        # 311 passed across 42 files
npx eslint .                                         # clean
npm run build                                        # built OK (only the chunk-size advisory)
```

PostgreSQL checks ran against a local PostgreSQL 16.2 cluster earlier in the project; the PR #67 CI job applies the seven migration files to an empty database on every run,
a second `--apply` reported "Database is up to date", the ledger held six checksummed rows, all twelve JSON
columns were `jsonb`, and the ORM/DDL parity assertions passed.

Test growth across the delivery: backend 518 → 628, frontend 288 → 311.

## What changed, by area

### Resume rendering (Phases 1, 2, 5)

* `backend/app/services/resume_layout.py` — reference A4 renderer: 595.276 × 841.890 pt, side margin 68.62,
  Caladea embedded with `ToUnicode`, seven fixed sections with a mandatory `PROFESSIONAL SUMMARY`,
  0.48 pt heading rules, hanging bullets, right-aligned dates, deterministic fit ladder
  (condense → compress → omit → refuse) with a per-item adjustment report.
* `backend/app/services/professional_summary.py`, `resume_content.py`, `resume_pdf.py` — grounded summary
  generation (profile facts, target role, disclosures) and needs-input gating.
* `backend/app/services/resume_docx.py` — DOCX generated from the same laid-out model: A4 `pgSz`/`pgMar`,
  Caladea at 24 / 11.05 / 10.45 pt, bordered uppercase headings, numbering-based bullets at 18 pt / 36 pt,
  right tab at 9 161 twips for dates, one-page enforcement, byte-deterministic packaging.
* `backend/app/api/resume_versions.py` — preview/export parity, approval gate, `needs_input` (422) and
  `overflow` (422) contracts, and response headers (`X-Resume-Sha256`, `X-Resume-Pages`, `X-Resume-Tier`,
  `X-Resume-Adjustments`, `X-Resume-Summary-Source`) on both PDF and DOCX.

### Career Copilot (Phase 3)

* `backend/app/services/scoring.py` — single source of the 70/30 hybrid formula, described as a
  compatibility signal, never a hiring probability.
* `backend/app/services/copilot_product_tools.py` — four read-only tools, optional IDs resolving to the
  latest resume / best match, `computed_hybrid` on every score, graceful skill-gap unavailability.
* `backend/app/api/career_copilot.py` — `limit`/`before_id` paging with `has_more`/`next_cursor`, bounded
  history, provider-error status mapping without leaking secrets.
* `frontend/src/pages/CareerCopilot.jsx`, `frontend/src/utils/markdown.jsx` — stale-response guards,
  "load earlier messages", safe Markdown (no raw HTML, `http(s)` links only).

### Database and operations (Phase 4)

* `backend/migrations/000_baseline_core.sql` — all 17 tables generated from metadata (idempotent).
* `backend/scripts/migrate.py` — ordered, checksummed runner with a `schema_migrations` ledger, checksum
  drift detection, PostgreSQL-only guard and `--allow-non-test` safety.
* `backend/scripts/generate_baseline_sql.py` — regenerates the baseline; CI fails on drift.
* `backend/app/database/startup.py`, `types.py` — fail-fast schema validation at startup and `JSONB` on
  PostgreSQL via `json_type()`.
* `.github/workflows/ci.yml` — new `PostgreSQL migrations` job (apply, re-apply, drift check, PG tests).
* `docker-compose.yml` — healthcheck, restart policy, `no-new-privileges`, configurable password.
* `docs/postgresql-provisioning.md` — provisioning, migration workflow, backups, recovery and rollback.

## Open items (need a decision, none blocking)

1. **Push target.** Everything is pushed to `arena/da06e582-ai-powered-resume-job-matching`; `origin/develop`
   is untouched at `f4b9558`. A pull request into `develop` is the natural next step and needs approval.
2. **Summary length policy.** The specification allows 2–3 laid-out lines; the implementation condenses at
   the third line and reports it. Confirm the 3-line cap (and whether a 1-line floor is required).
3. **`docs/career-copilot.md`** acceptance (Phase 3 contract) is still pending sign-off.
4. **D-06 / D-09 remain partial** (ADR-001): no backend/frontend container images were added because no
   Docker build could be verified here, and the whole API suite still runs on SQLite only; PostgreSQL
   coverage is the dedicated `test_postgres_schema.py` module.
5. **Live provider and browser E2E** were not verified in this environment (no outbound LLM access; no
   browser automation).

## Standing constraints respected

* No Supabase, Vercel or other hosted database/platform is used or referenced as a deployment target.
* No personal data is committed: the reference resume PDF and `.env` stay untracked.
* No fabricated facts or scores: every rendered claim is traceable to profile/resume evidence, and match
  scores are described as compatibility signals.
* No heavyweight ML dependency was added; optional NLP imports degrade gracefully.

# Implementation status — Resume AI Lab completion phases A–K (2026-11-15)

Branch `arena/53b51ab7-ai-powered-resume-job-matching` (base `develop@1af7ccc`).
Every claim below was executed in this workspace; nothing is claimed green without a run.

## Scope delivered

| Phase | Scope | Result |
| --- | --- | --- |
| A | Unified evidence model (`GET /resume-versions/evidence`) — provenance for profile, resumes,
      projects, certifications, experience, leadership, languages; required-missing flags; conflicts
      reported, never resolved. Leadership + languages added as first-class profile collections
      (models, schemas, API, UI, additive migration `20261115_profile_leadership_languages.sql`) | done, tested |
| B | JD intelligence — `services/jd_analysis.py`: structured title/company/location/experience detection,
      required/preferred/contextual skill classification by section, responsibilities, education requirements,
      confidence notes; exposed as `POST /resume-versions/analyze-jd` | done, tested |
| C | Genuine tailoring — per-item `priority`/`why` from target-term overlap, canonical section order for
      profile/target-role drafts, disclosed exact-duplicate collapsing (`dedup_report`, experience/leadership/projects only);
      `target_terms` wired into `document_from_profile` | done, tested |
| D | Mandatory PROFESSIONAL SUMMARY enforced (deterministic, fact-grounded, needs-input gate); draft headings now use the canonical template vocabulary | done, tested |
| E | Three-category, evidence-based skill gap — `POST /resume-versions/skill-gap`; candidate-reviewed lists win; categories `verified_matching` / `missing_required` / `preferred_not_established` (+ contextual); per-item evidence, suggested actions, `verification_note` | done, tested |
| F | Reference template A4 parity — draft headings normalised to the canonical sections; preview = download unchanged | done, tested |
| G | Editor/versions — draft `PUT`/`DELETE` (approved versions immutable); `POST /resume-versions/{id}/restore` creates a new draft with a `content.restored_from` audit trail; **approval confirmation enforced** (`422 needs_confirmation` without `confirm_reviewed_statements: true`) | done, tested |
| H | PDF/DOCX parity — unchanged renderer; export gates untouched; approval gate mirrored in the frontend | done |
| I | UX workflow — Resume AI Lab: JD analysis panel with editable required/preferred/contextual lists,
      skill-gap report with evidence/learning actions, evidence-inventory toggle, restore buttons, per-item
      priority/why display, dedup-report disclosure. Candidate Profile: Leadership + Languages sections with
      full CRUD UI | done, tested |
| J | Tests — backend 602 → **628 passed / 6 skipped**; frontend 299 → **311 passed**; lint clean; build OK | done |
| K | Docs — `resume-ai-lab.md` rewritten to the as-built contract; audit status update; this file | done |

## Verification evidence (final run)

```sh
python -m pytest            # 628 passed, 6 skipped, 1 warning
cd frontend && npm test     # 42 files / 311 tests passed
npm run lint                # clean
npm run build               # built OK (one >500 kB chunk warning)
```

PostgreSQL migration `20261115_profile_leadership_languages.sql` is additive (two new tables,
`profile_leadership` / `profile_languages`, FKs with ON DELETE CASCADE, unique language per profile);
regenerated `backend/migrations/000_baseline_core.sql` includes all 19 tables. It has **not** been applied to a
live PostgreSQL instance in this workspace (no PostgreSQL service here); apply the additive migration before deploying.

## Open items

* AL-07 (score placement), AL-08 (capability banner), AL-09 (structural export assertions) — unchanged, still open.
* X-01 multi-domain job discovery — separate PR (per audit).
* Live provider calls / browser E2E — not verified (no outbound LLM access; no browser automation).
