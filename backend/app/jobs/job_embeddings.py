from ..ai.embedding_service import generate_embedding
from .job_text import create_job_text


def generate_job_embedding(job: dict) -> list[float]:
    job_text = create_job_text(job)
    return generate_embedding(job_text)