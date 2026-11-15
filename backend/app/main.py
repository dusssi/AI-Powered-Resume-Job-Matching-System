import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database.connection import Base, engine
from .models import (User, Resume, ResumeVersion, Job, CandidateProfile, ProfileEducation, ProfileExperience, ProfileSkill, ProfileProject, ProfileCertification, MatchedJob, JobPosting, Shortlist, LearningItem, Application)
from .api.resume import router as resume_router
from .api.matching import router as matching_router
from .api.auth import router as auth_router
from .api.profile import router as profile_router
from .api.skill_gap import router as skill_gap_router
from .api.learning import router as learning_router
from .api.learning_progress import router as learning_progress_router
from .api.recruiter import router as recruiter_router
from .api.career_copilot import router as career_copilot_router
from .api.ats import router as ats_router
from .api.resume_versions import router as resume_versions_router
from .api.applications import router as applications_router, recruiter_router as recruiter_applications_router

logger = logging.getLogger(__name__)
if engine.dialect.name == "sqlite" or os.getenv("AUTO_CREATE_SCHEMA", "").lower() == "true":
    Base.metadata.create_all(bind=engine)
else:
    logger.warning(
        "PostgreSQL schema auto-creation is disabled; apply reviewed migrations "
        "before using newly added database-backed features."
    )

app = FastAPI(title="AI-Powered Resume & Job Matching System", version="1.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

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
app.include_router(career_copilot_router)
app.include_router(ats_router)
app.include_router(resume_versions_router)
app.include_router(applications_router)
app.include_router(recruiter_applications_router)
