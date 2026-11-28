# CareerMatch AI — AI-Powered Resume & Job Matching System

An academic full-stack career intelligence platform connecting candidates and recruiters through NLP, semantic search, evidence-grounded generative AI and transparent matching.

## Candidate experience

- PDF/DOCX resume upload, text extraction, technical skill detection and resume history.
- Live Adzuna job discovery, semantic ranking and skill compatibility.
- Skill-gap analysis, curated courses and certifications, saved learning progress.
- Deterministic ATS-oriented comparison against a job description (not an employer ATS score).
- Resume AI Lab: job-targeted generation, evidence review, editable drafts, undo/redo, nine templates, server-rendered PDF preview, approval and PDF/DOCX export.
- Career Copilot grounded in the candidate's own saved information.
- Job discovery, full internal job descriptions, application review and tracking. External listings may supply only excerpts.

## Recruiter experience

- Email-bound invitation registration, role-based authorization.
- Job posting management, candidate directory, ranking and shortlisting.
- Blind-review controls and owner-scoped application management.

## Architecture

```mermaid
flowchart TD
    UI[React / Vite] --> API[FastAPI REST API]
    API --> DB[(PostgreSQL)]
    API --> NLP[Resume parsing and spaCy]
    API --> Match[Sentence-BERT and FAISS]
    Match --> Jobs[Adzuna API]
    API --> AI[OpenRouter provider]
    API --> Export[Resume preview and export]
```

Hybrid ranking = 0.70 × semantic similarity + 0.30 × skill compatibility. Scores are comparison signals, not hiring probabilities.

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Database | PostgreSQL, psycopg |
| AI/NLP | spaCy, Sentence Transformers, PyTorch, FAISS |
| Integrations | Adzuna, OpenRouter |
| Testing | Pytest, Vitest, Playwright |
| Development | Docker, Git, GitHub |

## Security

Browser authentication uses revocable HttpOnly session cookies. Passwords are hashed using Argon2. Backend role and resource ownership checks enforce access independently of frontend route guards. AI-generated resume claims require supporting evidence and approval; unsupported qualifications must not be fabricated. Keep secrets, private resumes, database backups and invitation tokens out of Git.

## Local setup (Windows PowerShell)

From the repository root, using Python 3.12 and a compatible Node.js installation:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
docker compose up -d postgres
```

Only copy the example when creating a new configuration. Configure DATABASE_URL for your database, JWT_SECRET_KEY, Adzuna credentials and optional COPILOT_API_KEY / COPILOT_MODEL in the local environment. Local HTTP requires SESSION_COOKIE_SECURE=false; production requires HTTPS and secure cookies.

```powershell
python -m backend.scripts.migrate --status
```

For a new empty development database, review the migration plan and apply using the checked runner. For existing databases follow the reconciliation runbook; never replay historical migrations blindly.

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

- UI: http://127.0.0.1:5173
- API documentation: http://127.0.0.1:8000/docs
- Readiness: http://127.0.0.1:8000/ready

Recruiter invitations are issued by an administrator using `python -m backend.scripts.invite_recruiter --help`.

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


## Verification

```powershell
python -m pip install -r backend/requirements-dev.txt
python -m pytest
cd frontend
npm.cmd test
npm.cmd run lint
npm.cmd run build
npm.cmd run test:e2e
```

See the linked reports for historical test evidence and environment-specific limitations. This documentation update does not constitute a new test run or production certification.

## Documentation

- [Resume AI Lab completion](docs/RESUME_AI_LAB_COMPLETION.md)
- [Resume AI generation architecture](docs/RESUME_AI_GENERATION_ARCHITECTURE.md)
- [Completion report](docs/END_TO_END_COMPLETION_REPORT.md)
- [Test results](docs/END_TO_END_TEST_RESULTS.md)
- [Security remediation](docs/SECURITY_REMEDIATION_REPORT.md)
- [PostgreSQL provisioning](docs/postgresql-provisioning.md)
- [Production readiness checklist](docs/PRODUCTION_READINESS_CHECKLIST.md)

## Limitations

External job descriptions can be truncated by providers. ATS comparisons and matching scores are not employer decisions. Generative features depend on configured providers. Production readiness remains unverified pending staging, operational security, backup/restore and deployment checks.

Developed as an academic project.
