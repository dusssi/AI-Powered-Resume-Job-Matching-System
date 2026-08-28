from pathlib import Path

import pymupdf
from fastapi import APIRouter, File, HTTPException, UploadFile

from ..ai.skill_extractor import extract_skills
from ..database.connection import SessionLocal
from ..models.resume import Resume

router = APIRouter(
    prefix="/resumes",
    tags=["Resumes"],
)

UPLOAD_DIR = Path("backend/uploads/resumes")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/upload")
async def upload_resume(file: UploadFile = File(...)):
    # Validate file type
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF resume files are supported.",
        )

    # Save uploaded PDF
    file_path = UPLOAD_DIR / file.filename

    with file_path.open("wb") as buffer:
        buffer.write(await file.read())

    # Extract text using PyMuPDF
    document = pymupdf.open(file_path)

    extracted_text = []

    for page in document:
        text = page.get_text()
        if text:
            extracted_text.append(text)

    document.close()

    resume_text = "\n".join(extracted_text).strip()

    # Extract technical skills
    skills = extract_skills(resume_text)

    # Store resume information in PostgreSQL
    db = SessionLocal()

    try:
        resume = Resume(
            user_id=1,
            filename=file.filename,
            file_path=str(file_path),
            extracted_text=resume_text,
            skills=skills,
        )

        db.add(resume)
        db.commit()
        db.refresh(resume)

        return {
            "message": "Resume uploaded and processed successfully",
            "resume_id": resume.id,
            "filename": resume.filename,
            "extracted_characters": len(resume_text),
            "skills_found": len(skills),
            "skills": skills,
        }

    finally:
        db.close()