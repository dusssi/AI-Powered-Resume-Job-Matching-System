"""Owner-scoped preview, approval, persistence, and export of resume drafts."""
from datetime import datetime, timezone
from collections import Counter
from functools import lru_cache
from io import BytesIO
import json
import re
import zipfile
import xml.etree.ElementTree as ET

try:  # PyMuPDF supplies the Standard 14 advance-width tables.
    import pymupdf
except ImportError:  # pragma: no cover - requirements.txt pins PyMuPDF
    pymupdf = None

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import Response as BinaryResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database.connection import get_db
from ..models.matched_job import MatchedJob
from ..models.profile import CandidateProfile
from ..models.resume import Resume
from ..models.resume_version import ResumeVersion
from ..models.user import User
from ..schemas.resume_version import (
    ResumeDraftRequest,
    ResumeGenerationRequest,
    ResumePdfPreviewRequest,
    ResumeVersionApprovalIn,
    ResumeVersionCreate,
    ResumeVersionOut,
    ResumeVersionUpdate,
)
from ..services.auth import require_candidate
from ..services.resume_templates import (
    TEMPLATES,
    template_id_from_content,
    template_metadata,
)
from ..services.resume_content import (
    contact_lines as profile_contact_lines,
    document_from_profile,
    document_from_sections,
)
from ..services.resume_layout import canonical_key
from ..services.resume_pdf import (
    ResumeNeedsInput,
    ResumePdfOverflow,
    fingerprint,
    render_document,
    render_saved_version,
    with_summary,
)
from ..services.professional_summary import validate_llm_summary
from ..services.resume_tailoring import preview_resume_draft, validate_draft_sections
from ..services.resume_pdf import render_saved_version_docx
from ..services.rate_limit import limit_resume_suggestions

router = APIRouter(prefix="/resume-versions", tags=["Resume Versions"])


@router.get("/templates")
def list_templates(user: User = Depends(require_candidate)):
    return [template_metadata(key) for key, value in TEMPLATES.items() if value.get("renderer") == "studio-v1"]


