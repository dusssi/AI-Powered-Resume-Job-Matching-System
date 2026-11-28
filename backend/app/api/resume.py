import io
import logging
import uuid
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree

import pymupdf
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai.skill_extractor import extract_skills
from ..database.connection import get_db
from ..models.resume import Resume
from ..models.user import User
from ..services.auth import get_current_user_id, require_candidate
from ..services.resume_extraction import extract_resume_fields


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/resumes",
    tags=["Resumes"],
    dependencies=[Depends(require_candidate)],
)


# Resume files are stored under backend/uploads/resumes regardless
# of the current working directory.
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads" / "resumes"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Maximum accepted resume size: 5 MB.
MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024
MAX_DOCX_XML_SIZE_BYTES = 10 * 1024 * 1024
MAX_DOCX_ARCHIVE_ENTRIES = 256

PDF_MAGIC = b"%PDF-"
DOCX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def _extract_docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_DOCX_ARCHIVE_ENTRIES:
            raise ValueError("DOCX archive contains too many entries.")

        document_info = archive.getinfo("word/document.xml")
        if document_info.file_size > MAX_DOCX_XML_SIZE_BYTES:
            raise ValueError("DOCX document is too large to process.")

        with archive.open(document_info) as document_file:
            document_xml = document_file.read(MAX_DOCX_XML_SIZE_BYTES + 1)

    if len(document_xml) > MAX_DOCX_XML_SIZE_BYTES:
        raise ValueError("DOCX document is too large to process.")

    root = ElementTree.fromstring(document_xml)
    namespace = {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    }
    paragraphs = root.findall(".//w:p", namespace)
    return "\n".join(
        "".join(text.text or "" for text in paragraph.findall(".//w:t", namespace))
        for paragraph in paragraphs
    ).strip()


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

    original_filename = (
        Path(file.filename or "resume.pdf").name or "resume.pdf"
    )
    extension = Path(original_filename).suffix.lower()
    if file.content_type == "application/pdf":
        file_type = "pdf"
    elif extension == ".docx" and file.content_type in {
        DOCX_CONTENT_TYPE,
        "application/octet-stream",
        None,
    }:
        file_type = "docx"
    else:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX resume files are supported.",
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

    if file_type == "pdf" and not data.startswith(PDF_MAGIC):
        raise HTTPException(
            status_code=400,
            detail="The uploaded PDF is invalid or corrupt.",
        )

    # Never trust the client-supplied filename as a filesystem path.
    # The original name is kept only for display, while the stored
    # file receives a random name that cannot collide or traverse.
    file_path = UPLOAD_DIR / f"{uuid.uuid4().hex}.{file_type}"

    file_path.write_bytes(data)

    try:
        if file_type == "pdf":
            # Use in-memory bytes to avoid retaining native file handles
            # on Windows when the PDF is invalid.
            try:
                document = pymupdf.open(stream=data, filetype="pdf")
                try:
                    extracted_text = [
                        text
                        for page in document
                        if (text := page.get_text())
                    ]
                finally:
                    document.close()
                resume_text = "\n".join(extracted_text).strip()
            except Exception:
                logger.exception("Failed to read uploaded PDF %s", file_path.name)
                raise HTTPException(
                    status_code=400,
                    detail="The uploaded PDF is invalid or corrupt.",
                )
        else:
            try:
                resume_text = _extract_docx_text(data)
            except (
                ElementTree.ParseError,
                EOFError,
                KeyError,
                NotImplementedError,
                OSError,
                RuntimeError,
                ValueError,
                zipfile.BadZipFile,
                zipfile.LargeZipFile,
                zlib.error,
            ):
                logger.exception("Failed to read uploaded DOCX %s", file_path.name)
                raise HTTPException(
                    status_code=400,
                    detail="The uploaded DOCX is invalid or corrupt.",
                )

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
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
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
        "filename": resume.filename,
        "uploaded_at": resume.uploaded_at,
        "skills": resume.skills or [],
        "extracted_text": resume.extracted_text or "",
        "extraction": extract_resume_fields(resume.extracted_text or ""),
        "source": "uploaded_resume",
        "is_generated": False,
    }


@router.get("/{resume_id}/file")
def preview_uploaded_resume(
    resume_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    resume = db.scalar(
        select(Resume).where(
            Resume.id == resume_id,
            Resume.user_id == user_id,
        )
    )
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found for this user.")
    path = Path(resume.file_path).resolve()
    try:
        path.relative_to(UPLOAD_DIR.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Resume file not found.") from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Resume file is unavailable.")
    media_types = {
        ".pdf": "application/pdf",
        ".docx": DOCX_CONTENT_TYPE,
        ".doc": "application/msword",
        ".txt": "text/plain",
    }
    return FileResponse(
        path,
        media_type=media_types.get(path.suffix.lower(), "application/octet-stream"),
        filename=Path(resume.filename).name,
        content_disposition_type="inline",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
