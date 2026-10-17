"""Unit tests for the learning-recommendation service and the curated
resource data (Phase 4).

Covers known/unknown skills, empty and duplicate inputs, the fallback
general-guidance behaviour, the stable response shape, and the
integrity of every curated entry (URL scheme/hostname, non-empty
metadata, allowed resource types, normalized keys).
"""

from urllib.parse import urlsplit

import pytest

from backend.app.data.learning_resources import CURATED_RESOURCES
from backend.app.services.learning import build_recommendations
from backend.app.utils.text import normalize_skill_name


RECOMMENDATION_KEYS = {
    "skill",
    "normalized_skill",
    "resource",
    "suggestion",
}

RESOURCE_KEYS = {"title", "provider", "url", "type", "relevance"}


# ---------------------------------------------------------------------
# build_recommendations
# ---------------------------------------------------------------------


def test_known_skill_gets_curated_resource():
    result = build_recommendations(["Docker"])
    assert len(result) == 1
    entry = result[0]
    assert entry["skill"] == "Docker"
    assert entry["normalized_skill"] == "docker"
    assert entry["suggestion"] is None
    assert entry["resource"] == CURATED_RESOURCES["docker"]
    assert entry["resource"]["url"] == "https://docs.docker.com/"


def test_unknown_skill_gets_general_guidance_without_link():
    result = build_recommendations(["Quantum Flux"])
    assert len(result) == 1
    entry = result[0]
    assert entry["normalized_skill"] == "quantum flux"
    assert entry["resource"] is None
    assert entry["suggestion"] is not None
    assert "Quantum Flux" in entry["suggestion"]
    assert "http" not in entry["suggestion"]


def test_empty_and_none_inputs():
    assert build_recommendations([]) == []
    assert build_recommendations(None) == []


def test_duplicate_normalized_skills_collapse_first_display_wins():
    result = build_recommendations(["Docker", "docker", "  DOCKER "])
    assert len(result) == 1
    assert result[0]["skill"] == "Docker"
    assert result[0]["normalized_skill"] == "docker"


def test_malformed_entries_are_skipped_not_fatal():
    result = build_recommendations(["Docker", 42, None, ""])
    assert [entry["normalized_skill"] for entry in result] == ["docker"]


def test_each_entry_has_stable_keys():
    result = build_recommendations(["Python", "Quantum"])
    assert len(result) == 2
    for entry in result:
        assert set(entry) == RECOMMENDATION_KEYS


def test_multiple_skills_preserve_input_order():
    result = build_recommendations(["Kubernetes", "Python", "Docker"])
    assert [entry["normalized_skill"] for entry in result] == [
        "kubernetes",
        "python",
        "docker",
    ]


# ---------------------------------------------------------------------
# Curated resource data integrity
# ---------------------------------------------------------------------


def test_curated_mapping_is_not_trivially_small():
    assert len(CURATED_RESOURCES) >= 40


def test_all_curated_keys_are_in_normalized_form():
    for key in CURATED_RESOURCES:
        assert key == normalize_skill_name(key), f"key not normalized: {key!r}"


def test_all_curated_entries_have_complete_metadata():
    for key, resource in CURATED_RESOURCES.items():
        assert set(resource) == RESOURCE_KEYS, key
        for field in ("title", "provider", "relevance"):
            value = resource[field]
            assert isinstance(value, str) and value.strip(), (key, field)
        assert resource["type"] in ("documentation", "course", "tutorial"), key


def test_all_curated_urls_are_http_or_https_with_hostname():
    for key, resource in CURATED_RESOURCES.items():
        url = resource["url"]
        assert " " not in url, key
        parts = urlsplit(url)
        assert parts.scheme.lower() in ("http", "https"), key
        assert parts.hostname, key


def test_curated_urls_have_no_placeholders_or_sample_domains():
    for key, resource in CURATED_RESOURCES.items():
        url = resource["url"].lower()
        assert "example.com" not in url, key
        assert "todo" not in url, key
        assert "placeholder" not in url, key
        assert "lorem" not in url, key


def test_well_known_resources_are_curated():
    assert CURATED_RESOURCES["python"]["url"] == "https://docs.python.org/"
    assert CURATED_RESOURCES["docker"]["url"] == "https://docs.docker.com/"
    assert CURATED_RESOURCES["kubernetes"]["url"] == "https://kubernetes.io/docs/"
    assert CURATED_RESOURCES["react"]["url"] == "https://react.dev/learn"


def test_skill_extractor_vocabulary_skills_have_broad_coverage():
    """Most skills the job-description extractor can detect also have a
    curated resource; the rest fall back to general guidance.

    Skipped (not failed) in lean environments without spaCy, since
    ``skill_extractor`` loads a model at import time; the full test
    process usually has the real module or the harness stub already.
    """

    try:
        from backend.app.ai.skill_extractor import SKILL_VOCABULARY
    except Exception:
        pytest.skip("skill_extractor not importable without the ML stack")

    covered = set(CURATED_RESOURCES)
    total = len(SKILL_VOCABULARY)
    overlap = len(covered & set(SKILL_VOCABULARY))
    assert overlap >= 0.6 * total
