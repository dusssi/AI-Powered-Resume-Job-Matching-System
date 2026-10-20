"""Persistence of ranked job-match snapshots (FR-19).

Live listings disappear from the provider. To keep a
candidate's match results and the skill-gap analysis for a
selected job meaningful over time, the matching pipeline stores
a snapshot of every job it returns, keyed by
``(resume_id, external_id)``.

Each match run replaces the resume's previous snapshots, so a
resume never accumulates stale or duplicate rows for the same
listing while the analysis the candidate originally saw stays
available offline.
"""

from sqlalchemy import select

from ..models.matched_job import MatchedJob


def save_match_snapshots(db, *, user_id, resume_id, results, jobs):
    """Persist the current top-ranked matches for a resume.

    ``results`` are the ranked match payloads and ``jobs`` the
    full normalized provider jobs they were drawn from. Existing
    snapshots for this resume are replaced atomically.
    """

    jobs_by_id = {
        job.get("external_id"): job
        for job in jobs
        if isinstance(job, dict)
    }

    # Replace this resume's snapshots in one transaction so a
    # run never leaves a mix of old and new rows.
    db.query(MatchedJob).filter(
        MatchedJob.resume_id == resume_id,
        MatchedJob.user_id == user_id,
    ).delete(synchronize_session=False)

    for result in results:
        external_id = result.get("external_id")
        job = jobs_by_id.get(external_id)

        if job is None:
            # A result without a backing provider record cannot
            # be snapshotted; skip it rather than store blanks.
            continue

        db.add(
            MatchedJob(
                user_id=user_id,
                resume_id=resume_id,
                external_id=str(external_id),
                title=job.get("title") or "",
                company=job.get("company") or "",
                location=job.get("location") or "",
                url=job.get("url") or "",
                category=job.get("category"),
                contract_time=job.get("contract_time"),
                description=job.get("description") or "",
                semantic_score=float(result.get("semantic_score", 0.0)),
                skill_match=float(result.get("skill_match", 0.0)),
                hybrid_score=float(result.get("hybrid_score", 0.0)),
                matched_skills=list(result.get("matched_skills") or []),
            )
        )

    db.commit()


def find_job_snapshot(db, *, resume_id, external_id):
    """Return the stored snapshot ORM row for one match, or None."""

    return db.scalar(
        select(MatchedJob).where(
            MatchedJob.resume_id == resume_id,
            MatchedJob.external_id == str(external_id),
        )
    )


def snapshot_as_job(snapshot) -> dict:
    """Return a snapshot in the normalized-provider-job shape.

    The skill-gap pipeline consumes normalized job dicts; this
    adapter lets a stored snapshot stand in for a live provider
    record without the caller branching on the source.
    """

    return {
        "external_id": snapshot.external_id,
        "title": snapshot.title or "",
        "description": snapshot.description or "",
        "company": snapshot.company or "",
        "location": snapshot.location or "",
        "url": snapshot.url or "",
        "created_at": None,
        "contract_time": snapshot.contract_time or "",
        "category": snapshot.category or "",
    }
