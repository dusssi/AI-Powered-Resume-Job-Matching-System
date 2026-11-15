# Job description retrieval

## Why the stored description is an excerpt

The matched jobs in CareerMatch AI come from the **Adzuna Jobs API v1**.

Adzuna's own schema defines the search response `description` field as:

> The details of the advertisement, truncated to 500 characters.

(`https://developer.adzuna.com/swagger/spec/test2.json`, reviewed 2026-11-15)

The current published OpenAPI path list contains exactly these routes:

```
GET /jobs/{country}/search/{page}
GET /jobs/{country}/categories
GET /jobs/{country}/histogram
GET /jobs/{country}/top_companies
GET /jobs/{country}/geodata
GET /jobs/{country}/history
GET /version
```

There is **no documented job-details-by-id route**. The official `Job` schema
mentions that `adref` "may be used with the 'ad' endpoint to re-retrieve this
advertisement", but that endpoint is not in the published path list, and its
response shape and whether it returns an untruncated description are
unverified.

Consequently:

- CareerMatch AI stores and serves Adzuna's ~500-character excerpt.
- The application **never presents that excerpt as a complete description.**
- No advert text is generated, guessed or reconstructed locally.

A verification against the live database on 2026-11-15 found 20 of 20
`matched_jobs` rows holding 496–500 characters ending in `…`, which matches
Adzuna's documented truncation. The backend normalizer is **not** responsible:
`jobs/job_normalizer.py` copies `description` verbatim.

## How the application handles it

`GET /jobs/{external_id}/details?resume_id={id}` (candidate-only) returns the
advert text **with its provenance**:

| Field | Meaning |
| --- | --- |
| `description` | The advert body the candidate sees |
| `description_source` | `provider_details` (complete) or `provider_excerpt` |
| `description_complete` | `true` only when a longer provider description replaced the excerpt |
| `excerpt_truncated` | Whether the stored text looks truncated (500-char limit or trailing `…`) |
| `provider_details_supported` | Whether an operator configured a details endpoint |
| `fallback_reason` | `provider_details_not_supported`, `provider_details_unavailable` or `provider_details_failed` |
| `cached` | Whether the provider response came from the in-process cache |

The endpoint is scoped to the caller's own match snapshot, so a candidate can
only read adverts they were actually matched to. `GET /jobs/match/{id}` also
returns `description_summary` and `description_is_excerpt` so the dashboard can
show a labelled summary without inventing completeness.

## Enabling complete adverts

If Adzuna (or any other provider) gives you a working details endpoint, set:

```bash
# {external_id} is substituted with the matched job's external id
JOB_DETAILS_URL_TEMPLATE=https://api.adzuna.com/v1/api/jobs/in/ad/{external_id}

# optional
JOB_DETAILS_TIMEOUT_SECONDS=8
JOB_DETAILS_CACHE_TTL_SECONDS=21600     # 6 hours
JOB_DETAILS_FAILURE_TTL_SECONDS=60      # negative cache for missing adverts
JOB_DETAILS_MIN_INTERVAL_SECONDS=1      # spacing between provider calls
```

Behaviour when configured:

- A provider description is used only when it is **longer** than the stored
  excerpt; anything shorter is rejected and the excerpt is returned instead.
- HTML is converted to paragraphs and `- ` bullets, and `•` becomes `-`.
- Responses are cached in-process for `JOB_DETAILS_CACHE_TTL_SECONDS`, and
  failed lookups are cached briefly so a dashboard refresh cannot hammer the
  provider.
- Provider errors fall back to the excerpt with `fallback_reason` set. Provider
  credentials are sent as query parameters and never logged or returned.

Leave the variable unset and the API reports
`fallback_reason: "provider_details_not_supported"` — the honest answer, rather
than a fabricated "complete" description.

## Database impact

**No migration is required.** This feature reads `matched_jobs.description`,
which already exists as `TEXT NOT NULL`
(`backend/migrations/001_recruiter_learning_snapshots.sql`). Provider details
are cached in memory rather than in a new column, so the existing PostgreSQL
data is untouched and no raw-SQL migration needs to be applied.
