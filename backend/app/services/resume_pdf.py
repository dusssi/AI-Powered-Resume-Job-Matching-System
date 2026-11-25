"""Server-rendered resume PDFs for preview and export (one artefact, one hash).

Both the preview endpoint and the download endpoint call
:func:`render_document` with the same inputs, so the bytes - and therefore the
SHA-256 fingerprint - are identical. A document that cannot fit on one A4 page
raises :class:`ResumePdfOverflow`, which the API maps to HTTP 422.
"""
from __future__ import annotations

from hashlib import sha256

from .resume_content import (
    document_from_profile,
    document_from_sections,
    missing_sections,
)
from .resume_layout import (
    CONTENT_WIDTH_PT,
    RenderResult,
    ResumeLayoutError,
    render_reference_resume,
)
from .resume_docx import DocxResult, render_reference_docx
from .professional_summary import SummaryResult, build_professional_summary


class ResumePdfOverflow(Exception):
    """Raised when protected content cannot fit; carries the 422 payload."""

    def __init__(self, details: dict):
        super().__init__(details.get("message", "Resume cannot fit on one page."))
        self.details = details


class ResumeNeedsInput(Exception):
    """Raised when a mandatory section (for example the summary) is missing."""

    def __init__(self, missing: list[dict]):
        super().__init__("Resume needs additional information before export.")
        self.missing = missing


def _summary_for(document: dict, profile=None, *, target_title: str = "") -> SummaryResult:
    """Generate the summary from the document's own recorded facts."""

    sections = {section["key"]: section for section in document.get("sections", [])}
    degree = ""
    institution = ""
    education = sections.get("education", {}).get("items", [])
    for item in education:
        if item.get("kind") == "secondary":
            degree = item["text"]
        elif item.get("kind") == "primary":
            institution = item["text"]
        if degree and institution:
            break

    titles: list[str] = []
    for key in ("experience", "leadership"):
        for item in sections.get(key, {}).get("items", []):
            if item.get("kind") == "primary":
                titles.append(item["text"].split(" | ")[0])

    skills: list[str] = []
    for item in sections.get("skills", {}).get("items", []):
        label = item.get("label") or ""
        text = item["text"]
        if label and text.startswith(f"{label}:"):
            text = text[len(label) + 1:]
        for name in text.split(","):
            name = " ".join(name.split())
            if name:
                skills.append(name)

    headline = ""
    career_goals = ""
    if profile is not None:
        getter = profile.get if isinstance(profile, dict) else lambda key, default=None: getattr(profile, key, default)
        headline = " ".join(str(getter("headline", "") or "").split())
        career_goals = " ".join(str(getter("career_goals", "") or "").split())

    return build_professional_summary(
        headline=headline,
        degree=degree,
        institution=institution,
        experience=titles,
        verified_skills=skills,
        target_title=target_title or document.get("target_title", ""),
        career_goals=career_goals,
    )


def with_summary(
    document: dict,
    *,
    profile=None,
    target_title: str = "",
    summary_text: str = "",
    summary_source: str = "deterministic",
) -> tuple[dict, dict]:
    """Return the document with the canonical summary section inserted.

    The second value is the summary payload stored with the version so the UI
    can show provenance, disclosures and any missing input.
    """

    sections = [dict(section) for section in document.get("sections", [])]
    if not document.get("name"):
        raise ResumeNeedsInput([{
            "section": "HEADER",
            "field": "name",
            "reason": "Add your full name before exporting a resume.",
        }])

    stored_summary = " ".join(
        item.get("text", "")
        for section in sections
        if section.get("key") == "summary"
        for item in section.get("items", [])
    ).strip()
    result = _summary_for(document, profile, target_title=target_title)
    if summary_text or stored_summary:
        text = summary_text or stored_summary
        result = SummaryResult(
            text=text,
            status="grounded",
            evidence=result.evidence,
            disclosure=result.disclosure,
            source=summary_source,
        )
    if result.status != "grounded" or not result.text.strip():
        raise ResumeNeedsInput([{
            "section": "PROFESSIONAL SUMMARY",
            "field": "summary",
            "reason": (
                "A verified professional summary could not be generated. "
                "Add a headline, degree, or verified skills and experience."
            ),
            "missing": result.missing,
        }])

    summary_section = {
        "key": "summary",
        "heading": "PROFESSIONAL SUMMARY",
        "items": [{
            "text": result.text,
            "kind": "paragraph",
            "support_status": "profile_match" if result.source == "deterministic" else "ai_rewrite",
        }],
    }
    sections = [section for section in sections if section.get("key") != "summary"]
    sections.append(summary_section)
    order = ["education", "summary", "experience", "leadership", "skills", "certifications", "projects"]
    sections.sort(key=lambda section: order.index(section["key"]) if section.get("key") in order else 99)
    return {**document, "sections": sections}, result.as_dict()


