import logging
import uuid
from pathlib import Path

import pymupdf
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import (
    MAX_RESUME_EXTRACTED_CHARS,
    MAX_RESUME_OCR_PAGES,
    MAX_RESUME_PAGES,
    MAX_RESUME_UPLOAD_BYTES,
)
from ..database.connection import get_db
from ..models.resume import Resume
from ..models.user import User
from ..services.auth import get_current_user, get_current_user_id
from ..services.rate_limit import limit_resume_upload_id
from ..services.resume_evidence import persist_resume_evidence


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/resumes",
    tags=["Resumes"],
)


# Resume files are stored under backend/uploads/resumes regardless
# of the current working directory.
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads" / "resumes"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Preserve the 5 MiB default while allowing bounded deployment tuning.
MAX_UPLOAD_SIZE_BYTES = MAX_RESUME_UPLOAD_BYTES

PDF_MAGIC = b"%PDF-"


def _page_has_raster_content(page) -> bool:
    """Detect scanned image blocks even when the PDF image resource list is incomplete."""
    try:
        if page.get_images(full=True):
            return True
        # Text blocks use type 0; raster image blocks use type 1. This fallback
        # also catches image-backed pages that are not exposed by get_images().
        if any(
            len(block) > 6 and block[6] == 1
            for block in page.get_text("blocks")
        ):
            return True
        # Some scanned PDFs expose the image through a page content stream
        # without returning it in the image-resource or text-block lists.
        if page.get_contents():
            return True
        return bool(page.get_drawings())
    except Exception:
        return False


def _extract_resume_pages(data: bytes, filename: str) -> list[tuple[int, str]]:
    """Extract bounded text from a PDF, keeping parser errors non-sensitive."""

    try:
        document = pymupdf.open(stream=data, filetype="pdf")
        try:
            if getattr(document, "needs_pass", False):
                raise HTTPException(
                    status_code=400,
                    detail="Password-protected resume PDFs are not supported.",
                )
            if document.page_count > MAX_RESUME_PAGES:
                raise HTTPException(
                    status_code=413,
                    detail=f"Resume PDF exceeds the {MAX_RESUME_PAGES}-page limit.",
                )

            extracted_text: list[tuple[int, str]] = []
            extracted_characters = 0
            ocr_pages = 0
            for index, page in enumerate(document, start=1):
                text = page.get_text("text")
                if len((text or "").strip()) < 20 and _page_has_raster_content(page):
                    ocr_pages += 1
                    if ocr_pages > MAX_RESUME_OCR_PAGES:
                        raise HTTPException(
                            status_code=413,
                            detail=f"Resume PDF exceeds the {MAX_RESUME_OCR_PAGES}-page OCR limit.",
                        )
                    try:
                        text_page = page.get_textpage_ocr(language="eng", dpi=180, full=True)
                        text = page.get_text("text", textpage=text_page)
                    except Exception as exc:
                        logger.info("OCR unavailable or failed for resume page %s", index)
                        raise HTTPException(
                            status_code=422,
                            detail=(
                                "This PDF contains scanned pages that could not be read. "
                                "OCR may be unavailable on this server; upload a text-based PDF or contact support."
                            ),
                        ) from exc
                if not text:
                    continue
                extracted_characters += len(text)
                if extracted_characters > MAX_RESUME_EXTRACTED_CHARS:
                    raise HTTPException(
                        status_code=413,
                        detail="Resume PDF contains too much extractable text.",
                    )
                extracted_text.append((index, text))
        finally:
            document.close()
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to read uploaded PDF %s", filename)
        raise HTTPException(
            status_code=400,
            detail="The uploaded PDF is invalid or corrupt.",
        ) from exc

    resume_text = "\n".join(text for _page, text in extracted_text).strip()
    if not resume_text:
        raise HTTPException(
            status_code=400,
            detail="Could not extract text from the uploaded resume.",
        )
    return extracted_text


def _extract_resume_text(data: bytes, filename: str) -> str:
    """Compatibility helper returning bounded text from the PDF."""
    return "\n".join(text for _page, text in _extract_resume_pages(data, filename)).strip()


@router.post("/upload", dependencies=[Depends(limit_resume_upload_id)])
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
                f"The maximum allowed size is {MAX_UPLOAD_SIZE_BYTES / (1024 * 1024):g} MB."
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

    try:
        file_path.write_bytes(data)
        # Parse from in-memory bytes and enforce page/text limits before NLP.
        resume_pages = _extract_resume_pages(data, file_path.name)
        resume_text = "\n".join(text for _page, text in resume_pages).strip()

        # Load the NLP stack only when an upload reaches skill extraction.
        from ..ai.skill_extractor import extract_skills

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
        db.flush()
        persist_resume_evidence(db, resume, resume_pages)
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
        "review_url": f"/resumes/{resume.id}/facts",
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
