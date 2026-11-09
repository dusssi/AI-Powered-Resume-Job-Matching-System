"""Deterministic, evidence-linked resume extraction and conflict indexing.

This module treats resume text strictly as data. It does not interpret or
execute instructions found in documents and it deliberately emits no confidence
probabilities because the pattern-based extractor is not calibrated.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from ..models.profile import CandidateProfile
from ..models.resume import Resume
from ..models.resume_evidence import ResumeConflict, ResumeFact

_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_DATE = re.compile(
    rf"(?P<start>(?:{_MONTH}\.?\s+)?(?:19|20)\d{{2}}|{_MONTH}\.?\s+(?:19|20)\d{{2}})\s*(?:-|–|—|to)\s*(?P<end>(?:(?:{_MONTH}\.?\s+)?(?:19|20)\d{{2}}|{_MONTH}\.?\s+(?:19|20)\d{{2}})|present|current|ongoing)",
    re.I,
)
_HEADING_MAP = {
    "summary": "summary", "professional summary": "summary", "profile": "summary",
    "objective": "summary", "about me": "summary",
    "skills": "skills", "technical skills": "skills", "technologies": "skills",
    "experience": "experience", "work experience": "experience", "employment": "experience",
    "employment history": "experience", "professional experience": "experience",
    "education": "education", "qualifications": "education", "academic background": "education",
    "projects": "projects", "selected projects": "projects", "personal projects": "projects",
    "certifications": "certifications", "certificates": "certifications", "licenses and certifications": "certifications",
    "achievements": "achievements", "awards": "achievements", "accomplishments": "achievements",
}


def _clean(value: str) -> str:
    return " ".join(value.split()).strip(" \t-•·|,:;")


def _heading(value: str) -> str:
    value = re.sub(r"^\s*(?:[-*]|\d{1,2}[.)])\s*", "", value)
    return _clean(value).casefold().rstrip(": .")


def _key(*parts: str) -> str:
    raw = "\x1f".join(_clean(str(p)).casefold() for p in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _year(value: str | None) -> int | None:
    if not value:
        return None
    match = re.search(r"(?:19|20)\d{2}", value)
    return int(match.group()) if match else None


def extract_resume_facts(pages: list[tuple[int, str]], skills: list[str] | None = None) -> list[dict]:
    """Extract conservative facts with literal source excerpts and page refs."""
    facts: list[dict] = []
    section_lines: dict[str, list[tuple[int, str]]] = defaultdict(list)
    current = "other"
    all_lines: list[tuple[int, str]] = []
    total_chars = 0
    for page_number, page_text in pages:
        total_chars += len(page_text or "")
        for raw in (page_text or "").splitlines():
            line = _clean(raw)
            if not line:
                continue
            all_lines.append((page_number, line))
            heading = _heading(raw)
            if heading in _HEADING_MAP:
                current = _HEADING_MAP[heading]
                continue
            section_lines[current].append((page_number, line))

    def add(category: str, field: str, value: str, page: int | None, excerpt: str | None,
            group: str | None = None, extraction_status: str = "detected") -> None:
        clean_value = _clean(value)
        if not clean_value:
            return
        excerpt = _clean(excerpt or "") or None
        facts.append({
            "fact_key": _key(category, field, group or "", clean_value, str(page or ""), excerpt or ""),
            "group_key": group,
            "category": category,
            "field_name": field,
            "extracted_value": clean_value,
            "page_number": page,
            "evidence_excerpt": excerpt,
            "extraction_status": extraction_status if excerpt else "evidence_missing",
            "extraction_method": "deterministic_section_and_pattern_parser_v1",
            "confidence": None,
            "review_status": "unreviewed",
        })

    summary_by_page: dict[int, list[str]] = defaultdict(list)
    for page_number, line in section_lines["summary"]:
        summary_by_page[page_number].append(line)
    for page_number, lines in summary_by_page.items():
        value = " ".join(lines)[:4000]
        add("summary", "professional_summary", value, page_number, value[:500])

    for skill in sorted(set(skills or []), key=str.casefold):
        found = next(((page, line) for page, line in all_lines
                      if re.search(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", line, re.I)), None)
        add("skill", "skill_or_technology", skill,
            found[0] if found else None, found[1] if found else None)

    # Associate standalone dates with the closest preceding role header that lacks one.
    experience = section_lines["experience"]
    groups: list[list[tuple[int, str]]] = []
    for page, line in experience:
        has_date = bool(_DATE.search(line))
        is_bullet = line.startswith(("-", "*", "•", "·"))
        looks_like_header = bool(re.search(r"\bat\b|\||,\s*[A-Z]|\s+[–—-]\s+", line, re.I))
        previous_has_date = bool(groups and any(_DATE.search(item) for _p, item in groups[-1]))
        if not groups:
            groups.append([])
        elif has_date and previous_has_date:
            groups.append([])
        elif previous_has_date and looks_like_header and not is_bullet:
            groups.append([])
        groups[-1].append((page, line))

    for index, group_lines in enumerate(groups, start=1):
        group_key = f"experience:{index}"
        page_blocks: dict[int, list[str]] = defaultdict(list)
        for source_page, source_line in group_lines:
            page_blocks[source_page].append(source_line)
        for source_page, source_lines in page_blocks.items():
            block = " ".join(source_lines)[:4000]
            add("experience", "experience_entry", block, source_page, block[:600], group_key)
        date_match = next((_DATE.search(line) for _p, line in group_lines if _DATE.search(line)), None)
        date_line = next(((p, line) for p, line in group_lines if _DATE.search(line)), None)
        if date_match and date_line:
            date_value = date_match.group(0)
            add("employment_dates", "employment_dates", date_value, date_line[0], date_line[1], group_key,
                "uncertain" if not _year(date_match.group("start")) or not _year(date_match.group("end")) and date_match.group("end").casefold() not in {"present", "current", "ongoing"} else "detected")
        else:
            add("employment_dates", "employment_dates", "Not identified in source; review required", None, None,
                group_key, "evidence_missing")
        header = next(((p, line) for p, line in group_lines if _DATE.search(line) and _clean(_DATE.sub("", line))), None)
        if header is None:
            header = next(((p, line) for p, line in group_lines if not _DATE.search(line)), None)
        header_value = _clean(_DATE.sub("", header[1])) if header and _DATE.search(header[1]) else (header[1] if header else "")
        if header and header_value:
            separator = re.search(r"\s+at\s+|\s*\|\s*|\s*,\s*|\s+[–—-]\s+", header_value, re.I)
            if separator:
                title = _clean(header_value[:separator.start()])
                employer = _clean(header_value[separator.end():])
                if title and employer:
                    add("job_title", "job_title", title, header[0], header[1], group_key)
                    add("employer", "employer_name", employer, header[0], header[1], group_key)
        for p, line in group_lines:
            if re.search(r"(?:\d+(?:\.\d+)?\s*%|\$\s?\d|\b\d+\+?\s+(?:users|customers|teams|projects|employees))", line, re.I):
                add("achievement", "measurable_outcome", line, p, line, group_key)

    for section, category in (("education", "education"), ("projects", "project"),
                              ("certifications", "certification"), ("achievements", "achievement")):
        for index, (page, line) in enumerate(section_lines[section], start=1):
            add(category, category, line, page, line,
                f"{section}:{index}" if section in {"education", "projects", "certifications"} else None)

    # Sparse state is returned by review_status(); never fabricate confidence.
    return facts


def _conflict_key(kind: str, values: list[dict]) -> str:
    stable = json.dumps(values, sort_keys=True, ensure_ascii=False)
    return _key(kind, stable)


def detect_resume_conflicts(db: Session, resume: Resume, facts: list[ResumeFact]) -> list[dict]:
    """Build idempotent, unresolved review prompts; never choose a winner."""
    result: list[dict] = []
    by_group: dict[str, list[ResumeFact]] = defaultdict(list)
    for fact in facts:
        if fact.group_key and fact.group_key.startswith("experience:"):
            by_group[fact.group_key].append(fact)

    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == resume.user_id))
    if profile and profile.headline:
        for fact in facts:
            if fact.category == "job_title" and _clean(profile.headline).casefold() != fact.extracted_value.casefold():
                values = [
                    {"source": "candidate_profile", "label": "Profile headline", "value": profile.headline,
                     "fact_ids": [], "evidence_excerpt": None, "page_number": None},
                    {"source": "resume", "label": "Resume job title", "value": fact.extracted_value,
                     "fact_ids": [fact.id], "evidence_excerpt": fact.evidence_excerpt, "page_number": fact.page_number},
                ]
                result.append({"conflict_type": "profile_resume_difference", "title": "Profile and resume values differ", "competing_values": values})

    groups = list(by_group.items())
    def field_value(items, category):
        return next((f for f in items if f.category == category), None)

    for group_key, items in groups:
        date_fact = field_value(items, "employment_dates")
        title_fact = field_value(items, "job_title")
        employer_fact = field_value(items, "employer")
        if date_fact and date_fact.extraction_status == "evidence_missing":
            values = [{"source": "resume", "label": "Employment dates", "value": "Dates are absent or unclear",
                       "fact_ids": [date_fact.id], "evidence_excerpt": None, "page_number": None}]
            result.append({"conflict_type": "incomplete_employment_dates", "title": "Employment dates need review", "competing_values": values})
        if date_fact and re.search(r"\b(?:present|current|ongoing)\b", date_fact.extracted_value, re.I):
            # Unclear current status is always user-confirmed, even when the
            # source uses a present-tense label.
            values = [{"source": "resume", "label": "Resume date/status wording", "value": date_fact.extracted_value,
                       "fact_ids": [date_fact.id], "evidence_excerpt": date_fact.evidence_excerpt, "page_number": date_fact.page_number}]
            result.append({"conflict_type": "current_status_review", "title": "Confirm whether this employment is current", "competing_values": values})
        profile_experience = list(profile.experience) if profile else []
        if employer_fact and title_fact and date_fact:
            resume_dates = _DATE.search(date_fact.extracted_value)
            resume_start = _year(resume_dates.group("start")) if resume_dates else None
            resume_end = _year(resume_dates.group("end")) if resume_dates else None
            for prof in profile_experience:
                if prof.company.casefold() != employer_fact.extracted_value.casefold() or prof.title.casefold() != title_fact.extracted_value.casefold():
                    continue
                profile_start = prof.start_date.year if prof.start_date else None
                profile_end = prof.end_date.year if prof.end_date else (datetime.now(timezone.utc).year if prof.is_current else None)
                if (resume_start and profile_start and resume_start != profile_start) or (resume_end and profile_end and resume_end != profile_end):
                    values = [
                        {"source": "candidate_profile", "label": "Profile employment dates",
                         "value": f"{prof.start_date.isoformat() if prof.start_date else 'Start unknown'} – {prof.end_date.isoformat() if prof.end_date else ('Current' if prof.is_current else 'End unknown')}",
                         "fact_ids": [], "evidence_excerpt": prof.description, "page_number": None},
                        {"source": "resume", "label": "Resume employment dates", "value": date_fact.extracted_value,
                         "fact_ids": [date_fact.id], "evidence_excerpt": date_fact.evidence_excerpt, "page_number": date_fact.page_number},
                    ]
                    result.append({"conflict_type": "profile_resume_date_difference", "title": "Profile and resume employment dates differ", "competing_values": values})
        if title_fact or employer_fact:
            for prof in profile_experience:
                differs = ((employer_fact and prof.company.casefold() == employer_fact.extracted_value.casefold() and
                            prof.title.casefold() != (title_fact.extracted_value.casefold() if title_fact else "")) or
                           (title_fact and prof.title.casefold() == title_fact.extracted_value.casefold() and
                            employer_fact and prof.company.casefold() != employer_fact.extracted_value.casefold()))
                if differs:
                    values = [
                        {"source": "candidate_profile", "label": "Profile experience", "value": f"{prof.title} at {prof.company}",
                         "fact_ids": [], "evidence_excerpt": prof.description, "page_number": None},
                        {"source": "resume", "label": "Resume experience", "value": f"{title_fact.extracted_value if title_fact else 'Title unclear'} at {employer_fact.extracted_value if employer_fact else 'Employer unclear'}",
                         "fact_ids": [f.id for f in (title_fact, employer_fact) if f],
                         "evidence_excerpt": next((f.evidence_excerpt for f in (title_fact, employer_fact) if f and f.evidence_excerpt), None),
                         "page_number": next((f.page_number for f in (title_fact, employer_fact) if f and f.page_number), None)},
                    ]
                    result.append({"conflict_type": "profile_resume_difference", "title": "Profile and resume experience differ", "competing_values": values})

    for left_index, (left_key, left_items) in enumerate(groups):
        left_company = field_value(left_items, "employer")
        left_title = field_value(left_items, "job_title")
        left_date = field_value(left_items, "employment_dates")
        for right_key, right_items in groups[left_index + 1:]:
            right_company = field_value(right_items, "employer")
            right_title = field_value(right_items, "job_title")
            right_date = field_value(right_items, "employment_dates")
            duplicate = bool(left_company and right_company and left_title and right_title and \
                    left_company.extracted_value.casefold() == right_company.extracted_value.casefold() and \
                    left_title.extracted_value.casefold() == right_title.extracted_value.casefold())
            if duplicate:
                kind = "possible_duplicate_experience"
                title = "Check for a duplicate experience entry"
                values = []
                for group, group_items in ((left_key, left_items), (right_key, right_items)):
                    sf = field_value(group_items, "experience")
                    values.append({"source": "resume", "label": group,
                                   "value": sf.extracted_value if sf else "Experience entry",
                                   "fact_ids": [f.id for f in group_items],
                                   "evidence_excerpt": sf.evidence_excerpt if sf else None,
                                   "page_number": sf.page_number if sf else None})
                result.append({"conflict_type": kind, "title": title, "competing_values": values})
                if left_date and right_date and left_date.extracted_value != right_date.extracted_value:
                    date_values = [
                        {"source": "resume", "label": left_key, "value": left_date.extracted_value,
                         "fact_ids": [left_date.id], "evidence_excerpt": left_date.evidence_excerpt, "page_number": left_date.page_number},
                        {"source": "resume", "label": right_key, "value": right_date.extracted_value,
                         "fact_ids": [right_date.id], "evidence_excerpt": right_date.evidence_excerpt, "page_number": right_date.page_number},
                    ]
                    result.append({"conflict_type": "different_experience_dates", "title": "Repeated role entries have different dates", "competing_values": date_values})
            if left_date and right_date and left_date.extraction_status == right_date.extraction_status == "detected":
                lm, rm = _DATE.search(left_date.extracted_value), _DATE.search(right_date.extracted_value)
                ly0, ly1 = (_year(lm.group("start")), _year(lm.group("end"))) if lm else (None, None)
                ry0, ry1 = (_year(rm.group("start")), _year(rm.group("end"))) if rm else (None, None)
                ly1 = ly1 or (9999 if lm and re.search(r"present|current|ongoing", lm.group("end"), re.I) else None)
                ry1 = ry1 or (9999 if rm and re.search(r"present|current|ongoing", rm.group("end"), re.I) else None)
                if ly0 and ly1 and ry0 and ry1 and max(ly0, ry0) <= min(ly1, ry1):
                    kind = "overlapping_experience"
                    title = "Experience dates overlap; confirm the entries"
                else:
                    continue
            else:
                continue
            values = []
            for group, items in ((left_key, left_items), (right_key, right_items)):
                sf = field_value(items, "experience")
                values.append({"source": "resume", "label": group,
                               "value": sf.extracted_value if sf else "Experience entry",
                               "fact_ids": [f.id for f in items],
                               "evidence_excerpt": sf.evidence_excerpt if sf else None,
                               "page_number": sf.page_number if sf else None})
            result.append({"conflict_type": kind, "title": title, "competing_values": values})
    return result


def persist_resume_evidence(db: Session, resume: Resume, pages: list[tuple[int, str]]) -> None:
    """Idempotently append parsed facts/conflicts for one owned resume."""
    extracted = extract_resume_facts(pages, resume.skills or [])
    if extracted:
        dialect = db.get_bind().dialect.name
        builder = pg_insert if dialect == "postgresql" else sqlite_insert if dialect == "sqlite" else None
        for item in extracted:
            values = {**item, "source_resume_id": resume.id, "user_id": resume.user_id}
            if builder:
                statement = builder(ResumeFact).values(**values).on_conflict_do_nothing(
                    index_elements=[ResumeFact.source_resume_id, ResumeFact.fact_key]
                )
                db.execute(statement)
            else:
                existing = db.scalar(select(ResumeFact.id).where(
                    ResumeFact.source_resume_id == resume.id,
                    ResumeFact.fact_key == item["fact_key"],
                ))
                if existing is None:
                    db.add(ResumeFact(**values))
        db.flush()

    facts = list(db.scalars(select(ResumeFact).where(
        ResumeFact.source_resume_id == resume.id,
        ResumeFact.user_id == resume.user_id,
    )))
    for conflict in detect_resume_conflicts(db, resume, facts):
        conflict_key = _conflict_key(conflict["conflict_type"], conflict["competing_values"])
        dialect = db.get_bind().dialect.name
        builder = pg_insert if dialect == "postgresql" else sqlite_insert if dialect == "sqlite" else None
        values = {**conflict, "source_resume_id": resume.id, "user_id": resume.user_id,
                  "conflict_key": conflict_key, "resolution_status": "unresolved"}
        if builder:
            db.execute(builder(ResumeConflict).values(**values).on_conflict_do_nothing(
                index_elements=[ResumeConflict.source_resume_id, ResumeConflict.conflict_key]
            ))
        elif db.scalar(select(ResumeConflict.id).where(
                ResumeConflict.source_resume_id == resume.id,
                ResumeConflict.conflict_key == conflict_key)) is None:
            db.add(ResumeConflict(**values))
    db.flush()
