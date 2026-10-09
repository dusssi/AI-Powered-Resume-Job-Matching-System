"""Profile completeness scoring for the Candidate Profile API (PR 2A).

The rubric is intentionally transparent: every profile section carries a
fixed weight and the *currently implemented* sections sum to exactly
``COMPLETENESS_CEILING`` (83). A fully completed profile therefore reads
83%, never 100%.

Why a ceiling? The remaining 17 points are reserved for enrichment that is
deliberately out of scope for PR 2A and will be unlocked in PR 2B (for
example resume auto-import strength and verification signals). This
temporary 83% ceiling is an accepted, documented product decision -- see
docs/stage2-pr2a-api.md ("Completeness ceiling").

This module is pure computation over an already-loaded
``CandidateProfile`` ORM object; it performs no database access itself.
"""

from ..schemas.profile import Completeness


# Weights of the sections scored in PR 2A. They MUST sum to
# COMPLETENESS_CEILING; the gap to 100 is reserved for PR 2B.
_SECTION_WEIGHTS: dict[str, int] = {
    "basics": 20,
    "preferences": 10,
    "experience": 15,
    "education": 12,
    "skills": 15,
    "projects": 8,
    "certifications": 3,
}

COMPLETENESS_CEILING = sum(_SECTION_WEIGHTS.values())  # 83

# Basics fields that count towards the "basics" section. Contact links
# (LinkedIn / portfolio / GitHub) are intentionally excluded: they are
# optional enrichment, not core profile completeness.
_BASICS_FIELDS = (
    "headline",
    "professional_summary",
    "current_city",
    "current_country",
    "phone",
    "experience_level",
    "total_experience_years",
)

# Number of distinct skills at which the "skills" section is complete.
_SKILLS_FULL = 5
_SKILLS_PARTIAL = 1


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def _basics_ratio(profile) -> float:
    filled = sum(
        1
        for field in _BASICS_FIELDS
        if getattr(profile, field) not in (None, "")
    )
    return _ratio(filled, len(_BASICS_FIELDS))


def _preferences_ratio(profile) -> float:
    checks = (
        bool(profile.preferred_domains),
        bool(profile.preferred_roles),
        bool(profile.preferred_work_modes),
        bool(profile.career_goals) or bool(profile.open_to_relocation),
    )
    return _ratio(sum(checks), len(checks))


def _skills_ratio(profile) -> float:
    count = len(profile.skills)
    if count >= _SKILLS_FULL:
        return 1.0
    if count >= _SKILLS_PARTIAL:
        return 0.5
    return 0.0


def _presence_ratio(rows) -> float:
    return 1.0 if rows else 0.0


def compute_completeness(profile) -> Completeness:
    """Return the :class:`Completeness` for a loaded profile.

    ``percent`` is rounded and bounded above by ``COMPLETENESS_CEILING``
    by construction. ``missing_sections`` lists every section that is not
    yet fully complete (a partially-filled section such as 1-4 skills is
    reported as missing until it reaches its full threshold).
    """

    ratios = {
        "basics": _basics_ratio(profile),
        "preferences": _preferences_ratio(profile),
        "experience": _presence_ratio(profile.experience),
        "education": _presence_ratio(profile.education),
        "skills": _skills_ratio(profile),
        "projects": _presence_ratio(profile.projects),
        "certifications": _presence_ratio(profile.certifications),
    }

    percent = round(
        sum(_SECTION_WEIGHTS[name] * ratio for name, ratio in ratios.items())
    )

    # Defensive: the rubric can never exceed its ceiling or go negative.
    percent = max(0, min(COMPLETENESS_CEILING, percent))

    missing = [name for name, ratio in ratios.items() if ratio < 1.0]

    return Completeness(percent=percent, missing_sections=missing)
