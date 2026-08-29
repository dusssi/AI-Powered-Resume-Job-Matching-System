import numpy as np
import faiss

from backend.app.jobs.job_fetcher import fetch_jobs
from backend.app.jobs.job_normalizer import normalize_job
from backend.app.jobs.job_embeddings import generate_job_embedding


def build_live_job_index(
    keyword: str = "python developer",
    location: str = "India",
    results_per_page: int = 20,
):
    raw_jobs = fetch_jobs(
        keyword,
        location,
        results_per_page,
    )

    jobs = [
        normalize_job(job)
        for job in raw_jobs
    ]

    if not jobs:
        raise ValueError(
            f"No live jobs found for '{keyword}' in '{location}'."
        )

    embeddings = [
        generate_job_embedding(job)
        for job in jobs
    ]

    vectors = np.array(
        embeddings,
        dtype="float32",
    )

    index = faiss.IndexFlatIP(384)
    index.add(vectors)

    return index, jobs