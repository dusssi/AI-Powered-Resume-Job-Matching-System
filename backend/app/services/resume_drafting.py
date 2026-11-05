"""Deterministic resume structuring and source-overlap checks.

This module deliberately does not paraphrase or invent facts. It organizes
extracted text and flags statements that need human source verification.
"""
import re
from collections import OrderedDict

SECTION_ALIASES = {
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

def _heading(line: str) -> str | None:
    cleaned = re.sub(r"[:：]+$", "", line.strip()).strip()
    key = re.sub(r"\s+", " ", cleaned.lower())
    return SECTION_ALIASES.get(key)

def structure_source_text(source_text: str) -> dict[str, str]:
    """Split source text at recognized headings without rewriting its content."""
    sections: OrderedDict[str, list[str]] = OrderedDict()
    current = "Uncategorized"
    sections[current] = []
    for raw_line in (source_text or "").splitlines():
        heading = _heading(raw_line)
        if heading:
            current = heading
            sections.setdefault(current, [])
        elif raw_line.strip():
            sections[current].append(raw_line.rstrip())
    result = {}
    for name, lines in sections.items():
        text = "\n".join(lines).strip()
        if text:
            result[name] = text
    return result or {"Uncategorized": (source_text or "").strip()}

def _tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9+#.]+", (value or "").lower()))

def validate_against_source(source_text: str, candidate_text: str) -> dict:
    """Return conservative overlap warnings; never claim semantic truth."""
    source = re.sub(r"\s+", " ", (source_text or "").lower()).strip()
    sentences = [
        item.strip() for item in re.split(r"(?<=[.!?])\s+|\n+", candidate_text or "")
        if item.strip()
    ]
    results = []
    for sentence in sentences:
        normalized = re.sub(r"\s+", " ", sentence.lower()).strip()
        if normalized in source:
            score = 1.0
            status = "source_match"
        else:
            candidate_tokens = _tokens(sentence)
            source_tokens = _tokens(source_text)
            score = (
                len(candidate_tokens & source_tokens) / len(candidate_tokens)
                if candidate_tokens else 0.0
            )
            status = "review" if score >= 0.55 else "unsupported"
        results.append({
            "text": sentence,
            "status": status,
            "source_token_overlap": round(score, 3),
            "message": (
                "Exact text found in extracted source."
                if status == "source_match"
                else "Some terms overlap with the source; manually verify the complete claim."
                if status == "review"
                else "This statement was not sufficiently matched to the extracted source. Verify or remove it."
            ),
        })
    return {
        "method": "normalized_exact_match_and_token_overlap",
        "is_factuality_proof": False,
        "disclaimer": "Text overlap is only a review aid. It cannot establish that a claim is true or detect every contradiction.",
        "statements": results,
        "unsupported_count": sum(item["status"] == "unsupported" for item in results),
        "review_count": sum(item["status"] == "review" for item in results),
    }
