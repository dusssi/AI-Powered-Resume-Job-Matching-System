"""Deterministic, structured job-description analysis.

Parses a pasted (or matched) job description into a reviewable, editable
structure: title, company, location, experience level, responsibilities,
education requirements, technical keywords and role competencies, with every
detected skill classified as ``required`` / ``preferred`` / ``contextual``.

Design rules
------------
* **No invented facts.** Everything in the output is either detected in the
  text or explicitly reported as not found (``null`` / empty list / a note in
  ``confidence_notes``). Nothing is guessed to fill a blank.
* **Deterministic and offline.** Pure regex/line analysis over the same
  controlled skill vocabulary the application already uses
  (``match_skill_vocabulary``); no LLM and no network access, so the result
  is reproducible and testable.
* **A job requirement is not a candidate skill.** The output only describes
  the *job*; comparing it with the candidate's verified evidence is the job
  of :mod:`backend.app.services.jd_skill_gap`.
* **Classification honesty.** Skills found inside requirement-like sections
  become ``required``; skills found inside preferred-like sections become
  ``preferred``; skills found elsewhere become ``contextual``. When the
  document has no section markers at all, every detected skill is treated as
  ``required`` and a note says so explicitly, instead of silently mixing
  unrelated mentions into the mandatory set.
"""

from __future__ import annotations

import re

from ..ai.skill_extractor import match_skill_vocabulary
from ..utils.text import normalize_skill_name

MAX_JD_CHARS = 20_000
MIN_JD_CHARS = 30
_MAX_RESPONSIBILITIES = 12
_MAX_EDUCATION = 6
_MAX_COMPETENCIES = 12
_MAX_KEYWORDS = 60

# --- Section-state markers -------------------------------------------------
_REQUIRED_MARKERS = re.compile(
    r"^\s*(?:\d+[.)]\s*)?(?:#\s*)?(?:requirements?|required|qualifications?|"
    r"minimum qualifications?|basic qualifications?|must[- ]have|essential|"
    r"what you.?ll need|what we expect|who you are|skills? (?:you.?ll need|required|needed))\b",
    re.IGNORECASE,
)
_PREFERRED_MARKERS = re.compile(
    r"^\s*(?:\d+[.)]\s*)?(?:#\s*)?(?:preferred|nice[- ]to[- ]have|good[- ]to[- ]have|"
    r"bonus|desirable|ideally|plus(?:\s+points?)?|advantageous|it would be great)\b",
    re.IGNORECASE,
)
_RESPONSIBILITY_MARKERS = re.compile(
    r"^\s*(?:\d+[.)]\s*)?(?:#\s*)?(?:responsibilities?|key responsibilities|"
    r"what you.?ll do|your role|duties|day[- ]to[- ]day|the work|you will)\b",
    re.IGNORECASE,
)
_ABOUT_MARKERS = re.compile(
    r"^\s*(?:\d+[.)]\s*)?(?:#\s*)?(?:about (?:us|the role|the company|the team|you)|"
    r"who we are|our company|the role|overview)\b",
    re.IGNORECASE,
)

