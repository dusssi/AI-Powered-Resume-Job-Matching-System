import logging
import uuid
from pathlib import Path

import pymupdf
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai.skill_extractor import extract_skills
from ..database.connection import get_db
from ..models.resume import Resume
from ..models.user import User
from ..services.auth import get_current_user_id, require_candidate


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/resumes",
    tags=["Resumes"],
)


# Resume files are stored under backend/uploads/resumes regardless
# of the current working directory.
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads" / "resumes"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Maximum accepted resume size: 5 MB.
MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024

PDF_MAGIC = b"%PDF-"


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

    # Validate declared file type
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF resume files are supported.",
        )

    # Read the upload with a hard size cap before writing
    # anything to disk.
    data = await file.read(MAX_UPLOAD_SIZE_BYTES + 1)

    if len(data) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail=(
                "Resume file is too large. "
                "The maximum allowed size is 5 MB."
            ),
        )

    # Validate the actual file signature. The declared MIME type
    # can be spoofed, so the raw bytes must start with %PDF-.
    if not data.startswith(PDF_MAGIC):
        raise HTTPException(
            status_code=400,
            detail="Only PDF resume files are supported.",
        )

    # Never trust the client-supplied filename as a filesystem path.
    # The original name is kept only for display, while the stored
    # file receives a random name that cannot collide or traverse.
    original_filename = (
        Path(file.filename or "resume.pdf").name or "resume.pdf"
    )
    file_path = UPLOAD_DIR / f"{uuid.uuid4().hex}.pdf"

    file_path.write_bytes(data)

    try:
        # Extract text using PyMuPDF from in-memory bytes to avoid
        # retaining a native file handle on Windows for corrupt PDFs.
        try:
            document = pymupdf.open(stream=data, filetype="pdf")

            try:
                extracted_text = []

                for page in document:
                    text = page.get_text()

                    if text:
                        extracted_text.append(text)
            finally:
                document.close()
        except Exception:
            logger.exception(
                "Failed to read uploaded PDF %s",
                file_path.name,
            )

            raise HTTPException(
                status_code=400,
                detail="The uploaded PDF is invalid or corrupt.",
            )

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
            filename=original_filename,
            file_path=str(file_path),
            extracted_text=resume_text,
            skills=skills,
        )

        db.add(resume)
        db.commit()
        db.refresh(resume)

    except HTTPException:
        # Expected client-facing failure: remove the saved file.
        # No database record is created for failed uploads.
        # Guard cleanup so PermissionError on Windows (handle still open)
        # cannot mask the intended 400 response.
        try:
            file_path.unlink(missing_ok=True)
        except PermissionError:
            logger.exception(
                "Failed to delete rejected resume file %s after expected error",
                file_path.name,
            )
        raise

    except Exception:
        # Unexpected failure: remove the saved file, roll back the
        # session, log details server-side, and return a safe error.
        # Guard cleanup so it cannot replace the intended 500 handling.
        try:
            file_path.unlink(missing_ok=True)
        except PermissionError:
            logger.exception(
                "Failed to delete resume file %s after unexpected error",
                file_path.name,
            )
        db.rollback()

        logger.exception(
            "Resume upload failed for user %s",
            user_id,
        )

        raise HTTPException(
            status_code=500,
            detail="An unexpected server error occurred. Please try again later.",
        )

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


@router.get("/{resume_id}/review")
def get_resume_review(
    resume_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Return the authenticated candidate's extracted source for factual review.

    This endpoint intentionally returns source text, not an AI-generated
    rewrite. The owner check is part of the database query and the response
    is never cacheable because resume text can contain personal information.
    """
    response.headers["Cache-Control"] = "no-store"
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == user.id,
        )
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found for this user.",
        )

    return {
        "resume_id": resume.id,
        "filename": resume.filename,
        "uploaded_at": resume.uploaded_at,
        "skills": resume.skills or [],
        "extracted_text": resume.extracted_text or "",
        "source": "uploaded_resume",
        "is_generated": False,
    }
