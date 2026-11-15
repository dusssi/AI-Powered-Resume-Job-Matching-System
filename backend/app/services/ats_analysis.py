"""Explainable text-based resume and job-description comparison."""
from __future__ import annotations

import re
from collections import Counter

_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#.-]*")
_STOPWORDS = frozenset(
    "a an and are as at be by for from has have in into is it of on or our "
    "that the their this to we will with you your ability experience "
    "including role work working years year required requirements must have "
    "skills preferred preferably ideally bonus optional".split()
)
_SECTIONS = (
    "summary",
    "experience",
    "education",
    "skills",
    "projects",
    "certifications",
)
_REQUIRED_CUES = re.compile(
    r"\b(required|must[- ]have|must|required to|minimum|essential|mandatory)\b",
    re.IGNORECASE,
)
_PREFERRED_CUES = re.compile(
    r"\b(preferred|preferably|ideally|bonus|nice[- ]to[- ]have|optional)\b",
    re.IGNORECASE,
)
_RESPONSIBILITY_CUES = re.compile(
    r"^\s*(build|design|develop|deliver|drive|implement|improve|lead|maintain|own|partner|support|write|analyze|analyse|manage|create|deploy|operate|research|architect)\b",
    re.IGNORECASE,
)


def _tokens(text: str) -> list[str]:
    return [
        item.casefold().strip(".-")
        for item in _WORD.findall(text)
        if len(item.strip(".-")) > 2
        and item.casefold().strip(".-") not in _STOPWORDS
        and not item.strip(".-").isdigit()
    ]


def _job_signals(description: str) -> tuple[list[str], list[str], list[str]]:
    required: list[str] = []
    preferred: list[str] = []
    current_section = ""
    for line in description.splitlines():
        normalized = re.sub(r"[^a-z ]", "", line.casefold()).strip()
        if normalized and len(normalized.split()) <= 5:
            if re.search(r"\b(required|requirements|must have)\b", normalized):
                current_section = "required"
                continue
            if re.search(r"\b(preferred|nice to have|bonus)\b", normalized):
                current_section = "preferred"
                continue
            if re.search(r"\b(responsibilities|what you will do|about the role)\b", normalized):
                current_section = ""
                continue
        if current_section and _RESPONSIBILITY_CUES.search(line):
            current_section = ""
        for sentence in re.split(r"[.;]+", line):
            terms = list(dict.fromkeys(_tokens(sentence)))
            if _REQUIRED_CUES.search(sentence) or current_section == "required":
                required.extend(terms)
            elif _PREFERRED_CUES.search(sentence) or current_section == "preferred":
                preferred.extend(terms)
    required = list(dict.fromkeys(required))
    preferred = [term for term in dict.fromkeys(preferred) if term not in required]
    counts = Counter(_tokens(description))
    keywords = [
        term
        for term in sorted(counts, key=lambda item: (-counts[item], item))[:20]
    ]
    return list(dict.fromkeys(required)), list(dict.fromkeys(preferred)), keywords


def analyze_resume_against_job(*, resume_text: str, job_description: str) -> dict:
    """Score only literal text overlap and disclose every heuristic."""
    resume = (resume_text or "").strip()
    job = (job_description or "").strip()
    if not resume:
        raise ValueError("Resume text is required.")
    if len(resume) > 1_000_000:
        raise ValueError("Resume text exceeds the analysis limit.")
    if not 30 <= len(job) <= 20_000:
        raise ValueError("Job description must contain 30 to 20,000 characters.")

    required, preferred, keywords = _job_signals(job)
    resume_tokens = set(_tokens(resume))
    required_matched = [term for term in required if term in resume_tokens]
    preferred_matched = [term for term in preferred if term in resume_tokens]
    keyword_matched = [term for term in keywords if term in resume_tokens]
    section_presence = {
        section: bool(re.search(rf"(?im)^\s*{section}\s*:?\s*$", resume))
        for section in _SECTIONS
    }

    dimensions = {
        "required_terms": {
            "weight": 50,
            "score": (
                round(100 * len(required_matched) / len(required), 1)
                if required
                else None
            ),
            "matched": required_matched,
            "missing": [term for term in required if term not in required_matched],
        },
        "job_keywords": {
            "weight": 25,
            "score": round(100 * len(keyword_matched) / len(keywords), 1)
            if keywords
            else None,
            "matched": keyword_matched,
            "missing": [term for term in keywords if term not in keyword_matched],
            "considered": keywords,
        },
        "preferred_terms": {
            "weight": 10,
            "score": (
                round(100 * len(preferred_matched) / len(preferred), 1)
                if preferred
                else None
            ),
            "matched": preferred_matched,
            "missing": [term for term in preferred if term not in preferred_matched],
        },
        "section_checks": {
            "weight": 15,
            "score": round(
                100 * sum(section_presence.values()) / len(section_presence), 1
            ),
            "present": [key for key, value in section_presence.items() if value],
            "missing": [key for key, value in section_presence.items() if not value],
        },
    }
    available = [
        item for item in dimensions.values() if item["score"] is not None
    ]
    effective_weight = sum(item["weight"] for item in available)
    overall_score = round(
        sum(item["score"] * item["weight"] for item in available)
        / effective_weight,
        1,
    )
    return {
        "overall_score": overall_score,
        "score_scale": "0-100",
        "dimensions": dimensions,
        "job_signals": {
            "required_terms": required,
            "preferred_terms": preferred,
            "keywords": keywords,
        },
        "recommendations": [
            f"Consider addressing '{term}' only if it reflects your real experience."
            for term in (
                dimensions["required_terms"]["missing"]
                + dimensions["preferred_terms"]["missing"]
            )
        ][:10],
        "methodology": {
            "name": "CareerMatch literal text comparison v1",
            "weights": {
                "required_terms": 50,
                "job_keywords": 25,
                "preferred_terms": 10,
                "section_checks": 15,
            },
            "weight_normalization": (
                "Dimensions without measurable terms are excluded and remaining "
                "weights are normalized."
            ),
            "limitations": (
                "This is a deterministic text comparison, not a proprietary ATS "
                "replica, hiring probability, or verification of candidate claims."
            ),
        },
    }
