# API documentation

The running FastAPI application publishes the authoritative OpenAPI schema at `/openapi.json` and interactive docs at `/docs`. This concise endpoint map is based on the checked-in routers; request and response schemas in code are authoritative.

Protected endpoints require `Authorization: Bearer <access_token>`. Candidate and recruiter access is enforced by the backend, even if the frontend hides a route.

| Prefix | Principal routes | Access and purpose |
|---|---|---|
| `/` | `GET /` | API health message |
| `/auth` | `POST /register`, `POST /login`, `GET /me` | Registration creates candidates; `GET /me` requires authentication |
| `/resumes` | `POST /upload`, `GET /my`, `GET /{resume_id}` | Authenticated candidate upload and own-resume access |
| `/jobs` | `GET /match/{resume_id}`, `GET /skill-gap/{resume_id}` | Matching and skill-gap analysis; resume ownership is checked |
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
