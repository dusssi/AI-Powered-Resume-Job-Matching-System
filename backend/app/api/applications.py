"""Candidate saved-job and application lifecycle routes."""
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import Float, Text, case, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.application import Application
from ..models.matched_job import MatchedJob
from ..models.profile import CandidateProfile
from ..models.recruiter import JobPosting
from ..models.resume import Resume
from ..models.resume_version import ResumeVersion
from ..models.user import User
from ..schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    CandidateApplicationUpdate,
    RecruiterApplicationOut,
    RecruiterApplicationUpdate,
)
from ..schemas.recruiter import CandidateJobOut, CandidateJobPageOut
from ..services.auth import require_candidate, require_recruiter

router = APIRouter(prefix="/applications", tags=["Applications"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _application_event(status_value: str, actor: str, now: datetime) -> dict:
    return {"status": status_value, "actor": actor, "at": now.isoformat()}


@router.get("/available-jobs", response_model=CandidateJobPageOut)
def available_jobs(
    response: Response,
    q: str | None = Query(default=None, max_length=200),
    location: str | None = Query(default=None, max_length=200),
    work_mode: str | None = Query(default=None, max_length=30),
    employment_type: str | None = Query(default=None, max_length=30),
    experience_level: str | None = Query(default=None, max_length=30),
    skill: str | None = Query(default=None, max_length=80),
    sort: str = Query(default="recent", pattern="^(recent|relevance|salary_high|deadline)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=30),
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    today = datetime.now(timezone.utc).date().isoformat()
    conditions = [
        JobPosting.is_active.is_(True),
        or_(
            JobPosting.details["application_deadline"].as_string().is_(None),
            JobPosting.details["application_deadline"].as_string() >= today,
        ),
    ]
    if q and q.strip():
        term = f"%{q.strip()}%"
        conditions.append(
            or_(
                JobPosting.title.ilike(term),
                JobPosting.company.ilike(term),
                JobPosting.description.ilike(term),
            )
        )
    if location and location.strip():
        conditions.append(JobPosting.location.ilike(f"%{location.strip()}%"))
    if work_mode:
        conditions.append(JobPosting.work_mode == work_mode)
    if employment_type:
        conditions.append(JobPosting.employment_type == employment_type)
    if experience_level:
        conditions.append(
            JobPosting.details["experience_level"].as_string() == experience_level
        )
    if skill and skill.strip():
        needle = f"%{skill.strip()}%"
        conditions.append(
            or_(
                cast(JobPosting.required_skills, Text).ilike(needle),
                cast(JobPosting.details, Text).ilike(needle),
            )
        )
    query = select(JobPosting).where(*conditions)
    if sort == "relevance" and q and q.strip():
        term = f"%{q.strip()}%"
        relevance = case(
            (JobPosting.title.ilike(term), 3),
            (JobPosting.company.ilike(term), 2),
            (JobPosting.description.ilike(term), 1),
            else_=0,
        )
        query = query.order_by(relevance.desc(), JobPosting.created_at.desc())
    elif sort == "salary_high":
        salary = func.coalesce(
            cast(JobPosting.details["salary_max"].as_string(), Float),
            cast(JobPosting.details["salary_min"].as_string(), Float),
        )
        query = query.order_by(salary.desc().nullslast(), JobPosting.created_at.desc())
    elif sort == "deadline":
        deadline = JobPosting.details["application_deadline"].as_string()
        query = query.order_by(deadline.asc().nullslast(), JobPosting.created_at.desc())
    else:
        query = query.order_by(JobPosting.created_at.desc())
    total = db.scalar(
        select(func.count()).select_from(JobPosting).where(*conditions)
    ) or 0
    postings = db.scalars(
        query.offset((page - 1) * page_size).limit(page_size)
    ).all()
    posting_ids = [item.id for item in postings]
    applications = {
        posting_id: application_status
        for posting_id, application_status in db.execute(
            select(Application.job_posting_id, Application.status).where(
                Application.user_id == user.id,
                Application.job_posting_id.in_(posting_ids),
            )
        )
    }
    items = [
        _candidate_job_out(item, applications.get(item.id))
        for item in postings
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/available-jobs/{posting_id}", response_model=CandidateJobOut)
def available_job_details(
    posting_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    posting = db.scalar(select(JobPosting).where(JobPosting.id == posting_id))
    if posting is None:
        raise HTTPException(status_code=404, detail="Job posting not found.")
    application = db.scalar(
        select(Application).where(
            Application.user_id == user.id,
            Application.job_posting_id == posting.id,
        )
    )
    if not posting.is_active and application is None:
        raise HTTPException(status_code=404, detail="Job posting not found.")
    return _candidate_job_out(posting, application.status if application else None)


def _candidate_job_out(posting: JobPosting, application_status: str | None) -> dict:
    deadline = (posting.details or {}).get("application_deadline")
    return {
        "id": posting.id,
        "title": posting.title,
        "description": posting.description,
        "required_skills": posting.required_skills or [],
        "company": posting.company,
        "location": posting.location,
        "work_mode": posting.work_mode,
        "employment_type": posting.employment_type,
        "details": posting.details or {},
        "is_active": posting.is_active,
        "created_at": posting.created_at,
        "updated_at": posting.updated_at,
        "application_status": application_status,
        "is_expired": bool(deadline and str(deadline) < datetime.now(timezone.utc).date().isoformat()),
    }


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
    resume_id = payload.resume_id
    version = None
    if payload.resume_version_id is not None:
        version = db.scalar(
            select(ResumeVersion).where(
                ResumeVersion.id == payload.resume_version_id,
                ResumeVersion.user_id == user.id,
            )
        )
        if version is None:
            raise HTTPException(status_code=404, detail="Resume version not found.")
        if (
            version.approval_status != "approved"
            or not version.review_confirmed
        ):
            raise HTTPException(
                status_code=409,
                detail="Only an approved, reviewed resume version can be submitted.",
            )
        if resume_id is not None and resume_id != version.source_resume_id:
            raise HTTPException(
                status_code=422,
                detail="The selected resume version does not match the source resume.",
            )
        resume_id = version.source_resume_id
    if resume_id is not None and db.scalar(
        select(Resume.id).where(
            Resume.id == resume_id,
            Resume.user_id == user.id,
        )
    ) is None:
        raise HTTPException(status_code=404, detail="Resume not found.")

    if payload.job_posting_id is not None:
        job = db.scalar(select(JobPosting).where(
            JobPosting.id == payload.job_posting_id,
            JobPosting.is_active.is_(True),
        ))
        if job is None:
            raise HTTPException(status_code=404, detail="Active job posting not found.")
        deadline = (job.details or {}).get("application_deadline")
        if payload.action == "apply" and deadline:
            deadline_date = date.fromisoformat(str(deadline))
            if deadline_date < now.date():
                raise HTTPException(
                    status_code=409,
                    detail="The application deadline for this job has passed.",
                )
        job_posting_id = job.id
        external_job_id = None
        key = f"posting:{job.id}"
        title, company, url = job.title, job.company, None
    else:
        if resume_id is None:
            raise HTTPException(
                status_code=422,
                detail="Select a resume to track this matched job.",
            )
        resume = db.scalar(select(Resume).where(
            Resume.id == resume_id,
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
            existing.resume_id = resume_id
            existing.resume_version_id = version.id if version else None
            existing.notes = payload.notes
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
        resume_id=resume_id,
        resume_version_id=version.id if version else None,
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
        select(Application, User, JobPosting, Resume, ResumeVersion, CandidateProfile)
        .join(User, User.id == Application.user_id)
        .join(JobPosting, JobPosting.id == Application.job_posting_id)
        .outerjoin(Resume, Resume.id == Application.resume_id)
        .outerjoin(ResumeVersion, ResumeVersion.id == Application.resume_version_id)
        .outerjoin(CandidateProfile, CandidateProfile.user_id == User.id)
        .where(
            JobPosting.recruiter_id == user.id,
            Application.status.not_in(("saved", "withdrawn")),
        )
        .order_by(Application.updated_at.desc())
    ).all()
    result = []
    for application, candidate, job, resume, version, profile in rows:
        blind = bool(job.is_blind)
        profile_data = None
        if profile is not None:
            profile_data = {
                "headline": profile.headline,
                "professional_summary": profile.professional_summary,
                "current_city": profile.current_city,
                "current_state": profile.current_state,
                "current_country": profile.current_country,
                "experience_level": profile.experience_level,
                "total_experience_years": (
                    float(profile.total_experience_years)
                    if profile.total_experience_years is not None else None
                ),
                "skills": [
                    {"name": item.name, "category": item.category,
                     "proficiency": item.proficiency}
                    for item in profile.skills
                ],
                "education": [
                    {"institution": item.institution, "degree": item.degree,
                     "field_of_study": item.field_of_study,
                     "start_date": item.start_date, "end_date": item.end_date}
                    for item in profile.education
                ],
                "experience": [
                    {"company": item.company, "title": item.title,
                     "location": item.location, "start_date": item.start_date,
                     "end_date": item.end_date, "is_current": item.is_current,
                     "description": item.description}
                    for item in profile.experience
                ],
                "projects": [
                    {"name": item.name, "role": item.role,
                     "description": item.description, "skills": item.skills}
                    for item in profile.projects
                ],
                "certifications": [
                    {"name": item.name,
                     "issuing_organization": item.issuing_organization,
                     "issue_date": item.issue_date,
                     "expiry_date": item.expiry_date}
                    for item in profile.certifications
                ],
            }
            if blind:
                profile_data["headline"] = None
                profile_data["professional_summary"] = None
                profile_data["current_city"] = None
                profile_data["current_state"] = None
                profile_data["current_country"] = None
        result.append({
            "id": application.id,
            "job_posting_id": job.id,
            "job_title": job.title,
            "candidate_name": "Hidden candidate" if blind else candidate.name,
            "candidate_email": "Hidden" if blind else candidate.email,
            "candidate_phone": None if blind or profile is None else profile.phone,
            "candidate_location": (
                None if blind or profile is None
                else ", ".join(filter(None, [
                    profile.current_city, profile.current_state,
                    profile.current_country,
                ]))
            ),
            "resume_id": None if blind else application.resume_id,
            "resume_version_id": None if blind else application.resume_version_id,
            "resume_name": (
                None if blind else (
                    version.variant_name if version is not None
                    else resume.filename if resume is not None else None
                )
            ),
            "resume_variant_name": None if blind or version is None else version.variant_name,
            "resume_available": not blind and (resume is not None or version is not None),
            "blind_hiring": blind,
            "candidate_profile": profile_data,
            "cover_letter": "" if blind else application.notes,
            "status_history": application.status_history or [],
            "status": application.status,
            "submitted_at": application.submitted_at,
            "updated_at": application.updated_at,
        })
    return result


@recruiter_router.get("/{application_id}/resume")
def get_recruiter_application_resume(
    application_id: int,
    response: Response,
    user: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    row = db.execute(
        select(Application, JobPosting, User, Resume)
        .join(JobPosting, JobPosting.id == Application.job_posting_id)
        .join(User, User.id == Application.user_id)
        .outerjoin(Resume, Resume.id == Application.resume_id)
        .where(
            Application.id == application_id,
            JobPosting.recruiter_id == user.id,
            Application.status.not_in(("saved", "withdrawn")),
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    application, job, candidate, resume = row
    if job.is_blind:
        raise HTTPException(
            status_code=403,
            detail="Resume access is unavailable while blind hiring is enabled.",
        )
    if application.resume_version_id is not None:
        version = db.scalar(
            select(ResumeVersion).where(
                ResumeVersion.id == application.resume_version_id,
                ResumeVersion.user_id == candidate.id,
                ResumeVersion.source_resume_id == application.resume_id,
                ResumeVersion.approval_status == "approved",
                ResumeVersion.review_confirmed.is_(True),
            )
        )
        if version is None:
            raise HTTPException(status_code=404, detail="Submitted resume not found.")
        from .resume_versions import _render_version_pdf

        rendered, headers = _render_version_pdf(db, candidate, version)
        from fastapi.responses import Response as BinaryResponse

        return BinaryResponse(
            content=rendered.pdf,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'inline; filename="submitted-resume.pdf"',
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                **headers,
            },
        )
    if resume is None or resume.user_id != candidate.id:
        raise HTTPException(status_code=404, detail="Submitted resume not found.")
    from .resume import UPLOAD_DIR

    path = Path(resume.file_path).resolve()
    try:
        path.relative_to(UPLOAD_DIR.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Submitted resume not found.") from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Submitted resume file is unavailable.")
    media_types = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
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
