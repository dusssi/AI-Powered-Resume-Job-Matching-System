# AI-Powered Resume & Job Matching System

An AI-powered recruitment application that analyzes candidate resumes, extracts technical skills, searches live job listings, and ranks jobs using semantic similarity and skill compatibility.

The system combines resume processing, AI-based skill extraction, Sentence-BERT embeddings, FAISS similarity search, skill matching, and live job discovery to provide personalized job recommendations.

---

# Current Status

## MVP Core Flow: Working ✅

```text
Register
   ↓
Login
   ↓
JWT Authentication
   ↓
Upload Resume
   ↓
PDF / DOCX Text Extraction
   ↓
Technical Skill Extraction
   ↓
Resume Storage (PostgreSQL)
   ↓
Resume History
   ↓
Select Resume
   ↓
Role / Job Query Generation
   ↓
Live Job Search (Adzuna)
   ↓
Sentence-BERT Embeddings
   ↓
FAISS Similarity Search
   ↓
Skill Matching
   ↓
Hybrid Ranking
   ↓
React Candidate Dashboard
   ↓
Logout
```

The prototype is currently suitable for academic demonstration and viva presentation.

---

# Features

## Authentication

* User registration
* User login
* Secure password hashing using Argon2
* Eight-character minimum for new passwords (enforced by the API and UI)
* JWT-based authentication
* JWT token expiry
* Candidate and recruiter roles with role-based backend authorization
* Protected frontend routes
* Protected backend APIs
* Logout and session clearing
* User-specific resource access

## Resume Processing

* PDF and DOCX resume upload
* Format validation and bounded upload size
* PDF text extraction using PyMuPDF; DOCX text extraction from document XML
* Technical skill extraction using spaCy and a controlled skill vocabulary
* Resume storage in PostgreSQL
* Resume metadata storage
* Resume upload timestamp
* Multiple resumes per user
* Resume history
* Private, read-only review of extracted resume text and detected skills

## AI Job Matching

* Role-oriented job query generation
* Live job search through Adzuna
* Sentence-BERT semantic embeddings
* FAISS vector similarity search
* Explicit skill compatibility scoring
* Hybrid job ranking
* Top-K job recommendations
* Matched skill display

## Candidate Dashboard

The dashboard displays:

* Uploaded resume history
* Resume filename
* Upload date
* Extracted character count
* Detected technical skills
* Number of detected skills
* Semantic Match
* Skill Match
* Hybrid Match
* Matched Skills
* Company
* Job location
* External job link

## Candidate Profile

* Structured profile (basics, preferences, education, experience, leadership, projects, certifications, languages, skills)
* Server-calculated completeness score (ceiling 83%; the UI never recalculates it)
* Manual skills with server-controlled provenance (`candidate`)
* Read-only resume skill suggestions, confirmed explicitly and atomically (`resume_confirmed`)
* Unicode/case/whitespace duplicate rejection (`409`) and a 100-skill cap

## Skill Gap and Learning

* Per-job skill gap panel on the candidate dashboard (keyboard accessible, `aria-expanded`/`aria-controls`)
* Comparison of confirmed profile skills with skills detected in the job description; falls back to
  resume-extracted skills when the profile has none
* Grounded in a stored match snapshot first, then the same provider page the matcher used
* Curated first-party learning resources; skills without a verified resource get guidance and **no link**
* Distinct states for provider outage (`503`), `job_unavailable`, `no_requirements` and empty candidate skills

## ATS Analysis

* Deterministic text comparison of a resume against a pasted job description
* Disclosed dimensions and weights; explicitly **not** an employer ATS score or a hiring prediction

## Resume AI Lab

* Source-grounded resume drafts from an uploaded resume and a pasted job description
* Deterministic assembly of exact source lines — no invented skills, employers, dates, metrics or achievements
* Structured, editable job-description analysis (title, company, location, experience, responsibilities,
  required/preferred/contextual skill classification) — no LLM involved
* Three-category, evidence-based skill gap: verified matching / missing required / preferred not established,
  with per-skill evidence and first-party learning actions
* Unified evidence inventory with provenance; required-but-missing information is flagged, conflicts are
  reported but never auto-resolved
* Original-vs-proposed comparison, per-item factual warnings, named versions, enforced approval gate,
  restore-any-version-as-draft
* Three templates and validated one-page A4 DOCX/PDF export (export requires approval)
* See [`docs/resume-ai-lab.md`](docs/resume-ai-lab.md)

## Career Copilot

