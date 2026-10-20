"""Unit tests for matched-job snapshot persistence (FR-19).

Snapshots keep a candidate's match results and skill-gap
analysis meaningful after a live listing disappears. These
tests use the real SQLite test database and the genuine
ORM models (no ML or provider access is needed).
"""

import uuid

from backend.app.database.connection import SessionLocal
from backend.app.models import Resume, User
from backend.app.services.match_snapshot import (
    find_job_snapshot,
    save_match_snapshots,
    snapshot_as_job,
)


def _seed_user_with_resume():
    session = SessionLocal()
    try:
        user = User(
            name="Snapshot User",
            email=f"{uuid.uuid4().hex}@example.test",
            password_hash="not-a-real-hash",
        )
        session.add(user)
        session.flush()
        resume = Resume(
            user_id=user.id,
            filename="resume.pdf",
            file_path="/tmp/not-a-real-file.pdf",
            extracted_text="Python developer",
            skills=["python"],
        )
        session.add(resume)
        session.commit()
        session.refresh(user)
        session.refresh(resume)
        user_id, resume_id = user.id, resume.id
        return user_id, resume_id
    finally:
        session.close()


RESULTS = [
    {
        "external_id": "JOB-1",
        "title": "Python Developer",
        "company": "Acme",
        "location": "Bengaluru",
        "url": "https://jobs.example/JOB-1",
        "semantic_score": 0.9,
        "skill_match": 0.8,
        "hybrid_score": 0.87,
        "matched_skills": ["python"],
    }
]

JOBS = [
    {
        # Normalized provider shape (as returned by
        # rank_live_jobs): scalar strings, not nested dicts.
        "external_id": "JOB-1",
        "title": "Python Developer",
        "description": "Build Python APIs with FastAPI.",
        "company": "Acme",
        "location": "Bengaluru",
        "url": "https://jobs.example/JOB-1",
        "created_at": "2026-01-01T00:00:00",
        "contract_time": "full_time",
        "category": "Engineering",
    }
]


def test_save_persists_a_snapshot():
    user_id, resume_id = _seed_user_with_resume()
    session = SessionLocal()
    try:
        save_match_snapshots(
            session,
            user_id=user_id,
            resume_id=resume_id,
            results=RESULTS,
            jobs=JOBS,
        )

        snapshot = find_job_snapshot(
            session, resume_id=resume_id, external_id="JOB-1"
        )

        assert snapshot is not None
        assert snapshot.user_id == user_id
        assert snapshot.resume_id == resume_id
        assert snapshot.title == "Python Developer"
        assert snapshot.description == (
            "Build Python APIs with FastAPI."
        )
        assert snapshot.hybrid_score == 0.87
        assert snapshot.matched_skills == ["python"]
    finally:
        session.close()


def test_save_replaces_previous_snapshots():
    user_id, resume_id = _seed_user_with_resume()

    first_jobs = [dict(JOBS[0], external_id="OLD-1", id="OLD-1")]
    first_results = [dict(RESULTS[0], external_id="OLD-1")]

    session = SessionLocal()
    try:
        save_match_snapshots(
            session,
            user_id=user_id,
            resume_id=resume_id,
            results=first_results,
            jobs=first_jobs,
        )
        assert (
            find_job_snapshot(
                session,
                resume_id=resume_id,
                external_id="OLD-1",
            )
            is not None
        )

        # A new match run replaces the snapshot set.
        save_match_snapshots(
            session,
            user_id=user_id,
            resume_id=resume_id,
            results=RESULTS,
            jobs=JOBS,
        )

        assert (
            find_job_snapshot(
                session,
                resume_id=resume_id,
                external_id="OLD-1",
            )
            is None
        )
        assert (
            find_job_snapshot(
                session,
                resume_id=resume_id,
                external_id="JOB-1",
            )
            is not None
        )
    finally:
        session.close()


def test_snapshot_without_backing_job_is_skipped():
    user_id, resume_id = _seed_user_with_resume()

    orphan_result = [dict(RESULTS[0], external_id="NOPE")]

    session = SessionLocal()
    try:
        save_match_snapshots(
            session,
            user_id=user_id,
            resume_id=resume_id,
            results=orphan_result,
            jobs=JOBS,  # does not contain NOPE
        )

        assert (
            find_job_snapshot(
                session,
                resume_id=resume_id,
                external_id="NOPE",
            )
            is None
        )
    finally:
        session.close()


def test_find_snapshot_returns_none_when_absent():
    user_id, resume_id = _seed_user_with_resume()
    session = SessionLocal()
    try:
        assert (
            find_job_snapshot(
                session,
                resume_id=resume_id,
                external_id="MISSING",
            )
            is None
        )
    finally:
        session.close()


def test_snapshot_as_job_normalized_shape():
    user_id, resume_id = _seed_user_with_resume()
    session = SessionLocal()
    try:
        save_match_snapshots(
            session,
            user_id=user_id,
            resume_id=resume_id,
            results=RESULTS,
            jobs=JOBS,
        )
        snapshot = find_job_snapshot(
            session, resume_id=resume_id, external_id="JOB-1"
        )

        job = snapshot_as_job(snapshot)

        assert job == {
            "external_id": "JOB-1",
            "title": "Python Developer",
            "description": "Build Python APIs with FastAPI.",
            "company": "Acme",
            "location": "Bengaluru",
            "url": "https://jobs.example/JOB-1",
            "created_at": None,
            "contract_time": "full_time",
            "category": "Engineering",
        }
    finally:
        session.close()
