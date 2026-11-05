"""Owner-scoped, immutable resume snapshot API."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.resume import Resume
from ..models.resume_version import ResumeVersion
from ..models.user import User
from ..schemas.resume_version import ResumeVersionCreate, ResumeVersionOut
from ..services.auth import require_candidate


router = APIRouter(
    prefix="/resume-versions",
    tags=["Resume Versions"],
    dependencies=[Depends(require_candidate)],
)


def _owned_source(
    db: Session,
    user_id: int,
    resume_id: int,
    *,
    lock: bool = False,
) -> Resume:
    statement = select(Resume).where(
        Resume.id == resume_id,
        Resume.user_id == user_id,
    )
    # Serializes version-number allocation for the same source resume on
    # PostgreSQL. The unique constraint remains the final integrity guard.
    if lock:
        statement = statement.with_for_update()

    source = db.scalar(statement)
    if source is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")
    return source


@router.get("", response_model=list[ResumeVersionOut])
def list_resume_versions(
    response: Response,
    source_resume_id: int,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    _owned_source(db, user.id, source_resume_id)
    statement = (
        select(ResumeVersion)
        .where(
            ResumeVersion.user_id == user.id,
            ResumeVersion.source_resume_id == source_resume_id,
        )
        .order_by(ResumeVersion.version_number.desc())
    )
    return db.scalars(statement).all()


@router.post(
    "",
    response_model=ResumeVersionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_resume_version(
    body: ResumeVersionCreate,
    response: Response,
    source_resume_id: int,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    # Lock the owned parent row before reading MAX(version_number), so
    # concurrent saves for this source are allocated sequential numbers.
    _owned_source(db, user.id, source_resume_id, lock=True)
    latest = db.scalar(
        select(func.max(ResumeVersion.version_number)).where(
            ResumeVersion.user_id == user.id,
            ResumeVersion.source_resume_id == source_resume_id,
        )
    )
    version = ResumeVersion(
        user_id=user.id,
        source_resume_id=source_resume_id,
        version_number=(latest or 0) + 1,
        variant_name=body.variant_name,
        content=body.content,
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return version
