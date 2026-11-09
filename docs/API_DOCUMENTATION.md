# API documentation

The running FastAPI application publishes the authoritative OpenAPI schema at `/openapi.json` and interactive docs at `/docs`. This concise endpoint map is based on the checked-in routers; request and response schemas in code are authoritative.

Protected endpoints require `Authorization: Bearer <access_token>`. Candidate and recruiter access is enforced by the backend, even if the frontend hides a route.

| Prefix | Principal routes | Access and purpose |
|---|---|---|
| `/` | `GET /` | API health message |
| `/auth` | `POST /register`, `POST /login`, `GET /me` | Registration creates candidates; `GET /me` requires authentication |
| `/resumes` | `POST /upload`, `GET /my`, `GET /{resume_id}`, `GET /{resume_id}/facts`, `POST /{resume_id}/facts/extract`, `PATCH /facts/{fact_id}`, `POST /{resume_id}/conflicts/{conflict_id}/resolve` | Candidate-owned resume upload, evidence review and conflict review |
| `/jobs` | `GET /match/{resume_id}`, `GET /skill-gap/{resume_id}`, `POST /skill-gap/{resume_id}`, `GET /skill-gap/{resume_id}/history` | Matching; read-only compatibility analysis; persisted owner-scoped analysis; resume-scoped analysis history |
| `/applications` | `GET /jobs`, `GET /jobs/{job_posting_id}`, `POST /save`, `GET /`, `POST /{id}/apply`, `POST /{id}/unsave`, status/notes/archive routes | Candidate-owned saved opportunity and application lifecycle |
| `/recruiter/applications` | `GET /`, `PATCH /{application_id}/status` | Recruiter review/update of eligible submitted applications |
| `/recruiter` | `/analytics`, `/jobs`, `/jobs/{id}`, `/candidates`, `/jobs/{id}/candidates`, `/candidates/{identifier}`, `/jobs/{id}/shortlist` | Authenticated recruiter; job ownership and candidate eligibility apply |
| `/profile` | `/options`, `/me`, `/me/preferences`, `/me/{education,experience,projects,certifications,skills}` | Authenticated candidate's own profile collections |
| `/resume-versions` | `POST /preview`, collection `GET`/`POST`, `GET /{id}`, `POST /{id}/approve`, `GET /{id}/export/{pdf|docx}`, `GET /{id}/quality` | Candidate-owned job-specific versions; explicit approval required for export |
| `/ats` | `POST /analyze` | Candidate-owned resume/job comparison |
| `/copilot` | `/chat`, `/tools/execute`, `/conversations` | Candidate-only persisted Copilot; bounded allowlisted tools |
| `/learning` | `POST /recommendations` | Curated deterministic skill recommendations |
| `/learning` | `/items` collection routes | Candidate-owned learning progress lifecycle |

## Main internal application workflow

1. `GET /applications/jobs` discovers active recruiter postings.
2. `POST /applications/save` saves a posting or a candidate-owned matched-job snapshot without requiring a resume.
3. `GET /applications?status=saved` lists active saved opportunities.
4. Create and explicitly approve a resume version targeted to the exact job using `/resume-versions`.
5. `POST /applications/{id}/apply` converts the saved row into an internal application. It does not contact the external employer.
6. Candidate and authorized recruiter APIs track status and history.

For exact field definitions, constraints and status codes, use each route's FastAPI-generated OpenAPI schema. Endpoint presence alone is not an acceptance test; see [testing guide](TESTING_GUIDE.md).

## Resume evidence review

Upload returns the new resume ID and the frontend directs the candidate to `/resume-evidence/{resumeId}`. `GET /resumes/{resume_id}/facts` returns extracted values, literal excerpts, page references where retained, review revisions and detected conflict prompts. The deterministic extractor reports confidence as unknown. Older resumes without retained PDF page boundaries expose a null page reference. Candidates can confirm, correct, reject or mark a fact uncertain. Conflict actions record a selected value, a correction or an explicit unresolved state; none silently modifies the original resume or candidate profile. Resume-version approval is blocked while facts remain unreviewed and asks for an explicit acknowledgement when conflicts remain unresolved.

## Skill-gap analysis and history

`POST /jobs/skill-gap/{resume_id}` accepts `{ "job_external_id": "..." }`, computes against an owned resume and matched job, and stores the latest successful snapshot for that owner/resume/job pair. A provider miss returns `job_unavailable` without overwriting a prior successful snapshot. `GET /jobs/skill-gap/{resume_id}/history?limit=20` returns only that candidate's saved snapshots (limit 1–100). The original `GET /jobs/skill-gap/{resume_id}?job_external_id=...` remains read-only for compatibility. Saved rows retain compact job metadata, skill labels, statuses, priority signals and bounded evidence snippets; they do not store resume text or the full job description. Priority is a transparent text heuristic and does not represent an employer's formal ranking or prove skill competency.
