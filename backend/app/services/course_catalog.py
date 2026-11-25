import re

from ..data.course_catalog import BY_KEY, CATALOG, PATHS
from ..utils.text import normalize_skill_name


def recommend(query, known_skills=(), preferred_roles=()):
    """Explainable catalog ranking; never infer unmentioned job requirements."""
    known = {normalize_skill_name(s) for s in known_skills}
    requested = {normalize_skill_name(s) for s in query.skills if s.strip()}
    description = query.job_description.casefold()
    vocabulary = {s for item in CATALOG for s in item["skills"]}
    required = {s for s in vocabulary if re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", description)}
    gaps = required - known
    role = (query.target_role or " ".join(preferred_roles)).casefold()
    role_skills = {s for path in PATHS if any(word in role for word in path["title"].lower().split()[:-1]) for s in path["skills"]}
    results = []
    for item in CATALOG:
        if any(getattr(query, name) is not None and getattr(query, name) != item[name]
               for name in ("access_price", "certificate_price", "certification_type", "provider", "difficulty")):
            continue
        skills = set(item["skills"])
        if query.skill and normalize_skill_name(query.skill) not in skills:
            continue
        if query.max_duration_minutes is not None and (item["duration_minutes"] is None or item["duration_minutes"] > query.max_duration_minutes):
            continue
        reasons = []
        for matches, label in ((skills & gaps, "Addresses job skills absent from your recorded skills"),
                               (skills & requested, "Matches your selected learning interests"),
                               (skills & role_skills, "Supports your target role"),
                               (skills & known, "Builds on your recorded skills")):
            if matches:
                reasons.append(f"{label}: {', '.join(sorted(matches))}.")
        score = 4 * len(skills & gaps) + 3 * len(skills & requested) + 2 * len(skills & role_skills) + len(skills & known)
        results.append(dict(item, score=score, relevance=" ".join(reasons) or "Catalog option; no specific match to your supplied context.", missing_skills=sorted(skills & gaps)))
    results.sort(key=lambda item: (-item["score"], item["title"]))
    paths = [dict(path, steps=[{"key": key, "title": BY_KEY[key]["title"], "url": BY_KEY[key]["url"]} for key in path["resource_keys"]]) for path in PATHS]
    return dict(recommendations=results, missing_skills=sorted(gaps), known_skills=sorted(known), paths=paths,
                methodology="Editorial skill matching, not a prediction of employment or certification. Missing skills reflect recorded evidence only.")
