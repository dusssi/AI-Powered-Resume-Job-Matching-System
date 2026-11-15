"""Unified candidate-evidence model for the Resume AI Lab.

Every claim the AI Lab can show or render is resolved to an evidence item
with a stable structure and an explicit provenance:

* ``source_resume`` — extracted from the immutable uploaded resume;
* ``profile`` — saved in the candidate's (editable) profile record;
* ``needs_input`` — known to be missing, with what is required to fix it.

Nothing here writes data. The service only reads the resume, the profile,
the owning user and the caller's resume list, and reports:

* ``items`` — the provenance-carrying evidence set. Every caller-owned
  resume in the library contributes its detected skills (the selected resume
  keeps its ``source_resume`` items first), so evidence is never silently
  limited to one uploaded file;
* ``missing`` — required information that blocks a complete resume;
* ``informational_gaps`` — optional sections the candidate may add;
* ``conflicts`` — contradictory facts found **within the saved profile**
  (education, experience, project records). No resume↔profile or other
  cross-record comparison is attempted; conflicts are reported, never
  silently resolved.
* ``completeness`` — the profile completeness rubric from the profile
  service (reused, not recomputed differently).
"""

from __future__ import annotations

import hashlib
import re
from datetime import date

from ..services.completeness import compute_completeness

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+#./-]{1,}")


def _text(value) -> str:
    return " ".join(str(value or "").split())


def _excerpt(value, limit: int = 160) -> str:
    text = _text(value)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _norm(value) -> str:
    return _text(value).casefold()


def _item(source_type: str, source_id, field: str, category: str, label: str, excerpt: str) -> dict:
    digest = hashlib.sha256(f"{field}|{excerpt}".encode("utf-8")).hexdigest()[:8]
    return {
        "ref": f"{source_type}:{source_id if source_id is not None else '-'}:{field}:{digest}",
        "source_type": source_type,
        "source_id": source_id,
        "field": field,
        "category": category,
        "label": label,
        "excerpt": excerpt,
        "provenance": (
            "Uploaded resume (immutable source)"
            if source_type == "source_resume"
            else "Saved candidate profile"
        ),
    }


def _profile_items(profile) -> list[dict]:
    items: list[dict] = []
    pid = profile.id

    def add(field, category, label, excerpt):
        if excerpt:
            items.append(_item("profile", pid, field, category, label, excerpt))

    add("phone", "contact", "Phone", _excerpt(profile.phone))
    add("linkedin_url", "contact", "LinkedIn", _excerpt(profile.linkedin_url))
    add("github_url", "contact", "GitHub", _excerpt(profile.github_url))
    add("portfolio_url", "contact", "Portfolio", _excerpt(profile.portfolio_url))
    location = _text(", ".join(part for part in (profile.current_city, profile.current_state, profile.current_country) if part))
    add("location", "contact", "Location", _excerpt(location))
    add("headline", "summary", "Headline", _excerpt(profile.headline))
    add("professional_summary", "summary", "Profile summary", _excerpt(profile.professional_summary, 240))
    add("experience_level", "summary", "Experience level", _text(profile.experience_level))
    if profile.total_experience_years is not None:
        add("total_experience_years", "summary", "Years of experience", f"{profile.total_experience_years} years")

    for row in profile.education:
        label = _text(", ".join(part for part in (row.degree, row.field_of_study) if part)) or "Education"
        when = _text(f"{row.start_date or ''} – {'Present' if row.is_ongoing else (row.end_date or '')}".strip(" –"))
        add("education.institution", "education", row.institution,
            _excerpt(f"{row.institution} — {label} {when}".strip(" —")))
    for row in profile.experience:
        when = _text(f"{row.start_date or ''} – {'Present' if row.is_current else (row.end_date or '')}".strip(" –"))
        add("experience.title", "experience", f"{row.title} at {row.company}",
            _excerpt(f"{row.title} at {row.company} {when}".strip()))
        for line in re.split(r"[\r\n]+", str(row.description or "")):
            line = _text(line).lstrip("-*• ").strip()
            add("experience.description", "experience", row.company, _excerpt(line))
    for row in profile.projects:
        tech = ", ".join(_text(skill) for skill in (row.skills or []) if _text(skill))
        add("projects.name", "projects", row.name,
            _excerpt(f"{row.name}{' | ' + tech if tech else ''}"))
        for line in re.split(r"[\r\n]+", str(row.description or "")):
            line = _text(line).lstrip("-*• ").strip()
            add("projects.description", "projects", row.name, _excerpt(line))
    for row in profile.skills:
        add("skills.name", "skills", row.name,
            _excerpt(f"{row.name} ({row.category}{', ' + row.proficiency if row.proficiency else ''})"))
    for row in getattr(profile, "languages", []) or []:
        add("languages.language", "languages", row.language,
            _excerpt(f"{row.language} ({row.proficiency})"))
    for row in profile.certifications:
        add("certifications.name", "certifications", row.name,
            _excerpt(f"{row.name}{' — ' + row.issuing_organization if row.issuing_organization else ''}"))
    for row in getattr(profile, "leadership", []) or []:
        org = _text(row.organization)
        add("leadership.title", "leadership", f"{row.title}{' at ' + org if org else ''}",
            _excerpt(f"{row.title}{' at ' + org if org else ''}"))
        for line in re.split(r"[\r\n]+", str(row.description or "")):
            line = _text(line).lstrip("-*• ").strip()
            add("leadership.description", "leadership", row.title, _excerpt(line))
    return items


