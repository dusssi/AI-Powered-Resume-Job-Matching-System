"""Build canonical resume documents from profile records or saved drafts.

The renderer in :mod:`backend.app.services.resume_layout` expects one document
shape: a name, up to three contact lines and canonical sections. Everything in
the Resume AI Lab funnels through this module so the profile-grounded,
source-resume-grounded and job-tailored inputs all end up in the same
single-column reference template.
"""
from __future__ import annotations

from datetime import date
import re

from .resume_layout import CANONICAL_SECTIONS, canonical_key

CANONICAL_LABELS = dict(CANONICAL_SECTIONS)
MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)

#: Section keys that may legitimately be absent for a first-time candidate.
OPTIONAL_SECTIONS = frozenset({
    "experience", "leadership", "certifications", "projects", "skills",
})
MANDATORY_SECTIONS = frozenset({"education", "summary"})

_CATEGORY_LABELS = {
    "computer": "Computer",
    "technical": "Technical",
    "tool": "Technical",
    "tools": "Technical",
    "language": "Language",
    "languages": "Language",
    "interest": "Interests",
    "interests": "Interests",
    "soft": "Technical",
    "domain": "Technical",
    "certification": "Technical",
}



_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+#./-]{1,}")


def _terms_set(terms) -> set[str]:
    if not terms:
        return set()
    return {str(term).casefold() for term in terms if str(term).strip()}


def _overlap(text: str, terms: set[str]) -> int:
    if not terms:
        return 0
    tokens = {token.casefold() for token in _TOKEN_RE.findall(text)}
    return len(tokens & terms)


def _sort_blocks(blocks: list[list[dict]], terms: set[str], *, bullets_only: bool = True) -> list[list[dict]]:
    """Re-rank entry blocks (primary line + its bullets) for a target.

    The most relevant verified entries move first; relative order among
    equally relevant entries is preserved. Facts are never altered.
    """

    def score(block: list[dict]) -> int:
        return sum(_overlap(item.get("text", ""), terms) for item in block)

    return sorted(blocks, key=lambda block: -score(block))


def _rank_bullets(items: list[dict], terms: set[str]) -> list[dict]:
    primary = [item for item in items if item.get("kind") == "primary"]
    secondary = [item for item in items if item.get("kind") == "secondary"]
    bullets = [item for item in items if item.get("kind") not in {"primary", "secondary"}]
    order = {id(item): index for index, item in enumerate(bullets)}
    bullets = sorted(bullets, key=lambda item: (-_overlap(item.get("text", ""), terms), order[id(item)]))
    return [*primary, *secondary, *bullets]

