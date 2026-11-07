from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import cors_allowed_origins
from .database.connection import Base, engine
from .models import (User, Resume, Job, CandidateProfile, ProfileEducation, ProfileExperience, ProfileSkill, ProfileProject, ProfileCertification, MatchedJob, JobPosting, Shortlist, LearningItem, CopilotConversation, CopilotMessage)
from .api.resume import router as resume_router
from .api.matching import router as matching_router
from .api.auth import router as auth_router
from .api.auth_supabase import router as supabase_auth_router
from .api.profile import router as profile_router
from .api.skill_gap import router as skill_gap_router
from .api.learning import router as learning_router
from .api.learning_progress import router as learning_progress_router
from .api.recruiter import router as recruiter_router
from .api.copilot import router as copilot_router
from .api.ats import router as ats_router
from .api.resume_versions import router as resume_versions_router
from .api.applications import candidate_router as applications_router
from .api.applications import recruiter_router as recruiter_applications_router

# Validate deployment origins before the current startup DDL hook can run.
CORS_ORIGINS = cors_allowed_origins()

# create_all does not alter existing tables. Apply backend/migrations/20261024_supabase_auth.sql
# before deployment to add the identity mapping to an existing database.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI-Powered Resume & Job Matching System", version="1.1.0")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.get("/")
def root():
    return {"message": "ResumeMatch AI API is running"}

app.include_router(resume_router)
app.include_router(matching_router)
app.include_router(auth_router)
app.include_router(supabase_auth_router)
app.include_router(profile_router)
app.include_router(skill_gap_router)
app.include_router(learning_router)
app.include_router(learning_progress_router)
app.include_router(recruiter_router)
app.include_router(copilot_router)
app.include_router(ats_router)
app.include_router(resume_versions_router)
app.include_router(applications_router)
app.include_router(recruiter_applications_router)
