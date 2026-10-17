"""Pure skill-name logic for the Candidate Profile skill API (PR 2B).

These helpers contain no database, HTTP or ML imports, so they can be
unit-tested directly and shared by the suggestion and resume-confirmation
endpoints. All comparisons use the single normalizer in
``backend.app.utils.text`` (the same one backing ``ProfileSkill.normalized_name``).
"""

from ..utils.text import normalize_skill_name


def tidy_skill_name(value: str) -> str:
    """Return the stored display form: trimmed with single internal spaces."""

    return " ".join(value.split())


def unique_skills(names) -> list[tuple[str, str]]:
    """Return ``(display_name, normalized_name)`` pairs, first one wins.

    ``names`` may be ``None`` and may contain non-strings (for example a
    malformed legacy resume payload); such entries are skipped rather than
    raising. Deduplication is by normalized name, so ``"Python"`` and
    ``" python "`` collapse into a single entry that keeps the first
    display spelling.
    """

    result: list[tuple[str, str]] = []
    seen: set[str] = set()

    # A malformed legacy payload (e.g. a bare string) must not be treated
    # as an iterable of one-character skills.
    if not isinstance(names, (list, tuple, set)):
        return result

    for value in names:
        if not isinstance(value, str):
            continue

        display = tidy_skill_name(value)

        if not display:
            continue

        normalized = normalize_skill_name(display)

        if normalized in seen:
            continue

        seen.add(normalized)
        result.append((display, normalized))

    return result


def is_genuine_rename(old_name: str, new_name: str) -> bool:
    """True when the rename changes more than case/whitespace/Unicode form.

    A case-only or spacing-only edit (``"python"`` -> ``" Python "``) is
    not a genuine rename, so provenance must be preserved. ``"C#"`` and
    ``"C"`` are genuinely different because punctuation is meaningful.
    """

    return normalize_skill_name(old_name) != normalize_skill_name(new_name)


def new_resume_skills(resume_skills, existing_normalized) -> list[tuple[str, str]]:
    """Resume-derived skills that are not already stored on the profile.

    Used for suggestions and for the idempotent from-resume confirmation:
    already-confirmed skills are never proposed or created twice.
    """

    existing = set(existing_normalized or ())

    return [
        (display, normalized)
        for display, normalized in unique_skills(resume_skills)
        if normalized not in existing
    ]


def skills_missing_from_resume(requested, resume_skills) -> list[str]:
    """Requested display names that the resume does not actually contain.

    The confirmation endpoint must only accept skills the server itself
    extracted from the caller's resume, so a client cannot invent a
    resume provenance for an arbitrary skill.
    """

    available = {
        normalized for _display, normalized in unique_skills(resume_skills)
    }

    return [
        display
        for display, normalized in unique_skills(requested)
        if normalized not in available
    ]