_MAX_SKILLS_PER_RESUME = 60


def _resume_items(resume) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    for skill in (resume.skills or [])[:_MAX_SKILLS_PER_RESUME]:
        name = _text(skill)
        if not name:
            continue
        key = name.casefold()
        if key in seen:
            continue
        seen.add(key)
        items.append(_item(
            "source_resume", resume.id, "skills", "skills", f"Detected: {name}",
            _excerpt(name),
        ))
    return items


def _conflicts(profile) -> list[dict]:
    """Report contradictory facts without resolving them.

    Scope note: only the candidate's **saved profile** is compared
    (education, experience, projects). Resume text is not parsed for
    contradictions, so an absent conflict never implies the profile and the
    uploaded resume agree.
    """

    conflicts: list[dict] = []

    # Education: same institution recorded twice with different facts.
    by_institution: dict[str, list] = {}
    for row in profile.education:
        by_institution.setdefault(_norm(row.institution), []).append(row)
    for key, rows in by_institution.items():
        if len(rows) < 2:
            continue
        degrees = {_norm(row.degree) for row in rows}
        windows = {
            (row.start_date.isoformat() if row.start_date else "",
             row.end_date.isoformat() if isinstance(row.end_date, date) else "")
            for row in rows
        }
        if len(degrees - {""}) > 1 or len(windows) > 1:
            conflicts.append({
                "category": "education",
                "detail": (
                    f"“{rows[0].institution}” appears {len(rows)} times with different "
                    "degrees or dates. Verify which entry is correct; the AI Lab will "
                    "not choose for you."
                ),
                "values": [
                    _excerpt(f"{row.degree or '—'} · {row.start_date or '—'} – {row.end_date or 'present'}")
                    for row in rows
                ],
            })

    # Experience: same company + title with different date ranges.
    by_role: dict[tuple[str, str], list] = {}
    for row in profile.experience:
        by_role.setdefault((_norm(row.company), _norm(row.title)), []).append(row)
    for (company, _title), rows in by_role.items():
        if len(rows) < 2:
            continue
        windows = {
            (row.start_date.isoformat() if row.start_date else "",
             row.end_date.isoformat() if isinstance(row.end_date, date) else "",
             bool(row.is_current))
            for row in rows
        }
        if len(windows) > 1:
            conflicts.append({
                "category": "experience",
                "detail": (
                    f"“{rows[0].title}” at “{rows[0].company}” appears {len(rows)} times "
                    "with different date ranges. Verify the correct dates; both entries "
                    "are retained and shown."
                ),
                "values": [
                    _excerpt(f"{row.start_date or '—'} – {'Present' if row.is_current else (row.end_date or '—')}")
                    for row in rows
                ],
            })

    # Projects: identical name, different periods.
    by_project: dict[str, list] = {}
    for row in profile.projects:
        by_project.setdefault(_norm(row.name), []).append(row)
    for key, rows in by_project.items():
        if len(rows) < 2:
            continue
        tech = {frozenset(_norm(skill) for skill in (row.skills or [])) for row in rows}
        if len(tech) > 1:
            conflicts.append({
                "category": "projects",
                "detail": (
                    f"Project “{rows[0].name}” appears {len(rows)} times with different "
                    "skill tags. Verify which entry is current; both are retained."
                ),
                "values": [_excerpt(", ".join(row.skills or []) or "no skills") for row in rows],
            })

    return conflicts