def render_document(
    document: dict,
    *,
    title: str = "Resume",
    profile=None,
    target_title: str = "",
    summary_text: str = "",
    summary_source: str = "deterministic",
) -> tuple[RenderResult, dict]:
    """Render the reference PDF and return it with the summary payload."""

    document, summary = with_summary(
        document, profile=profile, target_title=target_title,
        summary_text=summary_text, summary_source=summary_source,
    )
    try:
        result = render_reference_resume(
            {**document, "name": document["name"], "contact_lines": document["contact_lines"]},
            title=title,
            target=target_title,
        )
    except ResumeLayoutError as exc:
        details = dict(exc.details or {})
        details.setdefault("status", "overflow")
        details.setdefault("message", str(exc))
        raise ResumePdfOverflow(details) from exc
    if result.page_count != 1:  # defensive: the renderer already asserts this
        raise ResumePdfOverflow({
            "status": "overflow",
            "page_count": result.page_count,
            "message": "The resume did not render to exactly one A4 page.",
        })
    return result, summary


def render_profile_resume(
    profile, *, user=None, name: str = "", title: str = "Resume", target_title: str = "",
) -> tuple[RenderResult, dict]:
    document = document_from_profile(profile, user=user, name=name, target_title=target_title)
    return render_document(document, title=title, profile=profile, target_title=target_title)


def render_saved_version(
    content: dict,
    *,
    name: str,
    contact_lines_in,
    title: str = "Resume",
    profile=None,
    target_title: str = "",
) -> tuple[RenderResult, dict, list[dict]]:
    """Render a stored version, reporting sections that have no canonical home."""

    if (content.get("template_metadata") or {}).get("renderer") == "studio-v1":
        from .resume_studio import render_studio_pdf
        return render_studio_pdf(content, name=name, contacts=contact_lines_in), content.get("summary", {}), []

    document, unmapped = document_from_sections(
        content.get("sections", []),
        name=name,
        contact_lines_in=contact_lines_in,
        target_title=target_title or content.get("job_title", ""),
    )
    missing = missing_sections(document)
    if missing:
        raise ResumeNeedsInput(missing)
    result, summary = render_document(
        document, title=title, profile=profile, target_title=target_title,
    )
    return result, summary, unmapped


def render_document_docx(
    document: dict,
    *,
    title: str = "Resume",
    profile=None,
    target_title: str = "",
    summary_text: str = "",
    summary_source: str = "deterministic",
) -> tuple[DocxResult, dict]:
    """Render the same laid-out document as DOCX (§7 parity).

    The summary is added exactly as for the PDF, so both formats share one
    content model; the one-page fit is enforced by the DOCX writer itself.
    """

    document, summary = with_summary(
        document, profile=profile, target_title=target_title,
        summary_text=summary_text, summary_source=summary_source,
    )
    try:
        result = render_reference_docx(document, target=target_title)
    except ResumeLayoutError as exc:
        details = dict(exc.details or {})
        details.setdefault("status", "overflow")
        details.setdefault("format", "docx")
        details.setdefault("message", str(exc))
        raise ResumePdfOverflow(details) from exc
    return result, summary


def render_saved_version_docx(
    content: dict,
    *,
    name: str,
    contact_lines_in,
    title: str = "Resume",
    profile=None,
    target_title: str = "",
) -> tuple[DocxResult, dict, list[dict]]:
    """DOCX counterpart of :func:`render_saved_version`."""

    if (content.get("template_metadata") or {}).get("renderer") == "studio-v1":
        from .resume_studio import render_studio_docx
        return render_studio_docx(content, name=name, contacts=contact_lines_in), content.get("summary", {}), []

    document, unmapped = document_from_sections(
        content.get("sections", []),
        name=name,
        contact_lines_in=contact_lines_in,
        target_title=target_title or content.get("job_title", ""),
    )
    missing = missing_sections(document)
    if missing:
        raise ResumeNeedsInput(missing)
    result, summary = render_document_docx(
        document, title=title, profile=profile, target_title=target_title,
    )
    return result, summary, unmapped


def fingerprint(payload: bytes) -> str:
    return sha256(payload).hexdigest()
