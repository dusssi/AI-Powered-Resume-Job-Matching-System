import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database.connection import Base, engine
from .database.startup import validate_schema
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
if engine.dialect.name == "sqlite":
    # Test and local SQLite databases are always built from metadata.
    Base.metadata.create_all(bind=engine)
elif os.getenv("AUTO_CREATE_SCHEMA", "").lower() == "true":
    # Development-only escape hatch for a throwaway PostgreSQL database.
    Base.metadata.create_all(bind=engine)
    logger.warning(
        "AUTO_CREATE_SCHEMA=true bypasses migrations; never use this in production."
    )
else:
    logger.info(
        "PostgreSQL schema management is migration-only "
        "(python -m backend.scripts.migrate --apply)."
    )
    # Fail fast with an actionable message instead of a 500 on the first request.
    validate_schema(engine)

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
