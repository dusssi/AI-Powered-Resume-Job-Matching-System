"""Candidate saved-job and application lifecycle routes."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.application import Application
from ..models.matched_job import MatchedJob
from ..models.recruiter import JobPosting
from ..models.resume import Resume
from ..models.user import User
from ..schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    CandidateApplicationUpdate,
    RecruiterApplicationOut,
    RecruiterApplicationUpdate,
)
from ..services.auth import require_candidate, require_recruiter

router = APIRouter(prefix="/applications", tags=["Applications"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _application_event(status_value: str, actor: str, now: datetime) -> dict:
    return {"status": status_value, "actor": actor, "at": now.isoformat()}


@router.get("/available-jobs")
def available_jobs(
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    _ = user
    response.headers["Cache-Control"] = "no-store"
    postings = db.scalars(
        select(JobPosting)
        .where(JobPosting.is_active.is_(True))
        .order_by(JobPosting.created_at.desc())
        .limit(100)
    )
    return [
        {
            "id": item.id,
            "title": item.title,
            "company": item.company,
            "location": item.location,
        }
        for item in postings
    ]


@router.get("", response_model=list[ApplicationOut])
def list_my_applications(
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return list(db.scalars(
        select(Application)
        .where(Application.user_id == user.id)
        .order_by(Application.updated_at.desc())
    ))


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    now = _utcnow()
    if payload.job_posting_id is not None:
        if payload.resume_id is not None and db.scalar(select(Resume.id).where(
            Resume.id == payload.resume_id,
            Resume.user_id == user.id,
        )) is None:
            raise HTTPException(status_code=404, detail="Resume not found.")
        job = db.scalar(select(JobPosting).where(
            JobPosting.id == payload.job_posting_id,
            JobPosting.is_active.is_(True),
        ))
        if job is None:
            raise HTTPException(status_code=404, detail="Active job posting not found.")
        job_posting_id = job.id
        external_job_id = None
        key = f"posting:{job.id}"
        title, company, url = job.title, job.company, None
    else:
        resume = db.scalar(select(Resume).where(
            Resume.id == payload.resume_id,
            Resume.user_id == user.id,
        ))
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found.")
        job = db.scalar(select(MatchedJob).where(
            MatchedJob.user_id == user.id,
            MatchedJob.resume_id == resume.id,
            MatchedJob.external_id == payload.external_job_id,
        ))
        if job is None:
            raise HTTPException(status_code=404, detail="Matched job not found.")
        job_posting_id = None
        external_job_id = job.external_id
        key = f"external:{job.external_id}"
        title, company, url = job.title, job.company, job.url

    existing = db.scalar(select(Application).where(
        Application.user_id == user.id,
        Application.job_target_key == key,
    ))
    if existing is not None:
        if existing.status == "saved" and payload.action == "apply":
            existing.status = "submitted"
            existing.submitted_at = now
            existing.updated_at = now
            existing.notes = payload.notes or existing.notes
            existing.status_history = list(existing.status_history or []) + [
                _application_event("submitted", "candidate", now)
            ]
            db.commit()
            db.refresh(existing)
            return existing
        if existing.status == "saved" and payload.action == "save":
            return existing
        raise HTTPException(status_code=409, detail="This job is already saved or tracked.")
    initial_status = "saved" if payload.action == "save" else "submitted"
    application = Application(
        user_id=user.id,
        job_posting_id=job_posting_id,
        external_job_id=external_job_id,
        resume_id=payload.resume_id,
        job_target_key=key,
        job_title=title,
        job_company=company,
        job_url=url,
        status=initial_status,
        notes=payload.notes,
        status_history=[_application_event(initial_status, "candidate", now)],
        saved_at=now if initial_status == "saved" else None,
        submitted_at=now if initial_status != "saved" else None,
        created_at=now,
        updated_at=now,
    )
    db.add(application)
    try:
        db.commit()
        db.refresh(application)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This job is already saved or tracked.") from exc
    return application


@router.patch("/{application_id}", response_model=ApplicationOut)
def update_my_application(
    application_id: int,
    payload: CandidateApplicationUpdate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(select(Application).where(
        Application.id == application_id,
        Application.user_id == user.id,
    ))
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    if payload.status:
        if application.status in {"withdrawn", "rejected", "offer"}:
            raise HTTPException(status_code=409, detail="This application cannot be withdrawn from its current status.")
        application.status = "withdrawn"
        application.status_history = list(application.status_history or []) + [
            _application_event("withdrawn", "candidate", _utcnow())
        ]
    if payload.notes is not None:
        application.notes = payload.notes
    application.updated_at = _utcnow()
    db.commit()
    db.refresh(application)
    return application


recruiter_router = APIRouter(
    prefix="/recruiter/applications",
    tags=["Recruiter Applications"],
)


@recruiter_router.get("", response_model=list[RecruiterApplicationOut])
def list_recruiter_applications(
    response: Response,
    user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(
        select(Application, User, JobPosting)
        .join(User, User.id == Application.user_id)
        .join(JobPosting, JobPosting.id == Application.job_posting_id)
        .where(
            JobPosting.recruiter_id == user.id,
            Application.status.not_in(("saved", "withdrawn")),
        )
        .order_by(Application.updated_at.desc())
    ).all()
    return [
        {
            "id": application.id,
            "job_posting_id": job.id,
            "job_title": job.title,
            "candidate_name": candidate.name,
            "candidate_email": candidate.email,
            "status": application.status,
            "submitted_at": application.submitted_at,
            "updated_at": application.updated_at,
        }
        for application, candidate, job in rows
    ]


@recruiter_router.patch("/{application_id}")
def update_recruiter_application(
    application_id: int,
    payload: RecruiterApplicationUpdate,
    response: Response,
    user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(
        select(Application)
        .join(JobPosting, JobPosting.id == Application.job_posting_id)
        .where(
            Application.id == application_id,
            JobPosting.recruiter_id == user.id,
        )
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    if application.status in {"rejected", "offer", "withdrawn"}:
        raise HTTPException(status_code=409, detail="This application is closed.")
    application.status = payload.status
    now = _utcnow()
    application.status_history = list(application.status_history or []) + [
        _application_event(payload.status, "recruiter", now)
    ]
    application.updated_at = now
    db.commit()
    db.refresh(application)
    return {"id": application.id, "status": application.status}
