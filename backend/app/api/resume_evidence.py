"""Owner-scoped APIs for extracting, reviewing and resolving resume evidence."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.profile import CandidateProfile
from ..models.resume import Resume
from ..models.resume_evidence import ResumeConflict, ResumeFact
from ..models.user import User
from ..schemas.resume_evidence import ResumeConflictResolutionIn, ResumeFactReviewIn
from ..services.auth import require_candidate
from ..services.resume_evidence import persist_resume_evidence


router = APIRouter(prefix="/resumes", tags=["Resume Evidence"], dependencies=[Depends(require_candidate)])


def _owned_resume(db: Session, user_id: int, resume_id: int) -> Resume:
    resume = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return resume


def _ensure_extracted(db: Session, resume: Resume) -> None:
    existing = db.scalar(select(func.count(ResumeFact.id)).where(
        ResumeFact.source_resume_id == resume.id,
        ResumeFact.user_id == resume.user_id,
    ))
    if existing:
        return
    # Older stored resumes do not retain per-page boundaries. Keep their page
    # reference unknown instead of pretending all text came from page one.
    pages = [(None, resume.extracted_text or "")]
    persist_resume_evidence(db, resume, pages)
    db.commit()


def _fact_out(fact: ResumeFact) -> dict:
    return {
        "id": fact.id,
        "source_resume_id": fact.source_resume_id,
        "category": fact.category,
        "field_name": fact.field_name,
        "extracted_value": fact.extracted_value,
        "effective_value": fact.corrected_value if fact.review_status == "corrected" else fact.extracted_value,
        "page_number": fact.page_number,
        "evidence_excerpt": fact.evidence_excerpt,
        "extraction_status": fact.extraction_status,
        "extraction_method": fact.extraction_method,
        "confidence": fact.confidence,
        "confidence_label": "unknown; extraction is not factual verification" if fact.confidence is None else None,
        "review_status": fact.review_status,
        "corrected_value": fact.corrected_value,
        "review_note": fact.review_note,
        "revision": fact.revision,
        "reviewed_at": fact.reviewed_at,
    }


def _conflict_out(conflict: ResumeConflict) -> dict:
    return {
        "id": conflict.id,
        "source_resume_id": conflict.source_resume_id,
        "conflict_type": conflict.conflict_type,
        "title": conflict.title,
        "competing_values": conflict.competing_values,
        "resolution_status": conflict.resolution_status,
        "resolution": conflict.resolution,
        "revision": conflict.revision,
    }


def _review_payload(db: Session, resume: Resume) -> dict:
    _ensure_extracted(db, resume)
    facts = list(db.scalars(select(ResumeFact).where(
        ResumeFact.source_resume_id == resume.id,
        ResumeFact.user_id == resume.user_id,
    ).order_by(ResumeFact.id)))
    conflicts = list(db.scalars(select(ResumeConflict).where(
        ResumeConflict.source_resume_id == resume.id,
        ResumeConflict.user_id == resume.user_id,
    ).order_by(ResumeConflict.id)))
    unreviewed = sum(f.review_status == "unreviewed" for f in facts)
    resolved = sum(c.resolution_status == "resolved" for c in conflicts)
    unresolved = len(conflicts) - resolved
    text_length = len(resume.extracted_text or "")
    sparse = text_length < 120 or len(facts) < 2
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == resume.user_id))
    return {
        "resume_id": resume.id,
        "filename": resume.filename,
        "source_quality": "sparse_or_unstructured" if sparse else "review_required",
        "source_quality_message": (
            "Little structured text was detected. Review the original PDF and add or correct facts manually."
            if sparse else "Pattern extraction is a starting point; confirm each value against the original PDF."
        ),
        "profile_comparison_available": profile is not None,
        "facts": [_fact_out(f) for f in facts],
        "conflicts": [_conflict_out(c) for c in conflicts],
        "review_status": {
            "total_facts": len(facts),
            "unreviewed_facts": unreviewed,
            "reviewed_facts": len(facts) - unreviewed,
            "total_conflicts": len(conflicts),
            "unresolved_conflicts": unresolved,
            "resolved_conflicts": resolved,
            "complete": unreviewed == 0 and unresolved == 0 and bool(facts),
        },
    }


@router.get("/{resume_id}/facts")
def get_resume_facts(
    resume_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    resume = _owned_resume(db, user.id, resume_id)
    return _review_payload(db, resume)


@router.post("/{resume_id}/facts/extract")
def retry_resume_extraction(
    resume_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Idempotently create any missing deterministic facts for legacy uploads."""
    response.headers["Cache-Control"] = "no-store"
    resume = _owned_resume(db, user.id, resume_id)
    persist_resume_evidence(db, resume, [(None, resume.extracted_text or "")])
    db.commit()
    return _review_payload(db, resume)


@router.patch("/facts/{fact_id}")
def review_resume_fact(
    fact_id: int,
    payload: ResumeFactReviewIn,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    fact = db.scalar(select(ResumeFact).where(
        ResumeFact.id == fact_id,
        ResumeFact.user_id == user.id,
    ).with_for_update())
    if fact is None:
        raise HTTPException(status_code=404, detail="Resume fact not found.")
    if fact.revision != payload.expected_revision:
        raise HTTPException(status_code=409, detail="This fact changed in another session. Reload before saving.")
    if payload.action == "confirm" and fact.extraction_status == "evidence_missing":
        raise HTTPException(status_code=422, detail="This fact has no usable source excerpt. Correct it or mark it uncertain instead of confirming it.")
    fact.review_status = {
        "confirm": "confirmed", "correct": "corrected",
        "reject": "rejected", "uncertain": "uncertain",
    }[payload.action]
    fact.corrected_value = payload.corrected_value if payload.action == "correct" else None
    fact.review_note = payload.note
    fact.revision += 1
    fact.reviewed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(fact)
    return _fact_out(fact)


@router.post("/{resume_id}/conflicts/{conflict_id}/resolve")
def resolve_resume_conflict(
    resume_id: int,
    conflict_id: int,
    payload: ResumeConflictResolutionIn,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    resume = _owned_resume(db, user.id, resume_id)
    conflict = db.scalar(select(ResumeConflict).where(
        ResumeConflict.id == conflict_id,
        ResumeConflict.source_resume_id == resume.id,
        ResumeConflict.user_id == user.id,
    ).with_for_update())
    if conflict is None:
        raise HTTPException(status_code=404, detail="Resume conflict not found.")
    if conflict.revision != payload.expected_revision:
        raise HTTPException(status_code=409, detail="This conflict changed in another session. Reload before saving.")
    if conflict.resolution_status == "resolved":
        raise HTTPException(status_code=409, detail="This conflict is already resolved. Reload its current state.")
    if payload.action == "retain_value":
        index = payload.selected_value_index
        if index is None or index >= len(conflict.competing_values):
            raise HTTPException(status_code=422, detail="Choose one of the listed values.")
        selected = conflict.competing_values[index]
        # Do not apply a selected profile value back to the profile. Record
        # only the candidate's resolution choice for this resume review.
        resolution = {"action": "retain_value", "selected_value_index": index,
                      "selected_value": selected, "note": payload.note}
    elif payload.action == "correct":
        resolution = {"action": "correct", "corrected_value": payload.corrected_value,
                      "note": payload.note}
    else:
        resolution = {"action": "leave_unresolved", "note": payload.note}
    conflict.resolution = resolution
    conflict.resolution_status = "resolved" if payload.action != "leave_unresolved" else "unresolved"
    conflict.revision += 1
    db.commit()
    db.refresh(conflict)
    return _conflict_out(conflict)