# --- Field detectors --------------------------------------------------------
_LABELED_VALUE = re.compile(
    r"^\s*(?:job\s+)?(title|role|position|company|organisation|organization|"
    r"employer|location|based in|office)\s*[:\-–—]\s*(?P<value>.{2,120})\s*$",
    re.IGNORECASE,
)
_ROLE_WORDS = re.compile(
    r"\b(engineer|developer|designer|analyst|scientist|architect|manager|lead|"
    r"consultant|specialist|administrator|intern|graduate|director|officer|"
    r"recruiter|marketer|accountant|technician|operator|writer|counsel|"
    r"coordinator|executive|president|associate|expert)s?\b",
    re.IGNORECASE,
)
_YEARS_RE = re.compile(
    r"(\d{1,2})(?:\s*[-–]\s*\d{1,2})?\s*(?:\+|plus)?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
_LEVEL_WORDS = [
    ("intern", re.compile(r"\b(intern|internship)s?\b", re.I)),
    ("entry", re.compile(r"\b(entry[- ]level|junior|jr\.?|graduate|new grad)", re.I)),
    ("mid", re.compile(r"\b(mid[- ]level|intermediate|associate)", re.I)),
    ("senior", re.compile(r"\b(senior|sr\.?)\b", re.I)),
    ("lead", re.compile(r"\b(lead|staff)\b", re.I)),
    ("principal", re.compile(r"\bprincipal\b", re.I)),
    ("manager", re.compile(r"\b(manager|head of|director)\b", re.I)),
]
_EDUCATION_RE = re.compile(
    r"\b(bachelor|master|b\.?\s?tech|m\.?\s?tech|b\.?\s?e\b|m\.?\s?e\b|"
    r"bsc|msc|mba|ph\.?\s?d|doctorate|degree|graduation|graduate|"
    r"b\.?\s?com|mca|bca|diploma)\b",
    re.IGNORECASE,
)
_COMPETENCY_WORDS = (
    "communication", "collaboration", "teamwork", "leadership", "ownership",
    "mentoring", "mentorship", "stakeholder", "problem solving",
    "problem-solving", "analytical", "agile", "scrum", "kanban",
    "time management", "adaptability", "flexibility", "creativity",
    "attention to detail", "detail-oriented", "prioritisation", "prioritization",
    "cross-functional", "presentation", "negotiation", "empathy",
    "customer focus", "self-starter", "organizational", "organisational",
    "documentation", "code review", "incident response",
)
_COMPETENCY_PATTERNS = tuple(
    (word, re.compile(r"\b" + re.escape(word) + r"\b", re.IGNORECASE))
    for word in _COMPETENCY_WORDS
)
_BULLET_PREFIX = re.compile(r"^\s*(?:[-*•▪◦‣]|\d{1,2}[.)])\s+")
_HEADING_LIKE = re.compile(r"^[A-Z][A-Za-z0-9 &/+,()-]{0,60}:?$")


def _clean_line(line: str) -> str:
    return " ".join(str(line or "").split())


def _is_heading(line: str) -> bool:
    stripped = _clean_line(line)
    if not stripped or len(stripped) > 64:
        return False
    if _BULLET_PREFIX.match(stripped):
        return True
    words = stripped.rstrip(":").split()
    return bool(stripped.endswith(":")) and all(
        not part.islower() for part in stripped.rstrip(":").split(" ")[:2]
    ) and len(words) <= 6


def _classify_line(line: str) -> str | None:
    """Return the section kind a marker line opens, or None."""

    if _REQUIRED_MARKERS.match(line):
        return "required"
    if _PREFERRED_MARKERS.match(line):
        return "preferred"
    if _RESPONSIBILITY_MARKERS.match(line):
        return "responsibilities"
    if _ABOUT_MARKERS.match(line):
        return "about"
    return None


def _detect_experience(text: str) -> tuple[float | None, str | None]:
    min_years: float | None = None
    for match in _YEARS_RE.finditer(text):
        value = float(match.group(1))
        if value > 30:  # not a plausible requirement; ignore stray numbers
            continue
        if min_years is None or value < min_years:
            min_years = value
    level = None
    for name, pattern in _LEVEL_WORDS:
        if pattern.search(text):
            level = name
            break
    if level is None and min_years is not None:
        level = "entry" if min_years <= 1 else "mid" if min_years <= 4 else "senior"
    return min_years, level


def _detect_labeled_fields(lines: list[str]) -> dict:
    found: dict[str, str] = {}
    for line in lines:
        match = _LABELED_VALUE.match(line)
        if not match:
            continue
        label = match.group(1).casefold()
        value = _clean_line(match.group("value")).rstrip(".")
        if not value:
            continue
        if label in {"title", "role", "position", "job title"} and "title" not in found:
            found["title"] = value
        elif label in {"company", "organisation", "organization", "employer"} and "company" not in found:
            found["company"] = value
        elif label in {"location", "based in", "office"} and "location" not in found:
            found["location"] = value
    return found


def _detect_title(lines: list[str]) -> str | None:
    """Heuristic role-title detection; returns None when unsure."""

    labeled = _detect_labeled_fields(lines).get("title")
    if labeled:
        return labeled
    for line in lines[:6]:
        stripped = _clean_line(line)
        if not stripped or len(stripped) > 80:
            continue
        if _LABELED_VALUE.match(stripped):
            continue
        if _ROLE_WORDS.search(stripped) and not stripped.endswith((".", "?", ",")):
            return stripped
    return None


def _detect_company(lines: list[str]) -> str | None:
    labeled = _detect_labeled_fields(lines).get("company")
    if labeled:
        return labeled
    for line in lines[:8]:
        stripped = _clean_line(line)
        match = re.match(r"about\s+([A-Z][A-Za-z0-9&.'\- ]{1,60})$", stripped)
        if match:
            return match.group(1).strip()
    return None


def _detect_location(text: str) -> str | None:
    labeled = _detect_labeled_fields(text.splitlines()).get("location")
    if labeled:
        return labeled
    if re.search(r"\b(remote[- ]first|fully remote|100% remote|work from home)\b", text, re.IGNORECASE):
        return "Remote"
    if re.search(r"\bremote\b", text, re.IGNORECASE):
        return "Remote"
    return None


def analyze_job_description(text: str, *, title_hint: str | None = None) -> dict:
    """Analyse ``text`` into the structured, editable job description model.

    Raises ``ValueError`` when the input is not a plausible job
    description. Every field is either grounded in the text or reported as
    missing via ``confidence_notes``; nothing is invented.
    """

    raw = str(text or "")
    stripped = raw.strip()
    if len(stripped) < MIN_JD_CHARS:
        raise ValueError(
            f"The job description is too short to analyse "
            f"(at least {MIN_JD_CHARS} characters are required)."
        )
    if len(stripped) > MAX_JD_CHARS:
        raise ValueError(
            f"The job description is too long to analyse "
            f"(at most {MAX_JD_CHARS} characters are supported)."
        )

    lines = [line for line in (raw.splitlines() or [stripped])]
    cleaned_lines = [_clean_line(line) for line in lines]
    cleaned_lines = [line for line in cleaned_lines if line]

    # --- Walk the document, tracking which kind of section we are in.
    state = None
    saw_marker = False
    required: list[str] = []
    preferred: list[str] = []
    contextual: list[str] = []
    responsibilities: list[str] = []
    education: list[str] = []

    def _add_unique(bucket: list[str], value: str) -> None:
        if value not in bucket:
            bucket.append(value)

    for line in cleaned_lines:
        marker = _classify_line(line)
        if marker:
            state = marker
            saw_marker = True
            # A pure heading line carries no skills of its own; skip only
            # when the line really is just the heading phrase.
            if len(line.split()) <= 8:
                continue

        for skill in match_skill_vocabulary(line):
            if state == "required":
                _add_unique(required, skill)
            elif state == "preferred":
                _add_unique(preferred, skill)
            elif saw_marker:
                _add_unique(contextual, skill)
            else:
                # No structure detected anywhere in this document.
                _add_unique(required, skill)

        if state == "responsibilities" and not _RESPONSIBILITY_MARKERS.match(line):
            item = _BULLET_PREFIX.sub("", line).strip()
            if item and len(item) <= 220 and len(responsibilities) < _MAX_RESPONSIBILITIES:
                responsibilities.append(item)

        if _EDUCATION_RE.search(line):
            item = _BULLET_PREFIX.sub("", line).strip()
            if item and item not in education and len(education) < _MAX_EDUCATION:
                education.append(item)

    # A skill detected in a "preferred" line also matched as required if the
    # document had no markers at all is impossible (handled above); enforce
    # mutual exclusion anyway.
    preferred = [skill for skill in preferred if skill not in required]
    contextual = [
        skill for skill in contextual if skill not in required and skill not in preferred
    ]

    technical_keywords = sorted({*required, *preferred, *contextual})[:_MAX_KEYWORDS]

    competencies: list[str] = []
    for word, pattern in _COMPETENCY_PATTERNS:
        if pattern.search(stripped):
            competencies.append(word.replace("-", " "))
        if len(competencies) >= _MAX_COMPETENCIES:
            break

    min_years, level = _detect_experience(stripped)
    labeled = _detect_labeled_fields(cleaned_lines)

    title = (
        _clean_line(title_hint)
        if title_hint and len(_clean_line(title_hint)) >= 3
        else _detect_title(cleaned_lines)
    )
    if labeled.get("title") and not title_hint:
        title = labeled["title"]

    notes: list[str] = []
    if not saw_marker:
        if technical_keywords:
            notes.append(
                "No explicit section markers (e.g. “Requirements” / “Preferred”) were "
                "found in the document, so every detected skill is treated as required. "
                "Review the classification and edit it before relying on it."
            )
        else:
            notes.append(
                "No recognised section markers and no vocabulary skills were found; "
                "the document may not be a technical job description."
            )
    if title is None:
        notes.append(
            "A job title could not be detected. Review the document or supply the "
            "role explicitly."
        )
    if not technical_keywords:
        notes.append(
            "No skills from the application's controlled vocabulary were detected; "
            "the gap analysis will have nothing to compare."
        )

    requirement_classification = {
        "required": list(required),
        "preferred": list(preferred),
        "contextual": list(contextual),
    }

    return {
        "status": "ok" if technical_keywords else "no_requirements",
        "title": title,
        "company": _detect_company(cleaned_lines),
        "location": _detect_location(stripped),
        "experience_level": level,
        "min_experience_years": min_years,
        "required_skills": list(required),
        "preferred_skills": list(preferred),
        "contextual_skills": list(contextual),
        "requirement_classification": requirement_classification,
        "responsibilities": responsibilities,
        "education_requirements": education,
        "technical_keywords": technical_keywords,
        "competencies": competencies,
        "word_count": len(stripped.split()),
        "requirement_source": "job_description",
        "methodology": (
            "Skills are detected in the job description with the application's "
            "controlled skill vocabulary and classified by the section they appear "
            "in (required / preferred / contextual). They describe the job, not "
            "your proficiency, and they are not the employer's official list."
        ),
        "confidence_notes": notes,
    }


def normalized_skill_list(values, *, limit: int = 40) -> list[str]:
    """Normalise a candidate-supplied skill list (edited analysis).

    Trims, collapses whitespace, drops blanks, and de-duplicates by the
    shared normal form while keeping first-seen display order.
    """

    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values or []:
        text = _clean_line(value)
        if not text or len(text) > 80:
            continue
        key = normalize_skill_name(text)
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned.append(text.lower())
        if len(cleaned) >= limit:
            break
    return cleaned
