"""Pure skill-gap comparison logic (Phase 4).

This module contains no database, HTTP or ML imports: it consumes
already-normalized candidate skills (from the candidate profile) and
already-extracted job skills (from the job description via the
application's existing ``extract_skills`` vocabulary matcher), then
computes the matched / missing partition. The endpoint layer owns
authentication, ownership checks and provider calls; everything in here
is deterministic and unit-testable in isolation.

Honesty rules
-------------
* A "missing skill" is a skill **detected in the job description** that
  the candidate's profile does not contain. Skills merely absent from
  the description are never treated as requirements, and no job
  requirement is invented when the provider does not supply one.
* When the selected job cannot be re-located in the provider's current
  results, the result is explicitly ``job_unavailable`` with empty
  matched/missing lists rather than a computed (and therefore
  ungrounded) gap.
* The comparison method (controlled-vocabulary detection over the job
  description) is disclosed in every response via ``methodology`` and
  ``requirement_source`` so the frontend can present it transparently.
"""

import re

from ..utils.text import normalize_skill_name

STATUS_OK = "ok"
STATUS_NO_REQUIREMENTS = "no_requirements"
STATUS_JOB_UNAVAILABLE = "job_unavailable"

STATUS_VALUES = (STATUS_OK, STATUS_NO_REQUIREMENTS, STATUS_JOB_UNAVAILABLE)

REQUIREMENT_SOURCE_DESCRIPTION = "job_description_skills"

METHODOLOGY_NOTE = (
    "Job skills were detected in the job description using the "
    "application's controlled skill vocabulary. They reflect skills "
    "mentioned in the posting and are not the employer's official "
    "requirements list."
)

PRIORITY_METHODOLOGY_NOTE = (
    "Priority reflects wording found near a skill in the job description: "
    "explicit required/preferred language first, then repeated mentions. "
    "It is a text signal, not an employer's formal ranking."
)

_NO_PROFILE_SKILLS_NOTE = (
    "Your profile has no skills yet, so every detected job skill "
    "appears as new. Add skills to your profile to refine this analysis."
)


def clean_job_skills(job_skills) -> list[str]:
    """Return a sorted, de-duplicated list of usable job skill strings.

    Non-string entries (malformed provider data that slipped through)
    are dropped rather than raising, and case/whitespace variants of
    the same vocabulary term collapse to one entry.
    """

    cleaned: set[str] = set()

    for skill in job_skills or ():
        if isinstance(skill, str) and skill.strip():
            cleaned.add(normalize_skill_name(skill))

    return sorted(cleaned)


def clean_candidate_skills(candidate_skills) -> list[tuple[str, str]]:
    """Return ``(display, normalized)`` pairs in stable (first-seen) order.

    ``candidate_skills`` is an iterable of ``(display_name,
    normalized_name)`` pairs as stored on the profile. Entries with a
    blank normalized name are dropped; duplicates by normalized name
    cannot occur (the profile enforces uniqueness) but are guarded
    against defensively with first-seen-wins.
    """

    result: list[tuple[str, str]] = []
    seen: set[str] = set()

    for entry in candidate_skills or ():
        if not isinstance(entry, (tuple, list)) or len(entry) < 2:
            continue
        display, normalized = entry[0], entry[1]
        proficiency = entry[2] if len(entry) > 2 else None
        if not isinstance(normalized, str) or not normalized:
            continue
        if normalized in seen:
            continue
        seen.add(normalized)
        result.append((display or normalized, normalized))

    return result


def split_skills(candidate_skills, job_skills) -> tuple[list[str], list[str]]:
    """Partition the detected job skills into matched and missing.

    Returns ``(matched, missing)``: both sorted lists of normalized
    skill names. ``matched`` are job skills the candidate's profile
    already contains; ``missing`` are job skills it does not.
    """

    have = {
        normalized
        for _display, normalized in clean_candidate_skills(candidate_skills)
    }
    job = clean_job_skills(job_skills)
    job_set = set(job)

    return sorted(have & job_set), sorted(job_set - have)


_REQUIRED_WORDING = re.compile(
    r"\b(?:required|must(?:[- ]have)?|essential|mandatory|minimum requirement)\b",
    re.IGNORECASE,
)
_PREFERRED_WORDING = re.compile(
    r"\b(?:preferred|nice to have|desirable|bonus|a plus)\b",
    re.IGNORECASE,
)