* Candidate-only chat assistant grounded in the caller's own resumes, stored matches and skill gaps
* Fixed allowlist of three read-only tools; bounded rounds and tool calls; fail-closed runtime
* "Sources used" provenance per answer; conversations are user-owned and deletable
* Requires `COPILOT_API_KEY` + `COPILOT_MODEL`; without them the UI reports "Copilot is not configured"
* See [`docs/career-copilot.md`](docs/career-copilot.md)

## Applications

* Save a matched job and track its lifecycle status
* Candidate-only, owner-scoped; recruiters only see applications for their own postings

## Recruiter Workspace

* Job postings (CRUD) owned by the authenticated recruiter
* Candidate directory, ranked candidates for a posting, and shortlists
* Candidate profile view read through recruiter-scoped endpoints, never raw candidate records

---

# Documentation

| Document | Subject |
| --- | --- |
| [`docs/PRD_v3_ATS_Resume_SkillGap_Fixes.md`](docs/PRD_v3_ATS_Resume_SkillGap_Fixes.md) | PRD v3: ATS resume generation, skill-gap, resume history, defect register |
| [`docs/resume-ai-lab.md`](docs/resume-ai-lab.md) | Resume AI Lab — as-built contract |
| [`docs/resume-template-reference.md`](docs/resume-template-reference.md) | Single-page reference resume template — measured spec, A4 adaptation, one-page policy, parity plan |
| [`docs/career-copilot.md`](docs/career-copilot.md) | Career Copilot — proposed contract (no earlier PRD existed) |
| [`docs/audit-resume-ai-lab-copilot.md`](docs/audit-resume-ai-lab-copilot.md) | Audit: baseline, requirement matrices, findings, phased plan |
| [`docs/implementation-status.md`](docs/implementation-status.md) | Delivery status (six-phase release and Resume AI Lab completion A–K), verification evidence and open items |
| [`docs/postgresql-provisioning.md`](docs/postgresql-provisioning.md) | PostgreSQL provisioning, migration workflow, backup and recovery runbook |
| [`docs/phase4-skill-gap-learning.md`](docs/phase4-skill-gap-learning.md) | Skill gap + learning recommendations |
| [`docs/phase3-profile-frontend.md`](docs/phase3-profile-frontend.md) | Candidate Profile frontend |
| [`docs/stage2-pr2a-api.md`](docs/stage2-pr2a-api.md) / [`stage2-pr2b-api.md`](docs/stage2-pr2b-api.md) | Profile API and skills contracts |
| [`docs/architecture-deployment.md`](docs/architecture-deployment.md) | ADR-001: FastAPI + standalone PostgreSQL deployment, migration verification, open gaps |
| [`docs/job-description-retrieval.md`](docs/job-description-retrieval.md) | Provider description excerpt provenance |
| [`backend/migrations/README.md`](backend/migrations/README.md) | PostgreSQL migration notes |

---

# System Architecture

```text
                    ┌─────────────────────┐
                    │      React UI       │
                    │  Vite + Tailwind    │
                    └──────────┬──────────┘
                               │
                               │ HTTP / REST
                               ▼
                    ┌─────────────────────┐
                    │      FastAPI        │
                    │       Backend       │
                    └──────────┬──────────┘
                               │
             ┌─────────────────┼─────────────────┐
             │                 │                 │
             ▼                 ▼                 ▼
       Authentication     Resume Engine      Job Matching
             │                 │                 │
             ▼                 ▼                 ▼
           JWT             PyMuPDF          Adzuna API
         Argon2          Skill Extraction   Sentence-BERT
                                              FAISS
                                                 │
                                                 ▼
                                           Hybrid Ranking
                                                 │
                                                 ▼
                    ┌─────────────────────┐
                    │     PostgreSQL      │
                    │      Database       │
                    └─────────────────────┘
```

---

# Resume Processing Pipeline

```text
Resume PDF or DOCX
    ↓
Format and size validation
    ↓
PyMuPDF (PDF) / OpenXML document text (DOCX)
    ↓
Text Extraction
    ↓
Technical Skill Extraction
    ↓
Resume Record
    ↓
PostgreSQL
```

The system supports PDF and DOCX resumes. Resume source review is read-only and
does not currently generate or export a modified resume.

---

# AI Job Matching Pipeline

```text
Resume Text
    ↓
Role / Query Generation
    ↓
Live Job Search
    ↓
Job Descriptions
    ↓
Sentence-BERT Embeddings
    ↓
FAISS Similarity Search
    ↓
Skill Matching
    ↓
Hybrid Ranking
    ↓
Top Matching Jobs
```

---

# Matching Method

