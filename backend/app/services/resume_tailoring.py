"""Deterministic source selection for candidate-edited resume drafts."""
from __future__ import annotations

import re

from ..services.ats_analysis import analyze_resume_against_job
from ..services.professional_summary import verify_summary_traceability
from ..services.resume_layout import canonical_key

# Draft section labels follow the canonical (template) vocabulary so the UI,
# the saved content and the rendered document all agree.
_HEADINGS = {
    "summary": "PROFESSIONAL SUMMARY",
    "professional summary": "PROFESSIONAL SUMMARY",
    "experience": "WORK EXPERIENCE",
    "work experience": "WORK EXPERIENCE",
    "employment": "WORK EXPERIENCE",
    "education": "EDUCATION",
    "skills": "SKILLS & INTERESTS",
    "technical skills": "SKILLS & INTERESTS",
    "projects": "PROJECTS",
    "certifications": "CERTIFICATIONS",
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
                if normalized and normalized in " ".join(source.split()).casefold()
            ]
            if is_summary:
                # The summary is composed from recorded facts, so it is checked
                # token by token instead of by exact line containment.
                unsupported_tokens = verify_summary_traceability(text, corpus)
                exact = not unsupported_tokens and bool(normalized)
                status = "profile_match" if exact else "unsupported"
                if not exact:
                    warnings.append(text)
                items.append({
                    "text": text,
                    "support_status": status,
                    "evidence": extra if exact else [],
                    "unsupported_tokens": unsupported_tokens,
                    "editable": True,
                })
                continue
            exact = bool(matches)
            status = "source_match" if exact else "unsupported"
            if not exact:
                warnings.append(text)
            items.append({
                "text": text,
                "support_status": status,
                "evidence": [
                    {
                        "source_type": "source_resume",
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