def _get(obj, key: str, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _text(value) -> str:
    return " ".join(str(value or "").split())


def format_month(value) -> str:
    if not value:
        return ""
    if isinstance(value, date):
        return f"{MONTHS[value.month - 1]} {value.year}"
    return _text(value)


def format_range(start, end, *, current_label: str = "Present") -> str:
    start_text = format_month(start)
    end_text = format_month(end) if end else (current_label if start_text else "")
    if start_text and end_text:
        return f"{start_text} - {end_text}"
    return start_text or end_text


def contact_lines(profile, user=None, *, max_lines: int = 3) -> list[str]:
    """Compose at most three contact lines, skipping anything unrecorded."""

    parts: list[str] = []
    phone = _text(_get(profile, "phone"))
    email = _text(_get(user, "email"))
    city = _text(_get(profile, "current_city"))
    country = _text(_get(profile, "current_country"))
    location = ", ".join(part for part in (city, country) if part)
    first = " | ".join(part for part in (phone, email, location) if part)
    if first:
        parts.append(first)

    second = " | ".join(
        part for part in (
            f"LinkedIn: {_text(_get(profile, 'linkedin_url'))}" if _get(profile, "linkedin_url") else "",
            f"GitHub: {_text(_get(profile, 'github_url'))}" if _get(profile, "github_url") else "",
            f"Portfolio: {_text(_get(profile, 'portfolio_url'))}" if _get(profile, "portfolio_url") else "",
        ) if part
    )
    if second:
        parts.append(second)
    return parts[:max_lines]


def _skills_section(profile, terms: set[str] | None = None) -> dict | None:
    """Verified skills, relevant ones first within each labelled group.

    Ranking is stable and only reorders evidence-backed entries; it never
    adds, removes or invents a skill. Languages recorded on the profile are
    rendered as a labelled line using the proficiency the candidate saved.
    """

    terms = terms or set()
    rows = list(_get(profile, "skills") or [])
    groups: dict[str, list[str]] = {}
    for row in rows:
        name = _text(_get(row, "name"))
        if not name:
            continue
        category = _text(_get(row, "category")).casefold()
        label = _CATEGORY_LABELS.get(category, category.title() or "Technical")
        groups.setdefault(label, [])
        if name not in groups[label]:
            groups[label].append(name)
    # Languages are candidate-verified profile data, not parser guesses.
    language_rows = list(_get(profile, "languages") or [])
    languages: list[str] = []
    for row in language_rows:
        language = _text(_get(row, "language"))
        proficiency = _text(_get(row, "proficiency")).title()
        if language:
            languages.append(f"{language} ({proficiency})" if proficiency else language)

    # A legacy category-mapped "Language" group (from profile skills) and the
    # profile languages collection are merged into one labelled line.
    legacy_language = groups.pop("Language", [])
    legacy_language.extend(languages)
    if legacy_language:
        groups["Language"] = legacy_language

    items = []
    ordered_labels = ["Computer", "Technical", "Language", "Interests"]
    for label in ordered_labels + [
        label for label in groups if label not in ordered_labels
    ]:
        if label not in groups:
            continue
        ranked = sorted(
            enumerate(groups[label]),
            key=lambda pair: (-_overlap(pair[1], terms), pair[0]),
        )
        names = [name for _index, name in ranked]
        evidence_field = "languages.language" if label == "Language" and languages else "skills.name"
        items.append({
            "text": f"{label}: {', '.join(names)}",
            "kind": "label",
            "label": label,
            "evidence_field": evidence_field,
        })
    if not items:
        return None
    return {"key": "skills", "heading": CANONICAL_LABELS["skills"], "items": items}


def _education_section(profile) -> dict | None:
    rows = list(_get(profile, "education") or [])
    items: list[dict] = []
    for row in rows:
        institution = _text(_get(row, "institution"))
        degree = _text(_get(row, "degree"))
        field = _text(_get(row, "field_of_study"))
        end = _get(row, "end_date")
        date_text = format_month(end) if end else _text(_get(row, "grade") or "")
        qualification = ", ".join(part for part in (degree, field) if part)
        if not institution and not qualification:
            continue
        items.append({
            "text": institution or qualification,
            "kind": "primary",
            **({"date": date_text} if date_text else {}),
            "evidence_field": "education.institution",
        })
        if institution and qualification:
            items.append({
                "text": qualification,
                "kind": "secondary",
                "evidence_field": "education.degree",
            })
    if not items:
        return None
    return {"key": "education", "heading": CANONICAL_LABELS["education"], "items": items}


def _experience_section(profile, key: str = "experience", terms: set[str] | None = None) -> dict | None:
    terms = terms or set()
    rows = list(_get(profile, "experience") or [])
    blocks: list[list[dict]] = []
    for row in rows:
        title = _text(_get(row, "title"))
        company = _text(_get(row, "company"))
        headline = ", ".join(part for part in (title, company) if part)
        if not headline:
            continue
        date_text = format_range(_get(row, "start_date"), _get(row, "end_date"))
        block = [{
            "text": headline,
            "kind": "primary",
            **({"date": date_text} if date_text else {}),
            "evidence_field": "experience.title",
        }]
        for line in re.split(r"[\r\n]+", str(_get(row, "description") or "")):
            bullet = _text(line).lstrip("-*• ").strip()
            if bullet:
                block.append({
                    "text": bullet,
                    "kind": "bullet",
                    "evidence_field": "experience.description",
                })
        blocks.append(block)
    if terms:
        blocks = _sort_blocks(blocks, terms)
        blocks = [_rank_bullets(block, terms) for block in blocks]
    items = [item for block in blocks for item in block]
    if not items:
        return None
    return {"key": key, "heading": CANONICAL_LABELS[key], "items": items}


def _leadership_section(profile, terms: set[str] | None = None) -> dict | None:
    terms = terms or set()
    rows = list(_get(profile, "leadership") or [])
    blocks: list[list[dict]] = []
    for row in rows:
        title = _text(_get(row, "title"))
        organization = _text(_get(row, "organization"))
        headline = ", ".join(part for part in (title, organization) if part)
        if not headline:
            continue
        date_text = format_range(_get(row, "start_date"), _get(row, "end_date"))
        block = [{
            "text": headline,
            "kind": "primary",
            **({"date": date_text} if date_text else {}),
            "evidence_field": "leadership.title",
        }]
        for line in re.split(r"[\r\n]+", str(_get(row, "description") or "")):
            bullet = _text(line).lstrip("-*• ").strip()
            if bullet:
                block.append({
                    "text": bullet,
                    "kind": "bullet",
                    "evidence_field": "leadership.description",
                })
        blocks.append(block)
    if terms:
        blocks = _sort_blocks(blocks, terms)
        blocks = [_rank_bullets(block, terms) for block in blocks]
    items = [item for block in blocks for item in block]
    if not items:
        return None
    return {"key": "leadership", "heading": CANONICAL_LABELS["leadership"], "items": items}


def _projects_section(profile, terms: set[str] | None = None) -> dict | None:
    terms = terms or set()
    rows = list(_get(profile, "projects") or [])
    blocks: list[list[dict]] = []
    for row in rows:
        name = _text(_get(row, "name"))
        skill_list = list(_get(row, "skills") or [])
        tech = ", ".join(_text(skill) for skill in skill_list if _text(skill))
        headline = f"{name} | {tech}" if name and tech else name
        if not headline:
            continue
        date_text = format_range(_get(row, "start_date"), _get(row, "end_date"), current_label="")
        block = [{
            "text": headline,
            "kind": "primary",
            **({"date": date_text} if date_text else {}),
            "evidence_field": "projects.name",
        }]
        for line in re.split(r"[\r\n]+", str(_get(row, "description") or "")):
            bullet = _text(line).lstrip("-*• ").strip()
            if bullet:
                block.append({
                    "text": bullet,
                    "kind": "bullet",
                    "evidence_field": "projects.description",
                })
        blocks.append(block)
    if terms:
        blocks = _sort_blocks(blocks, terms)
        blocks = [_rank_bullets(block, terms) for block in blocks]
    items = [item for block in blocks for item in block]
    if not items:
        return None
    return {"key": "projects", "heading": CANONICAL_LABELS["projects"], "items": items}


def _certifications_section(profile) -> dict | None:
    rows = list(_get(profile, "certifications") or [])
    items: list[dict] = []
    for row in rows:
        name = _text(_get(row, "name"))
        issuer = _text(_get(row, "issuing_organization"))
        if not name:
            continue
        text = f"{name}, {issuer}" if issuer else name
        items.append({"text": text, "kind": "cert", "evidence_field": "certifications.name"})
    if not items:
        return None
    return {"key": "certifications", "heading": CANONICAL_LABELS["certifications"], "items": items}


def document_from_profile(
    profile,
    *,
    user=None,
    name: str = "",
    target_title: str = "",
    target_terms=None,
) -> dict:
    """Profile-grounded document; missing sections are simply absent.

    ``target_terms`` (target-role / job-description tokens) only re-rank
    verified content: relevant entries move earlier inside their sections and
    relevant skills move earlier inside their labelled groups. No content is
    added, removed or altered.
    """

    terms = _terms_set(target_terms)
    display_name = (
        _text(name)
        or _text(_get(user, "name"))
        or _text(_get(user, "full_name"))
        or _text(_get(profile, "full_name"))
    )
    sections = [
        section for section in (
            _education_section(profile),
            _experience_section(profile, "experience", terms),
            _leadership_section(profile, terms),
            _skills_section(profile, terms),
            _certifications_section(profile),
            _projects_section(profile, terms),
        ) if section
    ]
    document = {
        "name": display_name,
        "contact_lines": contact_lines(profile, user),
        "sections": _sort_sections(sections),
    }
    if target_title:
        document["target_title"] = _text(target_title)
    return document


def _sort_sections(sections: list[dict]) -> list[dict]:
    order = {key: index for index, (key, _label) in enumerate(CANONICAL_SECTIONS)}
    return sorted(sections, key=lambda section: order.get(section.get("key"), 99))


def _normalise_items(items) -> list[dict]:
    output: list[dict] = []
    for item in items or []:
        if isinstance(item, str):
            text = _text(item)
            if text:
                output.append({"text": text})
            continue
        if not isinstance(item, dict):
            continue
        text = _text(item.get("text"))
        if not text:
            continue
        entry = {"text": text}
        for key in ("kind", "label", "date", "evidence_field", "support_status"):
            if item.get(key):
                entry[key] = item[key]
        output.append(entry)
    return output


def document_from_sections(
    sections,
    *,
    name: str = "",
    contact_lines_in=None,
    target_title: str = "",
) -> tuple[dict, list[dict]]:
    """Map saved-draft sections onto canonical sections.

    Returns the document plus a list of sections that carry content but no
    canonical home; callers surface those as ``needs_input`` instead of
    silently dropping candidate content.
    """

    by_key: dict[str, dict] = {}
    unmapped: list[dict] = []
    for section in sections or []:
        heading = section.get("heading", "") if isinstance(section, dict) else ""
        key = canonical_key(heading)
        items = _normalise_items(section.get("items") if isinstance(section, dict) else None)
        if not items:
            continue
        if key is None:
            unmapped.append({"heading": heading, "items": items})
            continue
        existing = by_key.get(key)
        if existing:
            existing["items"].extend(items)
        else:
            by_key[key] = {
                "key": key,
                "heading": CANONICAL_LABELS[key],
                "items": list(items),
            }
    document = {
        "name": _text(name),
        "contact_lines": [_text(line) for line in (contact_lines_in or []) if _text(line)][:3],
        "sections": _sort_sections(list(by_key.values())),
    }
    if target_title:
        document["target_title"] = _text(target_title)
    return document, unmapped


def document_from_source_text(
    text: str,
    *,
    name: str = "",
    contact_lines_in=None,
    target_title: str = "",
) -> tuple[dict, list[dict]]:
    """Split a source resume into canonical sections.

    A line is a heading when it maps through :func:`canonical_key`; everything
    else accumulates under the current section. Content before the first
    recognised heading is reported as unmapped, never discarded.
    """

    sections: list[dict] = []
    current: dict | None = None
    preamble: list[str] = []
    for raw in str(text or "").splitlines():
        line = _text(raw)
        if not line:
            continue
        key = canonical_key(line) if len(line) <= 48 else None
        if key:
            current = {"heading": line, "items": []}
            sections.append(current)
            continue
        target = current if current is not None else None
        if target is None:
            preamble.append(line)
        else:
            target["items"].append({"text": line.lstrip("-*• ").strip()})
    document, unmapped = document_from_sections(
        sections, name=name, contact_lines_in=contact_lines_in, target_title=target_title,
    )
    if preamble:
        unmapped.insert(0, {"heading": "Unrecognised header block", "items": [
            {"text": line} for line in preamble
        ]})
    return document, unmapped


def missing_sections(document: dict) -> list[dict]:
    """Sections that must exist before export, with a user-facing reason."""

    present = {section.get("key") for section in document.get("sections", []) if section.get("items")}
    missing: list[dict] = []
    if "education" not in present:
        missing.append({
            "section": "EDUCATION",
            "field": "education",
            "reason": "Add at least one degree or institution in your profile.",
        })
    if "summary" not in present:
        missing.append({
            "section": "PROFESSIONAL SUMMARY",
            "field": "summary",
            "reason": "A grounded summary could not be generated; add a headline, "
                      "a degree, or verified skills and experience.",
        })
    return missing
