# Local acceptance checks (Windows)

This is a read-only smoke test for a locally running CareerMatch AI stack. It does not create users, upload resumes, submit applications, alter migrations, or touch Docker volumes.

## Start the application

Use two terminals from the repository root.

**Terminal 1 — backend**

```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend**

```powershell
cd frontend
npm run dev -- --host 127.0.0.1
```

If the backend needs its local environment, use the project's existing configured environment. Do not paste secrets into chat or commit a local `.env`.

## Run the read-only smoke test

From a third PowerShell terminal at the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows-smoke-test.ps1
```

For non-default ports:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\windows-smoke-test.ps1 -FrontendUrl http://127.0.0.1:5174 -BackendUrl http://127.0.0.1:8001
```

Expected result: six checks pass. The recruiter endpoint check accepts 404 as well as 401 because the exact dashboard API route may differ by version; the frontend recruiter route is separately checked for SPA delivery. A failed check exits with code 1.

## What this does not prove

These HTTP checks do not replace real browser end-to-end testing, login with test accounts, consent grant/revocation journeys, accessibility audits, responsive viewport checks, OCR evaluation, or production security testing. Those remain separate acceptance gates.
