# Phase 4 — Skill-Gap Analysis + Learning Recommendations

Implemented on top of the verified `develop` merge `2e3ff731bab1db650c50ac2b23d5ed8e68ec3987` (PR #8, Phase 3). No database schema change, no new runtime dependency, no change to the existing 70% / 30% semantic/skill ranking weights.

## Candidate experience

- On the candidate dashboard, every matched job card has a **Skill gap analysis** toggle (keyboard-friendly button with `aria-expanded` / `aria-controls`). The panel is scoped to the selected job only; switching resumes closes it.
- The panel compares the candidate's **confirmed profile skills** (from the Phase 2/3 Candidate Profile, using the server-derived `normalized_name`) with the skills **detected in the job description** by the application's existing controlled-vocabulary extractor.
- It shows a matched-skills section, a missing-skills section, a transparent methodology note (the comparison is vocabulary detection over the description, not the employer's official requirements), a transparent summary with counts, and a note for candidates whose profile has no skills yet.
- For every missing skill the panel requests a learning recommendation: a curated **first-party official resource** (title, provider, type, direct URL, short relevance) when one exists, or a clearly-labelled "no verified resource yet" message with a general topic suggestion and **no invented link**.
- Distinct states: loading, error (with retry), provider-outage error (503 message, with retry), `job_unavailable` (the live provider no longer returns the job — requirements unavailable, with retry), `no_requirements` (job found but no recognized skills in its description), empty candidate skills, and nothing-missing success.

## API contracts

### `GET /jobs/skill-gap/{resume_id}?job_external_id={id}` (auth: Bearer JWT)

`job_external_id` is the `external_id` of a previously returned match. The endpoint re-derives the exact search query the match pipeline derived from the same resume (`build_job_query`) and re-requests the same provider page the match pipeline uses (`India`, `results_per_page=20`), then locates the job by `external_id`. Matched jobs are **not persisted** in this codebase, so this is the only way to ground the analysis in actual job data.

| Case | Result |
| --- | --- |
| Resume missing or owned by another user | `404 "Resume not found for this user."` (uniform, same as `/jobs/match/{resume_id}`) |
| Resume without extracted text | `400` |
| Caller has no profile | `404 "Profile not found."` (same as the profile API) |
| Missing `job_external_id` | `422` |
| Provider network/configuration failure | `503 "Job provider is unavailable. Please try again later."` |
| Provider returns no results / job not among them | `200` with `status="job_unavailable"`, `job=null`, empty matched/missing |
| Job found, no recognized skills in description | `200` with `status="no_requirements"` |
| Otherwise | `200` with `status="ok"` |

`200` body (stable shape, enforced by `SkillGapOut`):

```json
{
  "status": "ok",
  "resume_id": 1,
  "user_id": 1,
  "requested_external_id": "IN-SMOKE-1",
  "job": { "external_id": "IN-SMOKE-1", "title": "...", "company": "...", "location": "...", "url": "..." },
  "requirement_source": "job_description_skills",
  "methodology": "Job skills were detected in the job description using the application's controlled skill vocabulary. ...",
  "matched_skills": ["python", "sql"],
  "missing_skills": ["docker", "kubernetes"],
  "candidate_skills": ["Python", "SQL", "Git"],
  "candidate_skill_count": 3,
  "job_skill_count": 4,
  "summary": "Compared 3 skills from your profile with 4 skills detected in the job description: 2 matched and 2 are new to your profile."
}
```

`job` contains **only provider-verified data**; when the job cannot be re-located it is `null` and the client-supplied `requested_external_id` is echoed as-is. Responses carry `Cache-Control: no-store` (they list the caller's own profile skills).

Honesty rules: a missing skill is a skill *detected in the description* that the profile lacks; skills absent from the description are never treated as requirements; no requirement is invented when the provider does not supply one; the method is labelled in every response (`requirement_source`, `methodology`) so no heuristic is presented as a validated prediction.

### `POST /learning/recommendations` (auth: Bearer JWT)

Body: `{"skills": ["docker", "kubernetes"]}` (unknown fields rejected, `max 30`, names 1–80 chars after trimming). The response is one entry per **unique normalized** skill (duplicates collapse, first display spelling wins):

```json
{
  "skill_count": 2,
  "recommendations": [
    {
      "skill": "docker",
      "normalized_skill": "docker",
      "resource": {
        "title": "Docker documentation",
        "provider": "Docker",
        "url": "https://docs.docker.com/",
        "type": "documentation",
        "relevance": "Official Docker documentation for containers, images and the CLI."
      },
      "suggestion": null
    },
    {
      "skill": "Quantum Flux",
      "normalized_skill": "quantum flux",
      "resource": null,
      "suggestion": "No curated learning resource is available for Quantum Flux yet. ..."
    }
  ]
}
```

The endpoint is deterministic and offline: no network access, no ML.

## How job requirements are grounded

- **Candidate side**: `ProfileSkill` rows of the caller (profile is required; an empty skill list is a valid, explicitly summarised result — it is not conflated with "no profile").
- **Job side**: the normalized provider job's text (`create_job_text`, same helper the matching pipeline uses) is run through the existing `extract_skills` (spaCy + controlled vocabulary). Detection is therefore limited to skills the project already recognises, and that limitation is disclosed in `methodology`.
- **Comparison**: exact set partition on normalized names (`normalize_skill_name`, the same NFKC/whitespace/casefold rule backing `ProfileSkill.normalized_name`), so `"Python"`, `" python "` and full-width `ｐython` all compare equal to a detected `python`.
- **Malformed provider data**: non-dict entries and non-list payloads are ignored (leading to `job_unavailable` when nothing usable remains); on a matched entry, missing *or null* string fields are coerced to `""` by `normalize_job` (the pre-existing missing-key convention, extended to null values in the Phase 4 review), so a malformed entry yields an honest `no_requirements`/`ok` result instead of a response-validation 500. If the provider repeats an `external_id`, the **first** entry wins deterministically.
- **Logging**: provider request failures are logged with the resume id and exception class only. The exception message/traceback is deliberately *not* logged because requests' `HTTPError` embeds the provider URL whose query string carries `ADZUNA_APP_ID`/`ADZUNA_APP_KEY`. (The pre-existing `/jobs/match` endpoint still uses the older `logger.exception` pattern — known remaining risk, tracked for a separate focused fix.)

## How resources are selected and how unverified resources are handled

- `backend/app/data/learning_resources.py` holds a curated mapping of normalized skill name → at most one **first-party official** resource (official documentation or a first-party course such as Google's ML Crash Course or the Hugging Face LLM Course).
- Curation policy (documented in that module): no third-party course marketplaces, and therefore **no prices, ratings, durations, certificate claims or "best course" superlatives**; every URL is a well-known stable official entry point; keys are in `normalize_skill_name` form so extractor output and profile skills resolve identically.
- Skills without an entry return `resource: null` plus a general-guidance `suggestion` and **no URL**. The frontend renders that as "No verified learning resource is available for this skill yet." It never synthesizes links.
- The mapping is static: no runtime network verification is performed (the test suite must not depend on third-party websites), and the response labels the resources as curated official documentation/courses via `type`.

## Files

New backend:
- `backend/app/api/skill_gap.py` — gap endpoint (auth, ownership, provider grounding, 503 separation, `no-store`)
- `backend/app/api/learning.py` — recommendations endpoint
- `backend/app/services/skill_gap.py` — pure, deterministic comparison + summary logic
- `backend/app/services/learning.py` — pure recommendation logic (dedupe + curated lookup + fallback)
- `backend/app/data/learning_resources.py` — curated resource data (separate from business logic)
- `backend/app/schemas/skill_gap.py` — `SkillGapOut`, `JobRefOut`, `RecommendationsIn/Out`, `ResourceOut`, `RecommendationOut`

Changed backend:
- `backend/app/main.py` — registers the two new routers
- `backend/app/jobs/job_normalizer.py` — missing/null provider string fields are coerced to `""` (review fix; valid strings unchanged)

New tests (backend):
- `backend/tests/test_skill_gap_service.py` — pure logic: full/partial/empty matches, case/Unicode dedupe, statuses, stable keys, determinism
- `backend/tests/test_skill_gap_api.py` — endpoint: auth, ownership, missing profile/resume/text, all three statuses, provider failures (HTTP/connection/credentials → 503), malformed provider payloads (non-dict entries, non-list results, **null string fields**, **duplicate external ids → first wins**), `no-store`, exact response keys
- `backend/tests/test_job_normalizer.py` — provider normalization contract: valid strings pass through, missing keys and null fields become `""`, unexpected scalars are stringified (review regression for the null-`redirect_url` 500)
- `backend/tests/test_learning_service.py` — known/unknown/empty/duplicate skills, stable keys, curated-data integrity (URL scheme/hostname, metadata, types, normalized keys, placeholder scan, vocabulary coverage)
- `backend/tests/test_learning_api.py` — endpoint: auth, curated + fallback, duplicates, validation (extra fields, non-strings, blank/oversize names, 30 cap), stable schema
- `backend/tests/test_phase4_integration.py` — the **real** `backend.app.main` application: route registration, 401s, end-to-end gap → recommendations flow, foreign-resume 404, `no-store`

New frontend:
- `frontend/src/services/skillGapService.js` — `getSkillGap`, `getLearningRecommendations`, `SkillGapApiError` (same conventions as `profileService`)
- `frontend/src/components/SkillGapPanel.jsx` — the panel with all states

Changed frontend:
- `frontend/src/pages/CandidateDashboard.jsx` — per-job toggle + panel wiring (existing MVP layout preserved)

New frontend tests:
- `frontend/src/services/skillGapService.test.js` — URLs/encoding, bodies, token, 401/503/0 error mapping, unreadable body
- `frontend/src/components/SkillGapPanel.test.jsx` — loading/success, resource rendering (external link attrs), no-verified-resource, job_unavailable + retry, error + retry, no_requirements, empty-profile note, nothing-missing, recommendations-only retry
- `frontend/src/pages/CandidateDashboard.test.jsx` — MVP regression (resumes/details/matches), toggle open/close + `aria-controls`/panel id, panel error does not break the dashboard

## Verification (actual results, 2026-10-17)

```sh
python -m pytest            # 346 passed (268 pre-existing + 78 Phase 4), SQLite, real JWT
cd frontend
npm test                    # 67 passed (47 pre-existing + 20 Phase 4), jsdom
npm run lint                # clean
npm run build               # production build OK
git diff --check            # clean
```

Database environment actually tested: **SQLite** (temporary file), per the repository's existing test convention. **PostgreSQL behaviour was NOT verified** — no PostgreSQL server is available in this environment, and no schema change was made, so nothing here exercises Postgres-specific paths.

Real-application route verification: `test_phase4_integration.py` imports the genuine `backend.app.main` app (optional heavy ML / external imports stubbed **only when not importable**, as in the pre-existing `test_app_integration.py`), asserts `GET /jobs/skill-gap/{resume_id}` and `POST /learning/recommendations` are registered, that both return 401 unauthenticated, and runs the full gap → recommendations flow through real HTTP routing, real JWT dependency and the real database. Pre-existing MVP/profile route registration is re-asserted there and in the unchanged pre-existing integration suite.

HTTP-only smoke check: the genuine app (SQLite, ML imports stubbed in the smoke harness only) was served on port 8000 behind the Vite dev proxy (`/api` → 8000), and curl verified through the proxy: unauthenticated 401, registration/login (real Argon2 + JWT), `GET /profile/me`, a skill-gap `200` with `matched [python, sql]` / `missing [docker, kubernetes]` and `cache-control: no-store`, recommendations with `docs.docker.com` / `kubernetes.io/docs` and a null-resource fallback, `job_unavailable` for an unknown job id, the `/resumes/my` envelope, and SPA fallback. In that harness the single Adzuna call was patched to return a canned job because this environment has no Adzuna credentials or provider network access; the unpatched provider path (503) is covered by the API tests.

Browser testing status: **no browser automation is available in this environment**, so the UI was verified with jsdom component/page tests plus the HTTP smoke above, not with a real browser. Manual checklist below.

## Manual QA checklist (requires a running real backend with Adzuna credentials)

1. Register/login, upload a resume, open the dashboard and confirm the existing job cards render exactly as before, each with a new **Skill gap analysis** button.
2. Open the panel on a matched job: verify the loading state, then the methodology note, matched chips, missing chips, and the summary. Close it; open another job's panel and verify it re-fetches for that job only.
3. Check the recommendations section: every listed resource opens in a new tab (official site), shows provider and type; a skill without a curated resource shows the "no verified resource" message and no link.
4. Wait until a previously matched job disappears from Adzuna results (or use a job id that is no longer returned) and re-run the match: the panel should show the amber "Job requirements unavailable" state with retry, never a computed gap.
5. Log out of a second browser session (or clear the token), open the panel, and verify the 401 session-expiry message; confirm another user's resume id returns 404 and their skills are never visible.
6. Stop the backend and open the panel: the error state and retry should appear without breaking the rest of the dashboard.
7. Keyboard pass: toggle the panel with Tab/Enter, confirm focus is visible and `aria-expanded`/`aria-controls` update.

## Known limitations / boundaries

- Job requirements are **detected** from the description with the project's controlled vocabulary, not structured data from Adzuna; skills outside the vocabulary cannot appear in the gap, and the response says so via `methodology`.
- The gap depends on the provider still returning the selected job at analysis time (live, non-persisted jobs). This is an MVP data limitation of the matching pipeline itself; persisting matched jobs is a candidate for a later phase.
- Curated resources are a static, maintain-reviewed set (≈75 skills of the ≈88-entry vocabulary are covered); new skills fall back to general guidance until curated. No runtime link verification is performed (by design, to keep the suite offline).
- No caching was added: each gap request performs exactly one provider call (the same call the match pipeline makes), and the recommendations endpoint is offline.
- No PostgreSQL verification, no browser E2E automation, no deployment changes — same boundaries as the previous phases.
