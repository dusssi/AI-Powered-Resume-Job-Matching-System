"""Candidate-owned, job-specific resume versions and approval actions."""

from datetime import datetime
import re

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import Response as BinaryResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.resume_version import ResumeVersion
from ..models.user import User
from ..schemas.resume_version import (
    ResumeDraftRequest,
    ResumeVersionApprovalIn,
    ResumeVersionCreate,
    ResumeVersionOut,
)
from ..services.auth import require_candidate
from ..services.resume_tailoring import validate_draft_statements
from ..services.resume_export import (
    export_resume,
    inspect_export_layout,
    render_export_diagnostics,
)
from ..services.resume_workflow import (
    build_analysis,
    build_draft,
    get_candidate_profile_data,
    get_job_target,
    get_owned_resume,
)


router = APIRouter(
    prefix="/resume-versions",
    tags=["Resume Versions"],
    dependencies=[Depends(require_candidate)],
)


def _load_inputs(
    db: Session,
    user_id: int,
    source_resume_id: int,
    external_job_id=None,
    job_posting_id=None,
    target_mode=None,
    target_role=None,
    job_description=None,
):
    resume = get_owned_resume(db, user_id, source_resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")
    job = get_job_target(
        db,
        user_id=user_id,
        source_resume_id=resume.id,
        external_job_id=external_job_id,
        job_posting_id=job_posting_id,
        target_mode=target_mode,
        target_role=target_role,
        job_description=job_description,
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Selected job not found.")
    if len(job["description"]) > 100_000:
        raise HTTPException(status_code=413, detail="Job description is too large to analyze.")
    if len(resume.extracted_text or "") > 1_000_000:
        raise HTTPException(status_code=413, detail="Resume text is too large to tailor.")
    profile = get_candidate_profile_data(db, user_id)
    return resume, job, profile


@router.post("/preview")
def preview_job_specific_resume(
    payload: ResumeDraftRequest,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Generate an unpersisted source-only draft and deterministic comparison."""

    response.headers["Cache-Control"] = "no-store"
    resume, job, profile = _load_inputs(
        db,
        user.id,
        payload.source_resume_id,
        payload.external_job_id,
        payload.job_posting_id,
        payload.target_mode,
        payload.target_role,
        payload.job_description,
    )
    return {
        **build_draft(resume, profile, job),
        "analysis": build_analysis(resume, profile, job),
    }


def _generated_evidence(draft: dict) -> list[dict]:
    return [
        evidence
        for section in draft["sections"]
        for item in section["items"]
        for evidence in item["evidence"]
    ]


def _evidence_for_text(text: str, evidence_sources: list[dict]) -> list[dict]:
    normalized = " ".join(text.split()).casefold()
    tokens = {word.casefold() for word in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", text) if len(word) > 2}
    matched = []
    for source in evidence_sources:
        excerpt = " ".join(str(source.get("excerpt", "")).split()).casefold()
        source_tokens = {word.casefold() for word in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", excerpt)}
        overlap = len(tokens & source_tokens) / len(tokens) if tokens else 0.0
        if normalized and normalized in excerpt or overlap >= 0.35:
            matched.append(source)
    return matched


def _validated_content(submitted_sections: list, generated_draft: dict) -> tuple[dict, dict]:
    source_sections = generated_draft["sections"]
    allowed_headings = {section["heading"] for section in source_sections}
    evidence_sources = _generated_evidence(generated_draft)
    flat_statements = [
        {"text": item.text}
        for section in submitted_sections
        for item in section.items
    ]
    validation = validate_draft_statements(flat_statements, evidence_sources)
    statuses = iter(validation["statements"])
    output_sections = []
    seen_headings = set()
    total_characters = 0
    total_items = 0
    for section in submitted_sections:
        if section.heading not in allowed_headings:
            raise HTTPException(status_code=422, detail="Resume section headings must come from the source draft.")
        if section.heading in seen_headings:
            raise HTTPException(status_code=422, detail="Resume section headings cannot be duplicated.")
        seen_headings.add(section.heading)
        items = []
        for item in section.items:
            total_items += 1
            total_characters += len(item.text)
            check = next(statuses)
            items.append(
                {
                    "text": item.text,
                    "support_status": check["status"],
                    "support_overlap": check["source_token_overlap"],
                    "support_message": check["message"],
                    "evidence": _evidence_for_text(item.text, evidence_sources),
                    "editable": True,
                }
            )
        output_sections.append({"heading": section.heading, "items": items})
    if total_items > 300 or total_characters > 200_000:
        raise HTTPException(status_code=413, detail="Edited resume content exceeds the allowed size.")
    content = {
        "sections": output_sections,
        "generated_claims": False,
        "source_preserved": True,
        "validation_method": validation["method"],
        "is_factuality_proof": False,
        "unsupported_count": validation["unsupported_count"],
        "review_count": validation["review_count"],
    }
    return content, validation


def _content_text(content: dict) -> str:
    return "\n\n".join(
        f"{section['heading']}\n" + "\n".join(item["text"] for item in section["items"])
        for section in content.get("sections", [])
    )


@router.post("", response_model=ResumeVersionOut, status_code=status.HTTP_201_CREATED)
def create_resume_version(
    payload: ResumeVersionCreate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Save a new draft snapshot; edits create history rather than overwrite."""

    response.headers["Cache-Control"] = "no-store"
    resume, job, profile = _load_inputs(
        db,
        user.id,
        payload.source_resume_id,
        payload.external_job_id,
        payload.job_posting_id,
        payload.target_mode,
        payload.target_role,
        payload.job_description,
    )
    # The parent lock serializes version allocation for the same source resume.
    get_owned_resume(db, user.id, resume.id, lock=True)
    latest = db.scalar(
        select(func.max(ResumeVersion.version_number)).where(
            ResumeVersion.user_id == user.id,
            ResumeVersion.source_resume_id == resume.id,
            ResumeVersion.job_target_key == job["job_target_key"],
        )
    )
    generated_draft = build_draft(resume, profile, job)
    content, validation = _validated_content(payload.sections, generated_draft)
    edited_text = _content_text(content)
    analysis = {
        "original": build_analysis(resume, profile, job),
        "optimized": build_analysis(resume, profile, job, resume_text=edited_text),
    }
    version = ResumeVersion(
        user_id=user.id,
        source_resume_id=resume.id,
        job_posting_id=job["job_posting_id"],
        external_job_id=job["external_job_id"],
        target_mode=job["target_mode"],
        target_role=job["target_role"],
        job_target_key=job["job_target_key"],
        job_title=job["title"],
        job_company=job["company"],
        job_url=job["url"],
        job_description=job["description"],
        version_number=(latest or 0) + 1,
        variant_name=payload.variant_name.strip(),
        content=content,
        analysis=analysis,
        approval_status="draft",
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


@router.get("", response_model=list[ResumeVersionOut])
def list_resume_versions(
    response: Response,
    source_resume_id: int,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    resume = get_owned_resume(db, user.id, source_resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")
    return db.scalars(
        select(ResumeVersion)
        .where(
            ResumeVersion.user_id == user.id,
            ResumeVersion.source_resume_id == source_resume_id,
        )
        .order_by(ResumeVersion.created_at.desc(), ResumeVersion.version_number.desc())
    ).all()


@router.get("/{version_id}", response_model=ResumeVersionOut)
def get_resume_version(
    version_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    version = db.scalar(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.user_id == user.id,
        )
    )
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    return version


@router.post("/{version_id}/approve", response_model=ResumeVersionOut)
def approve_resume_version(
    version_id: int,
    payload: ResumeVersionApprovalIn,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    version = db.scalar(
        select(ResumeVersion)
        .where(ResumeVersion.id == version_id, ResumeVersion.user_id == user.id)
        .with_for_update()
    )
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status == "approved":
        raise HTTPException(status_code=409, detail="This resume version is already approved and cannot be edited.")
    unsupported = version.content.get("unsupported_count", 0)
    review = version.content.get("review_count", 0)
    if unsupported:
        raise HTTPException(status_code=422, detail="Remove or correct unsupported statements before approval.")
    if review and not payload.confirm_reviewed_statements:
        raise HTTPException(status_code=422, detail="Confirm that partially matched statements were manually reviewed.")
    version.review_confirmed = bool(review and payload.confirm_reviewed_statements)
    version.approval_status = "approved"
    version.approved_at = datetime.utcnow()
    db.commit()
    db.refresh(version)
    return version


@router.get("/{version_id}/export/{export_format}")
def export_saved_resume_version(
    version_id: int,
    export_format: str,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Export only the caller's saved version after round-trip validation."""

    if export_format not in {"pdf", "docx"}:
        raise HTTPException(status_code=404, detail="Export format not found.")
    version = db.scalar(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.user_id == user.id,
        )
    )
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status != "approved" or version.approved_at is None:
        raise HTTPException(status_code=409, detail="Approve this resume version before exporting.")
    try:
        payload, media_type, filename, _validation = export_resume(version, export_format)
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
    """Return owner-scoped export diagnostics; the report is not a visual approval."""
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
    if get_owned_resume(db, user.id, version.source_resume_id) is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")

    try:
        payload, _media_type, _filename, validation = export_resume(version, export_format)
        layout = inspect_export_layout(payload, export_format)
        visual = render_export_diagnostics(payload, export_format)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "version_id": version.id,
        "version_number": version.version_number,
        "export_format": export_format,
        "validation": validation,
        "layout": layout,
        "visual_render": visual,
        "human_review_required": True,
        "disclaimer": (
            "These automated checks measure text preservation and document structure. "
            "They do not prove factual accuracy, guarantee visual quality, or replace "
            "opening and reviewing the downloaded document."
        ),
    }
