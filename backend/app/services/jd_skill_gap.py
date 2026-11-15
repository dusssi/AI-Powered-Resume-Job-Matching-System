"""Evidence-based skill-gap analysis against a (parsed) job description.

Three separate categories, exactly as the candidate needs to act on them:

**A. ``verified_matching``** — the job asks for it and the candidate has
recorded evidence for it (profile skill, resume text, project skill tag,
experience/project description, or certification). This is a claim about
*evidence*, never about innate proficiency.

**B. ``missing_required``** — the job *requires* it and no candidate
evidence was found. The gap is reported; the skill is **never** inserted
into the resume.

**C. ``preferred_not_established``** — the job lists it as preferred and
no evidence was found. Same rules, lower priority.

Honesty rules enforced here:

* parser detection is not proof of absence — every missing item carries
  ``verification_available: true`` and can be closed by the candidate
  recording the skill on their profile (the frontend offers exactly that);
* a job requirement is never presented as a candidate skill;
* learning actions only reference first-party, curated resources
  (``app.data.learning_resources.CURATED_RESOURCES``); skills without an
  entry get honest generic guidance with no invented link.
"""

from __future__ import annotations

import re

from ..data.learning_resources import CURATED_RESOURCES
from ..utils.text import normalize_skill_name

_TOKEN_SOURCE_LABELS = {
    "profile_skill": "Verified profile skill",
    "source_resume": "Detected in uploaded resume text",
    "profile_project": "Profile project skills",
    "profile_experience": "Profile experience description",
    "profile_leadership": "Profile leadership description",
    "profile_certification": "Profile certification",
}


def _text(value) -> str:
    return " ".join(str(value or "").split())


def _excerpt(value, limit: int = 160) -> str:
    text = _text(value)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _term_pattern(term: str) -> re.Pattern:
    return re.compile(r"(?<!\w)" + re.escape(term.casefold()) + r"(?!\w)")


def _contains_term(text: str, term_pattern: re.Pattern) -> bool:
    return bool(term_pattern.search(_text(text).casefold()))


def _line_with_term(text: str, term_pattern: re.Pattern) -> str | None:
    for line in str(text or "").splitlines():
        if _contains_term(line, term_pattern):
            return _excerpt(line)
    return None


def _candidate_evidence_for(skill: str, *, profile, resume_text: str, resume_id: int | None = None) -> list[dict]:
    """Collect every recorded evidence pointer for ``skill``."""

    normalized = normalize_skill_name(skill)
    pattern = _term_pattern(normalized)
    evidence: list[dict] = []

    if profile is not None:
        for row in profile.skills:
            if row.normalized_name == normalized or pattern.search(row.name.casefold()):
                evidence.append({
                    "source_type": "profile_skill",
                    "source_id": getattr(row, "id", None),
                    "field": "skills.name",
                    "excerpt": _excerpt(
                        f"{row.name} ({row.category}{', ' + row.proficiency if row.proficiency else ''})"
                    ),
                    "source_label": _TOKEN_SOURCE_LABELS["profile_skill"],
                })
        for row in profile.projects:
            project_skills = [str(s).casefold() for s in (row.skills or [])]
            if any(normalize_skill_name(s) == normalized for s in project_skills):
                evidence.append({
                    "source_type": "profile_project",
                    "source_id": getattr(row, "id", None),
                    "field": "projects.skills",
                    "excerpt": _excerpt(f"{row.name}: {', '.join(row.skills or [])}"),
                    "source_label": _TOKEN_SOURCE_LABELS["profile_project"],
                })
                continue
            line = _line_with_term(row.description, pattern)
            if line:
                evidence.append({
                    "source_type": "profile_project",
                    "source_id": getattr(row, "id", None),
                    "field": "projects.description",
                    "excerpt": line,
                    "source_label": _TOKEN_SOURCE_LABELS["profile_project"],
                })
        for row in profile.experience:
            line = _line_with_term(row.description, pattern)
            if line:
                evidence.append({
                    "source_type": "profile_experience",
                    "source_id": getattr(row, "id", None),
                    "field": "experience.description",
                    "excerpt": line,
                    "source_label": _TOKEN_SOURCE_LABELS["profile_experience"],
                })
        for row in getattr(profile, "leadership", []) or []:
            line = _line_with_term(row.description, pattern)
            if line:
                evidence.append({
                    "source_type": "profile_leadership",
                    "source_id": getattr(row, "id", None),
                    "field": "leadership.description",
                    "excerpt": line,
                    "source_label": _TOKEN_SOURCE_LABELS["profile_leadership"],
                })
        for row in profile.certifications:
            if _contains_term(row.name, pattern):
                evidence.append({
                    "source_type": "profile_certification",
                    "source_id": getattr(row, "id", None),
                    "field": "certifications.name",
                    "excerpt": _excerpt(row.name),
                    "source_label": _TOKEN_SOURCE_LABELS["profile_certification"],
                })

    line = _line_with_term(resume_text, pattern)
    if line:
        evidence.append({
            "source_type": "source_resume",
            "source_id": resume_id,
            "field": "extracted_text",
            "excerpt": line,
            "source_label": _TOKEN_SOURCE_LABELS["source_resume"],
        })

    return evidence


