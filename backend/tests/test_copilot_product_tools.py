from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from backend.app.services.copilot_product_tools import build_candidate_read_registry
from backend.app.services.copilot_runtime import ActorContext, ToolCallBudget, ToolRuntimeError


def test_resume_summary_is_scoped_to_server_actor_and_returns_metadata_only():
    resume = SimpleNamespace(
        id=7,
        filename="resume.pdf",
        uploaded_at=datetime(2026, 10, 30),
        extracted_text="Python and SQL experience",
        skills=["Python", "SQL"],
    )
    db = Mock()
    db.scalar.return_value = resume
    registry = build_candidate_read_registry(db)

    result = registry.execute(
        "get_resume_summary",
        {"resume_id": 7},
        ActorContext(user_id=42, role="candidate"),
        ToolCallBudget(),
    )

    assert result == {
        "status": "ok",
        "resume_id": 7,
        "filename": "resume.pdf",
        "uploaded_at": "2026-10-30T00:00:00",
        "extracted_characters": len("Python and SQL experience"),
        "skills": ["Python", "SQL"],
        "skill_count": 2,
    }
    statement = db.scalar.call_args.args[0]
    compiled = str(statement.compile(compile_kwargs={"literal_binds": True}))
    assert "resumes.user_id = 42" in compiled
    assert "extracted_text" not in result


def test_resume_summary_does_not_accept_user_id_from_tool_arguments():
    db = Mock()
    registry = build_candidate_read_registry(db)

    with pytest.raises(ToolRuntimeError) as error:
        registry.execute(
            "get_resume_summary",
            {"resume_id": 7, "user_id": 999},
            ActorContext(user_id=42, role="candidate"),
            ToolCallBudget(),
        )

    assert error.value.code == "invalid_arguments"
    db.scalar.assert_not_called()


def test_match_explanation_uses_only_authenticated_users_snapshot():
    resume = SimpleNamespace(id=7)
    match = SimpleNamespace(
        external_id="job-1",
        title="Python Developer",
        company="Example Co",
        location="India",
        semantic_score=0.8,
        skill_match=0.5,
        hybrid_score=0.71,
        matched_skills=["Python"],
    )
    db = Mock()
    db.scalar.side_effect = [resume, match]
    registry = build_candidate_read_registry(db)

    result = registry.execute(
        "explain_job_match",
        {"resume_id": 7, "job_external_id": "job-1"},
        ActorContext(user_id=42, role="candidate"),
        ToolCallBudget(),
    )

    assert result["status"] == "ok"
    assert result["scores"]["hybrid"] == 0.71
    assert result["matched_skills"] == ["Python"]
    match_query = db.scalar.call_args_list[1].args[0]
    compiled = str(match_query.compile(compile_kwargs={"literal_binds": True}))
    assert "matched_jobs.user_id = 42" in compiled
    assert "matched_jobs.external_id = 'job-1'" in compiled


def test_missing_resume_returns_not_found_without_exposing_other_users_data():
    db = Mock()
    db.scalar.return_value = None
    registry = build_candidate_read_registry(db)

    result = registry.execute(
        "get_resume_summary",
        {"resume_id": 7},
        ActorContext(user_id=42, role="candidate"),
        ToolCallBudget(),
    )

    assert result == {"status": "not_found"}
