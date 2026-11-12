from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import cors_allowed_origins
from .api.resume import router as resume_router
from .api.matching import router as matching_router
from .api.auth import router as auth_router
from .api.profile import router as profile_router
from .api.skill_gap import router as skill_gap_router
from .api.learning import router as learning_router
from .api.learning_progress import router as learning_progress_router
from .api.recruiter import router as recruiter_router
from .api.copilot import router as copilot_router
from .api.ats import router as ats_router
from .api.resume_versions import router as resume_versions_router
from .api.resume_evidence import router as resume_evidence_router
from .api.applications import candidate_router as applications_router
from .api.applications import recruiter_router as recruiter_applications_router
from .api.greenhouse import router as greenhouse_router

# Validate deployment origins before the application starts.
CORS_ORIGINS = cors_allowed_origins()

app = FastAPI(title="AI-Powered Resume & Job Matching System", version="1.1.0")
app.add_middleware(\n    CORSMiddleware,\n    allow_origins=CORS_ORIGINS,\n    allow_credentials=False,\n    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],\n    allow_headers=["Authorization", "Content-Type", "Accept"],\n)

@app.get("/")
def root():
    return {"message": "ResumeMatch AI API is running"}

app.include_router(resume_router)
app.include_router(matching_router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(skill_gap_router)
app.include_router(learning_router)
app.include_router(learning_progress_router)
app.include_router(recruiter_router)
app.include_router(copilot_router)
app.include_router(ats_router)
app.include_router(resume_versions_router)
app.include_router(resume_evidence_router)
app.include_router(applications_router)
app.include_router(recruiter_applications_router)
app.include_router(greenhouse_router)
