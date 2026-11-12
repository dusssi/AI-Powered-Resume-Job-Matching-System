# Greenhouse Harvest v3 integration

**Implementation status:** Read-only synchronization and recruiter Integration Center are implemented. One organization-shared OAuth client is configured by the platform operator. Imported local jobs belong to the recruiter who first imports them; recruiter-visible sync history and mapping counts are scoped to that recruiter. Live verification requires an authorized Greenhouse OAuth integration. External candidate export is not enabled.

## Architecture and security

- OAuth client credentials are handled only by the FastAPI backend.
- Access tokens are cached in memory by the backend client and are never persisted or returned to the browser.
- The browser receives only a boolean connection state, mapping counts and sanitized sync-run metadata.
- List endpoints are paginated using the official Harvest v3 `Link` cursor. The client validates the next-link origin and path and enforces 50-page / 5,000-record limits.
- Re-running a read-only sync is safe because external records are upserted by their Greenhouse IDs.
- Sync runs record actor, entity, result and item counts. Raw candidate payloads and provider response bodies are not stored.
- Imported job posts are limited to public, live, non-internal postings. HTML is converted to bounded plain text before local persistence.
- Candidate synchronization stores external candidate IDs only. It does not import candidate names, emails, phone numbers or resume contents.
- Application synchronization stores external application/candidate/job IDs and status metadata only. It does not create local candidate accounts or local applications.
- A Greenhouse mapping is not automatically linked to a local user by matching email or name.
- Sync performs GET requests only. No Greenhouse record is created, updated or deleted by the sync buttons.

## Organization-shared account and recruiter isolation\n\nThe current configuration is one organization-shared Greenhouse integration, not a separate OAuth connection per recruiter. Use it only when the platform operator has authority to connect that organization's ATS. Do not reuse one company's credentials across unrelated customer organizations. A multi-organization SaaS deployment needs a tenant ID on every mapping and an explicit organization integration model before multiple customer ATS accounts are enabled. Sync history is filtered by the requesting recruiter, and mapping counts are scoped through that recruiter's local job postings.\n\n## Configure the integration

Set these backend environment variables in a secret manager or private `.env.app` file:

```env
GREENHOUSE_CLIENT_ID=
GREENHOUSE_CLIENT_SECRET=
GREENHOUSE_AUTHORIZING_USER_ID=
```

The authorizing user must have Site Admin access for the list endpoints used by this integration. The OAuth client needs read access to job posts, candidates and applications. Do not put client credentials or access tokens in Vite variables, browser storage, source code or chat messages.

For Docker Compose, copy `docker-compose.app.env.example` to `.env.app`, fill the values locally, then start with the instructions in [Docker Compose deployment](../deployment/DOCKER_COMPOSE_DEPLOYMENT.md).

## Supported local API

All routes require an authenticated recruiter role.

| Endpoint | Behavior |
|---|---|
| `GET /integrations/greenhouse/status` | Returns configuration state, mapping counts, required permission guidance and last sync summaries; makes no provider request |
| `GET /integrations/greenhouse/runs` | Returns recent sanitized sync-run audit records |
| `POST /integrations/greenhouse/sync/jobs` | Imports public/live job posts into the current recruiter's local workspace |
| `POST /integrations/greenhouse/sync/candidates` | Synchronizes external candidate IDs only |
| `POST /integrations/greenhouse/sync/applications` | Synchronizes external application IDs and status metadata |

The recruiter Integration Center is available at `/recruiter/integrations`.

## Mapping and duplicate behavior

- `greenhouse_record_mappings` has a unique key on object type + external ID.
- Candidate mappings remain unlinked until a separate, explicit identity-linking workflow exists.
- Job mappings are owned by the recruiter who first imports them. A different recruiter cannot overwrite another recruiter's mapped local posting; the sync skips that record.
- `greenhouse_application_mappings` uses the external application ID as its unique key.
- Sync run counts distinguish created, updated and skipped records.
- Provider errors are sanitized; raw response bodies and candidate PII are not written to logs or audit rows.

## Export status and required next gate

**External candidate export is intentionally disabled.** The premium career-platform requirements call for recruiter-approved export where the official API permits it. Before enabling writes, the project must add and verify:
1. Candidate consent specific to sending this application and approved resume to Greenhouse (separate from ordinary recruiter profile-sharing consent).
2. A recruiter confirmation step bound to the exact local application and mapped Greenhouse job.
3. Approved resume-version export and Greenhouse attachment mapping.
4. Idempotent export-attempt records and a `needs_reconciliation` state for uncertain network outcomes; POST requests must never be blindly retried.
5. Tests for duplicate candidates, existing applications, missing required Greenhouse fields, attachment failure and consent revocation.
6. A live sandbox test with the exact Greenhouse write scopes and an authorized Site Admin integration user.

Until these controls are implemented and tested, the UI explicitly states that external writes are disabled. Do not call Greenhouse POST/PUT/PATCH/DELETE endpoints manually from the application.

## Official references

- [Greenhouse Harvest API documentation](https://developers.greenhouse.io/harvest.html)
- [Harvest v3 job posts](https://harvestdocs.greenhouse.io/reference/get_v3-job_posts)
- [Harvest v3 candidates](https://harvestdocs.greenhouse.io/reference/get_v3-candidates)
- [Harvest v3 applications](https://harvestdocs.greenhouse.io/reference/get_v3-applications)

The API's own endpoint documentation is authoritative for required OAuth scopes, fields, filters, pagination and response contracts. Re-check it before changing request payloads.