The current system uses a hybrid matching score:

```text
Hybrid Score =
0.70 × Semantic Score +
0.30 × Skill Score
```

The semantic component captures contextual similarity between the resume and job information using normalized Sentence-BERT embeddings and FAISS inner-product (cosine) similarity. Cosine similarity can be negative; it is not inherently a 0–100 percentage.

The skill component measures explicit technical skill compatibility as a proportion from 0 to 1. The two components are combined without changing their scale to produce the final hybrid ranking. The UI displays the signed numeric value as a percent-style fraction label (for example, -12% means -0.12), while decorative bars are bounded to their tracks and are not a substitute for the signed value.

---

# Example

For a machine-learning-oriented resume, the system can generate:

```text
Search role: Machine Learning Engineer
```

The system can then search live job listings and return results such as:

```text
Machine Learning Engineer
LMES Academy
Chennai, Tamil Nadu

Hybrid Match: 47%
```

The exact job results depend on the live job data returned by the external job-search service.

---

# Technology Stack

## Backend

* Python
* FastAPI
* Uvicorn
* SQLAlchemy
* Pydantic

## Database

* PostgreSQL
* psycopg
* SQLAlchemy ORM

## Authentication & Security

* JWT
* python-jose
* pwdlib
* Argon2
* email-validator
* python-dotenv

## Resume Processing

* PyMuPDF
* spaCy
* Controlled Skill Vocabulary

## AI / Machine Learning

* Sentence-Transformers
* Sentence-BERT
* FAISS
* NumPy

## Job Search

* Adzuna Jobs API

## Frontend

* React
* Vite
* React Router
* Tailwind CSS
* JavaScript

## Development

* Git
* GitHub
* Python Virtual Environment
* Docker Compose

---

# Project Structure

```text
AI-Powered-Resume-Job-Matching-System/
│
├── backend/
│   ├── app/
│   │   ├── ai/               # spaCy skill extraction, Sentence-BERT + FAISS matching
│   │   ├── api/              # auth, resume, matching, profile, skill_gap, learning,
│   │   │                     #   learning_progress, ats, resume_versions,
│   │   │                     #   career_copilot, applications, recruiter
│   │   ├── data/             # curated static data (learning resources)
│   │   ├── database/         # engine, session, declarative Base
│   │   ├── integrations/     # Greenhouse client
│   │   ├── jobs/             # Adzuna fetch/normalize, query builder, live index, snapshots
│   │   ├── models/           # user, resume, resume_version, job, matched_job, profile,
│   │   │                     #   learning, recruiter, application, copilot
│   │   ├── schemas/          # Pydantic request/response contracts
│   │   ├── services/         # auth, security, ATS, skill gap, learning, tailoring,
│   │   │                     #   templates, PDF, recruiter, copilot runtime/provider/orchestrator
│   │   ├── utils/
│   │   └── main.py           # application factory, routers, CORS
│   │
│   ├── migrations/           # reviewed PostgreSQL SQL migrations (not auto-applied)
│   ├── tests/                # pytest suite (SQLite, real JWT, ML stubbed)
│   ├── uploads/resumes/      # local resume storage (git-ignored)
│   ├── requirements.txt
│   └── requirements-dev.txt
│
├── docs/                     # PRDs, phase contracts, feature contracts, audit
│
├── frontend/
│   ├── src/
│   │   ├── components/       # UI primitives, Navbar, profile/, recruiter/, SkillGapPanel
│   │   ├── context/          # AuthProvider, MotionProvider
│   │   ├── pages/            # Home, Login, Register, Settings, UploadResume,
│   │   │                     #   CandidateDashboard, CandidateProfile, ResumeAILab,
│   │   │                     #   ATSAnalysis, CareerCopilot, Learning, JobDetail,
│   │   │                     #   Applications, recruiter/*
│   │   ├── services/         # api client, auth/profile/recruiter/learning/skill-gap services
│   │   ├── test/             # fixtures and jsdom setup
│   │   ├── utils/            # routing, scores, forms, links
│   │   ├── App.jsx
│   │   └── routes.jsx        # router + role-aware guards
│   ├── public/
│   ├── package.json
│   └── vite.config.js        # /api dev proxy to the backend
│
├── .github/workflows/ci.yml  # backend tests, frontend tests, lint, production build
├── .env.example
├── docker-compose.yml
├── pytest.ini
└── README.md
```

---

# Database Models

## User

The `users` table stores candidate account information.

```text
User
├── id
├── name
├── email
├── password_hash
└── created_at
```

Passwords are never stored as plaintext.

