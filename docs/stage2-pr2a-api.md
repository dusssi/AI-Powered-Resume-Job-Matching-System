# Stage 2 — Candidate Profile API (PR 2A): Design & Decisions

- **Baseline:** `develop` @ `67666e81a84a116969ee26fb44aa861eb794141b` (PR #4,
  Stage 1, merged via a **merge commit** — confirmed in the G1–G7 gate).
- **Scope of this PR (2A):** the Candidate Profile HTTP API over the Stage 1
  data model + validation schemas, a completeness score, and tests. No
  frontend, no matching changes, no ML imports.
- **Deferred to PR 2B:** frontend integration, and unlocking the reserved
  portion of the completeness score (see *Completeness ceiling*).

> Note: the authoritative "Plan v3" document was not present in the repo,
> workspace, or GitHub at implementation time, so this API was built strictly
> against the Stage 1 contracts and the existing codebase conventions. The
> decisions below record every choice made in its absence.

## Routes (prefix `/profile`, tag `Candidate Profile`)

All routes require a bearer JWT (`Authorization: Bearer <token>`); a missing
or invalid token yields `401`.

| Method | Path | Body → Response | Notes |
|---|---|---|---|
| GET | `/profile` | → `ProfileOut` | `404 "Profile not found."` if none |
| GET | `/profile/completeness` | → `Completeness` | `404` if no profile |
| PUT | `/profile/basics` | `ProfileBasicsUpdate` → `ProfileOut` | replaces basics; auto-creates profile |
| PUT | `/profile/preferences` | `PreferencesUpdate` → `ProfileOut` | replaces preferences; auto-creates profile |
| GET | `/profile/education` | → `EducationOut[]` | `404` if no profile |
| POST | `/profile/education` | `EducationIn` → `EducationOut` | `201` |
| GET | `/profile/education/{id}` | → `EducationOut` | uniform `404` |
| PATCH | `/profile/education/{id}` | `EducationPatch` → `EducationOut` | uniform `404`; uses `merge_patch` |
| DELETE | `/profile/education/{id}` | → `204` | uniform `404` |
| … | same five for `experience`, `projects`, `certifications` | | |
| GET | `/profile/skills` | → `SkillOut[]` | `404` if no profile |
| POST | `/profile/skills` | `SkillIn` → `SkillOut` | `201`; `409` on duplicate |
| GET | `/profile/skills/suggestions` | → `SkillSuggestionOut[]` | read-only; no profile required |
| POST | `/profile/skills/from-resume` | `SkillFromResumeIn` → `SkillOut[]` | `404` if resume not owned; idempotent |
| GET | `/profile/skills/{id}` | → `SkillOut` | uniform `404` |
| PATCH | `/profile/skills/{id}` | `SkillPatch` → `SkillOut` | uniform `404`; `409` on rename clash |
| DELETE | `/profile/skills/{id}` | → `204` | uniform `404` |

Request validation failures return `422` (FastAPI + Pydantic). Cross-field
date/flag rules are enforced by the Stage 1 schemas and, for PATCH, by
`merge_patch()` on the merged stored+patch state.

## Ownership & the uniform 404 (resolved item)

Item-level `GET`/`PATCH`/`DELETE` on `/profile/<entity>/{id}` resolve the
caller's profile first, then fetch the item constrained to
`id == <id> AND profile_id == <caller profile>`. Consequently **all** of the
following return an **identical** `404 {"detail": "Not found."}`:

1. the id does not exist (missing),
2. the item was already deleted,
3. the item belongs to another user (foreign-owned),
4. the caller has no profile at all.

No existence or ownership information is leaked. This is asserted in
`test_uniform_404_for_item_operations`, which checks the four responses are
byte-for-byte equal.

Parent/list reads (`GET /profile`, `GET /profile/completeness`, `GET
/profile/<entity>`) return the distinct `404 "Profile not found."` when the
caller has no profile yet, so a client can tell it should create one.
Writes (`PUT /profile/basics`, `PUT /profile/preferences`, `POST
/profile/<entity>`, `POST /profile/skills/from-resume`) **auto-create** the
profile on first use.

## Completeness ceiling (resolved item — documented)

`compute_completeness` scores seven sections with fixed weights that **sum to
exactly 83**:

| Section | Weight | Complete when |
|---|---|---|
| basics | 20 | all of headline, summary, city, country, phone, experience_level, total_experience_years filled |
| preferences | 10 | domains, roles, work_modes, and (career_goals or open_to_relocation) all set |
| experience | 15 | ≥ 1 entry |
| education | 12 | ≥ 1 entry |
| skills | 15 | ≥ 5 skills (1–4 counts as half) |
| projects | 8 | ≥ 1 entry |
| certifications | 3 | ≥ 1 entry |
| **Total (ceiling)** | **83** | |

**A fully completed profile reads 83%, never 100%.** The remaining 17 points
are **reserved** for enrichment intentionally out of scope for PR 2A — resume
auto-import strength and verification signals — to be unlocked in PR 2B. This
temporary ceiling is an accepted, documented product decision.
`Completeness.percent` is clamped to `[0, 83]`; `missing_sections` lists every
section not yet fully complete. Locked in by
`test_full_profile_scores_the_83_ceiling` (asserts `percent == 83`,
`missing_sections == []`) and `test_empty_basics_is_zero_completeness…`.

## Skill provenance

`ProfileSkill.source` is server-controlled (`SkillIn` has no `source` field):
`POST /profile/skills` writes `source="candidate"`. `POST
/profile/skills/from-resume` requires the `resume_id` to belong to the caller
(`404` otherwise) and writes `source="resume_confirmed"` with
`source_resume_id`; it is idempotent (already-present skills are skipped).
`GET /profile/skills/suggestions` returns read-only resume-derived names not
yet in the profile (deduped by normalized name); it never stores anything and
does not require a profile.

## Two-PR split

- **PR 2A (this branch):** backend API + completeness + API tests + this doc.
- **PR 2B (follow-up):** frontend integration and unlocking the reserved 17%
  of the completeness score (plus any further deferred items from Plan v3).

## Test-infrastructure changes (PR 2A)

- `backend/tests/conftest.py`: the temp SQLite URL gains
  `?check_same_thread=false` so the FastAPI `TestClient` worker threads can
  write to the same file DB. (The existing 175 Stage 1 tests still pass.)
- `backend/requirements-dev.txt`: adds `fastapi`, `python-jose[cryptography]`,
  `pwdlib[argon2]` — the "once API tests are added" set it already anticipated.
  Still **no** spacy / sentence-transformers / faiss / PostgreSQL.
- `backend/tests/test_profile_api.py`: mounts a **minimal** app with only the
  profile router (importing `backend.app.main` would drag in the ML stack) and
  mints JWTs directly for seeded users.

## Assumptions made without Plan v3 (please confirm)

- Route base is `/profile` (matches the repo's `/resumes`, `/auth`; no `/api`).
- Basics/preferences are `PUT` (replace); sub-entities are full CRUD.
- Reads require an existing profile; writes auto-create it.
- The completeness rubric weights and the 83/17 split above.
