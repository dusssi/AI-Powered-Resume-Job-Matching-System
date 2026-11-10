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
PDF Text Extraction (PyMuPDF)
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
* JWT-based authentication
* JWT token expiry
* Protected frontend routes
* Protected backend APIs
* Logout and session clearing
* User-specific resource access

## Resume Processing

* PDF resume upload
* PDF validation
* Resume text extraction using PyMuPDF
* Technical skill extraction using spaCy and a controlled skill vocabulary
* Resume storage in PostgreSQL
* Resume metadata storage
* Resume upload timestamp
* Multiple resumes per user
* Resume history

## AI Job Matching

* Role-oriented job query generation
* Live job search through Adzuna
* Sentence-BERT semantic embeddings
* FAISS vector similarity search
* Explicit skill compatibility scoring
* Hybrid job ranking
* Top-K job recommendations
* Matched skill display
* Candidate-owned skill-gap analysis with explicit missing/underrepresented states, job-text priority signals and saved analysis history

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

## Saved Opportunities and Applications

Candidates can discover active recruiter postings and save them before selecting
or preparing a resume. Saved opportunities are candidate-owned application
records, so they persist across dashboard reloads and can be viewed, edited, or
unsaved from the Applications page.

Applying to a saved opportunity converts that same record and preserves its
saved timestamp, notes, and status history. The candidate must select an
approved resume version created for the exact job target. Direct application
submission remains available through the existing application endpoint.
Recruiter application listings include submitted applications only, not saved
opportunities.

The workflow uses `GET /applications/jobs`, `POST /applications/save`,
`GET /applications?status=saved`, `POST /applications/{id}/unsave`, and
`POST /applications/{id}/apply`. Candidate ownership, exact resume-version
ownership and job target, application uniqueness, and the requirement for a
resume version on every non-saved status are enforced by the API and database
constraints. See [backend/migrations/README.md](backend/migrations/README.md)
before applying the ordered migration chain. It is intended for a fresh
PostgreSQL 16 database; existing databases require a separately reviewed,
backup-based adoption plan.

Verification evidence is recorded in [PRD requirements traceability](docs/PRD_REQUIREMENTS_TRACEABILITY.md).
The latest local milestone includes full backend and frontend suites, lint,
production build, dependency audits and a fresh disposable PostgreSQL 16
migration/constraint run. The backend suite reported deprecation warnings.
A real-browser candidate-to-recruiter workflow has been added to CI and is documented in [browser E2E testing](docs/BROWSER_E2E_TESTING.md); its first CI run is pending. Responsive/accessibility acceptance, production deployment and existing-database adoption are not claimed. See [implementation status](docs/IMPLEMENTATION_STATUS.md),
[testing guide](docs/TESTING_GUIDE.md) and [known issues](docs/KNOWN_ISSUES.md).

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
Resume PDF
    ↓
PDF Validation
    ↓
PyMuPDF
    ↓
Text Extraction
    ↓
Technical Skill Extraction
    ↓
Resume Record
    ↓
PostgreSQL
```

The system currently supports PDF resumes.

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
│   │   ├── ai/
│   │   │   └── skill_extractor.py
│   │   │
│   │   ├── api/
│   │   │   ├── auth.py
│   │   │   ├── matching.py
│   │   │   └── resume.py
│   │   │
│   │   ├── database/
│   │   │   └── connection.py
│   │   │
│   │   ├── jobs/
│   │   │   ├── live_job_search.py
│   │   │   └── query_builder.py
│   │   │
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── resume.py
│   │   │   └── job.py
│   │   │
│   │   ├── schemas/
│   │   │   └── auth.py
│   │   │
│   │   ├── services/
│   │   │   ├── auth.py
│   │   │   └── security.py
│   │   │
│   │   └── main.py
│   │
│   ├── uploads/
│   │   └── resumes/
│   │
│   └── .venv/
│
├── database/
├── datasets/
├── docs/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   └── Navbar.jsx
│   │   │
│   │   ├── pages/
│   │   │   ├── Home.jsx
│   │   │   ├── Login.jsx
│   │   │   ├── Register.jsx
│   │   │   ├── UploadResume.jsx
│   │   │   └── CandidateDashboard.jsx
│   │   │
│   │   ├── services/
│   │   │   └── api.js
│   │   │
│   │   ├── App.jsx
│   │   └── routes.jsx
│   │
│   └── package.json
│
├── tests/
├── .env
├── .gitignore
├── docker-compose.yml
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

Currently accepts PDF resumes.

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
```

The `.env` file contains sensitive configuration and must not be committed to Git.

The repository includes `.env` in `.gitignore`.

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
Dashboard
  ↓
Resume History
  ↓
Select Resume
  ↓
AI Job Matching
  ↓
Live Job Results
  ↓
Logout
```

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

* PDF is currently the supported resume format.
* Job data depends on live external job-search availability.
* AI model loading may generate unauthenticated Hugging Face warnings.
* Development configuration is currently optimized for local execution.
* Production deployment infrastructure is not yet configured.
* Automated test coverage is still limited.
* Production monitoring and logging are not yet implemented.
* Rate limiting is not yet implemented.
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
- Resume-independent saved opportunities and application tracking
- Protected frontend routes

The system is currently implemented as an academic MVP and can be extended with additional production, testing, deployment, and performance features.

---

# Future Development

Planned improvements include:

- Advanced resume management
- Improved job filtering
- Better recommendation explanations
- Improved matching accuracy
- Automated API and unit testing
- Enhanced UI/UX
- Production deployment
- Monitoring and logging
- Rate limiting
- Performance optimization
- Additional security hardening

---

# License

This project is developed as an academic project.

The current version represents a functional MVP for academic demonstration and further development.


## Password recovery

Local JWT password recovery requires an SMTP provider. See [password recovery configuration](docs/PASSWORD_RECOVERY_CONFIGURATION.md) for required environment variables, one-time token behavior, and session revocation. Without SMTP configuration, the reset request endpoint fails closed with HTTP 503.

## Implementation handoff

- [Manual end-to-end acceptance checklist](docs/MANUAL_E2E_ACCEPTANCE_CHECKLIST.md)
- [Container build and run guide](docs/CONTAINER_DEPLOYMENT.md)
- [Password recovery and authentication security](docs/PASSWORD_RECOVERY_CONFIGURATION.md)
- [Database schema reconciliation](docs/database/SCHEMA_RECONCILIATION.md)
