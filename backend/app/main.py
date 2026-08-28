from fastapi import FastAPI

from .database.connection import Base, engine
from .models import User, Resume, Job
from .api.resume import router as resume_router
from .api.matching import router as matching_router


Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="AI-Powered Resume & Job Matching System",
    version="1.0.0",
)


@app.get("/")
def root():
    return {
        "message": "ResumeMatch AI API is running"
    }


app.include_router(resume_router)
app.include_router(matching_router)