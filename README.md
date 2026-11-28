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


## End-to-end workflows

### Candidate journey

Register → sign in → upload PDF/DOCX → extract text and skills → select resume → discover ranked jobs → inspect skill gaps → save learning resources → analyze ATS alignment → tailor resume → review and approve → submit application → track status.

### Matching pipeline

The backend validates file format and size, extracts PDF text using PyMuPDF or DOCX document text, and detects technical skills using spaCy and a controlled vocabulary. Role-oriented queries retrieve live jobs through Adzuna. Sentence-BERT generates normalized embeddings; FAISS retrieves semantically similar listings. Explicit skill overlap contributes 30% of the final ranking and semantic similarity contributes 70%. Cosine similarity can be negative; the displayed percentage-style score is not a probability.

### Resume AI Lab

1. Select the original resume and supply a target job description.
2. Review required and preferred skills and supporting evidence.
3. Generate proposed content with the configured AI provider.
4. Accept, reject or edit suggestions; confirm semantic changes against real evidence.
5. Edit the draft in Resume Studio, choose a template and inspect the server-rendered preview.
6. Save and approve the version before exporting PDF or editable DOCX.

Templates include Modern Professional, Classic ATS, Developer ATS, Executive Blue, Minimal Elegant, Creative Modern, Executive Two-Column, Professional Single-Column ATS and Elegant Professional Sidebar. Missing or learning-only skills are not treated as established qualifications.

### Recruiter journey

Administrator issues an email-bound invitation → recruiter registers → creates a job posting → reviews ranked candidates and applications → shortlists candidates and updates application status. Blind review limits identifying information during initial screening.

## Authentication and database

Registration hashes passwords with Argon2. Login verifies credentials and establishes a revocable HttpOnly browser session. Protected API requests are authenticated and checked for role and resource ownership. Logout revokes the session. Candidate records are not accessible merely by knowing their identifiers.

Core logical relationships:

- Users own resumes, profiles, learning items and Copilot conversations.
- Resumes have candidate-owned generated versions.
- Recruiters own job postings and shortlists.
- Applications associate candidates with postings and the selected resume or approved version.
- Match snapshots preserve job context for skill-gap and Copilot workflows.

## API overview

| Module | Representative endpoints |
| --- | --- |
| Authentication | POST /auth/register, POST /auth/login |
| Resume | POST /resumes/upload, GET /resumes/my |
| Matching | GET /jobs/match/{resume_id} |
| Profile | GET /profile/me |
| Skill gap | GET /jobs/skill-gap/{resume_id} |
| Learning | POST /learning/recommendations, GET /learning/items |
| ATS | POST /ats/analyze |
| Resume AI Lab | POST /resume-versions/generate, POST /resume-versions/preview |
| Approval/export | POST /resume-versions/{id}/approve, GET /resume-versions/{id}/export/{format} |
| Copilot | POST /copilot/chat |
| Applications | GET /applications/available-jobs, GET /applications |
| Recruiter | GET /recruiter/jobs, GET /recruiter/applications |

Use the running OpenAPI documentation for exact request schemas and authorization requirements.

## Product walkthrough

The eight application views intended for the screenshot gallery are:

| View | Demonstrated functionality |
| --- | --- |
| Landing page | Product introduction and role entry points |
| AI job matching | Ranked opportunities and semantic/skill scores |
| Skill gap analysis | Missing skills and learning recommendations |
| ATS analysis | Weighted resume-to-JD comparison |
| Personalized learning | Saved roadmap and progress |
| Resume AI Lab | Template selection, editing and PDF preview |
| Career Copilot | Grounded career guidance |
| Recruiter dashboard | Job management and blind review |

Screenshot image files are not yet committed; the gallery will be linked once the actual assets are uploaded.



## Visual workflow diagrams

These diagrams illustrate the logical workflows of CareerMatch AI rather than screenshots or deployment topology.

### 1. Complete platform journey

```mermaid
flowchart TD
    A[CareerMatch AI] --> B{Account role}
    B --> C[Candidate registration and login]
    B --> D[Invitation-based recruiter registration and login]
    C --> E[Profile and resume upload]
    E --> F[AI job matching]
    F --> G[Skill gap and learning roadmap]
    F --> H[ATS review and Resume AI Lab]
    E --> I[Career Copilot]
    H --> J[Review and approve tailored resume]
    D --> K[Create and publish job]
    K --> L[Candidate job discovery]
    J --> M[Review and submit application]
    L --> M
    M --> N[Recruiter application review]
    K --> O[Candidate ranking and blind review]
    O --> P[Shortlist]
    N --> Q[Application status updates]
    Q --> R[Candidate tracking]
```

### 2. AI matching pipeline

```mermaid
flowchart LR
    A[PDF or DOCX] --> B[Extract resume text]
    B --> C[spaCy and skill vocabulary]
    B --> D[Sentence-BERT embeddings]
    E[Adzuna job listings] --> F[Job text and skills]
    F --> G[Job embeddings]
    D --> H[FAISS semantic retrieval]
    G --> H
    C --> I[Skill compatibility]
    F --> I
    H --> J[70 percent semantic score]
    I --> K[30 percent skill score]
    J --> L[Hybrid ranking]
    K --> L
    L --> M[Ranked jobs and explanations]
```

### 3. Skill gap, ATS and learning

```mermaid
flowchart TD
    A[Resume skills] --> C[Compare detected skills]
    B[Job description] --> C
    C --> D[Matched skills]
    C --> E[Missing skills]
    E --> F[Relevant courses and certifications]
    F --> G[Save learning roadmap]
    G --> H[Track learning progress]
    A --> I[ATS-oriented review]
    B --> I
    I --> J[Required terms and keywords]
    I --> K[Preferred terms and section checks]
    J --> L[Weighted alignment estimate]
    K --> L
```