---

## Resume

The `resumes` table stores uploaded resume information.

```text
Resume
├── id
├── user_id
├── filename
├── file_path
├── extracted_text
├── skills
└── uploaded_at
```

Each resume belongs to a specific user through `user_id`.

---

# User-Resume Relationship

```text
User
  │
  ├── Resume 1
  ├── Resume 2
  ├── Resume 3
  └── ...
```

A user can upload multiple resumes.

---

# Authentication Flow

The application uses JWT-based authentication.

```text
Register
   ↓
Password hashed using Argon2
   ↓
User stored in PostgreSQL
```

For login:

```text
Login
   ↓
Find user by email
   ↓
Verify password
   ↓
Generate JWT
   ↓
Return access token
   ↓
Frontend stores token
```

Protected API requests send:

```http
Authorization: Bearer <access_token>
```

---

# Security

The application implements authentication and resource ownership validation.

Protected resources include:

```text
POST /resumes/upload
GET  /resumes/my
GET  /resumes/{resume_id}
GET  /jobs/match/{resume_id}
```

The backend identifies the current user from the JWT.

Resume access is restricted using:

```text
Resume ID == Requested Resume ID
AND
Resume user ID == Authenticated User ID
```

This prevents one candidate from accessing another candidate's resume.

The same ownership validation is performed before job matching.

---

# Security Testing

Cross-user access was explicitly tested.

Example database state:

```text
User 1 → Resumes 3, 4, 5, 6
User 5 → Resumes 7, 8
User 6 → Resumes 9, 10, 11, 12
```

While authenticated as User 6:

```text
GET /resumes/12
→ 200 OK
```

Own resume access succeeds.

```text
GET /resumes/8
→ 404 Not Found
```

Another user's resume is blocked.

```text
GET /jobs/match/8
→ 404 Not Found
```

Another user's resume cannot be used for job matching.

---

# Frontend Route Protection

The React application uses a protected route component.

Protected pages:

```text
/dashboard
/upload-resume
```

The flow is:

```text
User visits protected page
        ↓
Check access_token
        ↓
     Token exists?
       /      \
     Yes       No
      ↓         ↓
   Allow      /login
```

---

# Frontend Authentication State

When the user logs in successfully, the frontend stores:

```text
access_token
user information
```

When the user logs out:

```text
access_token → removed
user → removed
```

The user is then redirected to:

```text
/login
```

---

# API Endpoints

## Root

```http
GET /
```

Returns a basic API status message.

---

# Authentication

## Register

```http
POST /auth/register
```

Request body:

```json
{
  "name": "Dushyant",
  "email": "example@email.com",
  "password": "Test@123"
}
```

---

## Login

```http
POST /auth/login
```

Request body:

```json
{
  "email": "example@email.com",
  "password": "Test@123"
}
```

Successful login returns:

```json
{
  "message": "Login successful.",
  "user_id": 1,
  "name": "Dushyant",
  "email": "example@email.com",
  "access_token": "...",
  "token_type": "bearer"
}
```

---

# Resume APIs

## Upload Resume

```http
POST /resumes/upload
```

Requires:

```http
Authorization: Bearer <access_token>
```

Accepts PDF and DOCX resumes.

---

## Get My Resumes

```http
GET /resumes/my
```

Requires authentication.

Returns resumes belonging only to the authenticated user.

Example:

```json
{
  "user_id": 6,
  "results_count": 2,
  "resumes": [
    {
      "resume_id": 12,
      "filename": "resume.pdf",
      "skills": [
        "Python",
        "Machine Learning"
      ],
      "extracted_characters": 2500,
      "uploaded_at": "..."
    }
  ]
}
```

---

## Resume Details

```http
GET /resumes/{resume_id}
```

Requires authentication.

Returns resume metadata and extracted skills only when the resume belongs to the authenticated user.

---

# Job Matching API

```http
GET /jobs/match/{resume_id}?top_k=5
```

Requires authentication.

`top_k` currently supports:

```text
Minimum: 1
Maximum: 20
Default: 5
```

Returns ranked live job matches.

---

# Additional API Groups

All routes below require `Authorization: Bearer <access_token>` and enforce ownership server-side.
Full contracts live in the linked documents.

