"""Phase 3 tests: candidate-scoped discovery and the shared 70/30 formula."""
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.career_copilot import router as copilot_router
from backend.app.database.connection import SessionLocal
from backend.app.models.matched_job import MatchedJob
from backend.app.models.profile import CandidateProfile, ProfileSkill
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.scoring import FORMULA, calculate_hybrid_score
from backend.app.services.security import create_access_token

app = FastAPI()
app.include_router(copilot_router)
client = TestClient(app)


def _user(role="candidate"):
    session = SessionLocal()
    try:
        user = User(
            name="Discovery User",
            email=f"discovery-{uuid.uuid4().hex}@example.test",
            password_hash="test-hash",
            role=role,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
    finally:
        session.close()


def _headers(user):
    return {"Authorization": "Bearer " + create_access_token(user_id=user.id, email=user.email)}


def _resume(user, filename="latest.pdf", uploaded_at=None, skills=("Python", "SQL")):
    session = SessionLocal()
    try:
        resume = Resume(
            user_id=user.id,
            filename=filename,
            file_path=f"/tmp/{uuid.uuid4().hex}.pdf",
            extracted_text="Backend engineer with Python and SQL.",
            skills=list(skills),
            **({"uploaded_at": uploaded_at} if uploaded_at else {}),
        )
        session.add(resume)
        session.commit()
        return resume.id
    finally:
        session.close()


def _match(user, resume_id, external_id, hybrid, semantic, skill, matched=("Python",)):
    session = SessionLocal()
    try:
        session.add(MatchedJob(
            user_id=user.id,
            resume_id=resume_id,
            external_id=external_id,
            title=f"Role {external_id}",
            company="Example Co",
            location="Remote",
            url=f"https://jobs.example.test/{external_id}",
            description="Python, SQL and Docker.",
            semantic_score=semantic,
            skill_match=skill,
            hybrid_score=hybrid,
            matched_skills=list(matched),
        ))
        session.commit()
    finally:
        session.close()


def test_shared_formula_is_the_single_source_of_truth():
    assert FORMULA == "0.70 * semantic + 0.30 * skill"
    assert calculate_hybrid_score(1.0, 0.0) == pytest.approx(0.70)
    assert calculate_hybrid_score(0.5, 0.5) == pytest.approx(0.50)


def test_candidate_context_discovers_the_latest_resume_and_best_matches():
    user = _user()
    from datetime import datetime
    _resume(user, filename="older.pdf", uploaded_at=datetime(2024, 1, 1))
    latest = _resume(user, filename="newest.pdf", uploaded_at=datetime(2025, 5, 1))
    _match(user, latest, "job-low", hybrid=0.31, semantic=0.30, skill=0.33)
    _match(user, latest, "job-high", hybrid=0.82, semantic=0.85, skill=0.75)

    response = client.post(
        "/copilot/tools/execute",
        headers=_headers(user),
        json={"tool_name": "get_candidate_context", "arguments": {}},
    )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    assert result["status"] == "ok"
    assert result["resume"]["filename"] == "newest.pdf"
    assert result["resume"]["resume_id"] == latest
    assert [match["external_id"] for match in result["matches"]] == ["job-high", "job-low"]
    assert result["matches"][0]["hybrid_score"] == pytest.approx(0.82)
    assert result["scoring_formula"] == FORMULA
    assert "skill_gap_available" in result
    assert result["learning_recommendations"]
    assert "access_price" in result["learning_recommendations"][0]
    assert "certificate_price" in result["learning_recommendations"][0]
    assert result["learning_roadmap"] == []


def test_discovery_learning_progress_is_owned():
    from backend.app.models.learning import LearningItem
    owner, other = _user(), _user()
    _resume(owner)
    _resume(other)
    with SessionLocal() as db:
        db.add(LearningItem(user_id=owner.id, skill="python", normalized_skill="python",
            resource_key="kaggle-python", resource_title="Private learning entry", resource_provider="Kaggle Learn",
            resource_url="https://www.kaggle.com/learn/python", resource_type="course", status="completed"))
        db.commit()
    for user, count in ((owner, 1), (other, 0)):
        response = client.post("/copilot/tools/execute", headers=_headers(user),
            json={"tool_name": "get_candidate_context", "arguments": {}})
        assert response.status_code == 200
        assert len(response.json()["result"]["learning_roadmap"]) == count


def test_candidate_context_is_scoped_to_the_authenticated_candidate():
    owner = _user()
    other = _user()
    resume_id = _resume(owner, filename="owner.pdf")
    _match(owner, resume_id, "job-1", hybrid=0.9, semantic=0.9, skill=0.9)

    response = client.post(
        "/copilot/tools/execute",
        headers=_headers(other),
        json={"tool_name": "get_candidate_context", "arguments": {}},
    )
    assert response.status_code == 200
    assert response.json()["result"]["status"] == "no_resume"
    assert "owner.pdf" not in response.text


def test_tools_resolve_latest_resume_and_best_match_without_ids():
    user = _user()
    resume_id = _resume(user)
    _match(user, resume_id, "job-a", hybrid=0.40, semantic=0.40, skill=0.40)
    _match(user, resume_id, "job-b", hybrid=0.77, semantic=0.80, skill=0.70)

    summary = client.post(
        "/copilot/tools/execute",
        headers=_headers(user),
        json={"tool_name": "get_resume_summary", "arguments": {}},
    ).json()["result"]
    assert summary["status"] == "ok"
    assert summary["resume_id"] == resume_id
    assert summary["resolved_from"] == "latest"

    explained = client.post(
        "/copilot/tools/execute",
        headers=_headers(user),
        json={"tool_name": "explain_job_match", "arguments": {}},
    ).json()["result"]
    assert explained["status"] == "ok"
    assert explained["job"]["external_id"] == "job-b"
    assert explained["scores"]["formula"] == FORMULA
    assert explained["scores"]["computed_hybrid"] == pytest.approx(
        explained["scores"]["hybrid"], abs=1e-9
    )


def test_explicit_foreign_ids_fail_closed():
    owner = _user()
    other = _user()
    resume_id = _resume(owner)
    _match(owner, resume_id, "job-1", hybrid=0.5, semantic=0.5, skill=0.5)

    result = client.post(
        "/copilot/tools/execute",
        headers=_headers(other),
        json={"tool_name": "get_resume_summary", "arguments": {"resume_id": resume_id}},
    ).json()["result"]
    assert result == {"status": "not_found"}

    explained = client.post(
        "/copilot/tools/execute",
        headers=_headers(other),
        json={"tool_name": "explain_job_match", "arguments": {"job_external_id": "job-1"}},
    ).json()["result"]
    assert explained == {"status": "not_found"}


def test_recruiters_cannot_use_candidate_tools():
    recruiter = _user(role="recruiter")
    response = client.post(
        "/copilot/tools/execute",
        headers=_headers(recruiter),
        json={"tool_name": "get_candidate_context", "arguments": {}},
    )
    assert response.status_code in {401, 403}


def test_tool_arguments_are_allowlisted():
    user = _user()
    response = client.post(
        "/copilot/tools/execute",
        headers=_headers(user),
        json={"tool_name": "get_candidate_context", "arguments": {"user_id": 1}},
    )
    assert response.status_code == 400
    assert response.json()["detail"]
