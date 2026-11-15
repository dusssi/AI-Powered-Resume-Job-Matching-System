"""Fact-grounded PROFESSIONAL SUMMARY generation.

The summary is mandatory on the reference resume template. This module builds a
short, traceable summary from data the candidate already provided: the profile
headline, a verified degree, recorded experience titles and verified skills,
optionally tailored to a target role or job description.

Rules enforced here (``docs/resume-template-reference.md`` §2.1, AC-21..AC-26):

* never invent employers, dates, metrics, certifications or seniority;
* every number and every capitalised/technology token must occur in the
  evidence set, which is checked by :func:`verify_summary_traceability`;
* prefer to ask for input (``status="needs_input"``) over writing filler;
* the deterministic text is *not* presented as AI output.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re

from .resume_layout import _HEADING_ALIASES, limit_summary  # noqa: PLC2701

#: Words that assert a seniority level. They may only appear when the evidence
#: itself contains them (the candidate's own recorded title).
_SENIORITY_WORDS = frozenset({
    "senior", "sr", "lead", "principal", "head", "manager", "director",
    "architect", "staff", "chief", "vp", "president", "expert", "specialist",
    "advanced", "expertly", "seasoned", "veteran",
})

_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+#./-]*|\d+(?:\.\d+)?")
_TECH_LIKE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+#.]*[+#.]?$")

DETERMINISTIC_DISCLOSURE = (
    "Generated deterministically from your profile and source resume, not by AI; "
    "every statement is traceable to recorded information."
)
LLM_DISCLOSURE = (
    "Rewritten by an AI model from the same recorded facts; traceability checks "
    "passed before this text was shown."
)


@dataclass(frozen=True)
class SummaryResult:
    """Outcome of a summary build attempt."""

    text: str
    status: str = "grounded"          # grounded | needs_input
    evidence: list[dict] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    disclosure: str = DETERMINISTIC_DISCLOSURE
    source: str = "deterministic"     # deterministic | llm
    unsupported: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "text": self.text,
            "status": self.status,
            "evidence": list(self.evidence),
            "missing": list(self.missing),
            "disclosure": self.disclosure,
            "source": self.source,
            "unsupported": list(self.unsupported),
        }


def _sentence(value: str) -> str:
    text = " ".join(str(value or "").split())
    return text.rstrip(" .;,")


def _first_sentence(value: str, limit: int = 160) -> str:
    text = _sentence(value)
    if not text:
        return ""
    match = re.search(r"[.!?](\s|$)", text)
    if match:
        text = text[: match.end()].strip()
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return text


def _dedupe(values) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for value in values:
        text = _sentence(value)
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            output.append(text)
    return output


def verify_summary_traceability(text: str, evidence_text: str) -> list[str]:
    """Return tokens in ``text`` that the evidence does not support.

    Every number must appear verbatim in the evidence. Technology-style tokens
    (``Python``, ``C++``, ``Node.js``, ``REST``) must appear case-insensitively.
    The first word of each sentence is skipped, because sentence-initial
    capitalisation says nothing about the claim; seniority words are always
    checked.
    """

    evidence = evidence_text.casefold()
    unsupported: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", str(text or "")):
        tokens = _TOKEN_RE.findall(sentence)
        for position, token in enumerate(tokens):
            cleaned = token.strip(".,;:()")
            if not cleaned:
                continue
            lowered = cleaned.casefold()
            if cleaned[0].isdigit():
                if lowered not in evidence:
                    unsupported.append(cleaned)
                continue
            if lowered in _SENIORITY_WORDS and lowered not in evidence:
                unsupported.append(cleaned)
                continue
            if position == 0:
                continue
            if not _TECH_LIKE_RE.match(cleaned):
                continue
            looks_like_name = cleaned[0].isupper() or any(
                char in cleaned for char in "+#."
            ) or any(char.isdigit() for char in cleaned)
            if looks_like_name and lowered not in evidence:
                unsupported.append(cleaned)
    return unsupported


def _skill_phrase(skills: list[str], preferred: set[str]) -> str:
    ranked = sorted(
        skills,
        key=lambda name: (name.casefold() not in preferred, skills.index(name)),
    )
    chosen = ranked[:4]
    if not chosen:
        return ""
    if len(chosen) == 1:
        return chosen[0]
    return ", ".join(chosen[:-1]) + " and " + chosen[-1]


def build_professional_summary(
    *,
    headline: str = "",
    degree: str = "",
    institution: str = "",
    experience: tuple[str, ...] | list[str] = (),
    verified_skills: tuple[str, ...] | list[str] = (),
    target_title: str = "",
    career_goals: str = "",
    job_terms: tuple[str, ...] | list[str] = (),
    source_excerpt: str = "",
    max_lines: int = 3,
    max_sentences: int = 3,
) -> SummaryResult:
    """Build a measured 2-3 line summary, or report what input is missing."""

    skills = _dedupe(verified_skills)
    titles = _dedupe(experience)
    preferred = {term.casefold() for term in job_terms if term}
    evidence_items: list[dict] = []
    if headline:
        evidence_items.append({"field": "headline", "excerpt": _sentence(headline)})
    if degree:
        evidence_items.append({"field": "education.degree", "excerpt": _sentence(degree)})
    if institution:
        evidence_items.append({"field": "education.institution", "excerpt": _sentence(institution)})
    for title in titles:
        evidence_items.append({"field": "experience.title", "excerpt": title})
    for skill in skills:
        evidence_items.append({"field": "skills.name", "excerpt": skill})
    if target_title:
        evidence_items.append({"field": "target_role", "excerpt": _sentence(target_title)})
    if career_goals:
        evidence_items.append({"field": "career_goals", "excerpt": _sentence(career_goals)})

    opening = _first_sentence(headline) if headline else ""
    if not opening and degree:
        opening = f"{_sentence(degree)} candidate"
    if not opening and titles:
        opening = _sentence(titles[0])

    sentences: list[str] = []
    if opening:
        sentences.append(f"{opening}.")
    skill_phrase = _skill_phrase(skills, preferred)
    if skill_phrase:
        sentences.append(f"Hands-on with {skill_phrase}.")
    goal = ""
    if target_title:
        goal = f"Targeting {_sentence(target_title)} roles."
    elif career_goals:
        goals = _first_sentence(career_goals)
        if goals:
            goal = goals if goals.endswith(".") else f"{goals}."
    if goal:
        sentences.append(goal)
    if titles:
        sentences.append(f"Experience includes {titles[0]}.")

    sentences = sentences[:max_sentences]

    missing: list[str] = []
    if not opening:
        missing.append("headline or degree")
    if not skills and not titles:
        missing.append("verified skills or experience")
    if missing:
        return SummaryResult(
            text="",
            status="needs_input",
            evidence=evidence_items,
            missing=missing,
            disclosure=DETERMINISTIC_DISCLOSURE,
        )

    text = " ".join(sentences)
    text, _reason = limit_summary(text, max_lines)
    evidence_text = " ".join(
        [headline, degree, institution, *titles, *skills, target_title, career_goals, source_excerpt]
    )
    unsupported = verify_summary_traceability(text, evidence_text)
    if unsupported:
        # Never ship an unsupported claim: drop to the parts that are traceable.
        kept = [
            sentence for sentence in sentences
            if not verify_summary_traceability(sentence, evidence_text)
        ]
        text = " ".join(kept)
        text, _reason = limit_summary(text, max_lines)
        unsupported = verify_summary_traceability(text, evidence_text)
        if unsupported or not text.strip():
            return SummaryResult(
                text="",
                status="needs_input",
                evidence=evidence_items,
                missing=["summary evidence"],
                disclosure=DETERMINISTIC_DISCLOSURE,
                unsupported=unsupported,
            )

    return SummaryResult(
        text=text,
        status="grounded",
        evidence=evidence_items,
        disclosure=DETERMINISTIC_DISCLOSURE,
    )


def validate_llm_summary(text: str, evidence_text: str, max_lines: int = 3) -> SummaryResult:
    """Gate an optional LLM rewrite through the same traceability checks."""

    cleaned = " ".join(str(text or "").split())
    if not cleaned:
        return SummaryResult(
            text="", status="needs_input", missing=["summary text"],
            disclosure=LLM_DISCLOSURE, source="llm",
        )
    unsupported = verify_summary_traceability(cleaned, evidence_text)
    if unsupported:
        return SummaryResult(
            text="", status="needs_input", missing=["traceable summary"],
            disclosure=LLM_DISCLOSURE, source="llm", unsupported=unsupported,
        )
    limited, _reason = limit_summary(cleaned, max_lines)
    if limited != cleaned:
        unsupported = verify_summary_traceability(limited, evidence_text)
        if unsupported:
            return SummaryResult(
                text="", status="needs_input", missing=["traceable summary"],
                disclosure=LLM_DISCLOSURE, source="llm", unsupported=unsupported,
            )
    return SummaryResult(text=limited, status="grounded", disclosure=LLM_DISCLOSURE, source="llm")


def heading_alias_key(heading: str) -> str | None:
    """Small helper kept for callers that only have a heading string."""

    return _HEADING_ALIASES.get(" ".join(str(heading or "").split()).casefold())
