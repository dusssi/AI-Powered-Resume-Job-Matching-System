def normalize_job(job: dict) -> dict:
    company = job.get("company") or {}
    location = job.get("location") or {}
    category = job.get("category") or {}

    return {
        "external_id": job.get("id"),
        "title": job.get("title", ""),
        "description": job.get("description", ""),
        "company": company.get("display_name", ""),
        "location": location.get("display_name", ""),
        "url": job.get("redirect_url", ""),
        "created_at": job.get("created"),
        "contract_time": job.get("contract_time", ""),
        "category": category.get("label", ""),
    }