def _learning_action(skill: str, *, established: bool, preferred: bool) -> str:
    if established:
        return (
            "Keep this evidence current; mirror the job's exact terminology only "
            "where it stays accurate."
        )
    normalized = normalize_skill_name(skill)
    resource = CURATED_RESOURCES.get(normalized)
    if resource:
        return (
            f"{'Optional. ' if preferred else ''}Build verifiable evidence with {resource['title']} "
            f"({resource['provider']}): {resource['url']}"
        )
    qualifier = "Optionally, " if preferred else ""
    return (
        f"{qualifier}build verifiable evidence for {skill} — a project, certification or "
        "substantial on-the-job use — and record it on your profile. No official "
        "resource is listed for this skill."
    )


def _entry(skill: str, requirement_type: str, evidence: list[dict]) -> dict:
    established = bool(evidence)
    if requirement_type == "required":
        status = "verified" if established else "missing"
        priority = "high"
    elif requirement_type == "preferred":
        status = "verified" if established else "preferred_not_established"
        priority = "medium"
    else:
        status = "verified" if established else "contextual_not_established"
        priority = "low"
    primary_source = evidence[0]["source_type"] if evidence else None
    return {
        "name": skill,
        "requirement_type": requirement_type,
        "match_status": status,
        "priority": priority,
        "source": primary_source,
        "candidate_evidence": evidence,
        "suggested_learning_action": _learning_action(
            skill,
            established=established,
            preferred=requirement_type == "preferred",
        ),
        # Parser detection is not proof of absence: the candidate can always
        # verify a skill on their profile.
        "verification_available": not established,
    }


def build_jd_skill_gap(
    *,
    required_skills,
    preferred_skills,
    contextual_skills,
    profile,
    resume_text: str,
    resume_id: int | None = None,
) -> dict:
    """Build the three-category, evidence-based gap analysis."""

    def normalised(values) -> list[str]:
        out, seen = [], set()
        for value in values or []:
            text = _text(value)
            if not text:
                continue
            key = normalize_skill_name(text)
            if not key or key in seen:
                continue
            seen.add(key)
            out.append(text.casefold())
        return out

    required = normalised(required_skills)
    preferred = [s for s in normalised(preferred_skills) if s not in required]
    contextual = [s for s in normalised(contextual_skills) if s not in required and s not in preferred]

    verified_matching: list[dict] = []
    missing_required: list[dict] = []
    preferred_not_established: list[dict] = []
    contextual_out: list[dict] = []

    for skill in required:
        evidence = _candidate_evidence_for(skill, profile=profile, resume_text=resume_text, resume_id=resume_id)
        entry = _entry(skill, "required", evidence)
        (verified_matching if evidence else missing_required).append(entry)
    for skill in preferred:
        evidence = _candidate_evidence_for(skill, profile=profile, resume_text=resume_text, resume_id=resume_id)
        entry = _entry(skill, "preferred", evidence)
        (verified_matching if evidence else preferred_not_established).append(entry)
    for skill in contextual:
        evidence = _candidate_evidence_for(skill, profile=profile, resume_text=resume_text, resume_id=resume_id)
        contextual_out.append(_entry(skill, "contextual", evidence))

    counts = {
        "verified_matching": len(verified_matching),
        "missing_required": len(missing_required),
        "preferred_not_established": len(preferred_not_established),
        "contextual": len(contextual_out),
        "total_job_skills": len(required) + len(preferred) + len(contextual),
    }

    return {
        "status": "ok" if counts["total_job_skills"] else "no_requirements",
        "methodology": (
            "Each job skill was matched against the candidate's verified evidence: "
            "profile skills, project skill tags, experience/leadership/project "
            "descriptions, certifications and the uploaded resume text. Results "
            "describe recorded evidence, not innate proficiency."
        ),
        "requirement_source": "job_description",
        "verified_matching": verified_matching,
        "missing_required": missing_required,
        "preferred_not_established": preferred_not_established,
        "contextual_skills": contextual_out,
        "counts": counts,
        "candidate_skill_count": len(profile.skills) if profile is not None else 0,
        "verification_note": (
            "A parser failing to detect a skill does not prove you lack it. Every "
            "missing item can be closed by adding the skill to your verified profile "
            "(the analysis re-runs against your profile afterwards)."
        ),
        "learning_actions_note": (
            "Learning actions reference first-party, official resources only; skills "
            "without a curated entry receive general guidance instead of an invented link."
        ),
    }
