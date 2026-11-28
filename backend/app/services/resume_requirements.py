"""Conservative, explainable JD terminology coverage; never a qualification verifier."""
import re
from ..ai.skill_extractor import SKILL_VOCABULARY
from ..utils.text import normalize_skill_name

ALIASES = {
    "rest apis": ("rest apis", "rest api", "rest endpoints", "rest endpoint", "restful apis", "restful api"),
    "postgresql": ("postgresql", "postgres"),
    "ci/cd": ("ci/cd", "continuous integration and continuous delivery"),
    "javascript": ("javascript", "js"),
    "node.js": ("node.js", "nodejs"),
    "react": ("react", "react.js"),
    "machine learning": ("machine learning", "ml"),
}
QUALIFIED = re.compile(r"\b(no|not|without|lack|lacks|lacking|learning|studying|beginner|exposure|aspiring)\b", re.I)
REQUIRED = re.compile(r"\b(required|must|mandatory|essential|minimum)\b", re.I)
PREFERRED = re.compile(r"\b(preferred|optional|bonus|nice to have)\b", re.I)


def _terms():
    aliases = {alias for values in ALIASES.values() for alias in values}
    return {**{name: (name,) for name in SKILL_VOCABULARY if name not in aliases}, **ALIASES}


def _contains(text, variants):
    normalized = normalize_skill_name(text)
    return any(re.search(r"(?<![\w+#])" + re.escape(v) + r"(?![\w+#])", normalized) for v in variants)


def analyze_requirements(description, original_text, evidence_sections, current_sections, confirmed_facts=None):
    """Scores unique supported skill mentions only, with explicit limitations.

    Aliases do not imply related products: SQL is never PostgreSQL evidence.
    Qualified or negative mentions are deliberately left for manual review.
    """
    evidence = [(item['text'], item.get('support_status', 'source_match'))
                for section in evidence_sections for item in section['items']]
    current = [item['text'] for section in current_sections for item in section['items']]
    original = original_text.splitlines()
    requirements = []
    for name, variants in sorted(_terms().items()):
        excerpts = [line.strip() for line in description.splitlines() if _contains(line, variants)]
        if not excerpts:
            continue
        importance = 'required' if any(REQUIRED.search(line) for line in excerpts) else 'preferred' if any(PREFERRED.search(line) for line in excerpts) else 'unspecified'
        matches = [(text, status) for text, status in evidence if _contains(text, variants)]
        positive = [(text, status) for text, status in matches if not QUALIFIED.search(text)]
        is_present = bool(positive) and any(_contains(text, variants) and not QUALIFIED.search(text) for text in current)
        status = 'present' if is_present else 'supported_not_mentioned' if positive else 'ambiguous' if matches else 'not_evidenced'
        candidate_response = next((
            fact.get("candidate_status")
            for fact in (confirmed_facts or [])
            if fact.get("candidate_status") in {"missing", "skipped", "currently_learning"}
            and _contains(fact.get("text", ""), variants)
        ), None)
        if candidate_response:
            status = candidate_response
        requirements.append({
            'name': name, 'importance': importance, 'status': status,
            'candidate_response': candidate_response,
            'job_excerpts': excerpts, 'evidence': [{'text': text, 'status': provenance} for text, provenance in matches],
            'original_present': any(_contains(text, variants) and not QUALIFIED.search(text) for text in original),
            'current_present': is_present,
            'reason': {
                'present':'Supported terminology is present in the draft.',
                'supported_not_mentioned':'Existing evidence mentions this terminology; review whether it belongs in the draft.',
                'ambiguous':'A qualified or negative mention requires manual review; it is not counted as a match.',
                'not_evidenced':'No supporting mention was found. This does not establish whether you possess the skill.',
                'missing':'You confirmed this requirement is currently missing; no qualification was added.',
                'skipped':'You skipped this requirement; no qualification was added.',
                'currently_learning':'You confirmed that you are currently learning this; it is not counted as experience.',
            }[status],
        })
    def coverage(field):
        total = len(requirements)
        matched = sum(row[field] for row in requirements)
        return {'matched': matched, 'total': total, 'percent': round(100 * matched / total, 1) if total else None}
    return {'requirements': requirements, 'original_coverage': coverage('original_present'), 'current_coverage': coverage('current_present'),
            'methodology': 'Controlled skill vocabulary with explicit terminology aliases. Coverage = unique supported skill mentions / unique detected job skills. Repetition gives no extra credit. This is an internal terminology indicator, not an employer ATS score or proof of proficiency. Years, degrees, responsibilities and other requirements still need manual review. SQL is not treated as PostgreSQL; a REST endpoint mention can match REST API terminology.'}