def _skill_contexts(description: str, skill: str) -> list[str]:
    """Return bounded sentence fragments containing an exact skill term."""
    if not description or not skill:
        return []
    term = re.compile(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", re.IGNORECASE)
    contexts: list[str] = []
    # Semicolons commonly separate requirement clauses without ending a
    # grammatical sentence (for example, "Python required; Docker preferred").
    for sentence in re.split(r"(?<=[.!?])\s+|[;\r\n]+", description):
        match = term.search(sentence)
        if match:
            contexts.append(" ".join(sentence.split())[:240])
    return contexts


def _wording_near_skill(context: str, skill: str, wording: re.Pattern) -> bool:
    """Avoid transferring a requirement label across unrelated skills."""
    skill_pattern = re.compile(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", re.IGNORECASE)
    skill_match = skill_pattern.search(context)
    if skill_match is None:
        return False
    return any(
        max(0, max(skill_match.start(), cue.start()) - min(skill_match.end(), cue.end())) <= 80
        for cue in wording.finditer(context)
    )


def _priority_for_skill(description: str, skill: str) -> tuple[str, str, str | None]:
    contexts = _skill_contexts(description, skill)
    required = [
        context for context in contexts
        if _wording_near_skill(context, skill, _REQUIRED_WORDING)
    ]
    preferred = [
        context for context in contexts
        if _wording_near_skill(context, skill, _PREFERRED_WORDING)
    ]
    if required:
        return "high", "Explicit required wording appears near this skill in the job description.", required[0]
    if preferred:
        return "low", "Preferred or bonus wording appears near this skill in the job description.", preferred[0]
    if len(contexts) > 1:
        return "medium", "This skill is mentioned more than once in the job description.", contexts[0]
    return "standard", "No explicit priority wording was detected in the job description.", contexts[0] if contexts else None


def _summarize(
    status: str,
    candidate_count: int,
    job_count: int,
    matched_count: int,
    missing_count: int,
) -> str:
    if status == STATUS_JOB_UNAVAILABLE:
        return (
            "The selected job could not be verified in the job "
            "provider's current results, so its requirements are "
            "unavailable. Re-run job matching and select the job again."
        )

    if status == STATUS_NO_REQUIREMENTS:
        return (
            "The job was found, but no recognized skills were detected "
            "in its description, so a skill gap cannot be calculated "
            "for it."
        )

    if candidate_count == 0:
        return (
            f"Your profile has no skills yet, so all {job_count} skills "
            "detected in the job description appear as new. Add skills "
            "to your profile to refine this analysis."
        )

    return (
        f"Compared {candidate_count} skills from your profile with "
        f"{job_count} skills detected in the job description: "
        f"{matched_count} matched and {missing_count} are new to your "
        "profile."
    )


def build_skill_gap(
    *,
    resume_id: int,
    user_id: int,
    requested_external_id: str,
    job: dict | None,
    job_skills,
    candidate_skills,
    job_description: str | None = None,
) -> dict:
    """Build the stable skill-gap response payload.

    ``job`` is the normalized provider job (``None`` when the selected
    job could not be re-located), ``job_skills`` the vocabulary skills
    detected in its description, and ``candidate_skills`` the profile's
    ``(display, normalized)`` pairs. The returned dict has exactly the
    fields of ``SkillGapOut``.
    """

    candidate = clean_candidate_skills(candidate_skills)
    candidate_display = [display for display, _normalized in candidate]
    candidate_names = {normalized for _display, normalized in candidate}
    beginner_skills = {
        normalized
        for entry in candidate_skills or ()
        if isinstance(entry, (tuple, list)) and len(entry) > 2
        for normalized in [entry[1]]
        if isinstance(normalized, str) and str(entry[2] or "").casefold() == "beginner"
    }

    if job is None:
        status = STATUS_JOB_UNAVAILABLE
        matched: list[str] = []
        missing: list[str] = []
        job_ref = None
        job_skill_count = 0
        skill_assessments = []
    else:
        job_ref = {
            "external_id": job.get("external_id"),
            "title": job.get("title", ""),
            "company": job.get("company", ""),
            "location": job.get("location", ""),
            "url": job.get("url", ""),
        }
        job_skills_clean = clean_job_skills(job_skills)
        job_skill_count = len(job_skills_clean)
        description = job_description if isinstance(job_description, str) else job.get("description", "")

        if job_skill_count == 0:
            status = STATUS_NO_REQUIREMENTS
            matched = []
            missing = []
        else:
            status = STATUS_OK
            matched, missing = split_skills(candidate, job_skills_clean)

        skill_assessments = []
        for skill in job_skills_clean:
            if skill in beginner_skills:
                skill_status = "underrepresented"
            elif skill in candidate_names:
                skill_status = "matched"
            else:
                skill_status = "missing"
            priority, reason, evidence = _priority_for_skill(description or "", skill)
            skill_assessments.append({
                "skill": skill,
                "status": skill_status,
                "priority": priority,
                "priority_reason": reason,
                "job_evidence": evidence,
            })
        skill_assessments.sort(
            key=lambda item: (
                {"high": 0, "medium": 1, "standard": 2, "low": 3}[item["priority"]],
                item["status"] == "matched",
                item["skill"],
            )
        )

    return {
        "status": status,
        "resume_id": resume_id,
        "user_id": user_id,
        "requested_external_id": requested_external_id,
        "job": job_ref,
        "requirement_source": (
            REQUIREMENT_SOURCE_DESCRIPTION if job is not None else None
        ),
        "methodology": METHODOLOGY_NOTE if job is not None else None,
        "matched_skills": matched,
        "missing_skills": missing,
        # Only explicitly self-reported beginner proficiency is classified
        # as underrepresented; absent evidence is never treated as inability.
        "underrepresented_skills": sorted(
            normalized for normalized in beginner_skills if normalized in matched
        ),
        "skill_assessments": skill_assessments,
        "priority_methodology": PRIORITY_METHODOLOGY_NOTE if job is not None else None,
        "candidate_skills": candidate_display,
        "candidate_skill_count": len(candidate),
        "job_skill_count": job_skill_count,
        "summary": _summarize(
            status,
            len(candidate),
            job_skill_count,
            len(matched),
            len(missing),
        ),
        "analysis_id": None,
        "analyzed_at": None,
    }
