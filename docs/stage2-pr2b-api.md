# Stage 2 — Candidate Profile Skills (PR 2B): Design & Decisions

- **Baseline:** `develop` @ `8bbe0db` (PR #6 merged; the PR 2A profile
  router is registered on the real application).
- **Scope of this PR (2B):** the seven approved skill endpoints under
  `/profile`, server-controlled provenance, duplicate detection, the
  100-skill cap, resume-derived suggestions, and explicit atomic
  from-resume confirmation.
- **Explicitly out of scope:** any new ML call or change to the skill
  extractor, skill-gap analysis, the frontend, and database schema
  changes. The Stage 1 `ProfileSkill` model and the Stage 1/2A Pydantic
  schemas are reused unchanged.

## Route contract (7 routes, prefix `/profile`, tag `Candidate Profile`)

All routes require a bearer JWT; a missing or invalid token yields `401`.
They inherit the router-level `Cache-Control: no-store` header.

| Method | Path | Body / query → Response | Notes |
|---|---|---|---|
| GET | `/profile/me/skills` | → `list[SkillOut]` | `404 "Profile not found."` if the caller has no profile; ordered by `id` |
| POST | `/profile/me/skills` | `SkillIn` → `SkillOut` | `201`; auto-creates the profile; always `source="candidate"` |
| GET | `/profile/me/skills/{item_id}` | → `SkillOut` | uniform item `404 "Not found."` |
| PATCH | `/profile/me/skills/{item_id}` | `SkillPatch` → `SkillOut` | uniform item `404`; `409` on a duplicate rename |
| DELETE | `/profile/me/skills/{item_id}` | → `204` | uniform item `404` |
| GET | `/profile/me/skill-suggestions?resume_id=N` | → `list[SkillSuggestionOut]` | `404` for a missing/foreign resume; read-only |
| POST | `/profile/me/skills/from-resume` | `SkillFromResumeIn` → `list[SkillOut]` | `200`; explicit, atomic, idempotent confirmation |

The `GET`/`POST` list path, the `{item_id}` path, the suggestions path and
the `from-resume` path account for **4 new paths / 7 new operations**. The
application now exposes **22 paths / 31 operations**, of which **15 paths /
24 operations** belong to the profile router (17 PR 2A + 7 PR 2B).

## Ownership and 404 behavior

- Item routes (`GET`/`PATCH`/`DELETE` on `{item_id}`) keep the PR 2A
  uniform 404: no profile, missing id, already-deleted id and
  foreign-owned id all return the identical `404 {"detail": "Not found."}`.
- `GET /profile/me/skills` and `GET /profile/me/skill-suggestions` are
  collection reads, so they return `404 "Profile not found."` when the
  caller has no profile (the same rule as the other profile reads).
- `POST /profile/me/skills` and `POST /profile/me/skills/from-resume`
  auto-create the profile, matching the PR 2A write contract.
- Resume-scoped routes resolve the resume with
  `id == resume_id AND user_id == caller`. Missing and foreign-owned
  resumes return the identical `404 "Resume not found."`, so ownership is
  never leaked.

## Server-controlled provenance

`SkillIn`, `SkillPatch` and `SkillFromResumeIn` already reject unknown
fields (`extra="forbid"`), so a client cannot send `source` or
`source_resume_id`; such requests return `422`.

- Manual create: `source="candidate"`, `source_resume_id=None`.
- From-resume confirmation: `source="resume_confirmed"`,
  `source_resume_id=<confirmed resume>`.
- Category/proficiency edits never change provenance.
- **Genuine rename:** if the normalized name changes (anything beyond
  case/whitespace/Unicode form, e.g. `Python` → `Python 3`), a
  `resume_confirmed` skill is reset to `source="candidate"` and
  `source_resume_id=None`, because the stored name no longer matches the
  resume evidence. A cosmetic edit (`Python` → `  PYTHON  `) preserves
  provenance.
- **Source-resume deletion:** the schema's `ON DELETE SET NULL` keeps the
  skill and its `resume_confirmed` source while `source_resume_id`
  becomes `null`. A later genuine rename then resets the source to
  `candidate`.

## Duplicate detection

Skill identity is the shared `normalize_skill_name` comparison form
(NFKC, whitespace-collapsed, case-folded), which is the same function that
backs the `profile_skills.normalized_name` unique constraint. Therefore
`Python`, ` python ` and `Ｐｙｔｈｏｎ` collide, while `C`, `C++`, `C#` and
`.NET` remain distinct.

- `POST /profile/me/skills` with an existing skill → `409
  {"detail": "This skill already exists in your profile."}`.
- `PATCH` renaming onto another existing skill → the same `409`; the
  stored row is unchanged and keeps its provenance.
- The database unique constraint is also translated to the same `409`
  in case of a concurrent insert race.

## 100-skill cap

`MAX_SKILLS = 100` (Stage 1 schema constant).

- The 101st manual create returns `400 "You can save at most 100 skills
  entries."`, consistent with the existing per-collection cap messages.
- A duplicate is reported as `409` before the cap is considered.
- A from-resume batch is rejected with the same `400` if
  `existing + new > 100`, and **no row** from the batch is written.

## Resume suggestions

`GET /profile/me/skill-suggestions?resume_id=N` reads the skill list the
upload pipeline already stored on the resume; it performs **no** ML call.

- Skills already on the profile (by normalized name) are excluded.
- Duplicate resume entries collapse to the first display spelling.
- Every suggestion is `source="resume"`, includes `resume_id`, and
  defaults to `category="technical"` (`SkillSuggestionOut`).
- Suggestions are read-only: nothing is persisted until confirmation.
- A malformed or missing `resume_id` yields `422`.

## From-resume confirmation

`POST /profile/me/skills/from-resume` accepts
`{resume_id, skills: [...], category}`:

1. The resume must belong to the caller (`404 "Resume not found."`
   otherwise).
2. **Every** requested skill must already exist on that resume;
   otherwise `400 "One or more selected skills are not present in the
   selected resume."`. This prevents a client from inventing resume
   provenance for an arbitrary skill.
3. Skills already on the profile are skipped and returned as-is, so
   repeated calls are **idempotent** and never rewrite an existing
   manual skill's provenance or category.
4. New rows get `source="resume_confirmed"`, `source_resume_id`, the
   requested category and `proficiency=None`.
5. All validation happens before any row is added and the batch is
   written with a **single commit**, so any failure writes nothing
   (verified for unknown skills and for a cap breach).
6. The response is the resulting skill list in request order, with
   `200 OK` (an idempotent confirmation, not a fresh resource creation on
   every call).

## Test coverage

- `backend/tests/test_skills_service.py` — unit tests for the pure
  helpers (normalization/dedupe, genuine-rename detection, suggestion and
  resume-membership logic).
- `backend/tests/test_profile_skills_api.py` — 50 API tests covering the
  seven routes, auth, ownership/uniform 404, duplicates, cap, provenance
  reset, atomicity/idempotency, and source-resume deletion.
- `backend/tests/test_app_integration.py` — the real FastAPI app now
  asserts the exact 24-operation profile surface, including all seven
  skill operations, while the seven MVP routes remain registered.
- `backend/tests/test_profile_api.py` — the obsolete PR 2A assertion that
  skill routes must be absent was removed; the 2A behaviour it covered is
  unchanged.

## Completeness milestone

No completeness code changed. Because the existing rubric already
weights skills (15 points, complete at 5 skills), a fully completed
profile with five skills now reaches the declared **83%** ceiling; this
is locked in by
`test_full_profile_with_five_skills_reaches_the_83_ceiling`.
