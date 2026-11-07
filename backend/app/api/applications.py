"""Candidate application lifecycle and recruiter job-owner review routes."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.application import (
    APPLICATION_INTERVIEW,
    APPLICATION_IN_REVIEW,
    APPLICATION_OFFER,
    APPLICATION_REJECTED,
    APPLICATION_SUBMITTED,
    APPLICATION_WITHDRAWN,
    Application,
)
from ..models.recruiter import JobPosting
from ..models.resume_version import ResumeVersion
from ..models.user import User
from ..schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationRecruiterOut,
    ApplicationStatusUpdate,
)
from ..services.auth import require_candidate, require_recruiter


candidate_router = APIRouter(
    prefix="/applications",
    tags=["Applications"],
    dependencies=[Depends(require_candidate)],
)
recruiter_router = APIRouter(
    prefix="/recruiter/applications",
    tags=["Recruiter Applications"],
    dependencies=[Depends(require_recruiter)],
)

_RECRUITER_TRANSITIONS = {
    APPLICATION_SUBMITTED: {APPLICATION_IN_REVIEW, APPLICATION_INTERVIEW, APPLICATION_REJECTED, APPLICATION_OFFER},
    APPLICATION_IN_REVIEW: {APPLICATION_INTERVIEW, APPLICATION_REJECTED, APPLICATION_OFFER},
    APPLICATION_INTERVIEW: {APPLICATION_REJECTED, APPLICATION_OFFER},
    APPLICATION_REJECTED: set(),
    APPLICATION_OFFER: set(),
    APPLICATION_WITHDRAWN: set(),
}


@candidate_router.get("/jobs")
def list_application_jobs(
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """List active recruiter postings available for candidate applications."""

    response.headers["Cache-Control"] = "no-store"
    postings = db.scalars(
        select(JobPosting)
        .where(JobPosting.is_active.is_(True))
        .order_by(JobPosting.created_at.desc(), JobPosting.id.desc())
    ).all()
    return [
        {
            "job_posting_id": item.id,
            "title": item.title,
            "company": item.company,
            "location": item.location,
            "work_mode": item.work_mode,
            "employment_type": item.employment_type,
            "description": item.description,
            "required_skills": item.required_skills or [],
        }
        for item in postings
    ]


@candidate_router.get("/jobs/{job_posting_id}")
def get_application_job(
    job_posting_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    posting = db.scalar(
        select(JobPosting).where(
            JobPosting.id == job_posting_id,
            JobPosting.is_active.is_(True),
        )
    )
    if posting is None:
        raise HTTPException(status_code=404, detail="Job posting not found.")
    return {
        "job_posting_id": posting.id,
        "title": posting.title,
        "company": posting.company,
        "location": posting.location,
        "work_mode": posting.work_mode,
        "employment_type": posting.employment_type,
        "description": posting.description,
        "required_skills": posting.required_skills or [],
    }


@candidate_router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def submit_application(
    payload: ApplicationCreate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Submit only a version explicitly approved by this candidate."""

    response.headers["Cache-Control"] = "no-store"
    version = db.scalar(
        select(ResumeVersion)
        .where(
            ResumeVersion.id == payload.resume_version_id,
            ResumeVersion.user_id == user.id,
        )
        .with_for_update()
    )
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status != "approved" or version.approved_at is None:
        raise HTTPException(status_code=409, detail="Approve this exact resume version before applying.")
    if version.content.get("unsupported_count", 0):
        raise HTTPException(status_code=409, detail="The approved version contains unsupported statements.")
    if version.content.get("review_count", 0) and not version.review_confirmed:
        raise HTTPException(status_code=409, detail="Partially matched statements must be reviewed before applying.")

    if version.job_posting_id is not None:
        posting = db.scalar(
            select(JobPosting).where(
                JobPosting.id == version.job_posting_id,
                JobPosting.is_active.is_(True),
            )
        )
        if posting is None:
            raise HTTPException(status_code=409, detail="This recruiter job is no longer open.")

    existing = db.scalar(
        select(Application).where(
            Application.user_id == user.id,
            Application.job_target_key == version.job_target_key,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="You have already applied to this job.")

    application = Application(
        user_id=user.id,
        resume_version_id=version.id,
        job_target_key=version.job_target_key,
        job_posting_id=version.job_posting_id,
        external_job_id=version.external_job_id,
        job_title=version.job_title,
        job_company=version.job_company,
        job_url=version.job_url,
        status=APPLICATION_SUBMITTED,
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An application already exists for this job.") from exc
    db.refresh(application)
    return application


@candidate_router.get("", response_model=list[ApplicationOut])
def list_my_applications(
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return db.scalars(
        select(Application)
        .where(Application.user_id == user.id)
        .order_by(Application.submitted_at.desc(), Application.id.desc())
    ).all()


@candidate_router.get("/{application_id}", response_model=ApplicationOut)
def get_my_application(
    application_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(
        select(Application).where(
            Application.id == application_id,
            Application.user_id == user.id,
        )
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    return application


@candidate_router.post("/{application_id}/withdraw", response_model=ApplicationOut)
def withdraw_application(
    application_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(
        select(Application)
        .where(Application.id == application_id, Application.user_id == user.id)
        .with_for_update()
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    if application.status in (APPLICATION_REJECTED, APPLICATION_WITHDRAWN):
        raise HTTPException(status_code=409, detail="This application can no longer be withdrawn.")
    application.status = APPLICATION_WITHDRAWN
    db.commit()
    db.refresh(application)
    return application


@recruiter_router.get("", response_model=list[ApplicationRecruiterOut])
def list_job_applications(
    job_posting_id: int,
    response: Response,
    recruiter: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    posting = db.scalar(
        select(JobPosting).where(
            JobPosting.id == job_posting_id,
            JobPosting.recruiter_id == recruiter.id,
        )
    )
    if posting is None:
        raise HTTPException(status_code=404, detail="Job posting not found.")
    rows = db.execute(
        select(Application, User, ResumeVersion)
        .join(User, Application.user_id == User.id)
        .join(ResumeVersion, Application.resume_version_id == ResumeVersion.id)
        .where(Application.job_posting_id == posting.id)
        .order_by(Application.submitted_at.desc(), Application.id.desc())
    ).all()
    return [
        {
            **{field: getattr(application, field) for field in (
                "id", "user_id", "resume_version_id", "job_posting_id", "external_job_id",
                "job_title", "job_company", "job_url", "status", "submitted_at", "created_at", "updated_at",
            )},
            "candidate_name": "Anonymous Candidate" if posting.is_blind else applicant.name,
            "candidate_email": "" if posting.is_blind else applicant.email,
            "approved_resume": {
                "variant_name": version.variant_name,
                "version_number": version.version_number,
                "content": (
                    {"redacted": True, "message": "Resume content is withheld during blind review."}
                    if posting.is_blind
                    else version.content
                ),
            },
        }
        for application, applicant, version in rows
    ]


@recruiter_router.patch("/{application_id}/status", response_model=ApplicationOut)
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    response: Response,
    recruiter: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(
        select(Application)
        .join(JobPosting, Application.job_posting_id == JobPosting.id)
        .where(
            Application.id == application_id,
            JobPosting.recruiter_id == recruiter.id,
        )
        .with_for_update()
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found for a job you own.")
    if payload.status not in _RECRUITER_TRANSITIONS[application.status]:
        raise HTTPException(status_code=409, detail="This application status transition is not allowed.")
    application.status = payload.status
    db.commit()
    db.refresh(application)
    return application
