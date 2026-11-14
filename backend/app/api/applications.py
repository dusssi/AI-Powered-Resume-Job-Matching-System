"""Candidate application lifecycle and recruiter job-owner review routes."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.application import (
    APPLICATION_APPLIED,
    APPLICATION_ASSESSMENT,
    APPLICATION_INTERVIEW,
    APPLICATION_IN_REVIEW,
    APPLICATION_OFFER,
    APPLICATION_PROFILE_SHARING_STATUSES,
    APPLICATION_RECRUITER_VISIBLE_STATUSES,
    APPLICATION_REJECTED,
    APPLICATION_SAVED,
    APPLICATION_SUBMITTED,
    APPLICATION_WITHDRAWN,
    Application,
)
from ..models.recruiter import JobPosting
from ..models.matched_job import MatchedJob
from ..models.resume_version import ResumeVersion
from ..models.user import ROLE_CANDIDATE, User
from ..schemas.application import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationRecruiterOut,
    RecruiterApplicationStatusOut,
    ApplicationStatusUpdate,
    SaveOpportunity,
    ApplySavedOpportunity,
    ProfileConsentUpdate,
    ProfileConsentOut,
)
from ..services.application_consent import set_profile_sharing_consent
from ..services.auth import require_candidate, require_recruiter


def _normalize_status(value: str | None) -> str | None:
    return value.lower() if value else None


def _canonical_status(value: str | None) -> str | None:
    normalized = _normalize_status(value)
    return {
        APPLICATION_SUBMITTED: APPLICATION_APPLIED,
        APPLICATION_IN_REVIEW: APPLICATION_ASSESSMENT,
    }.get(normalized, normalized)


def _status_filter_values(value: str) -> set[str]:
    canonical = _canonical_status(value)
    if canonical == APPLICATION_APPLIED:
        return {APPLICATION_APPLIED, APPLICATION_SUBMITTED}
    if canonical == APPLICATION_ASSESSMENT:
        return {APPLICATION_ASSESSMENT, APPLICATION_IN_REVIEW}
    return {canonical}


def _status_transition_map() -> dict[str, set[str]]:
    # A saved-only opportunity has no approved resume version. It can only
    # become an application through POST /{application_id}/apply, which
    # validates the exact approved version before changing its status.
    return {
        # A saved record may transition to applied through this endpoint only
        # when it already carries a valid, approved resume version. Saved-only
        # records must use POST /{application_id}/apply after selecting one.
        APPLICATION_SAVED: {APPLICATION_APPLIED},
        APPLICATION_APPLIED: {APPLICATION_ASSESSMENT, APPLICATION_INTERVIEW, APPLICATION_REJECTED, APPLICATION_OFFER, APPLICATION_WITHDRAWN},
        APPLICATION_ASSESSMENT: {APPLICATION_INTERVIEW, APPLICATION_REJECTED, APPLICATION_OFFER, APPLICATION_WITHDRAWN},
        APPLICATION_INTERVIEW: {APPLICATION_REJECTED, APPLICATION_OFFER, APPLICATION_WITHDRAWN},
        APPLICATION_REJECTED: set(),
        APPLICATION_OFFER: set(),
        APPLICATION_WITHDRAWN: set(),
    }


def _record_status_change(application: Application, next_status: str, user_id: int) -> None:
    history = list(application.status_history or [])
    history.append({"status": next_status, "changed_at": datetime.utcnow().isoformat(), "changed_by": user_id})
    application.status_history = history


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
    # Saved-only opportunities are intentionally excluded from recruiter
    # review and cannot enter recruiter-managed transitions.
    APPLICATION_SAVED: set(),
    APPLICATION_APPLIED: {APPLICATION_ASSESSMENT, APPLICATION_INTERVIEW, APPLICATION_REJECTED, APPLICATION_OFFER},
    APPLICATION_ASSESSMENT: {APPLICATION_INTERVIEW, APPLICATION_REJECTED, APPLICATION_OFFER},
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


@candidate_router.post("/save", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def save_opportunity(payload: SaveOpportunity, response: Response, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    """Save a recruiter posting or candidate-owned matched-job snapshot without a resume."""
    response.headers["Cache-Control"] = "no-store"
    if payload.job_posting_id is not None:
        posting = db.scalar(select(JobPosting).where(JobPosting.id == payload.job_posting_id, JobPosting.is_active.is_(True)))
        if posting is None:
            raise HTTPException(status_code=404, detail="Job posting not found.")
        target = {"job_target_key": f"posting:{posting.id}", "job_posting_id": posting.id, "external_job_id": None, "job_title": posting.title, "job_company": posting.company, "job_url": None}
    else:
        snapshot = db.scalar(select(MatchedJob).where(MatchedJob.user_id == user.id, MatchedJob.external_id == payload.external_job_id).order_by(MatchedJob.updated_at.desc(), MatchedJob.id.desc()))
        if snapshot is None:
            raise HTTPException(status_code=404, detail="Matched job not found for this candidate.")
        target = {"job_target_key": f"external:{snapshot.external_id}", "job_posting_id": None, "external_job_id": snapshot.external_id, "job_title": snapshot.title, "job_company": snapshot.company, "job_url": snapshot.url}
    existing = db.scalar(select(Application).where(Application.user_id == user.id, Application.job_target_key == target["job_target_key"]).with_for_update())
    now = datetime.utcnow()
    if existing is not None:
        if existing.status != APPLICATION_SAVED:
            raise HTTPException(status_code=409, detail="This job already has an application.")
        existing.archived_at = None
        existing.last_activity_at = now
        existing.updated_at = now
        if payload.notes is not None:
            existing.notes = payload.notes.strip()[:2000]
        db.commit()
        db.refresh(existing)
        return existing
    application = Application(user_id=user.id, resume_version_id=None, **target, notes=(payload.notes or "").strip()[:2000], status=APPLICATION_SAVED, saved_at=now, last_activity_at=now, status_history=[{"status": APPLICATION_SAVED, "changed_at": now.isoformat(), "changed_by": user.id}])
    db.add(application)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This job is already saved or applied.") from exc
    db.refresh(application)
    return application


@candidate_router.post("/{application_id}/unsave", response_model=ApplicationOut)
def unsave_opportunity(application_id: int, response: Response, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    """Archive a saved opportunity; retain its record and notes."""
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(select(Application).where(Application.id == application_id, Application.user_id == user.id).with_for_update())
    if application is None:
        raise HTTPException(status_code=404, detail="Saved opportunity not found.")
    if application.status != APPLICATION_SAVED:
        raise HTTPException(status_code=409, detail="An application cannot be unsaved.")
    if application.archived_at is None:
        application.archived_at = datetime.utcnow()
        application.last_activity_at = datetime.utcnow()
        application.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(application)
    return application


@candidate_router.post("/{application_id}/apply", response_model=ApplicationOut)
def apply_to_saved_opportunity(application_id: int, payload: ApplySavedOpportunity, response: Response, user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    """Convert a saved opportunity with an approved resume for the exact job."""
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(select(Application).where(Application.id == application_id, Application.user_id == user.id).with_for_update())
    if application is None:
        raise HTTPException(status_code=404, detail="Saved opportunity not found.")
    if application.status != APPLICATION_SAVED:
        raise HTTPException(status_code=409, detail="Only a saved opportunity can be submitted.")
    version = db.scalar(select(ResumeVersion).where(ResumeVersion.id == payload.resume_version_id, ResumeVersion.user_id == user.id, ResumeVersion.job_target_key == application.job_target_key).with_for_update())
    if version is None:
        raise HTTPException(status_code=404, detail="Matching resume version not found.")
    if version.approval_status != "approved" or version.approved_at is None:
        raise HTTPException(status_code=409, detail="Approve this exact resume version before applying.")
    if version.content.get("unsupported_count", 0):
        raise HTTPException(status_code=409, detail="The approved version contains unsupported statements.")
    if version.content.get("review_count", 0) and not version.review_confirmed:
        raise HTTPException(status_code=409, detail="Partially matched statements must be reviewed before applying.")
    if application.job_posting_id is not None and db.scalar(select(JobPosting.id).where(JobPosting.id == application.job_posting_id, JobPosting.is_active.is_(True))) is None:
        raise HTTPException(status_code=409, detail="This recruiter job is no longer open.")
    now = datetime.utcnow()
    application.resume_version_id = version.id
    application.status = APPLICATION_APPLIED
    application.submitted_at = now
    application.saved_at = application.saved_at or application.created_at
    application.archived_at = None
    application.last_activity_at = now
    application.updated_at = now
    _record_status_change(application, APPLICATION_APPLIED, user.id)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This job already has an application.") from exc
    db.refresh(application)
    return application


@candidate_router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def submit_application(
    payload: ApplicationCreate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Submit only a version explicitly approved by this candidate."""

    response.headers["Cache-Control"] = "no-store"
    status_value = payload.status or APPLICATION_SUBMITTED
    if status_value not in {APPLICATION_SAVED, APPLICATION_APPLIED, APPLICATION_SUBMITTED}:
        raise HTTPException(status_code=422, detail="New applications must start as saved or applied.")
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

    notes_value = payload.notes.strip()[:2000] if (payload.notes or "").strip() else ""
    follow_up_value = payload.follow_up_at

    application = Application(
        user_id=user.id,
        resume_version_id=version.id,
        job_target_key=version.job_target_key,
        job_posting_id=version.job_posting_id,
        external_job_id=version.external_job_id,
        job_title=version.job_title,
        job_company=version.job_company,
        job_url=version.job_url,
        notes=notes_value,
        follow_up_at=follow_up_value,
        status=status_value,
        saved_at=datetime.utcnow() if status_value == APPLICATION_SAVED else None,
        last_activity_at=datetime.utcnow(),
        status_history=[{"status": status_value, "changed_at": datetime.utcnow().isoformat(), "changed_by": user.id}],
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
    status: str | None = Query(default=None, max_length=20),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_archived: bool = False,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    query = select(Application).where(Application.user_id == user.id)
    if not include_archived:
        query = query.where(Application.archived_at.is_(None))
    if status:
        query = query.where(Application.status.in_(_status_filter_values(status)))
    if q:
        search = f"%{q.strip()}%"
        query = query.where(
            or_(
                func.lower(Application.job_title).like(search.lower()),
                func.lower(Application.job_company).like(search.lower()),
                func.lower(Application.notes).like(search.lower()),
            )
        )
    return db.scalars(
        query.order_by(Application.updated_at.desc(), Application.id.desc()).limit(limit).offset(offset)
    ).all()


@candidate_router.patch("/{application_id}", response_model=ApplicationOut)
def update_application(
    application_id: int,
    payload: ApplicationStatusUpdate,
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

    next_status = payload.status
    if next_status is not None:
        current_status = _canonical_status(application.status)
        next_value = _canonical_status(next_status)
        if current_status == APPLICATION_SAVED and next_value == APPLICATION_APPLIED:
            if application.resume_version_id is None:
                raise HTTPException(status_code=409, detail="Select an approved resume using the saved opportunity apply action.")
            version = db.scalar(
                select(ResumeVersion)
                .where(
                    ResumeVersion.id == application.resume_version_id,
                    ResumeVersion.user_id == user.id,
                    ResumeVersion.job_target_key == application.job_target_key,
                )
                .with_for_update()
            )
            if version is None or version.approval_status != "approved" or version.approved_at is None:
                raise HTTPException(status_code=409, detail="Select an approved resume using the saved opportunity apply action.")
            if version.content.get("unsupported_count", 0):
                raise HTTPException(status_code=409, detail="The approved version contains unsupported statements.")
            if version.content.get("review_count", 0) and not version.review_confirmed:
                raise HTTPException(status_code=409, detail="Partially matched statements must be reviewed before applying.")
            if application.job_posting_id is not None and db.scalar(
                select(JobPosting.id).where(
                    JobPosting.id == application.job_posting_id,
                    JobPosting.is_active.is_(True),
                )
            ) is None:
                raise HTTPException(status_code=409, detail="This recruiter job is no longer open.")
        allowed = _status_transition_map().get(current_status, set())
        if next_value not in allowed and current_status != next_value:
            raise HTTPException(status_code=409, detail="This application status transition is not allowed.")
        if next_status != application.status:
            application.status = next_status
            if next_value == APPLICATION_WITHDRAWN:
                set_profile_sharing_consent(
                    db,
                    application,
                    candidate_user_id=user.id,
                    enabled=False,
                )
            _record_status_change(application, next_value, user.id)

    if payload.notes is not None:
        application.notes = payload.notes.strip()[:2000]
    if "follow_up_at" in payload.model_fields_set:
        application.follow_up_at = payload.follow_up_at

    application.last_activity_at = datetime.utcnow()
    application.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(application)
    return application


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


@candidate_router.put(
    "/{application_id}/profile-consent", response_model=ProfileConsentOut
)
def update_profile_sharing_consent(
    application_id: int,
    payload: ProfileConsentUpdate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Grant or revoke profile/contact sharing for this exact job application."""
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(
        select(Application)
        .where(Application.id == application_id, Application.user_id == user.id)
        .with_for_update()
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    if application.job_posting_id is None:
        raise HTTPException(
            status_code=409,
            detail="Profile sharing is available only for an in-platform recruiter job.",
        )

    if payload.enabled:
        if application.status not in APPLICATION_PROFILE_SHARING_STATUSES:
            raise HTTPException(
                status_code=409,
                detail="Profile sharing can be enabled only for an active application.",
            )
        version = db.scalar(
            select(ResumeVersion).where(
                ResumeVersion.id == application.resume_version_id,
                ResumeVersion.user_id == user.id,
                ResumeVersion.job_target_key == application.job_target_key,
                ResumeVersion.approval_status == "approved",
                ResumeVersion.approved_at.is_not(None),
            )
        )
        if version is None:
            raise HTTPException(
                status_code=409,
                detail="An approved resume version for this exact job is required.",
            )
        posting = db.scalar(
            select(JobPosting.id).where(
                JobPosting.id == application.job_posting_id,
                JobPosting.is_active.is_(True),
            )
        )
        if posting is None:
            raise HTTPException(
                status_code=409, detail="This recruiter job is no longer open."
            )

    if application.profile_sharing_enabled != payload.enabled:
        set_profile_sharing_consent(
            db, application, candidate_user_id=user.id, enabled=payload.enabled
        )
        db.commit()
        db.refresh(application)

    return {
        "application_id": application.id,
        "job_posting_id": application.job_posting_id,
        "enabled": application.profile_sharing_enabled,
        "updated_at": application.profile_sharing_updated_at,
    }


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
    set_profile_sharing_consent(
        db, application, candidate_user_id=user.id, enabled=False
    )
    _record_status_change(application, APPLICATION_WITHDRAWN, user.id)
    application.last_activity_at = datetime.utcnow()
    application.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(application)
    return application


@candidate_router.post("/{application_id}/archive", response_model=ApplicationOut)
def archive_application(
    application_id: int,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    application = db.scalar(
        select(Application).where(Application.id == application_id, Application.user_id == user.id).with_for_update()
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    if application.archived_at is None:
        application.archived_at = datetime.utcnow()
        application.last_activity_at = datetime.utcnow()
        application.updated_at = datetime.utcnow()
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
        .join(
            ResumeVersion,
            (ResumeVersion.id == Application.resume_version_id)
            & (ResumeVersion.user_id == Application.user_id)
            & (ResumeVersion.job_target_key == Application.job_target_key),
        )
        .where(
            Application.job_posting_id == posting.id,
            Application.status.in_(APPLICATION_RECRUITER_VISIBLE_STATUSES),
            ResumeVersion.approval_status == "approved",
            ResumeVersion.approved_at.is_not(None),
            User.role == ROLE_CANDIDATE,
        )
        .order_by(Application.submitted_at.desc(), Application.id.desc())
    ).all()
    return [
        {
            # Explicit allow-list: candidate-owned notes, follow-up dates,
            # archive metadata and status-history actor IDs are private to
            # the candidate and must never cross this recruiter boundary.
            "id": application.id,
            "user_id": None if posting.is_blind else application.user_id,
            "resume_version_id": None if posting.is_blind else application.resume_version_id,
            "job_posting_id": application.job_posting_id,
            "job_title": application.job_title,
            "job_company": application.job_company,
            "status": application.status,
            "submitted_at": application.submitted_at,
            "last_activity_at": application.last_activity_at,
            "created_at": application.created_at,
            "updated_at": application.updated_at,
            "profile_sharing_enabled": (
                application.profile_sharing_enabled if not posting.is_blind else False
            ),
            "profile_sharing_updated_at": (
                application.profile_sharing_updated_at if not posting.is_blind else None
            ),
            "candidate_ref": application.blind_reference if posting.is_blind else None,
            "candidate_name": "Anonymous Candidate" if posting.is_blind else applicant.name,
            "candidate_email": None,
            "approved_resume": {
                "variant_name": (
                    "Blind review resume" if posting.is_blind else version.variant_name
                ),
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


@recruiter_router.patch(
    "/{application_id}/status",
    response_model=RecruiterApplicationStatusOut,
)
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    response: Response,
    recruiter: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    if payload.model_fields_set != {"status"}:
        raise HTTPException(status_code=422, detail="Recruiters may update application status only.")
    application_record = db.execute(
        select(Application, JobPosting.is_blind)
        .join(JobPosting, Application.job_posting_id == JobPosting.id)
        .where(
            Application.id == application_id,
            JobPosting.recruiter_id == recruiter.id,
        )
        .with_for_update()
    ).first()
    if application_record is None:
        raise HTTPException(status_code=404, detail="Application not found for a job you own.")
    application, blind = application_record
    normalized_application_status = _canonical_status(application.status)
    normalized_payload_status = _canonical_status(payload.status)
    if normalized_payload_status not in _RECRUITER_TRANSITIONS.get(normalized_application_status, set()):
        raise HTTPException(status_code=409, detail="This application status transition is not allowed.")
    application.status = payload.status
    if normalized_payload_status in {"rejected", "offer", "withdrawn"}:
        set_profile_sharing_consent(
            db,
            application,
            candidate_user_id=application.user_id,
            enabled=False,
        )
    _record_status_change(application, payload.status, recruiter.id)
    application.last_activity_at = datetime.utcnow()
    application.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(application)
    return {
        "id": application.id,
        "user_id": None,
        "resume_version_id": None if blind else application.resume_version_id,
        "job_posting_id": application.job_posting_id,
        "status": application.status,
        "last_activity_at": application.last_activity_at,
        "updated_at": application.updated_at,
        "profile_sharing_enabled": (
            application.profile_sharing_enabled if not blind else False
        ),
        "profile_sharing_updated_at": (
            application.profile_sharing_updated_at if not blind else None
        ),
        "candidate_ref": application.blind_reference if blind else None,
    }