### 4. Evidence-grounded Resume AI Lab

```mermaid
flowchart TD
    A[Original resume and profile evidence] --> C[AI generation request]
    B[Target job description] --> C
    C --> D[OpenRouter provider]
    D --> E[Validate proposed claims]
    E --> F{Supported by evidence?}
    F -->|No| G[Reject or request confirmation]
    G --> H[Review supporting evidence]
    H --> E
    F -->|Yes| I[Candidate accepts or edits suggestions]
    I --> J[Resume Studio and nine templates]
    J --> K[Server-rendered PDF preview]
    K --> L{Approve named version?}
    L -->|No| J
    L -->|Yes| M[Approved resume version]
    M --> N[PDF or DOCX export]
    M --> O[Select for job application]
```

### 5. AI Career Copilot

```mermaid
flowchart LR
    A[Candidate question] --> B[Authenticated Copilot API]
    C[Own resume and profile] --> D[Grounded context]
    E[Saved matches and skill gaps] --> D
    D --> B
    B --> F[Configured AI provider]
    F --> G[Career guidance]
    G --> H[Conversation history]
```

### 6. Recruiter and application lifecycle

```mermaid
flowchart TD
    A[Administrator invitation] --> B[Recruiter registration]
    B --> C[Publish job posting]
    C --> D[Candidate searches and reads full posting]
    D --> E[Select original or approved resume]
    E --> F[Explicit application submission]
    F --> G[Owner-scoped recruiter review]
    C --> H[Candidate directory and hybrid ranking]
    H --> I{Blind review enabled?}
    I -->|Yes| J[Mask identifying details]
    I -->|No| K[Authorized candidate details]
    J --> L[Shortlist and review]
    K --> L
    G --> M[Update application status]
    M --> N[Candidate tracks application]
```

### 7. Authentication and authorization

```mermaid
sequenceDiagram
    actor U as User
    participant W as React frontend
    participant A as FastAPI
    participant P as PostgreSQL
    U->>W: Sign in
    W->>A: Submit credentials
    A->>P: Look up account
    P-->>A: Account and password hash
    A->>A: Verify Argon2 password
    A->>P: Establish revocable session
    A-->>W: HttpOnly session cookie
    W->>A: Protected request with cookie
    A->>P: Validate session and ownership
    A-->>W: Authorized response or rejection
    U->>W: Sign out
    W->>A: Logout request
    A->>P: Revoke session
    A-->>W: Clear session cookie
```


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

## Future Roadmap — AI Interview & Assessment Platform

The next development phase will extend CareerMatch AI into an integrated career preparation and recruitment assessment platform, inspired by AMCAT-style assessments. The following modules are planned, not currently implemented.

| Planned module | Proposed capabilities |
| --- | --- |
| AI Mock Interview Assistant | Role-specific technical, HR and behavioral interviews; adaptive follow-up questions; voice or text practice; personalized feedback |
| Coding Practice Arena | Programming challenges, difficulty levels, multiple languages, sample and hidden test cases, explanations and progress tracking |
| Aptitude Assessment | Quantitative aptitude, logical reasoning, verbal ability, timed practice and topic-wise performance |
| Recruiter Assessment Builder | Job-specific question banks, coding tests, configurable duration, scoring rubrics and assessment invitations |
| AI Interview Screening | Recruiter-assigned structured interviews, job-relevant questions, candidate consent, transcripts and evidence-based evaluation |
| Assessment Analytics | Topic-wise scores, coding correctness, interview feedback, improvement plans and recruiter review dashboards |
| Recruitment Pipeline | Shortlist, assign assessment, review results, schedule interviews and record human hiring decisions |

### Candidate practice workflow

```mermaid
flowchart TD
    A[Candidate practice dashboard] --> B{Choose practice mode}
    B --> C[AI mock interview]
    B --> D[Coding challenge]
    B --> E[Aptitude test]
    C --> F[Structured feedback]
    D --> G[Sandboxed code execution and test cases]
    E --> H[Topic-wise results]
    F --> I[Personalized improvement plan]
    G --> I
    H --> I
    I --> J[Practice again and track progress]
```

### Recruiter-driven assessment workflow

```mermaid
flowchart TD
    A[Publish job] --> B[Receive applications]
    B --> C[Recruiter shortlist]
    C --> D{Choose assessment}
    D --> E[AI structured interview]
    D --> F[Coding assessment]
    D --> G[Aptitude assessment]
    E --> H[Candidate completes assigned assessment]
    F --> H
    G --> H
    H --> I[Scores and evidence-based feedback]
    I --> J[Recruiter reviews results]
    J --> K{Human decision}
    K --> L[Next interview round]
    K --> M[Offer or other status update]
    L --> J
    M --> N[Candidate notification]
```

Planned assessment safeguards include isolated code execution with resource limits, accessible test alternatives, candidate consent, transparent job-related scoring, separation of practice and official results, and human review of consequential hiring decisions. AI feedback will support recruiters rather than automatically determine hiring outcomes.

---

<div align="center">

### 👨‍💻 Developed by Kunwar Dushyant Singh Chauhan (Bucky)

🎓 MCA Student | 🧠 AI/ML Enthusiast | 💻 Full-Stack Developer

`AI/ML · Python · Computer Vision · NLP · Full-Stack Development`

**🚀 Turning intelligent ideas into meaningful real-world solutions.**

[![GitHub](https://img.shields.io/badge/GitHub-%40dusssi-181717?style=for-the-badge&logo=github)](https://github.com/dusssi)

⭐ If you find CareerMatch AI useful, consider starring the repository.

</div>