def analyze_semantic_requirements(description, report, evidence_sections=None, current_sections=None, confirmed_facts=None):
    """Extract additional JD requirements without granting candidate evidence."""
    from typing import Literal
    from pydantic import BaseModel, ConfigDict, Field
    from .resume_generation import structured_completion
    from .copilot_provider import ProviderError, ProviderNotConfigured, ProviderResponseError

    class Requirement(BaseModel):
        model_config = ConfigDict(extra="forbid")
        name: str = Field(min_length=1, max_length=200)
        category: Literal["skill", "technology", "responsibility", "experience",
                          "education", "certification", "domain", "soft_skill"]
        importance: Literal["required", "preferred", "unspecified"]
        excerpt: str = Field(min_length=1, max_length=1000)

    class Extraction(BaseModel):
        model_config = ConfigDict(extra="forbid")
        requirements: list[Requirement] = Field(max_length=100)

    if not description.strip():
        return {**report, "semantic_status": "no_description", "semantic_requirements": []}
    try:
        result, model = structured_completion(
            "Extract distinct requirements from the job description, including implicit responsibilities "
            "and explicit experience, education and certification requirements. Each excerpt MUST be an "
            "exact contiguous quotation from the supplied description. Do not infer candidate qualifications. "
            "Use unspecified when priority is not explicit.",
            {"job_description": description}, Extraction)
    except (ProviderError, ProviderNotConfigured, ProviderResponseError):
        return {**report, "semantic_status": "unavailable", "semantic_requirements": []}

    rows = []
    seen = set()
    for item in result.requirements:
        key = " ".join(item.name.casefold().split())
        if not key or key in seen or item.excerpt not in description:
            continue
        seen.add(key)
        name_key = " ".join(item.name.casefold().split())
        normalized_terms = [name_key]
        for alias, variants in ALIASES.items():
            if name_key == alias or name_key in variants:
                normalized_terms.extend([alias, *variants])
        evidence_rows = [
            (entry.get("text", ""), entry.get("support_status", "source_match"))
            for section in (evidence_sections or [])
            for entry in section.get("items", [])
        ]
        confirmed_rows = [
            (fact.get("text", ""), fact.get("candidate_status", "has_skill"))
            for fact in (confirmed_facts or [])
            if fact.get("candidate_status") not in {"missing", "skipped"}
        ]
        matching = [(text, status) for text, status in evidence_rows + confirmed_rows
                    if any(_contains(text, (term,)) for term in normalized_terms)]
        candidate_response = next((
            fact.get("candidate_status")
            for fact in (confirmed_facts or [])
            if fact.get("candidate_status") in {"missing", "skipped", "currently_learning"}
            and any(_contains(fact.get("text", ""), (term,)) for term in normalized_terms)
        ), None)
        learning = any(
            status == "currently_learning" or re.search(r"\b(currently\s+learning|learning|studying)\b", text, re.I)
            for text, status in matching
        )
        positive = any(not re.search(r"\b(no|not|without|lack|lacks|lacking|missing|never)\b", text, re.I)
                       for text, _status in matching)
        status = candidate_response or ("currently_learning" if learning else "present" if positive else "requires_confirmation")
        evidence_text = "\n".join(text for text, _status in matching)
        rows.append({"name": item.name, "category": item.category,
                     "importance": item.importance, "job_excerpt": item.excerpt,
                     "status": status,
                     "candidate_response": candidate_response,
                     "resume_evidence": evidence_text[:1000] if matching else "",
                     "recommended_action": {
                         "present": "Supported; consider incorporating naturally.",
                         "currently_learning": "Preserve learning status; do not claim proficiency.",
                         "requires_confirmation": "Confirm whether you have, are learning, lack or want to skip this requirement.",
                     }[status]})
    return {**report, "semantic_status": "ai" if rows else "no_valid_requirements",
            "semantic_model": model, "semantic_requirements": rows}