| Group | Routes |
| --- | --- |
| Candidate Profile | `GET /profile/options`; `GET, PUT /profile/me`; `GET, PUT /profile/me/preferences`; `POST, PATCH, DELETE` on `/profile/me/education`, `/profile/me/experience`, `/profile/me/leadership`, `/profile/me/projects`, `/profile/me/certifications`, `/profile/me/languages`; `GET, POST /profile/me/skills`; `GET, PATCH, DELETE /profile/me/skills/{id}`; `GET /profile/me/skill-suggestions`; `POST /profile/me/skills/from-resume` |
| Skill Gap | `GET /jobs/skill-gap/{resume_id}?job_external_id=…` |
| Job Details | `GET /jobs/{external_id}/details?resume_id=…` |
| Learning | `POST /learning/recommendations`; `GET, POST /learning/items`; `PATCH, DELETE /learning/items/{id}` |
| ATS Analysis | `POST /ats/analyze` |
| Resume AI Lab | `POST /resume-versions/preview`; `POST /resume-versions/preview.pdf`; `GET /resume-versions/{id}/preview.pdf`; `GET /resume-versions?source_resume_id=…`; `POST /resume-versions`; `PUT, DELETE /resume-versions/{id}`; `POST /resume-versions/{id}/approve`; `POST /resume-versions/{id}/restore`; `POST /resume-versions/analyze-jd`; `POST /resume-versions/skill-gap`; `GET /resume-versions/evidence?source_resume_id=…`; `GET /resume-versions/{id}/export/{docx,pdf}` |
| Career Copilot | `POST, GET /copilot/conversations`; `GET, DELETE /copilot/conversations/{id}`; `POST /copilot/chat` |
| Applications | `GET /applications/available-jobs`; `GET, POST /applications`; `PATCH /applications/{id}` |
| Recruiter | `GET, POST /recruiter/jobs`; `GET, PATCH, DELETE /recruiter/jobs/{id}`; `GET /recruiter/candidates`; `GET /recruiter/jobs/{id}/candidates`; `GET /recruiter/candidates/{id}`; `GET /recruiter/jobs/{id}/shortlist`; `POST, DELETE /recruiter/jobs/{id}/shortlist/{candidate_id}`; `GET /recruiter/applications`; `PATCH /recruiter/applications/{id}` |

Candidate-only and recruiter-only routes are separated by role at the API layer; the frontend role guard is
UX only. Private responses are sent with `Cache-Control: no-store`.

---

# Swagger Documentation

When the backend is running:

```text
http://127.0.0.1:8000/docs
```

OpenAPI specification:

```text
http://127.0.0.1:8000/openapi.json
```

---

# Environment Variables

Create a `.env` file in the project root.

```env
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_APP_KEY=your_adzuna_app_key

DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5433/resume_match

JWT_SECRET_KEY=your_long_random_secret

# Optional: Career Copilot (leave blank to keep the feature disabled)
COPILOT_API_KEY=
COPILOT_MODEL=
COPILOT_API_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_HTTP_REFERER=
OPENROUTER_APP_TITLE=CareerMatch AI

# Optional: Greenhouse integration (recruiter job import)
GREENHOUSE_CLIENT_ID=
GREENHOUSE_CLIENT_SECRET=
GREENHOUSE_AUTHORIZING_USER_ID=
```

The `.env` file contains sensitive configuration and must not be committed to Git.

The repository includes `.env` in `.gitignore`.

`COPILOT_API_KEY` and `COPILOT_MODEL` are the only switches needed to enable Career Copilot. When either is
missing the `/copilot/chat` route returns `503` and the UI states that Copilot is not configured — it never
fabricates an answer. `COPILOT_API_BASE_URL` must use `https://`.

## Database and deployment

CareerMatch AI runs on **FastAPI + a standalone PostgreSQL 16 instance**. There is no hosted-database or
serverless-platform dependency: the frontend is a plain static build and the backend is a normal uvicorn
process, deployed independently. See **[ADR-001](docs/architecture-deployment.md)** for the full decision,
the measured PostgreSQL verification and the open provisioning gaps.

### Local PostgreSQL (Docker Compose)

```sh
docker compose up -d postgres              # postgres:16 on localhost:5433, volume postgres_data, healthcheck
psql "postgresql://postgres:postgres@localhost:5433/resume_match" -c 'select 1'
```

The Compose file defines **only** the database. Start the backend and frontend yourself:

```sh
cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
cd frontend && npm run dev                 # proxies /api -> 127.0.0.1:8000
```

### Migrations

Schema changes are applied only through the checked runner; the application never
migrates a PostgreSQL database at startup.

```sh
python -m backend.scripts.migrate --status                    # read-only: what is pending?
python -m backend.scripts.migrate --apply --allow-non-test    # apply in a maintenance window
```

