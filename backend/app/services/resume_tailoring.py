"""Deterministic source selection for candidate-edited resume drafts."""
from __future__ import annotations

import re

from ..services.ats_analysis import analyze_resume_against_job
from ..services.professional_summary import verify_summary_traceability
from ..services.resume_layout import canonical_key
from .resume_wording import supported_section_rewording, composition_evidence

_HEADINGS = {
    "summary": "Summary",
    "professional summary": "Summary",
    "experience": "Experience",
    "work experience": "Experience",
    "employment": "Experience",
    "education": "Education",
    "skills": "Skills",
    "technical skills": "Skills",
    "projects": "Projects",
    "certifications": "Certifications",
    "courses": "Courses",
    "languages": "Languages",
    "internships": "Experience",
    "contact details": "Contact",
}
_TOKENS = re.compile(r"[A-Za-z][A-Za-z0-9+#.-]*")


def _sections_from_source(text: str) -> list[dict]:
    sections: list[dict] = []
    current = {"heading": "Original Content", "items": []}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        heading = _HEADINGS.get(line.rstrip(":").casefold())
        if heading:
            if current["items"]:
                sections.append(current)
            current = {"heading": heading, "items": []}
        else:
            current["items"].append(line)
    if current["items"]:
        sections.append(current)
    if not sections and text.strip():
        sections.append({"heading": "Original Content", "items": [text.strip()]})
    return sections


def preview_resume_draft(
    *,
    source_resume_id: int,
    filename: str,
    source_text: str,
    job_title: str,
    job_description: str,
) -> dict:
    if not source_text.strip():
        raise ValueError("The selected resume contains no extracted text.")
    source_sections = _sections_from_source(source_text)
    job_terms = {
        token.casefold()
        for token in _TOKENS.findall(job_description)
        if len(token) > 2
    }

    def score(section: dict) -> int:
        terms = {
            token.casefold()
            for item in section["items"]
            for token in _TOKENS.findall(item)
            if len(token) > 2
        }
        return len(terms & job_terms)

    source_sections.sort(key=score, reverse=True)
    sections = []
    for section in source_sections:
        sections.append({
            "heading": section["heading"],
            "items": [
                {
                    "text": item,
                    "support_status": "source_match",
                    "evidence": [{
                        "source_type": "source_resume",
                        "source_id": source_resume_id,
                        "field": "extracted_text",
                        "excerpt": item,
                    }],
                    "editable": True,
                }
                for item in section["items"]
            ],
        })
    return {
        "source_resume_id": source_resume_id,
        "source_filename": filename,
        "job_title": job_title,
        "sections": sections,
        "generated_claims": False,
        "source_preserved": True,
        "factual_warning": (
            "This draft only reorders exact lines from your source resume. "
            "Edited text is checked against source excerpts but that check is "
            "not proof of factual accuracy. Verify every statement yourself."
        ),
        "analysis": analyze_resume_against_job(
            resume_text=source_text,
            job_description=job_description,
        ),
    }


def validate_draft_sections(
    submitted_sections: list[dict],
    source_sections: list[dict],
    *,
    extra_evidence: list[dict] | None = None,
) -> tuple[dict, list[str]]:
    allowed = {section["heading"] for section in source_sections}
    evidence = [
        item["text"]
        for section in source_sections
        for item in section["items"]
    ]
    extra = [
        {
            "source_type": item.get("source_type", "profile"),
            "field": item.get("field", ""),
            "excerpt": " ".join(str(item.get("excerpt", "")).split()),
        }
        for item in (extra_evidence or [])
        if " ".join(str(item.get("excerpt", "")).split())
    ]
    evidence.extend(item["excerpt"] for item in extra)
    confirmed = {item["text"] for section in source_sections for item in section["items"]
                 if item.get("support_status") == "user_confirmed"}
    corpus = " ".join(evidence)
    seen: set[str] = set()
    warnings: list[str] = []
    sections = []
    total_items = 0
    total_characters = 0
    for section in submitted_sections:
        heading = section["heading"].strip()
        if heading not in allowed:
            raise ValueError("Resume section headings must come from the source draft.")
        if heading in seen:
            raise ValueError("Resume section headings cannot be duplicated.")
        seen.add(heading)
        is_summary = canonical_key(heading) == "summary"
        items = []
        for item in section["items"]:
            text = item["text"].strip()
            total_items += 1
            total_characters += len(text)
            normalized = " ".join(text.split()).casefold()
            matches = [
                source for source in evidence
                if normalized and supported_section_rewording(text, source, heading)
            ]
            if is_summary:
                # The summary is composed from recorded facts, so it is checked
                # token by token instead of by exact line containment.
                unsupported_tokens = verify_summary_traceability(text, corpus)
                # Token overlap alone cannot establish a claim: e.g. deleting
                # "not" or adding lowercase achievements must never pass.
                composed = composition_evidence(text, source_sections)
                exact = bool(matches or composed)
                if not exact and not unsupported_tokens:
                    unsupported_tokens = ["Statement is not supported by a complete source fact."]
                user_confirmed = any(source in confirmed for source in matches) or any(i.get('support_status') == 'user_confirmed' for i in composed)
                status = ("user_confirmed" if user_confirmed else "profile_match") if exact else "unsupported"
                if not exact:
                    warnings.append(text)
                items.append({
                    "text": text,
                    "support_status": status,
                    "evidence": ([{"source_type": "user_confirmation" if source in confirmed else "source_resume", "excerpt": source} for source in matches]
                                 + [{"source_type": "user_confirmation" if i.get('support_status') == 'user_confirmed' else "source_resume", "excerpt": i['text']} for i in composed]) if exact else [],
                    "unsupported_tokens": unsupported_tokens,
                    "editable": True,
                })
                continue
            exact = bool(matches)
            status = ("user_confirmed" if any(source in confirmed for source in matches) else "source_match") if exact else "unsupported"
            if not exact:
                warnings.append(text)
            items.append({
                "text": text,
                "support_status": status,
                "evidence": [
                    {
                        "source_type": "user_confirmation" if source in confirmed else "source_resume",
                        "excerpt": source,
                    }
                    for source in matches
                ],
                "editable": True,
            })
        sections.append({"heading": heading, "items": items})
    if not sections:
        raise ValueError("At least one resume section is required.")
    if total_items > 300 or total_characters > 200_000:
        raise ValueError("Resume draft exceeds the allowed size.")
    return {
        "sections": sections,
        "generated_claims": False,
        "source_preserved": True,
        "unsupported_count": len(warnings),
    }, warnings
