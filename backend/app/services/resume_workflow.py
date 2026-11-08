"""Owner-scoped data assembly for ATS analysis and resume drafts."""

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.matched_job import MatchedJob
from ..models.profile import CandidateProfile
from ..models.recruiter import JobPosting
from ..models.resume import Resume
from ..services.ats_analysis import analyze_resume_against_job
from ..services.resume_tailoring import build_job_specific_draft


def get_owned_resume(db: Session, user_id: int, resume_id: int, *, lock: bool = False) -> Resume | None:
    query = select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    if lock:
        query = query.with_for_update()
    return db.scalar(query)


def get_candidate_profile_data(db: Session, user_id: int) -> dict:
    profile = db.scalar(
        select(CandidateProfile).where(CandidateProfile.user_id == user_id)
    )
    if profile is None:
        return {}
    scalar_fields = (
        "id",
        "headline",
        "professional_summary",
        "total_experience_years",
        "experience_level",
    )
    result = {field: getattr(profile, field) for field in scalar_fields}
    collection_fields = {
        "skills": ("id", "name", "category", "proficiency", "source", "source_resume_id"),
        "experience": ("id", "employment_type", "company", "title", "location", "work_mode", "start_date", "end_date", "is_current", "description"),
        "projects": ("id", "name", "role", "description", "url", "start_date", "end_date", "skills"),
        "education": ("id", "institution", "degree", "field_of_study", "start_date", "end_date", "is_ongoing", "grade", "description"),
        "certifications": ("id", "name", "issuing_organization", "issue_date", "expiry_date", "credential_id", "credential_url"),
    }
    for name, fields in collection_fields.items():
        result[name] = [
            {field: getattr(item, field) for field in fields}
            for item in getattr(profile, name)
        ]
    return result


def get_job_target(
    db: Session,
    *,
    user_id: int,
    source_resume_id: int,
    external_job_id: str | None = None,
    job_posting_id: int | None = None,
    target_mode: str | None = None,
    target_role: str | None = None,
    job_description: str | None = None,
) -> dict | None:
    if target_mode in {"role", "description"}:
        if external_job_id is not None or job_posting_id is not None:
            return None
        role = " ".join((target_role or "").split())
        description = (job_description or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        if not role or len(role) > 120:
            return None
        if target_mode == "role":
            if job_description is not None:
                return None
        elif not 30 <= len(description) <= 20_000:
            return None
        target_identity = json.dumps(
            {"mode": target_mode, "role": role, "description": description},
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        digest = hashlib.sha256(target_identity.encode("utf-8")).hexdigest()
        return {
            "job_posting_id": None,
            "external_job_id": None,
            "target_mode": target_mode,
            "target_role": role,
            "job_target_key": f"custom:{digest}",
            "title": role,
            "company": None,
            "url": None,
            "description": description,
            "target_reference": f"custom:{digest}",
            "is_application_target": False,
        }

    if target_mode not in (None, "job_posting", "external_job"):
        return None
    if (external_job_id is None) == (job_posting_id is None):
        return None
    if job_posting_id is not None:
        if target_mode == "external_job":
            return None
        posting = db.scalar(
            select(JobPosting).where(
                JobPosting.id == job_posting_id,
                JobPosting.is_active.is_(True),
            )
        )
        if posting is None:
            return None
        skills = posting.required_skills or []
        description = posting.description or ""
        if skills:
            description = "Required Skills\n" + "\n".join(str(skill) for skill in skills) + "\n" + description
        return {
            "job_posting_id": posting.id,
            "external_job_id": None,
            "target_mode": "job_posting",
            "target_role": None,
            "job_target_key": f"posting:{posting.id}",
            "title": posting.title,
            "company": posting.company,
            "url": None,
            "description": description,
            "target_reference": f"job-posting:{posting.id}",
            "is_application_target": True,
        }

    if target_mode == "job_posting":
        return None
    snapshot = db.scalar(
        select(MatchedJob).where(
            MatchedJob.user_id == user_id,
            MatchedJob.resume_id == source_resume_id,
            MatchedJob.external_id == external_job_id,
        )
    )
    if snapshot is None:
        return None
    return {
        "job_posting_id": None,
        "external_job_id": snapshot.external_id,
        "target_mode": "external_job",
        "target_role": None,
        "job_target_key": f"external:{snapshot.external_id}",
        "title": snapshot.title,
        "company": snapshot.company,
        "url": snapshot.url,
        "description": snapshot.description or "",
        "target_reference": f"external:{snapshot.external_id}",
        "is_application_target": True,
    }


def build_analysis(resume: Resume, profile: dict, job: dict, *, resume_text: str | None = None) -> dict:
    profile_copy = dict(profile)
    profile_copy["skills"] = list(profile_copy.get("skills") or [])
    return analyze_resume_against_job(
        job_description=job["description"],
        resume_text=resume.extracted_text or "" if resume_text is None else resume_text,
        candidate_evidence={
            "profile": profile_copy,
            "resume_skills": resume.skills or [],
        },
    )


def build_draft(resume: Resume, profile: dict, job: dict) -> dict:
    draft = build_job_specific_draft(
        source_resume_id=resume.id,
        source_filename=resume.filename,
        source_text=resume.extracted_text or "",
        profile=profile,
        job_description=job["description"],
        job_title=job["title"],
        job_reference=job["target_reference"],
    )
    draft["target_mode"] = job["target_mode"]
    draft["target_role"] = job["target_role"]
    draft["role_suggestions"] = (
        [
            {
                "type": "manual_review",
                "verified": False,
                "text": (
                    "No job description was supplied. Review whether the selected source evidence "
                    "supports this target role; add no facts that are absent from your resume or profile."
                ),
            }
        ]
        if job["target_mode"] == "role"
        else []
    )
    draft["manual_review_required"] = job["target_mode"] == "role"
    return draft
