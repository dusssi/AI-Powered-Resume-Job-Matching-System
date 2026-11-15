# Phase 3 — Candidate Profile frontend

This is a **new implementation** based on the verified `develop` merge `555d55d856ab494d5c9be88c2280eec2e2538fc8` (PR #7). The previously reported local Phase 3 commit `073cf00` could not be recovered; no claim is made that this recreates that commit or its exact diff. No profile backend route or schema is changed.

## Candidate experience

- `/profile` is protected by the existing bearer-token route guard and linked from the responsive primary navigation. The page provides labelled basics, preferences, education, experience, leadership, projects, certifications, languages, and skills sections.
- Basics and preferences are saved independently. Each `PUT` sends **all** fields in its respective input schema, including `null` or empty lists for cleared values; it does not send `id`, completeness, timestamps, or provenance.
- Education, experience, leadership, projects, certifications, and languages are read from `GET /profile/me` (`ProfileOut` embeds the lists). Adds use `POST`, edits send only changed input fields via `PATCH`, and deletes require a native confirmation before `DELETE`. There are no collection GET endpoints. Date order, required fields, URL schemes, option vocabularies, and collection limits are checked in the form; FastAPI remains authoritative and may return `422`/`400`.
- Skills are shown from `ProfileOut.skills`. Manual adds are `candidate`; duplicates, including Unicode/case/whitespace duplicates, are rejected by the backend with `409` and displayed beside the name field. Edits/deletes use the seven Phase 2 operations. A genuine rename of a confirmed skill resets provenance on the **server**, not in the browser.
- Resume choices come from the real `/resumes/my` envelope (`resumes[].resume_id`, `filename`). `GET /profile/me/skill-suggestions?resume_id=N` is read-only. The candidate must choose a resume, select suggested skills, click **Confirm selected skills**, and accept the confirmation prompt before `POST /profile/me/skills/from-resume` sends `{resume_id, skills, category}`. The browser never sends `source` or `source_resume_id` and never imports skills on page load.
- The progress score and missing sections come **only** from `ProfileOut.completeness`, refreshed with `GET /profile/me` after every successful mutation. The backend's present score ceiling is 83%; the UI does not recalculate or inflate it.
- Initial load, no-profile `404`, empty lists, in-flight writes, successful saves, client/server validation, stale-item/resume `404`, skill conflict `409`, offline/invalid-response errors, and expired-token `401` are distinct states. A lost save response is treated as **uncertain**: the UI asks the candidate to reload and check before retrying. A `401` clears the MVP's stored token/user and redirects to login, with an expiry notice and return path.

## API configuration and runtime

The old MVP client called `http://127.0.0.1:8000` directly from the browser. Both MVP and profile calls now use the **same** `apiUrl()` configuration:

| Setting | Effect |
| --- | --- |
| No override | Browser calls same-origin `/api/...`. Vite development server proxies `/api` to `http://127.0.0.1:8000` **server-side** and strips `/api`. This also works through remote preview hosts. |
| `API_PROXY_TARGET` | Optional dev-server-only target, e.g. `http://backend:8000`; not exposed to the browser. |
| `VITE_API_BASE_URL` | Optional public browser API base (same-origin prefix or explicit deployed origin). Set it at build/dev-server time. A cross-origin deployment also needs the backend to allow the frontend origin; the current backend CORS list only includes local development origins. |

A production deployment using the default `/api` must reverse-proxy that prefix to FastAPI and strip the prefix. `vite preview` serves the build but is **not** the production reverse proxy. Do not place credentials in `VITE_` variables. A commented `frontend/.env.example` records the switches without a secret.

For local development, configure the root `.env` for the real FastAPI app (see root `.env.example` and `backend/requirements.txt`), run the backend on port 8000, then:

```sh
cd frontend
npm ci
npm run dev
```

Vite binds to `0.0.0.0` and accepts the Arena preview host suffix. The frontend requires the repository's React 19 / Vite 8 toolchain and a compatible Node version (tested with Node 22.22.3). The three added **dev-only** packages are Vitest 5, React Testing Library 16, and jsdom 30; their peer/engine ranges were checked against React 19, Vite 8, and Node 22. Two pre-existing transitive lock resolutions were moved to compatible patched versions after dependency audit: `source-map-js` 1.2.1 → 1.2.2 (production build tooling) and `brace-expansion` 5.0.9 → 5.0.12 (dev lint tooling). No runtime dependency was added.

## Verification

From repository root:

```sh
python -m pytest
cd frontend
npm ci
npm test
npm run lint
npm run build
npm audit
npm audit --omit=dev
```

The backend suite includes real-app `TestClient` checks with a temporary SQLite database and real JWT/profile persistence. Its optional heavy ML modules are stubbed **only for the test harness**, as before; the profile routes, auth, and database logic are not mocked. New checks exercise frontend-shaped basics and preferences replacements, each child collection's POST/PATCH/DELETE with ProfileOut reads, and resume suggestions remaining unchanged until an explicit confirmation. Frontend tests use mocked fetch/service responses **only in test code** to cover serializers, navigation, validation, CRUD, conflicts, read-only suggestions, confirmation, error states, and MVP URL regressions. They do not replace the production API client. An additional **HTTP-only** smoke check through the Vite development proxy to the genuine FastAPI app (SQLite, with only optional ML imports stubbed in the existing integration harness) verified SPA fallback, unauthenticated `401`, MVP registration/login, profile options and first-time `404`, basics `PUT`, manual skill `POST`, and the resume-history envelope. This was not a browser UI check; the temporary servers were stopped afterward.

## Manual verification checklist (requires a running real backend)

1. Register/login via the existing screens. Visit **My Profile**; confirm first-time empty state, navigation/keyboard focus, and no automatic resume import.
2. Save and edit basics and preferences, including clearing a location/role. Check that other sections remain intact and the score changes only to the value returned by `/profile/me`.
3. Add, edit, and delete one education, experience, project, and certification entry. Verify required-field/date/URL errors, cancelled deletes, and mobile layout at ~320px, tablet, and desktop widths.
4. Add a manual skill, then try a case/whitespace duplicate and confirm the `409` feedback. Rename and delete a skill; verify the list and backend completeness refresh.
5. Upload a real PDF through the existing upload flow; return to My Profile, select the uploaded resume, and inspect suggestions. **Reload before selecting/confirming**: suggestions must not appear as saved skills. Select one, cancel the native prompt, verify no write, then confirm and verify `resume_confirmed` provenance and its source resume ID in the API response.
6. Remove the token or let it expire and try a profile read/write. Verify redirection to login, the expiry notice, and return to `/profile` after signing in. Disable the backend temporarily to verify the retry/uncertain-save messaging.

## Boundaries

No PostgreSQL runtime, browser E2E automation, or external-origin CORS deployment is covered by the SQLite/JS test suites. The existing resume extractor and job-matching ML functionality are untouched; those flows still require the full backend runtime dependencies and credentials. This phase does not implement skill-gap analysis or Phase 4. Existing unused placeholder files were **not** deleted.