| Order | Migration | Contents |
| --- | --- | --- |
| 1 | `000_baseline_core.sql` | all 17 ORM tables, constraints and indexes (generated from the models, idempotent) |
| 2 | `001_recruiter_learning_snapshots.sql` | recruiter learning snapshots |
| 3 | `002_greenhouse_mappings.sql` | Greenhouse mapping tables (apply only when the import is enabled) |
| 4 | `20261020_copilot_conversations.sql` | `copilot_conversations`, `copilot_messages` |
| 5 | `20261117_resume_versions.sql` | `resume_versions` |
| 6 | `20261118_applications.sql` | `applications`, `saved_jobs` |

The runner records every applied file in `schema_migrations` with its SHA-256
checksum, refuses to run against a non-PostgreSQL URL, refuses `--apply` without
`--allow-non-test` unless the database name contains `test`, and aborts if an
applied file changed. Every statement is `IF NOT EXISTS`, so a re-run is a no-op.
JSON columns are declared with `json_type()` and stored as `JSONB`; a test asserts
that the DDL and the ORM agree on types, nullability and indexes.

After changing a model, regenerate the baseline and commit the diff (CI fails if
it drifts):

```sh
python -m backend.scripts.generate_baseline_sql
```

On PostgreSQL the backend validates the schema at startup and stops with an
actionable message if tables or migrations are missing, instead of failing on the
first request. `AUTO_CREATE_SCHEMA=true` remains a development-only escape hatch
and is never used in production. Full runbook (provisioning, backup, recovery):
[`docs/postgresql-provisioning.md`](docs/postgresql-provisioning.md).

### `DATABASE_URL` encoding

Percent-encode reserved characters in the password before building the URL:

```text
password p@ss:w/rd   →   DATABASE_URL=postgresql+psycopg://postgres:p%40ss%3Aw%2Frd@localhost:5433/resume_match
```

An unencoded `@`, `:`, `/`, `?`, `#` or `%` produces a malformed URL and a confusing connection failure
(historical defect BUG-03 in the PRD, now tracked as ADR-001 D-07).

---

# Backend Setup

From the project root:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
```

Activate the backend virtual environment:

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

Install the declared backend dependencies from the repository root:

```powershell
python -m pip install -r backend/requirements.txt
```

For tests, also install:

```powershell
python -m pip install -r backend/requirements-dev.txt
```

---

# Running the Backend

From the project root:

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

Then:

```powershell
python -m uvicorn backend.app.main:app --reload
```

Backend:

```text
http://127.0.0.1:8000
```

Swagger:

```text
http://127.0.0.1:8000/docs
```

---

# Running the Frontend

Open a second terminal:

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System\frontend
```

Install dependencies if required:

```powershell
npm install
```

Start the development server:

```powershell
npm run dev
```

Frontend:

```text
http://localhost:5173
```

---

# Frontend Flow

```text
Home
  ↓
Register
  ↓
Login
  ↓
JWT Stored
  ↓
Upload Resume
  ↓
Resume Processing
  ↓
Dashboard ────────────────┬──────────────────────────────┐
  ↓                       ↓                              ↓
Resume History        My Profile                    Resume AI Lab
  ↓                       ↓                              ↓
Select Resume         Skills / collections          Source review
  ↓                       ↓                              ↓
AI Job Matching       Skill gap + learning          Draft → edit → save
  ↓                       ↓                              ↓
Live Job Results      Learning progress             Approve → DOCX/PDF
  ↓
Per-job actions: skill gap · job details · ATS analysis · Copilot · save/apply
  ↓
Logout
```

Candidate routes: `/dashboard`, `/profile`, `/upload-resume`, `/resume-ai`, `/ats`, `/copilot`,
`/learning`, `/jobs/:externalId`, `/applications`. Recruiter routes: `/recruiter`,
`/recruiter/applications`, `/recruiter/candidates`, `/recruiter/jobs/:jobId`,
`/recruiter/jobs/:jobId/candidates/:candidateId`. Every route except `/`, `/login` and `/register` is
guarded by `ProtectedRoute`, and the backend re-authorises every request.

---

# Development Commands

## Project Navigation

```powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
```

## Activate Backend Environment

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

## Inspect Backend

```powershell
Get-ChildItem backend
Get-ChildItem backend\app
Get-ChildItem backend\app\models
Get-ChildItem backend\app\api
```

## Inspect Frontend

```powershell
Get-ChildItem frontend\src
```

## Read Files

```powershell
Get-Content backend\app\api\resume.py
Get-Content backend\app\api\matching.py
Get-Content backend\app\api\auth.py
Get-Content backend\app\services\auth.py
Get-Content backend\app\services\security.py
Get-Content backend\app\database\connection.py
```

