import pytest
from pydantic import ValidationError

from backend.app.schemas.resume_version import ResumeHeader


def test_resume_header_normalizes_name_and_contact_lines():
    header = ResumeHeader.model_validate({
        "name": "  Maya   Candidate ",
        "contact_lines": [" maya@example.test ", "", "https://example.test/maya"],
    })

    assert header.model_dump() == {
        "name": "Maya Candidate",
        "contact_lines": ["maya@example.test", "https://example.test/maya"],
    }


@pytest.mark.parametrize("payload", [
    {"name": "Candidate", "contact_lines": ["one", "two", "three", "four"]},
    {"name": "Candidate", "contact_lines": ["x" * 201]},
    {"name": "   "},
    {"name": "Candidate", "unvalidated": "extra"},
])
def test_resume_header_rejects_invalid_contact_data(payload):
    with pytest.raises(ValidationError):
        ResumeHeader.model_validate(payload)
