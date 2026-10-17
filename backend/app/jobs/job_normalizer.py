def _opt_text(value) -> str:
    """Coerce a provider string field for downstream string consumers.

    Adzuna normally sends plain strings, but malformed payloads may
    omit a key or carry ``null`` (or an unexpected scalar). Missing
    keys and ``null`` become the empty string (the pre-existing
    missing-key convention), and any other value is stringified rather
    than surfaced as ``None``, so a normalized job never feeds ``None``
    into response models or :func:`create_job_text`. Valid strings pass
    through unchanged.
    """
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def normalize_job(job: dict) -> dict:
    company = job.get("company") or {}
    location = job.get("location") or {}
    category = job.get("category") or {}

    return {
        "external_id": job.get("id"),
        "title": _opt_text(job.get("title")),
        "description": _opt_text(job.get("description")),
        "company": _opt_text(company.get("display_name")),
        "location": _opt_text(location.get("display_name")),
        "url": _opt_text(job.get("redirect_url")),
        "created_at": job.get("created"),
        "contract_time": _opt_text(job.get("contract_time")),
        "category": _opt_text(category.get("label")),
    }