Frontend:

```powershell
Get-Content frontend\src\services\api.js
Get-Content frontend\src\pages\Login.jsx
Get-Content frontend\src\pages\Register.jsx
Get-Content frontend\src\pages\CandidateDashboard.jsx
Get-Content frontend\src\components\Navbar.jsx
Get-Content frontend\src\routes.jsx
```

## Edit Files

```powershell
notepad backend\app\api\auth.py
notepad backend\app\api\resume.py
notepad backend\app\services\security.py
notepad frontend\src\services\api.js
notepad frontend\src\pages\Login.jsx
notepad frontend\src\pages\Register.jsx
```

---

# Authentication Testing Commands

Check JWT installation:

```powershell
python -c "from jose import jwt; print('JWT: OK')"
```

Check password hashing:

```powershell
python -c "from pwdlib import PasswordHash; print('Password hashing: OK')"
```

Test password hashing:

```powershell
python -c "from backend.app.services.security import hash_password, verify_password; h=hash_password('Test@123'); print('Password:', verify_password('Test@123',h))"
```

Test JWT creation:

```powershell
python -c "from backend.app.services.security import create_access_token; t=create_access_token(6,'test@example.com'); print('JWT: OK'); print(t[:30] + '...')"
```

Test JWT decoding:

```powershell
python -c "from backend.app.services.security import create_access_token, decode_access_token; t=create_access_token(6,'test@example.com'); print(decode_access_token(t))"
```

Check database configuration:

```powershell
python -c "from backend.app.database.connection import engine; print('DATABASE: OK')"
```

---

# Database Inspection

Inspect stored resumes:

```powershell
python -c "from backend.app.database.connection import SessionLocal; from backend.app.models.resume import Resume; db=SessionLocal(); print([(r.id, r.user_id, r.filename) for r in db.query(Resume).order_by(Resume.id).all()]); db.close()"
```

---

# Git

The project currently uses the:

```text
develop
```

branch.

Check current branch:

```powershell
git branch
```

Check repository status:

```powershell
git status
```

Stage changes:

```powershell
git add backend frontend
```

Or stage all project changes:

```powershell
git add .
```

Commit:

```powershell
git commit -m "Your commit message"
```

Push:

```powershell
git push -u origin develop
```

Check whether `.env` is ignored:

```powershell
git check-ignore -v .env
```

Check whether `.env` is tracked:

```powershell
git ls-files .env
```

`.env` should produce no output from:

```powershell
git ls-files .env
```

---

# Git Safety

Sensitive configuration is stored in:

```text
.env
```

The repository ignores it using:

```gitignore
.env
*.env
```

Never commit:

* Database passwords
* JWT secrets
* Adzuna credentials
* API keys
* Other private credentials

For GitHub, a safe `.env.example` file can be provided instead.

---

# Current MVP Verification

The following functionality has been manually tested:

```text
Registration                         ✅
Login                                ✅
Argon2 password hashing              ✅
JWT generation                       ✅
JWT validation                       ✅
Frontend JWT storage                 ✅
Protected frontend routes            ✅
Logout                               ✅
Protected resume upload              ✅
Resume ownership validation          ✅
Job matching ownership validation    ✅
PDF text extraction                  ✅
Technical skill extraction           ✅
Resume history                       ✅
Candidate dashboard                  ✅
Live job matching                    ✅
Semantic matching                    ✅
Skill matching                       ✅
Hybrid ranking                       ✅
Environment configuration            ✅
.env Git protection                  ✅
Git commit / push                    ✅
```

---

# Cross-User Authorization Test

The system was tested using multiple users and resumes.

Example:

```text
User 1
├── Resume 3
├── Resume 4
├── Resume 5
└── Resume 6

User 5
├── Resume 7
└── Resume 8

User 6
├── Resume 9
├── Resume 10
├── Resume 11
└── Resume 12
```

When authenticated as User 6:

```text
Own Resume
GET /resumes/12
→ 200 OK
```

Another user's resume:

```text
GET /resumes/8
→ 404 Not Found
```

Another user's job matching:

```text
GET /jobs/match/8
→ 404 Not Found
```

This verifies that resume resources and job matching are restricted to the authenticated user's own data.

---

# Current Prototype Limitations

The current system is an academic MVP/prototype and is not yet intended to be considered a production deployment.

Current limitations include:

