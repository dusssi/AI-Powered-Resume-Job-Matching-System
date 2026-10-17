"""Unit tests for provider job normalization (Phase 4 review fix).

``normalize_job`` had no direct tests; the Phase 4 review found that
present-but-``null`` provider fields (e.g. ``"redirect_url": null``)
survived normalization as ``None`` and later broke the skill-gap
response model with a validation 500. These tests pin the coercion
contract: valid strings pass through unchanged, missing keys and
``null`` become ``""`` (the pre-existing missing-key convention), and
other scalar values are stringified rather than surfaced as ``None``.
"""

from backend.app.jobs.job_normalizer import normalize_job


def _valid_job() -> dict:
    return {
        "id": "IN-1",
        "title": "Senior Python Developer",
        "description": "Python and Docker.",
        "company": {"display_name": "TestCo"},
        "location": {"display_name": "Delhi"},
        "redirect_url": "https://jobs.example.test/IN-1",
        "created": "2026-10-01T00:00:00",
        "contract_time": "full_time",
        "category": {"label": "Engineering"},
    }


def test_valid_fields_pass_through_unchanged():
    normalized = normalize_job(_valid_job())

    assert normalized == {
        "external_id": "IN-1",
        "title": "Senior Python Developer",
        "description": "Python and Docker.",
        "company": "TestCo",
        "location": "Delhi",
        "url": "https://jobs.example.test/IN-1",
        "created_at": "2026-10-01T00:00:00",
        "contract_time": "full_time",
        "category": "Engineering",
    }


def test_missing_keys_become_empty_strings():
    normalized = normalize_job({"id": "IN-2"})

    assert normalized["external_id"] == "IN-2"
    assert normalized["title"] == ""
    assert normalized["description"] == ""
    assert normalized["company"] == ""
    assert normalized["location"] == ""
    assert normalized["url"] == ""
    assert normalized["contract_time"] == ""
    assert normalized["category"] == ""


def test_null_fields_become_empty_strings():
    job = _valid_job()
    for field in (
        "title",
        "description",
        "redirect_url",
        "contract_time",
        "category",
    ):
        job[field] = None
    job["company"] = None
    job["location"] = None

    normalized = normalize_job(job)

    assert normalized["external_id"] == "IN-1"
    assert normalized["title"] == ""
    assert normalized["description"] == ""
    assert normalized["company"] == ""
    assert normalized["location"] == ""
    assert normalized["url"] == ""
    assert normalized["contract_time"] == ""
    assert normalized["category"] == ""
    # Every downstream string consumer must receive a str.
    for key in (
        "title",
        "description",
        "company",
        "location",
        "url",
        "contract_time",
        "category",
    ):
        assert isinstance(normalized[key], str), key


def test_nested_null_display_names_become_empty_strings():
    job = _valid_job()
    job["company"] = {"display_name": None}
    job["location"] = {"display_name": None}
    job["category"] = {"label": None}

    normalized = normalize_job(job)

    assert normalized["company"] == ""
    assert normalized["location"] == ""
    assert normalized["category"] == ""


def test_unexpected_scalar_values_are_stringified_not_nulled():
    job = _valid_job()
    job["title"] = 123
    job["company"] = {"display_name": 42}

    normalized = normalize_job(job)

    assert normalized["title"] == "123"
    assert normalized["company"] == "42"


def test_empty_strings_stay_empty():
    job = _valid_job()
    job["title"] = ""
    job["redirect_url"] = ""

    normalized = normalize_job(job)

    assert normalized["title"] == ""
    assert normalized["url"] == ""
