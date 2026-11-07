"""Deterministic, explainable ATS-style job/resume analysis.

This is a transparent text comparison aid, not a reproduction of any
proprietary applicant tracking system. It uses literal evidence and fixed
heuristics; it does not call an LLM or infer candidate facts.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping

from ..utils.text import normalize_skill_name


DIMENSION_WEIGHTS = {
    "required_skills": 30,
    "keyword_coverage": 20,
    "experience_relevance": 20,
    "preferred_skills": 10,
    "qualifications": 10,
    "formatting_readability": 10,
}

SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "python": ("python", "py"),
    "javascript": ("javascript", "js", "ecmascript"),
    "typescript": ("typescript", "ts"),
    "java": ("java",),
    "rust": ("rust",),
    "golang": ("golang", "go language"),
    "ruby": ("ruby",),
    "php": ("php",),
    "c++": ("c++", "cpp"),
    "c#": ("c#", "c sharp"),
    ".net": (".net", "dotnet", "dot net"),
    "node.js": ("node.js", "nodejs", "node js"),
    "react": ("react", "react.js", "reactjs"),
    "next.js": ("next.js", "nextjs"),
    "vue": ("vue", "vue.js", "vuejs"),
    "angular": ("angular", "angular.js", "angularjs"),
    "fastapi": ("fastapi", "fast api"),
    "django": ("django",),
    "flask": ("flask",),
    "rest apis": ("rest api", "rest apis", "restful api", "restful apis"),
    "graphql": ("graphql", "graph ql"),
    "sql": ("sql",),
    "postgresql": ("postgresql", "postgres", "postgre sql"),
    "mysql": ("mysql", "my sql"),
    "mongodb": ("mongodb", "mongo db"),
    "redis": ("redis",),
    "aws": ("aws", "amazon web services"),
    "azure": ("azure", "microsoft azure"),
    "gcp": ("gcp", "google cloud platform", "google cloud"),
    "docker": ("docker",),
    "kubernetes": ("kubernetes", "k8s"),
    "terraform": ("terraform",),
    "machine learning": ("machine learning", "ml"),
    "deep learning": ("deep learning",),
    "natural language processing": ("natural language processing", "nlp"),
    "generative ai": ("generative ai", "gen ai"),
    "llm": ("llm", "large language model", "large language models"),
    "pytorch": ("pytorch", "py torch"),
    "tensorflow": ("tensorflow", "tensor flow"),
    "scikit-learn": ("scikit-learn", "scikit learn", "sklearn"),
    "pandas": ("pandas",),
    "numpy": ("numpy", "num py"),
    "faiss": ("faiss",),
    "spacy": ("spacy", "spa cy"),
    "sentence-bert": ("sentence-bert", "sentence bert", "sbert"),
    "spark": ("apache spark", "spark"),
    "airflow": ("apache airflow", "airflow"),
    "tableau": ("tableau",),
    "power bi": ("power bi", "powerbi"),
    "excel": ("microsoft excel", "excel"),
    "git": ("git",),
    "github actions": ("github actions",),
    "linux": ("linux",),
    "bash": ("bash",),
}

_ALIAS_TO_CANONICAL = {
    normalize_skill_name(alias): canonical
    for canonical, aliases in SKILL_ALIASES.items()
    for alias in aliases
}
_SKILL_PATTERNS = tuple(
    sorted(
        (
            (canonical, re.compile(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", re.I))
            for alias, canonical in _ALIAS_TO_CANONICAL.items()
        ),
        key=lambda item: (-len(item[1].pattern), item[0]),
    )
)

_PREFERRED_CUES = re.compile(
    r"\b(preferred|preferably|ideally|bonus|nice[- ]to[- ]have|a plus|desired|optional)\b",
    re.I,
)
_REQUIRED_CUES = re.compile(
    r"\b(required|must[- ]have|must|required to|minimum|essential|mandatory|you have|need to have)\b",
    re.I,
)
_HEADING_ALIASES = {
    "requirements": "required",
    "required qualifications": "required",
    "required skills": "required",
    "minimum qualifications": "required",
    "must have": "required",
    "what you need": "required",
    "preferred qualifications": "preferred",
    "preferred skills": "preferred",
    "nice to have": "preferred",
    "bonus qualifications": "preferred",
    "what you will do": "responsibilities",
    "what you'll do": "responsibilities",
    "responsibilities": "responsibilities",
    "duties": "responsibilities",
    "education": "qualifications",
    "qualifications": "qualifications",
    "certifications": "qualifications",
}
_STOPWORDS = frozenset(
    "a an and are as at be by for from has have in into is it of on or our that the their this to we will with you your"
    " ability across all also any build can capabilities company experience ideal including join looking must new not"
    " opportunity role should strong team use work working years year"
    .split()
)
_QUALIFICATION_CUES = re.compile(
    r"\b(bachelor'?s?|master'?s?|ph\.?d|doctorate|degree|diploma|certification|certified|certificate|license|licence|\d+\+?\s+years?)\b",
    re.I,
)
_YEARS_PATTERN = re.compile(r"\b(?:at least|minimum of|min\.?|over)?\s*(\d+(?:\.\d+)?)\s*\+?\s+years?\b", re.I)
_HEADING_LINE = re.compile(r"^\s*([A-Za-z][A-Za-z '&/+-]{1,60})\s*:?\s*$")
_WORD_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9+#.-]*")


def canonical_skill(value: str) -> str:
    """Normalize a supported skill alias to one stable display key."""

    normalized = normalize_skill_name(value)
    return _ALIAS_TO_CANONICAL.get(normalized, normalized)


def _skill_mentions(text: str) -> list[dict[str, str | int]]:
    found: dict[str, int] = {}
    for canonical, pattern in _SKILL_PATTERNS:
        match = pattern.search(text)
        if match:
            found.setdefault(canonical, match.start())
    return [
        {"skill": skill, "position": position}
        for skill, position in sorted(found.items(), key=lambda item: item[1])
    ]


def _lines_with_sections(description: str) -> list[tuple[str, str | None]]:
    current_section: str | None = None
    result: list[tuple[str, str | None]] = []
    for raw_line in description.splitlines():
        line = raw_line.strip(" \t-*â€¢")
        if not line:
            continue
        heading_match = _HEADING_LINE.match(line.rstrip(":"))
        if heading_match:
            heading = re.sub(r"\s+", " ", heading_match.group(1).lower()).strip()
            if heading in _HEADING_ALIASES:
                current_section = _HEADING_ALIASES[heading]
                continue
        result.append((line, current_section))
    return result


def _sentences(description: str) -> list[tuple[str, str | None]]:
    sentences: list[tuple[str, str | None]] = []
    for line, section in _lines_with_sections(description):
        for sentence in re.split(r"(?<=[.!?])\s+|\s*[;â€¢]\s*", line):
            sentence = sentence.strip()
            if sentence:
                sentences.append((sentence, section))
    return sentences


def _classify_skill_sentence(sentence: str, section: str | None) -> str:
    if section == "preferred" or _PREFERRED_CUES.search(sentence):
        return "preferred"
    if section == "required" or _REQUIRED_CUES.search(sentence):
        return "required"
    return "mentioned"


def _extract_keywords(description: str, limit: int = 20) -> list[str]:
    words = [
        word.casefold().strip(".-")
        for word in _WORD_PATTERN.findall(description)
        if len(word.strip(".-")) > 2
        and word.casefold().strip(".-") not in _STOPWORDS
        and not word.strip(".-").isdigit()
    ]
    counts = Counter(words)
    if not counts:
        return []
    ranked = sorted(counts, key=lambda word: (-counts[word], word))
    repeated = [word for word in ranked if counts[word] > 1]
    selected = repeated[:limit]
    if len(selected) < min(8, limit):
        selected.extend(word for word in ranked if word not in selected)
    return selected[:limit]


def _qualification_statements(sentences: list[tuple[str, str | None]]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for sentence, section in sentences:
        if section == "qualifications" or _QUALIFICATION_CUES.search(sentence):
            key = normalize_skill_name(sentence)
            if key not in seen:
                seen.add(key)
                result.append(sentence)
    return result


def _responsibilities(sentences: list[tuple[str, str | None]]) -> list[str]:
    action_cues = re.compile(
        r"\b(build|design|develop|deliver|drive|implement|improve|lead|maintain|own|partner|support|write|analy[sz]e|manage|create|deploy|operate|research|architect)\b",
        re.I,
    )
    return [
        sentence
        for sentence, section in sentences
        if section == "responsibilities" or action_cues.search(sentence)
    ]


def parse_job_description(description: str) -> dict:
    """Extract transparent job requirement signals using fixed text rules."""

    text = (description or "").strip()
    if not text:
        return {
            "required_skills": [],
            "preferred_skills": [],
            "mentioned_skills": [],
            "keywords": [],
            "qualifications": [],
            "experience_requirements": [],
            "responsibilities": [],
            "method": "section_and_phrase_rules_v1",
        }

    sentences = _sentences(text)
    skills_by_type: dict[str, list[str]] = {
        "required": [],
        "preferred": [],
        "mentioned": [],
    }
    for sentence, section in sentences:
        kind = _classify_skill_sentence(sentence, section)
        for mention in _skill_mentions(sentence):
            skill = str(mention["skill"])
            if skill not in skills_by_type[kind]:
                skills_by_type[kind].append(skill)

    required = skills_by_type["required"]
    preferred = [skill for skill in skills_by_type["preferred"] if skill not in required]
    mentioned = [
        skill
        for skill in skills_by_type["mentioned"]
        if skill not in required and skill not in preferred
    ]
    experience_requirements = list(
        dict.fromkeys(match.group(0).strip() for match in _YEARS_PATTERN.finditer(text))
    )
    return {
        "required_skills": required,
        "preferred_skills": preferred,
        "mentioned_skills": mentioned,
        "keywords": _extract_keywords(text),
        "qualifications": _qualification_statements(sentences),
        "experience_requirements": experience_requirements,
        "responsibilities": _responsibilities(sentences),
        "method": "section_and_phrase_rules_v1",
    }


def _evidence_texts(candidate_evidence: Mapping | None) -> dict[str, str]:
    evidence = candidate_evidence or {}
    resume_text = evidence.get("resume_text") or ""
    profile = evidence.get("profile") or {}
    if not isinstance(profile, Mapping):
        profile = {}

    def join_values(values: Iterable) -> str:
        chunks: list[str] = []
        for value in values or ():
            if isinstance(value, str):
                chunks.append(value)
            elif isinstance(value, Mapping):
                chunks.extend(
                    str(item)
                    for item in value.values()
                    if isinstance(item, (str, int, float)) and item != ""
                )
        return "\n".join(chunks)

    skills = profile.get("skills") or evidence.get("profile_skills") or ()
    skill_names = []
    for item in skills:
        if isinstance(item, str):
            skill_names.append(item)
        elif isinstance(item, Mapping) and isinstance(item.get("name"), str):
            skill_names.append(item["name"])

    experience_text = join_values(profile.get("experience") or evidence.get("experience") or ())
    qualification_text = "\n".join(
        part
        for part in (
            join_values(profile.get("education") or evidence.get("education") or ()),
            join_values(profile.get("certifications") or evidence.get("certifications") or ()),
        )
        if part
    )
    extracted_skills = evidence.get("resume_skills") or ()
    extracted_skill_names = [
        item if isinstance(item, str) else item.get("name")
        for item in extracted_skills
        if isinstance(item, str) or (isinstance(item, Mapping) and isinstance(item.get("name"), str))
    ]
    return {
        "resume": str(resume_text),
        "skills": "\n".join(skill_names),
        "resume_skills": "\n".join(extracted_skill_names),
        "experience": experience_text,
        "qualifications": qualification_text,
        "experience_years": profile.get("total_experience_years")
        or evidence.get("total_experience_years"),
        "all": "\n".join(
            part
            for part in (str(resume_text), "\n".join(skill_names), "\n".join(extracted_skill_names), experience_text, qualification_text)
            if part
        ),
    }


def _literal_skill_evidence(skill: str, evidence: dict[str, str]) -> list[str]:
    result = []
    normalized_skill_text = normalize_skill_name(skill)
    profile_skills = {
        canonical_skill(line.strip())
        for line in evidence["skills"].splitlines()
        if line.strip()
    }
    if skill in profile_skills or normalized_skill_text in profile_skills:
        result.append("candidate_profile.skill")
    resume_skills = {
        canonical_skill(line.strip())
        for line in evidence["resume_skills"].splitlines()
        if line.strip()
    }
    if skill in resume_skills:
        result.append("source_resume.extracted_skills")
    if any(canonical_skill(str(item["skill"])) == skill for item in _skill_mentions(evidence["resume"])):
        result.append("source_resume.extracted_text")
    return result


def _partial_overlap(requirement: str, evidence_text: str) -> float:
    requirement_tokens = {
        word.casefold()
        for word in _WORD_PATTERN.findall(requirement)
        if len(word) > 2 and word.casefold() not in _STOPWORDS
    }
    evidence_tokens = {
        word.casefold()
        for word in _WORD_PATTERN.findall(evidence_text)
        if len(word) > 2 and word.casefold() not in _STOPWORDS
    }
    if not requirement_tokens:
        return 0.0
    return len(requirement_tokens & evidence_tokens) / len(requirement_tokens)


def _percentage(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(100 * numerator / denominator, 1)


def _dimension(score: float | None, weight: int, explanation: str, details: dict) -> dict:
    return {
        "score": score,
        "weight": weight,
        "explanation": explanation,
        **details,
    }


def _formatting_score(resume_text: str) -> tuple[float | None, list[str]]:
    if not resume_text.strip():
        return None, ["No extracted resume text was available for readability checks."]
    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    if not lines:
        return None, ["No non-empty lines were available for readability checks."]

    score = 100.0
    notes: list[str] = []
    char_count = len(resume_text.strip())
    if char_count < 300:
        score -= 20
        notes.append("Extracted text is very short; confirm the PDF contains the complete resume.")
    elif char_count > 20_000:
        score -= 15
        notes.append("Extracted text is unusually long and may contain clutter or repeated content.")

    heading_pattern = re.compile(
        r"\b(experience|education|skills|projects|certifications|summary)\b", re.I
    )
    if not any(heading_pattern.search(line) for line in lines):
        score -= 15
        notes.append("No common resume section heading was detected in the extracted text.")

    bullet_lines = sum(line.startswith(("-", "*", "â€¢", "â–ª")) for line in lines)
    if len(lines) >= 8 and bullet_lines == 0:
        score -= 10
        notes.append("No conventional bullet lines were detected; check whether achievements are easy to scan.")

    long_lines = sum(len(line) > 180 for line in lines)
    if long_lines:
        score -= min(20, 5 * long_lines)
        notes.append("Some extracted lines are unusually long and may be hard to scan.")

    replacement_chars = resume_text.count("\ufffd")
    if replacement_chars:
        score -= min(20, replacement_chars * 2)
        notes.append("Text extraction contains replacement characters; review the exported document.")

    if not notes:
        notes.append("Text-based section and line-length checks found no common readability issue.")
    notes.append("This checks extracted text only; it does not inspect visual PDF layout or reproduce an ATS.")
    return max(0.0, round(score, 1)), notes


def analyze_resume_against_job(
    *,
    job_description: str,
    resume_text: str = "",
    candidate_evidence: Mapping | None = None,
) -> dict:
    """Compare a job description with candidate-provided source evidence.

    Profile skill entries and resume text are treated as evidence supplied by
    the candidate, not independently verified facts. All dimensions with no
    available comparison data are excluded and the remaining weights are
    normalized to total 100 percent.
    """

    parsed = parse_job_description(job_description)
    evidence = _evidence_texts({**(candidate_evidence or {}), "resume_text": resume_text or (candidate_evidence or {}).get("resume_text", "")})
    dimensions: dict[str, dict] = {}

    required = parsed["required_skills"]
    skill_evidence_available = bool(evidence["resume"].strip() or evidence["skills"].strip() or evidence["resume_skills"].strip())
    required_matches = {
        skill: _literal_skill_evidence(skill, evidence) for skill in required
    }
    required_matched = [skill for skill, sources in required_matches.items() if sources]
    required_partial = [
        skill
        for skill, sources in required_matches.items()
        if not sources and _partial_overlap(skill, evidence["all"]) >= 0.5
    ]
    required_missing = [
        skill for skill in required if skill not in required_matched and skill not in required_partial
    ]
    dimensions["required_skills"] = _dimension(
        _percentage(len(required_matched) + 0.5 * len(required_partial), len(required))
        if skill_evidence_available
        else None,
        DIMENSION_WEIGHTS["required_skills"],
        "Matched required skills only when their names appear in profile skills or extracted source-resume text.",
        {
            "matched": required_matched,
            "partially_matched": required_partial,
            "missing": required_missing,
            "evidence_sources": required_matches,
        },
    )

    preferred = parsed["preferred_skills"]
    preferred_matches = {
        skill: _literal_skill_evidence(skill, evidence) for skill in preferred
    }
    preferred_matched = [skill for skill, sources in preferred_matches.items() if sources]
    preferred_partial = [
        skill
        for skill, sources in preferred_matches.items()
        if not sources and _partial_overlap(skill, evidence["all"]) >= 0.5
    ]
    dimensions["preferred_skills"] = _dimension(
        _percentage(len(preferred_matched) + 0.5 * len(preferred_partial), len(preferred))
        if skill_evidence_available
        else None,
        DIMENSION_WEIGHTS["preferred_skills"],
        "Matched preferred skills using the same literal candidate-evidence check.",
        {
            "matched": preferred_matched,
            "partially_matched": preferred_partial,
            "missing": [skill for skill in preferred if skill not in preferred_matched and skill not in preferred_partial],
            "evidence_sources": preferred_matches,
        },
    )

    keywords = parsed["keywords"]
    resume_lower = evidence["all"].casefold()
    matched_keywords = [keyword for keyword in keywords if re.search(r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", resume_lower)]
    dimensions["keyword_coverage"] = _dimension(
        _percentage(len(matched_keywords), len(keywords)) if evidence["all"].strip() else None,
        DIMENSION_WEIGHTS["keyword_coverage"],
        "Coverage of up to 20 deterministic content words selected from the job description and found literally in supplied candidate evidence.",
        {"matched": matched_keywords, "missing": [word for word in keywords if word not in matched_keywords], "considered": keywords},
    )

    responsibility_terms = _extract_keywords(" ".join(parsed["responsibilities"]), limit=20)
    experience_lower = evidence["experience"].casefold()
    matched_responsibility_terms = [
        term
        for term in responsibility_terms
        if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", experience_lower)
    ]
    experience_scores: list[float] = []
    if responsibility_terms and (evidence["experience"].strip() or evidence["resume"].strip()):
        experience_scores.append(100 * len(matched_responsibility_terms) / len(responsibility_terms))
    candidate_experience_years = evidence["experience_years"]
    try:
        candidate_experience_years = float(candidate_experience_years) if candidate_experience_years is not None else None
    except (TypeError, ValueError):
        candidate_experience_years = None
    job_years = [float(match.group(1)) for match in _YEARS_PATTERN.finditer(" ".join(parsed["experience_requirements"]))]
    required_years = max(job_years) if job_years else None
    years_score = None
    if required_years is not None and candidate_experience_years is not None:
        years_score = min(100.0, 100 * candidate_experience_years / required_years) if required_years else 100.0
        experience_scores.append(years_score)
    experience_score = round(sum(experience_scores) / len(experience_scores), 1) if experience_scores else None
    dimensions["experience_relevance"] = _dimension(
        experience_score,
        DIMENSION_WEIGHTS["experience_relevance"],
        "Literal overlap between job responsibility terms and candidate profile work-history fields; this is not semantic assessment.",
        {
            "matched_terms": matched_responsibility_terms,
            "considered_terms": responsibility_terms,
            "required_years": required_years,
            "candidate_reported_years": candidate_experience_years,
            "years_coverage_score": round(years_score, 1) if years_score is not None else None,
        },
    )

    qualifications = parsed["qualifications"]
    qualification_evidence = (evidence["qualifications"] + "\n" + evidence["resume"]).casefold()
    qualification_terms = _extract_keywords(" ".join(qualifications), limit=30)
    matched_qualification_terms = [
        term
        for term in qualification_terms
        if re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", qualification_evidence)
    ]
    matched_qualification_statements = []
    partially_matched_qualifications = []
    missing_qualifications = []
    for statement in qualifications:
        normalized_statement = normalize_skill_name(statement)
        if normalized_statement and normalized_statement in normalize_skill_name(qualification_evidence):
            matched_qualification_statements.append(statement)
        elif _partial_overlap(statement, qualification_evidence) >= 0.3:
            partially_matched_qualifications.append(statement)
        else:
            missing_qualifications.append(statement)
    qualification_credit = (
        len(matched_qualification_statements) + 0.5 * len(partially_matched_qualifications)
    )
    qualification_statement_score = _percentage(qualification_credit, len(qualifications))
    qualification_sources_available = bool(evidence["qualifications"].strip() or evidence["resume"].strip())
    dimensions["qualifications"] = _dimension(
        (
            qualification_statement_score
            if qualifications
            else _percentage(len(matched_qualification_terms), len(qualification_terms))
        )
        if qualification_sources_available
        else None,
        DIMENSION_WEIGHTS["qualifications"],
        "Literal text overlap for job qualification statements against candidate education, certification, and resume evidence; it does not validate credentials.",
        {
            "matched": matched_qualification_statements,
            "partially_matched": partially_matched_qualifications,
            "missing": missing_qualifications,
            "matched_terms": matched_qualification_terms,
            "considered_terms": qualification_terms,
            "job_statements": qualifications,
        },
    )

    formatting_score, formatting_notes = _formatting_score(evidence["resume"])
    dimensions["formatting_readability"] = _dimension(
        formatting_score,
        DIMENSION_WEIGHTS["formatting_readability"],
        "Heuristic checks of extracted text length, common section headings, bullet lines, long lines, and replacement characters.",
        {"notes": formatting_notes},
    )

    eligible = {
        name: dimension
        for name, dimension in dimensions.items()
        if dimension["score"] is not None
    }
    effective_weight = sum(dimension["weight"] for dimension in eligible.values())
    overall = (
        round(
            sum(dimension["score"] * dimension["weight"] for dimension in eligible.values())
            / effective_weight,
            1,
        )
        if effective_weight
        else None
    )
    return {
        "overall_score": overall,
        "score_scale": "0-100",
        "effective_weight": effective_weight,
        "excluded_dimensions": [name for name, dimension in dimensions.items() if dimension["score"] is None],
        "dimensions": dimensions,
        "job_analysis": parsed,
        "methodology": {
            "name": "CareerMatch deterministic text comparison v1",
            "proprietary_ats_replica": False,
            "weights": DIMENSION_WEIGHTS,
            "weight_normalization": "Weights of unavailable dimensions are excluded; remaining weights are normalized to sum to 100%.",
            "evidence_note": "Candidate evidence is user-provided resume/profile content. A text match is not independent verification of a candidate claim.",
        },
    }
