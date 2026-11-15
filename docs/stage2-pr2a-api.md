# Stage 2 — Candidate Profile API (PR 2A): Design & Decisions

- **Baseline:** `develop` @ `67666e81a84a116969ee26fb44aa861eb794141b` (PR #4,
  Stage 1, merged via a **merge commit** — confirmed in the G1–G7 gate).
- **Scope of this PR (2A):** the Candidate Profile HTTP API over the Stage 1
  data model + validation schemas, plus an embedded completeness score.
  No skills, no frontend, no matching changes, no ML imports.
- **Deferred to PR 2B:** all **skill** routes (list/get-one/create/update/
  delete/suggestions/from-resume) and the 83% full-profile milestone.

> **PR 2B follow-up:** the seven skill routes are now implemented on the
> PR 2B branch; see [`docs/stage2-pr2b-api.md`](stage2-pr2b-api.md). The
> PR 2A behaviour described here is otherwise unchanged. The frontend
> remains deferred.

> Note: the authoritative "Plan v3" document was not present in the repo,
> workspace, or GitHub at implementation time, so this API was built strictly
> against the Stage 1 contracts, the existing codebase conventions, and the
> route contract supplied during review. The decisions below record every
> choice made.

## Route contract (17 routes, prefix `/profile`, tag `Candidate Profile`)

All routes require a bearer JWT; a missing/invalid token yields `401`.
Paths follow the approved `/profile/me` convention.

| Method | Path | Body → Response | Notes |
|---|---|---|---|
| GET | `/profile/options` | → enum vocabularies + limits | form metadata (see below) |
| GET | `/profile/me` | → `ProfileOut` | `404 "Profile not found."` if none |
| PUT | `/profile/me` | `ProfileBasicsUpdate` → `ProfileOut` | replaces basics; auto-creates profile |
| GET | `/profile/me/preferences` | → `ProfileOut` | returns the existing `ProfileOut` model |
| PUT | `/profile/me/preferences` | `PreferencesUpdate` → `ProfileOut` | replaces preferences; auto-creates profile |
| POST | `/profile/me/education` | `EducationIn` → `EducationOut` | `201` |
| PATCH | `/profile/me/education/{id}` | `EducationPatch` → `EducationOut` | uniform `404`; uses `merge_patch` |
| DELETE | `/profile/me/education/{id}` | → `204` | uniform `404` |
| POST | `/profile/me/experience` | `ExperienceIn` → `ExperienceOut` | `201` |
| PATCH | `/profile/me/experience/{id}` | `ExperiencePatch` → `ExperienceOut` | uniform `404` |
| DELETE | `/profile/me/experience/{id}` | → `204` | uniform `404` |
| POST | `/profile/me/projects` | `ProjectIn` → `ProjectOut` | `201` |
| PATCH | `/profile/me/projects/{id}` | `ProjectPatch` → `ProjectOut` | uniform `404` |
| DELETE | `/profile/me/projects/{id}` | → `204` | uniform `404` |
| POST | `/profile/me/certifications` | `CertificationIn` → `CertificationOut` | `201` |
| PATCH | `/profile/me/certifications/{id}` | `CertificationPatch` → `CertificationOut` | uniform `404` |
| DELETE | `/profile/me/certifications/{id}` | → `204` | uniform `404` |
| POST | `/profile/me/leadership` | `LeadershipIn` → `LeadershipOut` | `201` (added 2026-11-15) |
| PATCH | `/profile/me/leadership/{id}` | `LeadershipPatch` → `LeadershipOut` | uniform `404` |
| DELETE | `/profile/me/leadership/{id}` | → `204` | uniform `404` |
| POST | `/profile/me/languages` | `LanguageIn` → `LanguageOut` | `201`; `409` on duplicate (unique per profile) |
| PATCH | `/profile/me/languages/{id}` | `LanguagePatch` → `LanguageOut` | uniform `404`; `409` on duplicate |
| DELETE | `/profile/me/languages/{id}` | → `204` | uniform `404` |

There are **no** per-collection `GET` list / `GET {id}` routes: collections are
read via `GET /profile/me`, whose `ProfileOut` embeds every child array.
Request validation failures return `422`; cross-field date/flag rules are
enforced by the Stage 1 schemas and, for PATCH, by `merge_patch()` on the
merged stored+patch state.

### `GET /profile/options`

Returns the enum vocabularies (sourced from the Stage 1 enums) and the
relevant limits (sourced from the Stage 1 constants) for the profile form:

- `domains`, `work_modes`, `experience_levels`, `employment_types`,
  `skill_categories`, `skill_proficiencies`, `language_proficiencies`
- `limits`: `max_education`, `max_experience`, `max_projects`,
  `max_certifications`, `max_leadership`, `max_languages`, `max_preferred_roles`, `max_preferred_locations`,
  `max_project_skills`, `skill_name_max`, `url_max`.

