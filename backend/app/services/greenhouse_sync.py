"""Idempotent, privacy-minimizing Greenhouse Harvest v3 import services."""

from __future__ import annotations

from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.greenhouse import GreenhouseApplicationMapping, GreenhouseRecordMapping
from ..models.recruiter import JobPosting


def extract_skills(text: str) -> list[str]:
    """Load the NLP model only when a Greenhouse job sync actually needs it."""
    try:
        from ..ai.skill_extractor import extract_skills as extractor
        return extractor(text)
    except Exception:
        return []


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script", "style"}:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag.lower() in {"script", "style"} and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)


def _plain_text(value: object, limit: int = 20000) -> str:
    if not isinstance(value, str):
        return ""
    parser = _PlainText()
    parser.feed(value)
    return " ".join(" ".join(parser.parts).split())[:limit]


def _safe_public_url(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return None
    return value.strip()[:1000]


def _external_datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _counts(seen=0, created=0, updated=0, skipped=0) -> dict[str, int]:
    return {
        "items_seen": int(seen),
        "items_created": int(created),
        "items_updated": int(updated),
        "items_skipped": int(skipped),
    }


def sync_job_posts(db: Session, posts: list[dict], actor_user_id: int) -> dict[str, int]:
    """Import only public/live job posts; Greenhouse remains the source of truth."""
    selected: dict[str, dict] = {}
    skipped = 0
    for post in posts:
        job_id = post.get("job_id")
        title = post.get("title")
        description = _plain_text(post.get("content"))
        if not job_id or not isinstance(title, str) or not title.strip() or not description:
            skipped += 1
            continue
        if post.get("live") is False or post.get("internal") is True:
            skipped += 1
            continue
        key = str(job_id)
        current = selected.get(key)
        if current is None or str(post.get("updated_at") or "") > str(current.get("updated_at") or ""):
            selected[key] = post

    created = 0
    updated = 0
    for job_id, post in selected.items():
        title = str(post["title"]).strip()[:200]
        description = _plain_text(post.get("content"))
        try:
            required_skills = extract_skills(description)
        except Exception:
            required_skills = []
        required_skills = sorted({str(skill).strip() for skill in required_skills if str(skill).strip()})

        mapping = db.scalar(
            select(GreenhouseRecordMapping)
            .where(
                GreenhouseRecordMapping.object_type == "job",
                GreenhouseRecordMapping.greenhouse_id == job_id,
            )
            .with_for_update()
        )
        posting = db.get(JobPosting, mapping.local_job_posting_id) if mapping and mapping.local_job_posting_id else None
        if posting is not None and posting.recruiter_id != actor_user_id:
            skipped += 1
            continue
        if posting is None:
            posting = JobPosting(
                recruiter_id=actor_user_id,
                title=title,
                description=description,
                required_skills=required_skills,
                preferred_skills=[],
                company=None,
                location=None,
                is_blind=False,
                is_active=True,
            )
            db.add(posting)
            db.flush()
            created += 1
        else:
            posting.title = title
            posting.description = description
            posting.required_skills = required_skills
            posting.is_active = True
            posting.updated_at = datetime.utcnow()
            updated += 1

        if mapping is None:
            mapping = GreenhouseRecordMapping(
                object_type="job",
                greenhouse_id=job_id,
                local_job_posting_id=posting.id,
                sync_status="synced",
            )
            db.add(mapping)
        mapping.local_job_posting_id = posting.id
        mapping.source_url = _safe_public_url(post.get("public_url"))
        mapping.external_updated_at = _external_datetime(post.get("updated_at"))
        mapping.last_synced_at = datetime.utcnow()
        mapping.last_error = None
        mapping.sync_status = "synced"

    return _counts(len(selected) + skipped, created, updated, skipped)


def sync_candidate_ids(db: Session, candidates: list[dict]) -> dict[str, int]:
    """Persist external candidate IDs only; never import names, emails or resumes."""
    created = 0
    updated = 0
    skipped = 0
    for candidate in candidates:
        external_id = candidate.get("id")
        if external_id is None:
            skipped += 1
            continue
        external_id = str(external_id)
        mapping = db.scalar(
            select(GreenhouseRecordMapping).where(
                GreenhouseRecordMapping.object_type == "candidate",
                GreenhouseRecordMapping.greenhouse_id == external_id,
            ).with_for_update()
        )
        if mapping is None:
            mapping = GreenhouseRecordMapping(
                object_type="candidate",
                greenhouse_id=external_id,
                sync_status="synced",
            )
            db.add(mapping)
            created += 1
        else:
            mapping.sync_status = "synced"
            mapping.last_error = None
            updated += 1
        mapping.last_synced_at = datetime.utcnow()
    return _counts(len(candidates), created, updated, skipped)


def sync_applications(db: Session, applications: list[dict]) -> dict[str, int]:
    """Persist external application IDs/status only; no candidate PII is retained."""
    created = 0
    updated = 0
    skipped = 0
    for item in applications:
        external_id = item.get("id")
        candidate_id = item.get("candidate_id")
        job_id = item.get("job_id")
        if external_id is None or candidate_id is None or job_id is None:
            skipped += 1
            continue
        external_id = str(external_id)
        candidate_id = str(candidate_id)
        job_id = str(job_id)
        candidate_mapping = db.scalar(
            select(GreenhouseRecordMapping).where(
                GreenhouseRecordMapping.object_type == "candidate",
                GreenhouseRecordMapping.greenhouse_id == candidate_id,
            )
        )
        if candidate_mapping is None:
            candidate_mapping = GreenhouseRecordMapping(
                object_type="candidate", greenhouse_id=candidate_id, sync_status="pending"
            )
            db.add(candidate_mapping)
            db.flush()
        job_mapping = db.scalar(
            select(GreenhouseRecordMapping).where(
                GreenhouseRecordMapping.object_type == "job",
                GreenhouseRecordMapping.greenhouse_id == job_id,
            )
        )
        mapping = db.scalar(
            select(GreenhouseApplicationMapping).where(
                GreenhouseApplicationMapping.greenhouse_application_id == external_id
            ).with_for_update()
        )
        if mapping is None:
            mapping = GreenhouseApplicationMapping(
                greenhouse_application_id=external_id,
                greenhouse_candidate_id=candidate_id,
                greenhouse_job_id=job_id,
            )
            db.add(mapping)
            created += 1
        else:
            updated += 1
        mapping.greenhouse_candidate_id = candidate_id
        mapping.greenhouse_job_id = job_id
        mapping.local_candidate_user_id = candidate_mapping.local_user_id
        mapping.local_job_posting_id = job_mapping.local_job_posting_id if job_mapping else None
        status = item.get("status")
        mapping.greenhouse_status = str(status)[:100] if status is not None else None
        mapping.sync_status = "synced"
        mapping.last_synced_at = datetime.utcnow()
        mapping.last_error = None
    return _counts(len(applications), created, updated, skipped)
