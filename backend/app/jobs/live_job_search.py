import numpy as np

from ..ai.embedding_service import generate_embedding
from ..ai.skill_extractor import extract_skills
from ..ai.matching_service import calculate_skill_match
from ..ai.matching_service import calculate_hybrid_score
from ..services.job_details import looks_truncated
from .live_job_index import build_live_job_index
from .query_builder import build_job_query
from .job_text import create_job_text


def rank_live_jobs(
    resume_text: str,
    location: str = "India",
    top_k: int = 5,
):
    """Search live jobs from Adzuna and rank them.

    Returns ``(results, jobs)`` where ``results`` is the ranked,
    trimmed list of match payloads and ``jobs`` is the full list
    of normalized provider jobs the results were drawn from, so a
    caller can persist the complete job record (including the
    description) alongside each result.
    """

    # Build a job-search query from the resume.
    keyword = build_job_query(resume_text)

    # Fetch live jobs and build a FAISS index.
    index, jobs = build_live_job_index(
        keyword=keyword,
        location=location,
        results_per_page=20,
    )

    # Generate the resume embedding.
    resume_vector = np.array(
        [generate_embedding(resume_text)],
        dtype="float32",
    )

    # Retrieve the top semantic candidates from FAISS.
    scores, indices = index.search(
        resume_vector,
        min(len(jobs), 10),
    )

    # Extract skills from the resume.
    resume_skills = extract_skills(resume_text)

    results = []

    for score, index_position in zip(scores[0], indices[0]):
        job = jobs[index_position]

        # Extract skills from the complete structured job text.
        job_skills = extract_skills(
            create_job_text(job)
        )

        # Calculate skill overlap.
        skill_score = calculate_skill_match(
            resume_skills,
            job_skills,
        )

        # Combine semantic and skill scores.
        hybrid_score = calculate_hybrid_score(
            float(score),
            skill_score,
        )

        # Find skills shared by resume and job.
        matched_skills = sorted(
            set(resume_skills).intersection(job_skills)
        )

        summary = job.get("description") or ""

        results.append(
            {
                "external_id": job["external_id"],
                "title": job["title"],
                "company": job["company"],
                "location": job["location"],
                "url": job["url"],
                "semantic_score": float(score),
                "skill_match": skill_score,
                "hybrid_score": hybrid_score,
                "matched_skills": matched_skills,
                # Provider excerpt only. Clients must label it as a summary:
                # Adzuna truncates search descriptions to 500 characters.
                "description_summary": summary,
                "description_is_excerpt": looks_truncated(summary),
            }
        )

    # Rank by final hybrid score.
    results.sort(
        key=lambda result: result["hybrid_score"],
        reverse=True,
    )

    return results[:top_k], jobs


def search_live_jobs(
    resume_text: str,
    location: str = "India",
    top_k: int = 5,
):
    """Search live jobs from Adzuna and rank them using
    Sentence-BERT semantic similarity, FAISS, and hybrid skill
    matching. Returns only the ranked match payloads."""

    results, _jobs = rank_live_jobs(
        resume_text=resume_text,
        location=location,
        top_k=top_k,
    )

    return results
