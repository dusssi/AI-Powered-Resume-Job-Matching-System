from sqlalchemy import select

from ..database.connection import SessionLocal
from ..models import Job, Resume
from .matching_service import (
    calculate_hybrid_score,
    calculate_similarity,
    calculate_skill_match,
)
from .embedding_service import generate_embedding
from .faiss_service import search_faiss
from .job_index import build_job_index


def search_jobs_for_resume(
    resume_id: int,
    top_k: int = 5,
):
    """
    Find the top matching jobs for a resume using:
    - Sentence-BERT semantic similarity
    - FAISS vector search
    - Resume/job skill overlap
    - Hybrid scoring
    """

    db = SessionLocal()

    try:
        resume = db.scalar(
            select(Resume).where(Resume.id == resume_id)
        )

        if resume is None:
            raise ValueError(
                f"Resume with ID {resume_id} not found."
            )

        if not resume.extracted_text:
            raise ValueError(
                "Resume does not contain extracted text."
            )

        index, jobs = build_job_index()

        resume_embedding = generate_embedding(
            resume.extracted_text
        )

        # FAISS finds the candidate jobs efficiently.
        scores, indices = search_faiss(
            index,
            resume_embedding,
            top_k,
        )

        resume_skills = resume.skills or []

        results = []

        for faiss_score, index_position in zip(scores, indices):
            if index_position < 0:
                continue

            job = jobs[int(index_position)]

            # Calculate semantic similarity explicitly.
            semantic_score = calculate_similarity(
                resume.extracted_text,
                job.description,
            )

            # Calculate structured skill overlap.
            skill_score = calculate_skill_match(
                resume_skills,
                job.required_skills or [],
            )

            hybrid_score = calculate_hybrid_score(
                semantic_score,
                skill_score,
            )

            matched_skills = sorted(
                {
                    skill.strip().lower()
                    for skill in resume_skills
                }.intersection(
                    {
                        skill.strip().lower()
                        for skill in (job.required_skills or [])
                    }
                )
            )

            results.append(
                {
                    "job_id": job.id,
                    "title": job.title,
                    "semantic_score": round(
                        semantic_score,
                        4,
                    ),
                    "skill_match": round(
                        skill_score,
                        4,
                    ),
                    "hybrid_score": round(
                        hybrid_score,
                        4,
                    ),
                    "matched_skills": matched_skills,
                }
            )

        # Rank using the final hybrid score.
        results.sort(
            key=lambda item: item["hybrid_score"],
            reverse=True,
        )

        return results

    finally:
        db.close()