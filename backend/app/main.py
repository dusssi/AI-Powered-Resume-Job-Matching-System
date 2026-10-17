from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database.connection import Base, engine
from .models import (
    User,
    Resume,
    Job,
    CandidateProfile,
    ProfileEducation,
    ProfileExperience,
    ProfileSkill,
    ProfileProject,
    ProfileCertification,
)
from .api.resume import router as resume_router
from .api.matching import router as matching_router
from .api.auth import router as auth_router
from .api.profile import router as profile_router
from .api.skill_gap import router as skill_gap_router
from .api.learning import router as learning_router


Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="AI-Powered Resume & Job Matching System",
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "ResumeMatch AI API is running"
    }


app.include_router(resume_router)
app.include_router(matching_router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(skill_gap_router)
app.include_router(learning_router)