* PDF and DOCX are the supported resume formats.
* Job data depends on live external job-search availability.
* AI model loading may generate unauthenticated Hugging Face warnings.
* Development configuration is currently optimized for local execution.
* Production deployment infrastructure is not yet configured.
* Test coverage is substantial but not exhaustive: 518 backend tests and 288 frontend tests pass, using SQLite
  and a stubbed ML harness. CI runs SQLite only, so PostgreSQL is not covered automatically, and no browser
  E2E automation exists.
* PostgreSQL provisioning is incomplete: there is no baseline migration for 9 of 17 tables, the three newest
  migrations cannot be re-applied, and `create_all` and the migrations disagree on JSON vs JSONB for three
  columns (ADR-001 D-01…D-03).
* Production monitoring and logging are not yet implemented.
* Rate limiting exists only for Career Copilot, and it is per-IP and in-process (not shared across workers);
  no other endpoint is rate limited.
* Resume AI Lab drafts are deterministic and source-grounded: they reorder exact resume lines and do not
  rewrite wording. Saved versions are immutable and cannot yet be deleted or edited.
* Resume export is **not** yet a single-page document: the PDF writer paginates and adds a "Page X of Y"
  footer, the preview is a separate HTML/CSS layout that does not match the PDF, and no font is embedded.
  The approved single-page A4 reference template (mandatory PROFESSIONAL SUMMARY after EDUCATION, Caladea,
  server-rendered preview, page-count validation) is specified in
  [`docs/resume-template-reference.md`](docs/resume-template-reference.md) but **not yet implemented**.
* Career Copilot requires an external model provider (OpenRouter) and was never exercised against a live
  provider in CI; grounding relies on a fixed read-only tool allowlist plus prompt instructions.
* ATS Analysis and match scores are compatibility/comparison signals, never employer ATS results or hiring
  probabilities.
* Additional production-level security hardening is planned.

---

# Project Status

The project currently provides a functional end-to-end MVP covering:

- User registration and authentication
- JWT-based authorization
- Resume upload and processing
- Technical skill extraction
- PostgreSQL data persistence
- Resume history
- User-specific resume access
- Live job search
- AI-based job matching
- Semantic similarity
- Skill compatibility scoring
- Hybrid job ranking
- Candidate dashboard
- Protected frontend routes
- Structured candidate profile with server-calculated completeness
- Per-job skill gap analysis with curated learning resources
- Deterministic ATS-oriented resume analysis and Resume AI Lab draft generation
- Source-grounded Career Copilot with read-only tools and persisted conversations
- Saved jobs / application tracking and a recruiter workspace (postings, shortlists, applications)

Verified on branch `arena/53b51ab7-ai-powered-resume-job-matching` (base `develop`), 2026-11-15:

```sh
python -m pytest            # 628 passed, 6 skipped (PostgreSQL-only module)
cd frontend && npm test     # 311 passed (42 files)
npm run lint                # clean
npm run build               # production build OK
```

PostgreSQL 16.2 was additionally verified on a standalone instance: the seven migration files build the complete
schema from empty (baseline + increments, ledgered and idempotent), a second apply is a no-op, every JSON
column is `jsonb`, the DDL matches the ORM on types/nullability/indexes, and the PostgreSQL schema tests
pass. `create_all` is no longer needed for PostgreSQL. See
[`docs/postgresql-provisioning.md`](docs/postgresql-provisioning.md) and
[ADR-001](docs/architecture-deployment.md). Browser E2E and live provider/LLM calls were **not** verified. See [`docs/audit-resume-ai-lab-copilot.md`](docs/audit-resume-ai-lab-copilot.md) for the
measured baseline, the requirement matrices, and the open findings.

The system is currently implemented as an academic MVP and can be extended with additional production, testing, deployment, and performance features.

---

# Future Development

Planned improvements include:

- Advanced resume management (profile-grounded drafts, editable/deletable versions)
- Improved job filtering and candidate-selected role/domain discovery
- Better recommendation explanations
- Improved matching accuracy
- Baseline PostgreSQL migration, a `schema_migrations` ledger, and JSONB parity between models and migrations
- A PostgreSQL CI job and an opt-in PostgreSQL run of the test suite
- Browser end-to-end test automation
- Enhanced UI/UX
- Production deployment
- Monitoring and logging
- Per-user, shared rate limiting across endpoints
- Performance optimization
- Additional security hardening

The concrete, evidence-backed work items are tracked as AL/CP/X findings in
[`docs/audit-resume-ai-lab-copilot.md`](docs/audit-resume-ai-lab-copilot.md).

---

# License

This project is developed as an academic project.

The current version represents a functional MVP for academic demonstration and further development.