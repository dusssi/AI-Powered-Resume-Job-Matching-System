# Project Development Handoff

## Resume AI Lab handoff — 2026-11-25

The current branch is `feature/resume-ai-lab-completion`. The latest implementation adds real PDF and DOCX multi-column layouts, explicit requirement response provenance, semantic/deterministic requirement actions, and source-item preservation in generated sections. See [Resume AI Lab completion](RESUME_AI_LAB_COMPLETION.md) for modified files, manual verification steps, exact test results, and remaining gaps.

Verification:

- Resume Lab deterministic backend subset: **35 passed, 8 TestClient integration tests excluded** because Windows asyncio's local socketpair hangs in this sandbox before application route execution.
- Full frontend: **327 passed**; ESLint, Vite production build, and backend compilation passed.
- Playwright listing succeeded, but local test servers were unreachable from the sandbox shell, so no browser journey is claimed.
- OpenRouter credentials were not configured; live AI verification remains outstanding.
- Git status/diff and whitespace validation were blocked because Git could not be launched in this sandbox.

The requested Resume AI Lab acceptance is **not fully verified**. Do not treat the current branch as production-ready. No commit, push, merge, deployment, database reset, or credential inspection occurred.

### Manual Resume AI Lab checklist

1. Use a synthetic candidate resume with Python, FastAPI, SQL, and REST APIs.
2. Analyze a JD requesting PostgreSQL, Docker, Kubernetes, and CI/CD. Confirm SQL does not imply PostgreSQL.
3. Enter explicit supporting facts for synthetic PostgreSQL experience; mark the other unsupported requirements missing/skipped and verify they do not enter resume claims.
4. With OpenRouter configured, generate a complete resume, review/decline proposals, and regenerate a section.
5. Test all three new templates, editing, sidebar/column settings, visibility, section ordering, undo/redo, PDF preview and DOCX.
6. Save a named draft, refresh/reopen it, verify requirement response provenance, approve, and confirm the approved version is immutable.

Local Playwright command after the backend fixture, Vite and browser ports are accessible:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
$env:NO_PROXY = "127.0.0.1,localhost"
$env:no_proxy = "127.0.0.1,localhost"
npm.cmd run test:e2e -- --grep "studio templates" --reporter=list
```

The real-provider generation journey additionally requires `E2E_LIVE_AI=1` and configured `COPILOT_API_KEY`/`COPILOT_MODEL`. Do not substitute mocked provider responses for that verification.

## Changed files from this audit

- `backend/app/main.py`: environment-configurable CORS allowlist.
- `backend/app/services/rate_limit.py`: login and registration throttling.
- `backend/app/api/auth.py`: auth route dependencies for throttling.
- `backend/app/services/security.py`: PyJWT HS256 implementation.
- `backend/app/services/auth.py`: PyJWT exception handling.
- `backend/requirements.txt`: replaced `python-jose` with `PyJWT`.
- `backend/requirements-dev.txt`: updated dependency comment.
- `backend/tests/conftest.py`: reset auth rate-limit state between tests.
- `backend/tests/test_auth_roles.py`: login throttling coverage.
- `.env.example`: documented `CORS_ALLOW_ORIGINS`.

The migration reconciliation files and database recovery documents were
pre-existing working-tree changes and were preserved, inspected and included
in the audit.

## Start application

Backend:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
& .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
& npm.cmd run dev
```

PostgreSQL via Compose:

```powershell
docker compose up -d postgres
```

Do not start against a live PostgreSQL database until the read-only
`--status`/`--plan` output has been reviewed and the live reconciliation
maintenance procedure is explicitly approved.
