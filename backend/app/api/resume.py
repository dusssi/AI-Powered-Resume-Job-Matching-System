from pathlib import Path

import pymupdf
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai.skill_extractor import extract_skills
from ..database.connection import get_db
from ..models.resume import Resume
from ..models.user import User
from ..services.auth import get_current_user_id


router = APIRouter(
    prefix="/resumes",
    tags=["Resumes"],
)


UPLOAD_DIR = Path("backend/uploads/resumes")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    # Verify authenticated user exists
    user = db.scalar(
        select(User).where(User.id == user_id)
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Authenticated user not found.",
        )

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

    if not resume_text:
        raise HTTPException(
            status_code=400,
            detail="Could not extract text from the uploaded resume.",
        )

    # Extract technical skills
    skills = extract_skills(resume_text)

    # Store resume for authenticated user
    resume = Resume(
        user_id=user_id,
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
        "user_id": resume.user_id,
        "filename": resume.filename,
        "extracted_characters": len(resume_text),
        "skills_found": len(skills),
        "skills": skills,
    }


@router.get("/my")
def get_my_resumes(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    Get all resumes belonging to the authenticated user.
    """

    resumes = db.scalars(
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(Resume.uploaded_at.desc())
    ).all()

    return {
        "user_id": user_id,
        "results_count": len(resumes),
        "resumes": [
            {
                "resume_id": resume.id,
                "filename": resume.filename,
                "skills": resume.skills or [],
                "extracted_characters": len(
                    resume.extracted_text or ""
                ),
                "uploaded_at": resume.uploaded_at,
            }
            for resume in resumes
        ],
    }


@router.get("/{resume_id}")
def get_resume(
    resume_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """
    Get a resume only if it belongs to the authenticated user.
    """

    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == user_id,
        )
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found for this user.",
        )

    return {
        "resume_id": resume.id,
        "user_id": resume.user_id,
        "filename": resume.filename,
        "skills": resume.skills or [],
        "extracted_characters": len(
            resume.extracted_text or ""
        ),
        "uploaded_at": resume.uploaded_at,
    }