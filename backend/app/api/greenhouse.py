"""Recruiter-only Greenhouse Harvest v3 sync and status endpoints."""

from datetime import datetime
import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..integrations.greenhouse import GreenhouseClient, GreenhouseConfig, GreenhouseError
from ..models.greenhouse import GreenhouseApplicationMapping, GreenhouseRecordMapping, GreenhouseSyncRun
from ..models.recruiter import JobPosting
from ..models.user import User
from ..services.auth import require_recruiter
from ..services.greenhouse_sync import sync_applications, sync_candidate_ids, sync_job_posts

router = APIRouter(
    prefix="/integrations/greenhouse",
    tags=["Greenhouse Integration"],
    dependencies=[Depends(require_recruiter)],
)


def _configured() -> bool:
    return bool(os.getenv("GREENHOUSE_CLIENT_ID", "").strip() and os.getenv("GREENHOUSE_CLIENT_SECRET", "").strip())


def _client() -> GreenhouseClient:
    try:
        return GreenhouseClient(GreenhouseConfig.from_env())
    except GreenhouseError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


def _run_payload(run: GreenhouseSyncRun) -> dict:
    return {
        "id": run.id,
        "entity_type": run.entity_type,
        "direction": run.direction,
        "status": run.status,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "items_seen": run.items_seen,
        "items_created": run.items_created,
        "items_updated": run.items_updated,
        "items_skipped": run.items_skipped,
        "error_code": run.error_code,
    }


def _recruiter_mapping_counts(db: Session, recruiter_id: int) -> dict[str, int]:
    """Count only records linked to local jobs owned by the requesting recruiter."""
    jobs = db.scalar(
        select(func.count(GreenhouseRecordMapping.id))
        .join(JobPosting, JobPosting.id == GreenhouseRecordMapping.local_job_posting_id)
        .where(
            GreenhouseRecordMapping.object_type == "job",
            JobPosting.recruiter_id == recruiter_id,
        )
    ) or 0
    applications = db.scalar(
        select(func.count(GreenhouseApplicationMapping.id))
        .join(JobPosting, JobPosting.id == GreenhouseApplicationMapping.local_job_posting_id)
        .where(JobPosting.recruiter_id == recruiter_id)
    ) or 0
    candidates = db.scalar(
        select(func.count(func.distinct(GreenhouseRecordMapping.id)))
        .join(
            GreenhouseApplicationMapping,
            GreenhouseApplicationMapping.greenhouse_candidate_id == GreenhouseRecordMapping.greenhouse_id,
        )
        .join(JobPosting, JobPosting.id == GreenhouseApplicationMapping.local_job_posting_id)
        .where(
            GreenhouseRecordMapping.object_type == "candidate",
            JobPosting.recruiter_id == recruiter_id,
        )
    ) or 0
    return {"jobs": int(jobs), "candidates": int(candidates), "applications": int(applications)}


@router.get("/status")
def greenhouse_status(user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    # OAuth credentials are shared at organization level; audit visibility is not.
    last_runs = db.scalars(
        select(GreenhouseSyncRun)
        .where(GreenhouseSyncRun.actor_user_id == user.id)
        .order_by(GreenhouseSyncRun.started_at.desc(), GreenhouseSyncRun.id.desc())
        .limit(12)
    ).all()
    latest_by_entity = {}
    for run in last_runs:
        latest_by_entity.setdefault(run.entity_type, _run_payload(run))
    verified = any(run.status in {"succeeded", "partial"} for run in last_runs)
    configured = _configured()
    return {
        "configured": configured,
        "connection_state": "not_configured" if not configured else ("verified" if verified else "configured_unverified"),
        "authorizing_user_configured": bool(os.getenv("GREENHOUSE_AUTHORIZING_USER_ID", "").strip()),
        "mapping_counts": _recruiter_mapping_counts(db, user.id),
        "last_syncs": latest_by_entity,
        "integration_scope": "organization_shared_recruiter_workspace_scoped",
        "required_permissions": [
            "Greenhouse Harvest v3 OAuth client credentials",
            "A Site Admin authorizing user for list endpoints",
            "Read access to job posts, candidates and applications",
        ],
        "external_writes_enabled": False,
        "external_writes_note": "Sync is read-only. Candidate export requires a separate candidate-consent and recruiter-confirmation workflow.",
    }


def _perform_sync(entity: str, user: User, db: Session):
    client = _client()
    run = GreenhouseSyncRun(
        actor_user_id=user.id,
        entity_type=entity,
        direction="import",
        status="running",
        started_at=datetime.utcnow(),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    run_id = run.id

    try:
        if entity == "jobs":
            records = client.list_all(
                "/v3/job_posts",
                params={"per_page": 100, "internal": False, "live": True,
                        "fields": ["id", "job_id", "title", "content", "public_url", "updated_at", "live"]},
            )
            counts = sync_job_posts(db, records, user.id)
        elif entity == "candidates":
            records = client.list_all("/v3/candidates", params={"per_page": 100, "fields": ["id"]})
            counts = sync_candidate_ids(db, records)
        elif entity == "applications":
            records = client.list_all(
                "/v3/applications",
                params={"per_page": 100, "fields": ["id", "candidate_id", "job_id", "status"]},
            )
            counts = sync_applications(db, records)
        else:
            raise HTTPException(status_code=404, detail="Unknown Greenhouse sync entity.")

        db.flush()
        run = db.get(GreenhouseSyncRun, run_id)
        run.items_seen = counts["items_seen"]
        run.items_created = counts["items_created"]
        run.items_updated = counts["items_updated"]
        run.items_skipped = counts["items_skipped"]
        run.status = "partial" if counts["items_skipped"] else "succeeded"
        run.completed_at = datetime.utcnow()
        db.commit()
        return _run_payload(run)
    except GreenhouseError as exc:
        db.rollback()
        run = db.get(GreenhouseSyncRun, run_id)
        run.status = "failed"
        run.completed_at = datetime.utcnow()
        run.error_code = "provider_permission_or_request_error"
        db.commit()
        raise HTTPException(status_code=502, detail=str(exc)) from None
    except HTTPException:
        db.rollback()
        run = db.get(GreenhouseSyncRun, run_id)
        run.status = "failed"
        run.completed_at = datetime.utcnow()
        run.error_code = "invalid_sync_request"
        db.commit()
        raise
    except Exception:
        db.rollback()
        run = db.get(GreenhouseSyncRun, run_id)
        run.status = "failed"
        run.completed_at = datetime.utcnow()
        run.error_code = "internal_sync_error"
        db.commit()
        raise HTTPException(status_code=500, detail="Greenhouse sync failed. Check the sync run details.") from None


@router.post("/sync/jobs")
def sync_greenhouse_jobs(user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    return _perform_sync("jobs", user, db)


@router.post("/sync/candidates")
def sync_greenhouse_candidates(user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    return _perform_sync("candidates", user, db)


@router.post("/sync/applications")
def sync_greenhouse_applications(user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    return _perform_sync("applications", user, db)


@router.get("/runs")
def list_greenhouse_sync_runs(user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    runs = db.scalars(
        select(GreenhouseSyncRun)
        .where(GreenhouseSyncRun.actor_user_id == user.id)
        .order_by(GreenhouseSyncRun.started_at.desc(), GreenhouseSyncRun.id.desc())
        .limit(20)
    ).all()
    return [_run_payload(run) for run in runs]