def _missing(profile, user) -> tuple[list[dict], list[dict]]:
    required: list[dict] = []
    informational: list[dict] = []

    def need(bucket, section, field, reason):
        bucket.append({"section": section, "field": field, "reason": reason})

    if profile is None:
        need(required, "PROFILE", "profile",
             "Create your candidate profile — education, experience and skills saved there "
             "are the verified evidence the AI Lab tailors from.")
        need(required, "PROFESSIONAL SUMMARY", "summary",
             "A grounded summary cannot be composed without any verified information.")
        return required, informational

    if not profile.education:
        need(required, "EDUCATION", "education",
             "Add at least one education entry; EDUCATION is the first section of the template.")
    if not (profile.headline or profile.professional_summary or profile.skills or profile.experience):
        need(required, "PROFESSIONAL SUMMARY", "summary",
             "Add a headline, a profile summary, verified skills or experience so a truthful "
             "PROFESSIONAL SUMMARY can be composed; it is mandatory on the template.")
    if not _text(getattr(user, "email", "")) and not profile.phone:
        need(required, "CONTACT", "contact",
             "Add at least an email or phone number so the header is reachable.")

    if not profile.experience:
        need(informational, "WORK EXPERIENCE", "experience",
             "No work experience recorded; the section will be omitted until you add one.")
    if not getattr(profile, "leadership", None):
        need(informational, "LEADERSHIP", "leadership",
             "No leadership experience recorded; the section will be omitted until you add one.")
    if not profile.skills:
        need(informational, "SKILLS & INTERESTS", "skills",
             "No verified skills recorded; the section will be omitted until you add skills.")
    if not getattr(profile, "languages", None):
        need(informational, "SKILLS & INTERESTS", "languages",
             "No languages recorded; add the languages you work in if relevant.")
    if not profile.projects:
        need(informational, "PROJECTS", "projects",
             "No projects recorded; the section will be omitted until you add one.")
    if not profile.certifications:
        need(informational, "CERTIFICATIONS", "certifications",
             "No certifications recorded; the section will be omitted until you add one.")
    contact_bits = [
        profile.phone, profile.linkedin_url, profile.github_url, profile.portfolio_url,
        profile.current_city, profile.current_country,
    ]
    if not any(_text(bit) for bit in contact_bits):
        need(informational, "CONTACT", "contact_lines",
             "Only your account email will appear in the header; add a phone, location or links "
             "to strengthen it.")
    return required, informational


def build_candidate_evidence(*, resume, profile, user, resumes=None) -> dict:
    """Assemble the unified, provenance-carrying evidence model."""

    items: list[dict] = []
    items.extend(_resume_items(resume))
    seen_resume_ids = {resume.id}
    for row in resumes or []:
        row_id = getattr(row, "id", None)
        if row_id is None or row_id in seen_resume_ids:
            continue
        seen_resume_ids.add(row_id)
        items.extend(_resume_items(row))
    conflicts: list[dict] = []
    if profile is not None:
        items.extend(_profile_items(profile))
        conflicts = _conflicts(profile)

    required_missing, informational_gaps = _missing(profile, user)

    counts: dict[str, int] = {}
    for item in items:
        counts[item["category"]] = counts.get(item["category"], 0) + 1

    completeness = None
    if profile is not None:
        try:
            completeness = compute_completeness(profile).model_dump()
        except Exception:  # pragma: no cover - defensive: never block the lab on the rubric
            completeness = None

    return {
        "source_resume": {
            "id": resume.id,
            "filename": resume.filename,
            "skills": list(resume.skills or []),
            "has_text": bool((resume.extracted_text or "").strip()),
            "uploaded_at": str(getattr(resume, "uploaded_at", "") or ""),
        },
        "resumes": [
            {
                "id": row.id,
                "filename": row.filename,
                "uploaded_at": str(getattr(row, "uploaded_at", "") or ""),
            }
            for row in (resumes or [])
        ],
        "profile": {
            "present": profile is not None,
            "headline": _text(getattr(profile, "headline", "")) if profile else "",
            "experience_level": _text(getattr(profile, "experience_level", "")) if profile else "",
            "total_experience_years": (
                float(profile.total_experience_years)
                if profile is not None and profile.total_experience_years is not None
                else None
            ),
            "completeness": completeness,
        },
        "items": items,
        "item_count": len(items),
        "counts": counts,
        "missing": required_missing,
        "informational_gaps": informational_gaps,
        "conflicts": conflicts,
        "summary_ready": not any(entry["section"] == "PROFESSIONAL SUMMARY" for entry in required_missing),
        "provenance_note": (
            "Every item above is sourced either from an immutable uploaded resume "
            "(source_resume, with the owning resume's id) or from your saved profile "
            "(profile). Items supported by neither are never added to a draft."
        ),
    }