@router.post("/suggestions", dependencies=[Depends(limit_resume_suggestions)])
def ai_suggestions(payload: ResumePdfPreviewRequest, response: Response,
                   user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    from ..services.resume_suggestions import suggest_improvements
    from ..services.copilot_provider import ProviderNotConfigured, ProviderError, ProviderResponseError
    response.headers["Cache-Control"] = "no-store"
    _resume, title, description, draft, _profile = _preview_inputs(db, user, payload)
    sections = [s.model_dump() for s in payload.sections] if payload.sections else draft["sections"]
    # Re-review uses the same original-source validator as preview and save.
    try:
        validated, _warnings = validate_draft_sections(sections, draft['sections'])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if validated['unsupported_count']:
        raise HTTPException(422, "Generate a fresh source-grounded draft before requesting AI suggestions.")
    try:
        return suggest_improvements(sections, description or title)
    except ProviderNotConfigured as exc:
        raise HTTPException(503, "AI suggestions require a configured model provider.") from exc
    except ProviderError as exc:
        raise HTTPException(exc.http_status, "The AI provider is temporarily unavailable. Your draft is unchanged.") from exc
    except ProviderResponseError as exc:
        raise HTTPException(502, "The AI response could not be validated. Your draft is unchanged.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/requirements", dependencies=[Depends(limit_resume_suggestions)])
def resume_requirements(payload: ResumePdfPreviewRequest, response: Response,
                        user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    from ..services.resume_requirements import analyze_requirements, analyze_semantic_requirements
    resume, _title, description, draft, _profile = _preview_inputs(db, user, payload)
    sections = [section.model_dump() for section in payload.sections] if payload.sections else draft['sections']
    try:
        validated, _warnings = validate_draft_sections(sections, draft['sections'])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if validated['unsupported_count']:
        raise HTTPException(422, "Resolve unsupported draft statements before calculating supported keyword coverage.")
    response.headers['Cache-Control'] = 'no-store'
    hidden = set(payload.design.hidden_sections) if payload.design else set()
    visible_sections = [section for section in sections if section['heading'] not in hidden]
    confirmed_facts = [fact.model_dump() for fact in payload.confirmed_facts]
    report = analyze_requirements(
        description or '', resume.extracted_text or '',
        draft['sections'], visible_sections, confirmed_facts=confirmed_facts,
    )
    return analyze_semantic_requirements(
        description or '', report,
        evidence_sections=draft['sections'],
        current_sections=visible_sections,
        confirmed_facts=confirmed_facts,
    )


@router.post("/generate", dependencies=[Depends(limit_resume_suggestions)])
def generate_optimized_resume(payload: ResumeGenerationRequest, response: Response,
                              user: User = Depends(require_candidate), db: Session = Depends(get_db)):
    from ..services.resume_generation import generate_resume
    from ..services.resume_extraction import extract_resume_fields
    from ..services.copilot_provider import ProviderNotConfigured, ProviderError, ProviderResponseError
    resume, title, description, draft, profile = _preview_inputs(db, user, payload)
    source_sections = list(draft['sections'])
    if profile is not None and payload.input_mode == 'source_resume':
        profile_document = document_from_profile(profile, user=user, name='', target_title='')
        source_sections += _draft_from_document(profile_document, resume)['sections']
    response.headers['Cache-Control'] = 'no-store'
    try:
        result = generate_resume(source_sections, {'job_description':description,'target_role':payload.target_role or title,
            'target_company':payload.target_company,'extracted_source':extract_resume_fields(resume.extracted_text or '')},
            scope=payload.scope,action=payload.action,validation_sections=draft['sections'])
        result['header'] = draft['header']
        return result
    except ProviderNotConfigured as exc:
        raise HTTPException(503, 'AI generation requires a configured provider. Your draft is unchanged.') from exc
    except ProviderError as exc:
        raise HTTPException(exc.http_status, 'AI generation is temporarily unavailable. Your draft is unchanged.') from exc
    except ProviderResponseError as exc:
        raise HTTPException(502, 'The generated resume could not be validated. Your draft is unchanged.') from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _preview_inputs(db: Session, user: User, payload: ResumeDraftRequest):
    resume = db.scalar(select(Resume).where(
        Resume.id == payload.source_resume_id,
        Resume.user_id == user.id,
    ))
    if resume is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")

    job = None
    if payload.external_job_id:
        job = db.scalar(select(MatchedJob).where(
            MatchedJob.user_id == user.id,
            MatchedJob.resume_id == resume.id,
            MatchedJob.external_id == payload.external_job_id,
        ))
        if job is None:
            raise HTTPException(status_code=404, detail="Matched job not found.")

    title, description = _job_context(payload, job)
    profile = _candidate_profile(db, user.id)
    name, contacts = _identity(profile, user)

    if payload.input_mode == "source_resume":
        try:
            draft = preview_resume_draft(
                source_resume_id=resume.id,
                filename=resume.filename,
                source_text=resume.extracted_text or "",
                job_title=title,
                job_description=description,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    else:
        if profile is None:
            raise HTTPException(
                status_code=422,
                detail={
                    "status": "needs_input",
                    "message": "Complete your profile before using profile-grounded modes.",
                    "needs_input": [{
                        "section": "PROFILE",
                        "field": "profile",
                        "reason": "Add education, experience or skills to your profile first.",
                    }],
                },
            )
        document = document_from_profile(
            profile,
            user=user,
            name=name,
            target_title=payload.target_role or "",
        )
        if payload.input_mode == "target_role":
            document = _order_for_target(
                document,
                target=f"{payload.target_role or ''} {payload.target_domain or ''} {description}",
            )
        draft = _draft_from_document(document, resume)

    _attach_summary(
        draft,
        profile=profile,
        name=name,
        contacts=contacts,
        target=title if title != "Pasted job description" else "",
        target_role=payload.target_role or "",
    )
    for fact in payload.confirmed_facts:
        if fact.candidate_status in {'missing', 'skipped'}:
            continue
        existing = next((section for section in draft["sections"] if section["heading"] == fact.section), None)
        if existing is None:
            existing = {"heading": fact.section, "items": []}
            draft["sections"].append(existing)
        if not any(item["text"] == fact.text for item in existing["items"]):
            existing["items"].append({"text": fact.text, "support_status": "user_confirmed",
                "evidence": [{"source_type": "user_confirmation", "excerpt": fact.text}], "editable": True})
    draft["confirmed_facts"] = [fact.model_dump() for fact in payload.confirmed_facts]
    draft["header"] = {"name": name, "contact_lines": contacts}
    draft["input_mode"] = payload.input_mode
    draft["target"] = {
        "role": payload.target_role,
        "domain": payload.target_domain,
    }
    draft["provenance"] = _provenance(resume, payload, draft, job)
    return resume, title, description, draft, profile


def _job_context(payload: ResumeDraftRequest, job) -> tuple[str, str]:
    if job is not None:
        return job.title, job.description or ""
    if payload.job_description:
        return "Pasted job description", payload.job_description
    label = payload.target_role or payload.target_domain or "Target role"
    return label, ""


def _draft_from_document(document: dict, resume: Resume) -> dict:
    labels = {
        "education": "Education",
        "summary": "Summary",
        "experience": "Work Experience",
        "leadership": "Leadership",
        "skills": "Skills & Interests",
        "certifications": "Certifications",
        "projects": "Projects",
    }
    sections = []
    for section in document.get("sections", []):
        items = []
        for item in section.get("items", []):
            text = item.get("text", "").strip()
            if not text:
                continue
            items.append({
                "text": text,
                "support_status": "profile_match",
                "evidence": [{
                    "source_type": "profile",
                    "field": item.get("evidence_field", ""),
                    "excerpt": text,
                }],
                "editable": True,
            })
        if items:
            sections.append({
                "heading": labels.get(section.get("key"), section.get("heading", "")),
                "items": items,
            })
    return {
        "source_resume_id": resume.id,
        "source_filename": resume.filename,
        "generated_claims": False,
        "source_preserved": True,
        "factual_warning": (
            "This draft is assembled from the records saved in your profile. "
            "Nothing is invented, but you must still verify every statement."
        ),
        "sections": sections,
        "analysis": None,
    }


_TARGET_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+#.\-]{2,}")


def _order_for_target(document: dict, *, target: str) -> dict:
    terms = {token.casefold() for token in _TARGET_TOKEN_RE.findall(target)}
    if not terms:
        return document

    def score(item: dict) -> int:
        haystack = {token.casefold() for token in _TARGET_TOKEN_RE.findall(item.get("text", ""))}
        return len(haystack & terms)

    copied = []
    for section in document.get("sections", []):
        items = list(section.get("items", []))
        if section.get("key") in {"projects", "experience"}:
            headers = [item for item in items if item.get("kind") == "primary"]
            bullets = [item for item in items if item.get("kind") != "primary"]
            if headers and bullets:
                ordered: list[dict] = []
                for header in headers:
                    ordered.append(header)
                bullets.sort(key=lambda item: (-score(item), items.index(item)))
                ordered.extend(bullets)
                items = ordered
        copied.append({**section, "items": items})
    return {**document, "sections": copied}


def _provenance(resume: Resume, payload: ResumeDraftRequest, draft: dict, job) -> dict:
    return {
        "source_resume_id": resume.id,
        "source_filename": resume.filename,
        "input_mode": payload.input_mode,
        "target": {
            "role": payload.target_role,
            "domain": payload.target_domain,
        },
        "job": {
            "external_id": payload.external_job_id,
            "title": job.title if job is not None else None,
        },
        "generated_at": _utcnow().replace(microsecond=0).isoformat() + "Z",
        "renderer": "reference-a4-v1",
        "summary_source": (draft.get("summary") or {}).get("source"),
        "source_preserved": True,
    }


def _candidate_profile(db: Session, user_id: int) -> CandidateProfile | None:
    return db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user_id))


def _identity(profile: CandidateProfile | None, user: User) -> tuple[str, list[str]]:
    name = " ".join(str(user.name or "").split())
    return name, profile_contact_lines(profile, user)


def _summary_section(summary: dict) -> dict:
    evidence = [
        {
            "source_type": item.get("source_type", "profile"),
            "field": item.get("field", ""),
            "excerpt": item.get("excerpt", ""),
        }
        for item in summary.get("evidence", [])
        if item.get("excerpt")
    ]
    return {
        "heading": "Professional Summary",
        "items": [{
            "text": summary["text"],
            "support_status": "profile_match",
            "evidence": evidence,
            "editable": True,
            "generated": "deterministic",
            "disclosure": summary.get("disclosure", ""),
        }],
    }


def _attach_summary(
    draft: dict,
    *,
    profile: CandidateProfile | None,
    name: str,
    contacts: list[str],
    target: str,
    target_role: str = "",
) -> dict:
    """Insert the mandatory, grounded PROFESSIONAL SUMMARY into a draft."""

    target_title = target if target != "Pasted job description" else target_role
    document, unmapped = document_from_sections(
        draft.get("sections", []),
        name=name,
        contact_lines_in=contacts,
        target_title=target_title,
    )
    try:
        _, summary = with_summary(
            document,
            profile=profile,
            target_title=target_title,
        )
    except ResumeNeedsInput as exc:
        draft["summary"] = {"status": "needs_input", "text": "", "missing": exc.missing}
        draft["needs_input"] = exc.missing
        draft["unmapped_sections"] = unmapped
        return draft
    sections = [
        section for section in draft.get("sections", [])
        if canonical_key(section.get("heading", "")) != "summary"
    ]
    summary_section = _summary_section(summary)
    insert_at = 0
    for index, section in enumerate(sections):
        if canonical_key(section.get("heading", "")) == "education":
            insert_at = index + 1
            break
    sections.insert(insert_at, summary_section)
    draft["sections"] = sections
    draft["summary"] = summary
    draft["needs_input"] = []
    draft["unmapped_sections"] = unmapped
    return draft


@router.post("/preview")
def preview_resume(
    payload: ResumeDraftRequest,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    draft = _preview_inputs(db, user, payload)[3]
    return draft


@router.get("", response_model=list[ResumeVersionOut])
def list_versions(
    response: Response,
    source_resume_id: int,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    owned = db.scalar(select(Resume.id).where(
        Resume.id == source_resume_id,
        Resume.user_id == user.id,
    ))
    if owned is None:
        raise HTTPException(status_code=404, detail="Source resume not found.")
    return list(db.scalars(
        select(ResumeVersion)
        .where(
            ResumeVersion.user_id == user.id,
            ResumeVersion.source_resume_id == source_resume_id,
        )
        .order_by(ResumeVersion.version_number.desc())
    ))


@router.post(
    "",
    response_model=ResumeVersionOut,
    status_code=status.HTTP_201_CREATED,
)
def save_version(
    payload: ResumeVersionCreate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    resume, title, description, generated, profile = _preview_inputs(db, user, payload)
    submitted = [section.model_dump() for section in payload.sections]
    summary_payload = generated.get("summary") or {}
    extra_evidence = [
        {
            "source_type": item.get("source_type", "profile"),
            "field": item.get("field", ""),
            "excerpt": item.get("excerpt", ""),
        }
        for item in summary_payload.get("evidence", [])
        if item.get("excerpt")
    ]
    try:
        content = validate_draft_sections(
            submitted, generated["sections"], extra_evidence=extra_evidence,
        )[0]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    name, contacts = _identity(profile, user)
    header = payload.header.model_dump() if payload.header else {
        "name": name,
        "contact_lines": contacts,
    }
    db.scalar(select(Resume.id).where(
        Resume.id == resume.id,
        Resume.user_id == user.id,
    ).with_for_update())
    latest = db.scalar(select(func.max(ResumeVersion.version_number)).where(
        ResumeVersion.user_id == user.id,
        ResumeVersion.source_resume_id == resume.id,
    ))
    version = ResumeVersion(
        user_id=user.id,
        source_resume_id=resume.id,
        version_number=(latest or 0) + 1,
        variant_name=" ".join(payload.variant_name.split()) or "Tailored draft",
        job_title=title,
        job_description=description,
        content={
            **content,
            "header": header,
            "confirmed_facts": generated.get("confirmed_facts", []),
            "summary": _validated_summary(content, summary_payload),
            "target": generated.get("target", {}),
            "provenance": generated.get("provenance", {}),
            "template_metadata": template_metadata(payload.template_id),
            **({"design": payload.design.model_dump()} if payload.design else {}),
        },
        approval_status="draft",
        created_at=_utcnow(),
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


@router.put("/{version_id}", response_model=ResumeVersionOut)
def update_version(
    version_id: int,
    payload: ResumeVersionUpdate,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Edit a draft. Approved versions are immutable history."""

    response.headers["Cache-Control"] = "no-store"
    version = db.scalar(select(ResumeVersion).where(
        ResumeVersion.id == version_id,
        ResumeVersion.user_id == user.id,
    ).with_for_update())
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status == "approved":
        raise HTTPException(
            status_code=409,
            detail="Approved versions are immutable. Save a new draft instead.",
        )

    # Revalidate against the original source, never against an unapproved edit.
    provenance = version.content.get("provenance") or {}
    _resume, _title, _description, original, _profile = _preview_inputs(db, user, ResumeDraftRequest(
        source_resume_id=version.source_resume_id,
        confirmed_facts=version.content.get("confirmed_facts", []),
        job_description=version.job_description or None,
        input_mode=provenance.get("input_mode", "source_resume"),
        target_role=(provenance.get("target") or {}).get("role"),
        target_domain=(provenance.get("target") or {}).get("domain"),
    ))
    stored_sections = original.get("sections", [])
    try:
        validated, warnings = validate_draft_sections(
            [section.model_dump() for section in payload.sections],
            stored_sections,
            extra_evidence=_summary_evidence(version.content),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    content = {
        **version.content,
        **validated,
        "edited_at": _utcnow().replace(microsecond=0).isoformat() + "Z",
    }
    summary = dict(content.get("summary") or {})
    if payload.summary_text:
        summary_sections = _replace_summary_text(content["sections"], payload.summary_text)
        revised, _ = validate_draft_sections(summary_sections, stored_sections,
                                            extra_evidence=_summary_evidence(version.content))
        if revised["unsupported_count"]:
            raise HTTPException(422, {"status": "needs_input", "message": "The edited summary is not supported by source facts."})
        content.update(revised)
        summary.update({"text": payload.summary_text, "status": "grounded"})
        content["summary"] = summary
    if payload.template_id:
        content["template_metadata"] = template_metadata(payload.template_id)
    content["summary"] = _validated_summary(content, content.get("summary") or {})
    if payload.design:
        content["design"] = payload.design.model_dump()
    if payload.header:
        content["header"] = payload.header.model_dump()
    if payload.variant_name:
        version.variant_name = " ".join(payload.variant_name.split())

    version.content = content
    db.commit()
    db.refresh(version)
    return version


def _validated_summary(content: dict, previous: dict) -> dict:
    """Describe the current validated summary, never an earlier generated draft."""
    items = [item for section in content.get("sections", [])
             if canonical_key(section.get("heading", "")) == "summary"
             for item in section.get("items", []) if item.get("text", "").strip()]
    grounded = bool(items) and all(item.get("support_status") in
                                   {"source_match", "profile_match", "user_confirmed"}
                                   for item in items)
    return {**previous, "text": " ".join(item["text"] for item in items),
            "status": "grounded" if grounded else "needs_input",
            "missing": [] if grounded else ["professional summary"],
            "evidence": [evidence for item in items for evidence in item.get("evidence", [])]}


def _summary_evidence(content: dict) -> list[dict]:
    summary = content.get("summary") or {}
    return [
        {
            "source_type": item.get("source_type", "profile"),
            "field": item.get("field", ""),
            "excerpt": item.get("excerpt", ""),
        }
        for item in summary.get("evidence", [])
        if item.get("excerpt")
    ]


def _summary_corpus(content: dict) -> str:
    parts = [
        item.get("text", "")
        for section in content.get("sections", [])
        for item in section.get("items", [])
    ]
    parts.extend(item.get("excerpt", "") for item in _summary_evidence(content))
    return " ".join(parts)


def _replace_summary_text(sections: list[dict], text: str) -> list[dict]:
    updated = []
    for section in sections:
        if canonical_key(section.get("heading", "")) != "summary":
            updated.append(section)
            continue
        items = [dict(item) for item in section.get("items", [])]
        if items:
            items[0] = {**items[0], "text": text, "support_status": "profile_match"}
        else:
            items = [{"text": text, "support_status": "profile_match", "evidence": [], "editable": True}]
        updated.append({**section, "items": items})
    return updated


@router.delete("/{version_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_version(
    version_id: int,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Delete a draft version; approved versions are retained."""

    version = db.scalar(select(ResumeVersion).where(
        ResumeVersion.id == version_id,
        ResumeVersion.user_id == user.id,
    ).with_for_update())
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status == "approved":
        raise HTTPException(
            status_code=409,
            detail="Approved versions cannot be deleted.",
        )
    db.delete(version)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{version_id}/approve", response_model=ResumeVersionOut)
def approve_version(
    version_id: int,
    payload: ResumeVersionApprovalIn,
    response: Response,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    version = db.scalar(select(ResumeVersion).where(
        ResumeVersion.id == version_id,
        ResumeVersion.user_id == user.id,
    ).with_for_update())
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status == "approved":
        raise HTTPException(status_code=409, detail="This version is already approved.")
    if version.content.get("unsupported_count", 0):
        raise HTTPException(
            status_code=422,
            detail="Remove unsupported statements before approval.",
        )
    summary = version.content.get("summary") or {}
    if summary.get("status") != "grounded":
        raise HTTPException(
            status_code=422,
            detail={
                "status": "needs_input",
                "message": "A verified professional summary is required before approval.",
                "needs_input": summary.get("missing") or ["professional summary"],
            },
        )
    version.approval_status = "approved"
    version.review_confirmed = payload.confirm_reviewed_statements
    version.approved_at = _utcnow()
    db.commit()
    db.refresh(version)
    return version


def _plain_text(content: dict) -> str:
    return "\n\n".join(
        section["heading"] + "\n" + "\n".join(
            item["text"] for item in section["items"]
        )
        for section in content.get("sections", [])
    )


_MM_TO_PT = 72 / 25.4
_A4_WIDTH_PT = 595.28
_A4_HEIGHT_PT = 841.89
_PAGE_TOP_MARGIN_MM = 16
_PAGE_SIDE_MARGIN_MM = 18
_PAGE_BOTTOM_MARGIN_PT = 44.0
_PAGE_SIDE_MARGIN_PT = _PAGE_SIDE_MARGIN_MM * _MM_TO_PT
_PAGE_CONTENT_WIDTH_PT = _A4_WIDTH_PT - 2 * _PAGE_SIDE_MARGIN_PT
_PAGE_CONTENT_HEIGHT_PT = (
    _A4_HEIGHT_PT - _PAGE_TOP_MARGIN_MM * _MM_TO_PT - _PAGE_BOTTOM_MARGIN_PT
)
_HEADING_FONT_SIZE = 12.0
_BODY_FONT_SIZE = 10.0
_HEADING_LEADING_PT = 15.5
_BODY_LEADING_PT = 13.6
_HEADING_RULE_GAP_PT = 3.5
_SECTION_GAP_PT = 9.0
_ITEM_GAP_PT = 5.0
_FOOTER_FONT_SIZE = 8.0
_FOOTER_Y_PT = 9.5 * _MM_TO_PT
_BASELINE_RATIO = 0.78
_MIN_HORIZONTAL_SCALE = 55.0
_TECH_CATEGORY_LABEL = re.compile(
    r"^(programming languages?|languages?|frameworks?|databases?|libraries|"
    r"tools?|platforms?|ai/ml(?: technologies)?|machine learning|"
    r"technologies|tech(?:nology)? stack):\s*",
    re.IGNORECASE,
)

# The writer emits the PDF Standard 14 fonts by name (no embedding), so the
# matching metrics must come from those same built-in fonts. PyMuPDF already
# ships their advance-width tables and is an existing runtime dependency.
_PDF_FONT_ALIASES = {
    "Times-Roman": "tiro",
    "Times-Bold": "tibo",
    "Times-Italic": "tiit",
    "Times-BoldItalic": "tibi",
    "Helvetica": "helv",
    "Helvetica-Bold": "hebo",
    "Helvetica-Oblique": "heit",
    "Helvetica-BoldOblique": "hebi",
    "Courier": "cour",
    "Courier-Bold": "cobo",
    "Courier-Oblique": "coit",
    "Courier-BoldOblique": "cobi",
}
_PDF_FALLBACK_AVERAGE_WIDTH = 0.5


def _pdf_bytes(
    _title: str,
    content: dict,
    template_id: str,
    *,
    name: str = "",
    contact_lines_in=None,
    target: str = "",
) -> bytes:
    """Render the reference single-page A4 PDF from stored draft content.

    Kept as a thin wrapper so callers cannot accidentally reach a second layout
    engine: ``template_id`` is recorded in the content metadata only, because
    every export now uses the one approved reference template.
    """

    document, _unmapped = document_from_sections(
        content.get("sections", []),
        name=name,
        contact_lines_in=contact_lines_in or [],
        target_title=target,
    )
    result, _summary = render_document(document, title=_title, target_title=target)
    return result.pdf


def _pdf_text(payload: bytes) -> str:
    """Validate the PDF envelope (one A4 page, embedded Caladea) and extract text."""

    if pymupdf is None:  # pragma: no cover - requirements pin PyMuPDF
        raise HTTPException(status_code=500, detail="PDF support is unavailable.")
    try:
        document = pymupdf.open(stream=payload, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - any parse failure is a bad export
        raise HTTPException(status_code=422, detail="PDF export validation failed.") from exc
    try:
        if document.page_count != 1:
            raise HTTPException(
                status_code=422,
                detail="PDF export must be exactly one page.",
            )
        page = document[0]
        if abs(page.rect.width - 595.276) > 0.5 or abs(page.rect.height - 841.890) > 0.5:
            raise HTTPException(status_code=422, detail="PDF export is not A4.")
        fonts = {entry[3] for entry in page.get_fonts(full=True)}
        if not any("Caladea" in font_name for font_name in fonts):
            raise HTTPException(
                status_code=422,
                detail="PDF export is missing the embedded reference font.",
            )
        return page.get_text("text")
    finally:
        document.close()


def _validate_export(payload: bytes, export_format: str, expected_text: str, content: dict | None = None) -> None:
    if export_format == "docx":
        try:
            with zipfile.ZipFile(BytesIO(payload)) as archive:
                root = ET.fromstring(archive.read("word/document.xml"))
            namespace = {
                "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            }
            extracted = "\n".join(
                "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
                for paragraph in root.findall(".//w:p", namespace)
            )
        except (KeyError, OSError, ET.ParseError, zipfile.BadZipFile) as exc:
            raise HTTPException(status_code=422, detail="DOCX export validation failed.") from exc
    elif content and (content.get("template_metadata") or {}).get("renderer") == "studio-v1":
        from ..services.resume_studio import studio_settings
        settings = studio_settings(content["template_metadata"]["id"], content.get("design"))
        width, height = (595.276, 841.890) if settings["page_size"] == "A4" else (612, 792)
        with pymupdf.open(stream=payload, filetype="pdf") as document:
            if not len(document) or (settings["layout"] == "one_page" and len(document) != 1):
                raise HTTPException(422, "PDF page count does not match the selected layout.")
            for page in document:
                if abs(page.rect.width-width) > .5 or abs(page.rect.height-height) > .5:
                    raise HTTPException(422, "PDF page size does not match the approved design.")
            extracted = "\n".join(page.get_text() for page in document)
    else:
        extracted = _pdf_text(payload)
    expected = Counter(token.casefold() for token in re.findall(r"\w+", expected_text))
    actual = Counter(token.casefold() for token in re.findall(r"\w+", extracted))
    if not expected or expected - actual:
        raise HTTPException(
            status_code=422,
            detail=f"{export_format.upper()} export failed text preservation validation.",
        )


@router.get("/{version_id}/export/{export_format}")
def export_version(
    version_id: int,
    export_format: str,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    version = db.scalar(select(ResumeVersion).where(
        ResumeVersion.id == version_id,
        ResumeVersion.user_id == user.id,
    ))
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status != "approved":
        raise HTTPException(status_code=409, detail="Approve this version before exporting.")
    visible_content = version.content
    if (version.content.get("template_metadata") or {}).get("renderer") == "studio-v1":
        hidden = (version.content.get("design") or {}).get("hidden_sections", [])
        visible_content = {**version.content, "sections": [s for s in version.content.get("sections", []) if s["heading"] not in hidden]}
    text = _plain_text(visible_content)
    try:
        template_id_from_content(version.content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not text.strip():
        raise HTTPException(status_code=422, detail="Saved version has no exportable text.")
    extra_headers: dict[str, str] = {}
    if export_format == "docx":
        result, extra_headers = _render_version_docx(db, user, version)
        payload = result.docx
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif export_format == "pdf":
        result, extra_headers = _render_version_pdf(db, user, version)
        payload = result.pdf
        media_type = "application/pdf"
    else:
        raise HTTPException(status_code=404, detail="Export format not found.")
    _validate_export(payload, export_format, text, version.content)
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", version.variant_name).strip("-_") or "resume"
    return BinaryResponse(
        content=payload,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{name}-v{version.version_number}.{export_format}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            **extra_headers,
        },
    )


def _render_version_docx(db: Session, user: User, version: ResumeVersion):
    """DOCX export with the same content, fit ladder and 422 contract as the PDF."""

    profile = _candidate_profile(db, user.id)
    default_name, default_contacts = _identity(profile, user)
    header = version.content.get("header") or {}
    name = " ".join(str(header.get("name") or default_name).split())
    contacts = [str(line) for line in (header.get("contact_lines") or default_contacts)][:3]
    try:
        result, summary, _unmapped = render_saved_version_docx(
            version.content,
            name=name,
            contact_lines_in=contacts,
            title=version.variant_name,
            profile=profile,
            target_title=version.job_title or "",
        )
    except ResumePdfOverflow as exc:
        detail = dict(exc.details)
        detail.setdefault("status", "overflow")
        detail.setdefault("format", "docx")
        detail.setdefault("version_id", version.id)
        raise HTTPException(status_code=422, detail=detail) from exc
    except ResumeNeedsInput as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "status": "needs_input",
                "message": "This resume needs additional information before it can be exported.",
                "needs_input": exc.missing,
                "version_id": version.id,
            },
        ) from exc
    adjustments = [item.as_dict() for item in result.adjustments]
    headers = {
        "X-Resume-Sha256": result.sha256,
        "X-Resume-Pages": str(result.page_count),
        "X-Resume-Tier": str(result.tier),
        "X-Resume-Adjustments": json.dumps(adjustments, separators=(",", ":"))[:4000],
        "X-Resume-Summary-Source": str(summary.get("source", "deterministic")),
    }
    return result, headers


def _render_version_pdf(db: Session, user: User, version: ResumeVersion):
    """Render the exact bytes used by both the preview and the download."""

    profile = _candidate_profile(db, user.id)
    default_name, default_contacts = _identity(profile, user)
    header = version.content.get("header") or {}
    name = " ".join(str(header.get("name") or default_name).split())
    contacts = [str(line) for line in (header.get("contact_lines") or default_contacts)][:3]
    stored_summary = (version.content.get("summary") or {})
    try:
        result, summary, _unmapped = render_saved_version(
            version.content,
            name=name,
            contact_lines_in=contacts,
            title=version.variant_name,
            profile=profile,
            target_title=version.job_title or "",
        )
    except ResumePdfOverflow as exc:
        detail = dict(exc.details)
        detail.setdefault("status", "overflow")
        detail.setdefault("version_id", version.id)
        raise HTTPException(status_code=422, detail=detail) from exc
    except ResumeNeedsInput as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "status": "needs_input",
                "message": "This resume needs additional information before it can be rendered.",
                "needs_input": exc.missing,
                "version_id": version.id,
            },
        ) from exc
    adjustments = [
        adjustment.as_dict() if hasattr(adjustment, "as_dict") else dict(adjustment)
        for adjustment in result.adjustments
    ]
    headers = {
        "X-Resume-Sha256": result.sha256,
        "X-Resume-Pages": str(result.page_count),
        "X-Resume-Tier": str(result.tier),
        "X-Resume-Adjustments": json.dumps(adjustments, separators=(",", ":"))[:4000],
        "X-Resume-Summary-Source": str(summary.get("source", "deterministic")),
    }
    if stored_summary.get("status") == "needs_input":
        headers["X-Resume-Summary-Status"] = "needs_input"
    return result, headers


@router.get("/{version_id}/preview.pdf")
def preview_version_pdf(
    version_id: int,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Server-rendered preview: byte-identical to the approved PDF download."""

    version = db.scalar(select(ResumeVersion).where(
        ResumeVersion.id == version_id,
        ResumeVersion.user_id == user.id,
    ))
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    result, headers = _render_version_pdf(db, user, version)
    return BinaryResponse(
        content=result.pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": "inline; filename=\"resume-preview.pdf\"",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            **headers,
        },
    )


@router.post("/preview.pdf")
def preview_draft_pdf(
    payload: ResumePdfPreviewRequest,
    user: User = Depends(require_candidate),
    db: Session = Depends(get_db),
):
    """Render a not-yet-saved draft with the same server-side engine."""

    resume, title, _description, draft, profile = _preview_inputs(db, user, payload)
    if payload.sections is not None:
        try:
            edited, _warnings = validate_draft_sections(
                [section.model_dump() for section in payload.sections], draft.get("sections", []),
                extra_evidence=(draft.get("summary") or {}).get("evidence", []),
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if edited.get("unsupported_count", 0):
            raise HTTPException(422, "Remove unsupported statements before rendering this preview.")
        draft = {**draft, **edited}
    name, contacts = _identity(profile, user)
    if payload.header:
        name, contacts = payload.header.name, payload.header.contact_lines
    document, _unmapped = document_from_sections(
        draft.get("sections", []),
        name=name,
        contact_lines_in=contacts,
        target_title=title if title != "Pasted job description" else "",
    )
    try:
        if TEMPLATES[payload.template_id].get("renderer") == "studio-v1":
            from ..services.resume_studio import render_studio_pdf
            content = {**draft, "template_metadata": template_metadata(payload.template_id),
                       **({"design": payload.design.model_dump()} if payload.design else {})}
            result = render_studio_pdf(content, name=name, contacts=contacts)
            summary = draft.get("summary", {})
        else:
            result, summary = render_document(
                document,
                title="Resume preview",
            profile=profile,
            target_title=title if title != "Pasted job description" else "",
        )
    except ResumePdfOverflow as exc:
        detail = dict(exc.details)
        detail.setdefault("status", "overflow")
        raise HTTPException(status_code=422, detail=detail) from exc
    except ResumeNeedsInput as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "status": "needs_input",
                "message": "This draft needs additional information before rendering.",
                "needs_input": exc.missing,
            },
        ) from exc
    return BinaryResponse(
        content=result.pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": "inline; filename=\"resume-preview.pdf\"",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Resume-Sha256": result.sha256,
            "X-Resume-Pages": str(result.page_count),
            "X-Resume-Tier": str(result.tier),
            "X-Resume-Adjustments": json.dumps(
                [a.as_dict() for a in result.adjustments], separators=(",", ":")
            )[:4000],
            "X-Resume-Summary-Source": str(summary.get("source", "deterministic")),
        },
    )
