# Full-stack Docker Compose deployment

This deployment file is separate from the existing `docker-compose.yml`, which remains the PostgreSQL-only local development stack.

## What it starts

- PostgreSQL 16 with a dedicated named data volume.
- FastAPI backend, built from `backend/Dockerfile`.
- React/Vite production build served by Nginx.
- Same-origin `/api/` reverse proxy from Nginx to FastAPI.
- Persistent resume-upload volume.
- Database/API/frontend health checks and startup ordering.

The backend runs the guarded migration runner before starting Uvicorn. On a new empty database it applies the ordered migration chain, including Greenhouse mapping and sync-audit tables. On a database with a valid migration ledger it verifies checksums and applies only unapplied migrations. If the volume contains legacy tables without a ledger, the migration runner intentionally refuses to initialize it. Do not bypass this protection.

## Prepare secrets

Copy the template and generate two independent URI-safe random hex secrets. In PowerShell:

```powershell
Copy-Item .\docker-compose.app.env.example .\.env.app
$postgresSecret = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLower()
$jwtSecret = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLower()
```

Edit `.env.app` and replace the two placeholder values with the generated secrets. Keep `.env.app` private and never commit it. The hex format avoids special-character parsing problems in the PostgreSQL connection URL. Use different secrets for PostgreSQL and JWT signing. Optional provider settings are available for Adzuna, Career Copilot, SMTP password reset and Greenhouse Harvest v3. Leave them blank until each provider is configured; never place provider secrets in frontend variables.

## Start the stack

```powershell
docker compose --env-file .env.app -f docker-compose.app.yml config --quiet
docker compose --env-file .env.app -f docker-compose.app.yml up -d --build --wait
```

Open `http://localhost:8080` (or the configured `APP_PORT`). The frontend uses same-origin `/api` calls; Nginx forwards those requests to the internal FastAPI service. PostgreSQL and FastAPI are not published on host ports by default.

Check status and logs:

```powershell
docker compose --env-file .env.app -f docker-compose.app.yml ps
docker compose --env-file .env.app -f docker-compose.app.yml logs --tail 200 api web db
```

## Stop safely

```powershell
docker compose --env-file .env.app -f docker-compose.app.yml down
```

This stops containers but preserves the database and uploaded-resume volumes. **Do not add `--volumes` for an ordinary stop.** Volume deletion is destructive and is not part of the normal workflow.

## Existing database safety

The compose stack creates its own named volume `careermatch_app_postgres_data`. It is not the same as the volume in the existing PostgreSQL-only `docker-compose.yml`. Do not change the project name or volume mapping to point this stack at an existing populated database unless the exact target backup has been restored to a disposable copy and the legacy adoption plan is approved.

The migration runner requires an exact expected database name and refuses a populated schema without a migration ledger. Never disable that guard, fabricate ledger rows, or run the fresh migration chain against the legacy audit database or production.

## Production caveats

This file provides an isolated container topology, not a complete internet-facing production platform. Before public exposure, configure TLS at a trusted reverse proxy/load balancer, production domain and allowed origins as appropriate, secrets management, shared rate limiting for multi-worker deployments, monitoring/alerts, encrypted backup/restore, private file-storage lifecycle and approved retention/deletion policy. Do not expose the PostgreSQL port publicly.

For Greenhouse setup and the read-only sync boundaries, see [Greenhouse Harvest v3 integration](../integrations/GREENHOUSE_HARVEST_V3.md).
