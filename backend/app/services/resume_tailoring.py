"""Source-preserving, deterministic resume draft assembly.

The service only selects, orders, and labels candidate-provided content. It
does not paraphrase, add skills, or invent facts. All draft items carry a
source reference and can be checked again after candidate edits.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from ..services.ats_analysis import canonical_skill, parse_job_description


_SECTION_ALIASES = {
    "summary": "Professional Summary",
    "professional summary": "Professional Summary",
    "profile": "Professional Summary",
    "objective": "Objective",
    "career objective": "Objective",
    "experience": "Experience",
    "work experience": "Experience",
    "employment": "Experience",
    "employment history": "Experience",
    "education": "Education",
    "academic background": "Education",
    "skills": "Skills",
    "technical skills": "Skills",
    "projects": "Projects",
    "personal projects": "Projects",
    "certifications": "Certifications",
    "certificates": "Certifications",
    "achievements": "Achievements",
    "awards": "Achievements",
    "publications": "Publications",
    "languages": "Languages",
    "internships": "Internships",
}
_SECTION_ORDER = (
    "Professional Summary",
    "Objective",
    "Skills",
    "Experience",
    "Projects",
    "Education",
    "Certifications",
    "Achievements",
    "Publications",
    "Languages",
    "Internships",
    "Original Content",
    "Uncategorized",
)
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#.-]*")
_HEADING_CHARS = re.compile(r"[:ï¼š]+$")


def _heading(line: str) -> str | None:
    key = re.sub(r"\s+", " ", _HEADING_CHARS.sub("", line.strip()).strip()).casefold()
    return _SECTION_ALIASES.get(key)


def _source_sections(source_text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = [("Uncategorized", [])]
    for line in (source_text or "").splitlines():
        section = _heading(line)
        if section:
            sections.append((section, []))
            continue
        if line.strip():
            sections[-1][1].append(line.rstrip())
    result = [(name, "\n".join(lines).strip()) for name, lines in sections]
    result = [(name, content) for name, content in result if content]
    return result or ([ ("Original Content", (source_text or "").strip()) ] if (source_text or "").strip() else [])


def _clean(value) -> str:
    if value is None or isinstance(value, bool):
        return ""
    return str(value).strip()


def _profile_items(profile: Mapping | None, source_resume_id: int) -> list[dict]:
    """Convert structured profile fields into individually traceable items."""

    profile = profile or {}
    result: list[dict] = []

    def add(section: str, text: str, source_type: str, source_id, field: str, label: str):
        text = _clean(text)
        if not text:
            return
        result.append(
            {
                "section": section,
                "label": label,
                "text": text,
                "evidence": [
                    {
                        "source_type": source_type,
                        "source_id": source_id,
                        "field": field,
                        "excerpt": text,
                    }
                ],
                "editable": True,
            }
        )

    add("Professional Summary", profile.get("headline"), "candidate_profile", profile.get("id"), "headline", "Headline")
    add("Professional Summary", profile.get("professional_summary"), "candidate_profile", profile.get("id"), "professional_summary", "Summary")

    collections = (
        ("skills", "Skills", ("name", "category", "proficiency")),
        ("experience", "Experience", ("title", "company", "employment_type", "location", "work_mode", "start_date", "end_date", "is_current", "description")),
        ("projects", "Projects", ("name", "role", "url", "start_date", "end_date", "description", "skills")),
        ("education", "Education", ("institution", "degree", "field_of_study", "start_date", "end_date", "is_ongoing", "grade", "description")),
        ("certifications", "Certifications", ("name", "issuing_organization", "issue_date", "expiry_date", "credential_id", "credential_url")),
    )
    for collection, section, fields in collections:
        for row in profile.get(collection, ()) or ():
            if not isinstance(row, Mapping):
                continue
            record_id = row.get("id")
            for field in fields:
                value = row.get(field)
                if field == "skills" and isinstance(value, (list, tuple)):
                    value = ", ".join(_clean(item) for item in value if _clean(item))
                if isinstance(value, bool):
                    value = "Current" if value and field in ("is_current", "is_ongoing") else ""
                label = field.replace("_", " ").capitalize()
                add(section, _clean(value), "candidate_profile", record_id, f"{collection}.{field}", label)

    return result


def _relevance(text: str, job_terms: set[str]) -> int:
    words = {word.casefold().strip(".-") for word in _WORD.findall(text) if len(word.strip(".-")) > 2}
    return len(words & job_terms)


def build_job_specific_draft(
    *,
    source_resume_id: int,
    source_filename: str,
    source_text: str,
    profile: Mapping | None,
    job_description: str,
    job_title: str = "",
    job_reference: str = "",
) -> dict:
    """Build an editable section outline without rewriting candidate claims."""

    parsed_job = parse_job_description(job_description)
    job_terms = {
        word.casefold().strip(".-")
        for value in (
            [job_title]
            + parsed_job["required_skills"]
            + parsed_job["preferred_skills"]
            + parsed_job["keywords"]
        )
        for word in _WORD.findall(value)
        if len(word.strip(".-")) > 2
    }

    statements: list[dict] = []
    for section, content in _source_sections(source_text):
        statements.append(
            {
                "section": section,
                "label": None,
                "text": content,
                "evidence": [
                    {
                        "source_type": "source_resume",
                        "source_id": source_resume_id,
                        "field": "extracted_text",
                        "excerpt": content,
                    }
                ],
                "relevance": _relevance(content, job_terms),
                "editable": True,
            }
        )

    for item in _profile_items(profile, source_resume_id):
        item["relevance"] = _relevance(item["text"], job_terms)
        statements.append(item)

    section_order = {section: index for index, section in enumerate(_SECTION_ORDER)}
    # Keep familiar sections in a predictable order. Within Experience and
    # Projects, surface the exact source items sharing more job terms first.
    statements.sort(
        key=lambda item: (
            section_order.get(item["section"], len(section_order)),
            -item["relevance"] if item["section"] in ("Experience", "Projects", "Skills") else 0,
        )
    )

    grouped: list[dict] = []
    for statement in statements:
        if not grouped or grouped[-1]["heading"] != statement["section"]:
            grouped.append({"heading": statement["section"], "items": []})
        grouped[-1]["items"].append(statement)

    parsed_source = parse_job_description(source_text)
    evidence_skills = [
        canonical_skill(skill)
        for skill in (
            parsed_source["required_skills"]
            + parsed_source["preferred_skills"]
            + parsed_source["mentioned_skills"]
        )
    ]
    for item in statements:
        if item["section"] == "Skills" and item["label"] == "Name":
            evidence_skills.append(canonical_skill(item["text"]))
    supported_skills = set(evidence_skills)
    gaps = [
        {
            "requirement": skill,
            "type": "required_skill",
            "status": "missing",
            "message": "No matching skill statement was found in this resume/profile evidence. Add it only if you can support it with real experience.",
        }
        for skill in parsed_job["required_skills"]
        if canonical_skill(skill) not in supported_skills
    ]

    return {
        "source_resume_id": source_resume_id,
        "source_filename": source_filename,
        "job": {"reference": job_reference, "title": job_title},
        "sections": grouped,
        "gaps": gaps,
        "generated_by": "deterministic_source_selection_v1",
        "generated_claims": False,
        "source_preserved": True,
        "disclaimer": (
            "This draft only reorders exact resume text and candidate profile fields. "
            "It does not paraphrase, verify, or add candidate claims. Text edits must "
            "be reviewed against the attached evidence before approval."
        ),
    }


def validate_draft_statements(statements: list[Mapping], evidence_sources: list[Mapping]) -> dict:
    """Flag edited draft statements by literal source overlap, never as proof."""

    sources = [
        " ".join(str(source.get("excerpt", "")).split()).casefold()
        for source in evidence_sources
        if isinstance(source, Mapping) and isinstance(source.get("excerpt"), str)
    ]
    checked = []
    for statement in statements:
        if not isinstance(statement, Mapping) or not isinstance(statement.get("text"), str):
            continue
        text = statement["text"]
        normalized = " ".join(text.split()).casefold()
        exact = bool(normalized) and any(normalized in source for source in sources)
        tokens = {
            word.casefold()
            for word in _WORD.findall(text)
            if len(word) > 2
        }
        overlap = max(
            (
                len(tokens & set(re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", source))) / len(tokens)
                for source in sources
            ),
            default=0.0,
        ) if tokens else 0.0
        if exact:
            status = "source_match"
        elif overlap >= 0.35:
            status = "review"
        else:
            status = "unsupported"
        checked.append(
            {
                "text": text,
                "status": status,
                "source_token_overlap": round(overlap, 3),
                "message": (
                    "Exact text found in the supplied evidence."
                    if exact
                    else "Some terms overlap with the evidence; manually verify the complete claim."
                    if status == "review"
                    else "This statement was not sufficiently matched to the supplied evidence. Verify or remove it."
                ),
            }
        )
    return {
        "method": "normalized_exact_match_and_token_overlap",
        "is_factuality_proof": False,
        "statements": checked,
        "unsupported_count": sum(item["status"] == "unsupported" for item in checked),
        "review_count": sum(item["status"] == "review" for item in checked),
    }
