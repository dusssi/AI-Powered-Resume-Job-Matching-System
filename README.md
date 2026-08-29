AI-Powered Resume & Job Matching System
An AI-powered recruitment application that analyzes resumes, extracts
technical skills, searches live job listings, and ranks jobs using
semantic similarity and skill compatibility.
Current Status
MVP Core Flow: Working
``` text
Resume PDF
   ↓
Text Extraction (PyMuPDF)
   ↓
Technical Skill Extraction (spaCy + Skill Vocabulary)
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
```
Features
PDF resume upload
Resume text extraction using PyMuPDF
Technical skill extraction using spaCy and a controlled vocabulary
Role-oriented job query generation
Live job search through Adzuna
Sentence-BERT semantic embeddings
FAISS vector similarity search
Hybrid job matching
Skill compatibility scoring
React dashboard for resume analysis
Live matched-job cards with:
Semantic Match
Skill Match
Hybrid Match
Matched Skills
Job location
External job link
Matching Method
The current hybrid score uses:
``` text
Hybrid Score = 0.70 × Semantic Score + 0.30 × Skill Score
```
This combines contextual similarity from Sentence-BERT with explicit
technical skill compatibility.
Example
For a machine-learning-oriented resume, the system can generate:
``` text
Search role: Machine Learning Engineer
```
and return live jobs such as:
``` text
Machine Learning Engineer
LMES Academy
Chennai, Tamil Nadu
Hybrid Match: 47%
```
Technology Stack
Backend
Python
FastAPI
SQLAlchemy
PostgreSQL
PyMuPDF
spaCy
Sentence-Transformers
FAISS
NumPy
Adzuna Jobs API
Frontend
React
Vite
React Router
Tailwind CSS
Development
Git / GitHub
Python virtual environment
Docker Compose
Project Structure
``` text
AI-Powered-Resume-Job-Matching-System/
│
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   ├── api/
│   │   ├── database/
│   │   ├── jobs/
│   │   ├── models/
│   │   └── main.py
│   │
│   └── .venv/
│
├── database/
├── datasets/
├── docs/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── routes.jsx
│   └── package.json
│
├── tests/
├── .env
├── docker-compose.yml
└── README.md
```
API Endpoints
Root
``` http
GET /
```
Upload Resume
``` http
POST /resumes/upload
```
Currently accepts PDF resumes.
Resume Details
``` http
GET /resumes/{resume_id}
```
Returns resume metadata and extracted skills.
Match Jobs
``` http
GET /jobs/match/{resume_id}?top_k=5
```
Returns the top live job matches for a resume.
Running the Backend
From the project root:
``` powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-System
.ackend\.venv\Scripts\Activate.ps1
python -m uvicorn backend.app.main:app --reload
```
Backend:
``` text
http://127.0.0.1:8000
```
Swagger documentation:
``` text
http://127.0.0.1:8000/docs
```
Running the Frontend
Open a second terminal:
``` powershell
cd E:\Projects\AI-Powered-Resume-Job-Matching-Systemrontend
npm run dev
```
Frontend:
``` text
http://localhost:5173
```
Frontend Flow
``` text
Home
 ↓
Upload Resume
 ↓
PDF Upload
 ↓
Resume Processing
 ↓
Automatic Dashboard Redirect
 ↓
Resume Analysis
 ↓
Live Job Matches
```
Git
The project currently uses the `develop` branch.
``` powershell
git status
git add .
git commit -m "your message"
git push -u origin develop
```
Current MVP Notes
Authentication UI exists, but real backend authentication is not yet
connected.
Resume uploads are currently associated with the default candidate
user in the backend.
PDF is currently the supported resume format.
Job data is fetched live rather than relying only on a static
dataset.
Hugging Face may display an unauthenticated-request warning when
loading/downloading model resources.
Next Development Tasks
Planned work for the next session:
Connect Register page to PostgreSQL.
Implement real user authentication.
Connect Login page to backend authentication.
Associate uploaded resumes with the logged-in user.
Improve dashboard resume history.
Handle `/dashboard` without a `resume_id` gracefully.
Improve job-skill extraction and matching quality.
Add better error/loading states.
Add tests for APIs and matching logic.
Polish the UI for final project presentation.
License
This project is currently under development.