## Ownership & the uniform 404 (resolved item)

Item-level `PATCH`/`DELETE` on `/profile/me/<collection>/{id}` resolve the
caller's profile first, then fetch the item constrained to
`id == <id> AND profile_id == <caller profile>`. Consequently **all** of the
following return an **identical** `404 {"detail": "Not found."}`:

1. the id does not exist (missing),
2. the item was already deleted,
3. the item belongs to another user (foreign-owned),
4. the caller has no profile at all.

No existence or ownership information is leaked. Locked in by
`test_uniform_404_for_item_operations`, which checks the four responses are
byte-for-byte equal.

Parent reads (`GET /profile/me`, `GET /profile/me/preferences`) return the
distinct `404 "Profile not found."` when the caller has no profile yet, so a
client can tell it should create one. Writes (`PUT /profile/me`,
`PUT /profile/me/preferences`, `POST /profile/me/<collection>`) **auto-create**
the profile on first use.

## Completeness ceiling (resolved item — documented)

`compute_completeness` scores seven sections with fixed weights that **sum to
exactly 83** — this **declared ceiling is preserved**:

| Section | Weight | Complete when |
|---|---|---|
| basics | 20 | headline, summary, city, country, phone, experience_level, total_experience_years all filled |
| preferences | 10 | domains, roles, work_modes, and (career_goals or open_to_relocation) all set |
| experience | 15 | ≥ 1 entry |
| education | 12 | ≥ 1 entry |
| skills | 15 | ≥ 5 skills (1–4 counts as half) |
| projects | 8 | ≥ 1 entry |
| certifications | 3 | ≥ 1 entry |
| **Total (declared ceiling)** | **83** | |

**The remaining 17 points are reserved** for enrichment intentionally out of
scope for PR 2A (resume auto-import strength and verification signals), to be
unlocked in PR 2B. `Completeness.percent` is clamped to `[0, 83]`.

Because **skills (weight 15) are added in PR 2B**, a profile completed
entirely through PR 2A reaches **68%**, not 83%. `test_full_profile_scores_68_in_2a`
asserts the achievable 2A maximum of 68 (`missing_sections == ["skills"]`); the
83% full-profile assertion now lives in PR 2B
(`test_full_profile_with_five_skills_reaches_the_83_ceiling`). The declared
83 ceiling and this documentation are unchanged.

The dedicated `GET /profile/completeness` endpoint was **removed** — it was not
in the approved contract and the score is already embedded in `ProfileOut`
returned by `GET /profile/me` (`test_completeness_route_removed_but_embedded`).

## Skill provenance (implemented in PR 2B)

All skill functionality is implemented in PR 2B under the `/profile/me` namespace:
`GET/POST /profile/me/skills`, `GET/PATCH/DELETE /profile/me/skills/{id}`,
`GET /profile/me/skill-suggestions`, `POST /profile/me/skills/from-resume`.
Provenance (`candidate` vs `resume_confirmed`), duplicate detection, the
100-skill cap, and owner-checked, atomic, idempotent from-resume
confirmation are documented in [`docs/stage2-pr2b-api.md`](stage2-pr2b-api.md).
The real-application route assertion in `test_app_integration.py` now locks
the complete 17 + 7 operation surface.

## Two-PR split

- **PR 2A (this branch):** the 17 routes above + completeness + API tests + this doc.
- **PR 2B (follow-up):** the seven skill routes and the 83% milestone.
  Frontend integration remains deferred.

## Test-infrastructure changes (PR 2A)

- `backend/tests/conftest.py`: the temp SQLite URL gains
  `?check_same_thread=false` so the FastAPI TestClient worker threads can
  write to the same file DB. (The existing 175 Stage 1 tests still pass.)
- `backend/requirements-dev.txt`: **unchanged from the verified baseline**
  (`pytest`, `httpx`). The API tests additionally need `fastapi`,
  `python-jose[cryptography]`, `pwdlib[argon2]`, but those are **already
  declared in `requirements.txt`** — no package was missing, so no new
  dependency entry was added (install both requirements files). Still **no**
  spacy / sentence-transformers / faiss / PostgreSQL.
- `backend/tests/test_profile_api.py`: mounts a **minimal** app with only the
  profile router (importing `backend.app.main` would drag in the ML stack) and
  mints JWTs directly for seeded users.

## Assumptions made without Plan v3 (confirmed during review)

- Route base `/profile` with the `/profile/me` convention; basics/preferences
  are `PUT` (replace); collections are POST/PATCH/DELETE (reads via `GET /profile/me`).
- Reads require an existing profile; writes auto-create it.
- `GET /profile/me/preferences` returns `ProfileOut` (no new `PreferencesOut`).
- Completeness weights and the 83-declared / 68-achievable split above.
