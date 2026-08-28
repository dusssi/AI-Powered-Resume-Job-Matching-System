from sqlalchemy import select

from ..database.connection import SessionLocal
from ..models import Job
from .embedding_service import generate_embedding
from .faiss_service import create_faiss_index


def build_job_index():
    """
    Fetch all jobs from PostgreSQL, generate embeddings
    for their descriptions, and build a FAISS index.

    Returns:
        index: FAISS similarity index
        jobs: Jobs in the same order as their vectors
    """

    db = SessionLocal()

    try:
        jobs = db.scalars(
            select(Job).order_by(Job.id)
        ).all()

        if not jobs:
            raise ValueError("No jobs found in the database.")

        embeddings = []

        for job in jobs:
            embedding = generate_embedding(
                job.description
            )
            embeddings.append(embedding)

        index = create_faiss_index(embeddings)

        return index, jobs

    finally:
        db.close()