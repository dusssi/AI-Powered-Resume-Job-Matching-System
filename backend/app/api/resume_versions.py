"""Owner-scoped, immutable resume snapshot API."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import Response as BinaryResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..database.connection import get_db
from ..models.resume import Resume
from ..models.resume_version import ResumeVersion
from ..models.user import User
from ..schemas.resume_version import ResumeVersionCreate, ResumeVersionOut
from ..schemas.resume_drafting import ResumeDraftPreviewOut, ResumeClaimCheckIn, ResumeClaimCheckOut
from ..services.resume_drafting import structure_source_text, validate_against_source
from ..services.resume_export import export_resume, validate_export
from ..services.auth import require_candidate

router = APIRouter(prefix="/resume-versions", tags=["Resume Versions"], dependencies=[Depends(require_candidate)])

def _owned_source(db: Session, user_id: int, resume_id: int) -> Resume:
    source = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))
    if source is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")
    return source

@router.get("", response_model=list[ResumeVersionOut])
def list_resume_versions(response: Response, source_resume_id: int, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    _owned_source(db, user.id, source_resume_id)
    return db.scalars(select(ResumeVersion).where(ResumeVersion.user_id == user.id, ResumeVersion.source_resume_id == source_resume_id).order_by(ResumeVersion.version_number.desc())).all()

@router.post("", response_model=ResumeVersionOut, status_code=status.HTTP_201_CREATED)
def create_resume_version(body: ResumeVersionCreate, response: Response, source_resume_id: int, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    _owned_source(db, user.id, source_resume_id)
    latest = db.scalar(select(func.max(ResumeVersion.version_number)).where(ResumeVersion.user_id == user.id, ResumeVersion.source_resume_id == source_resume_id))
    version = ResumeVersion(user_id=user.id, source_resume_id=source_resume_id, version_number=(latest or 0) + 1, variant_name=body.variant_name, content=body.content)
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


@router.get("/preview/{resume_id}", response_model=ResumeDraftPreviewOut)
def preview_source_grounded_draft(
    resume_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Structure the owner's extracted source into sections without rewriting."""
    response.headers["Cache-Control"] = "no-store"
    source = _owned_source(db, user.id, resume_id)
    return {
        "source_resume_id": source.id,
        "source_filename": source.filename,
        "sections": structure_source_text(source.extracted_text or ""),
        "generated_by": "deterministic_source_structuring",
        "generated_claims": False,
        "disclaimer": (
            "This preview only groups existing extracted text under recognized "
            "headings. It does not paraphrase, verify, or add resume claims."
        ),
    }


@router.post("/claim-check/{resume_id}", response_model=ResumeClaimCheckOut)
def check_draft_claims(
    resume_id: int,
    body: ResumeClaimCheckIn,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Compare draft statements with source text as a review aid, not proof."""
    response.headers["Cache-Control"] = "no-store"
    source = _owned_source(db, user.id, resume_id)
    return validate_against_source(source.extracted_text or "", body.text)


@router.get("/{version_id}/export/{export_format}")
def export_saved_resume_version(
    version_id: int,
    export_format: str,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Export only an explicitly saved, owner-scoped resume snapshot."""
    if export_format not in {"pdf", "docx"}:
        raise HTTPException(status_code=404, detail="Export format not found.")
    version = db.scalar(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.user_id == user.id,
        )
    )
    if version is None:
        raise HTTPException(status_code=404, detail="Saved resume version not found.")
    _owned_source(db, user.id, version.source_resume_id)
    try:
        payload, media_type, filename = export_resume(version, export_format)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return BinaryResponse(
        content=payload,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{version_id}/quality")
def review_saved_resume_export_quality(
    version_id: int,
    response: Response,
    export_format: str = "pdf",
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Return owner-scoped export diagnostics without downloading the file."""
    response.headers["Cache-Control"] = "no-store"
    if export_format not in {"pdf", "docx"}:
        raise HTTPException(status_code=404, detail="Export format not found.")
    version = db.scalar(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.user_id == user.id,
        )
    )
    if version is None:
        raise HTTPException(status_code=404, detail="Saved resume version not found.")
    _owned_source(db, user.id, version.source_resume_id)
    try:
        payload, _, _ = export_resume(version, export_format)
        report = validate_export(
            payload,
            (version.content or {}).get("resume_text", ""),
            export_format,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "version_id": version.id,
        "version_number": version.version_number,
        "variant_name": version.variant_name,
        "export_format": export_format,
        "report": report,
        "human_review_required": True,
        "disclaimer": (
            "Automated checks assess text preservation and measurable rendering "
            "signals only. They do not verify factual accuracy, visual quality, "
            "or suitability. Review the downloaded document before use."
        ),
    }
