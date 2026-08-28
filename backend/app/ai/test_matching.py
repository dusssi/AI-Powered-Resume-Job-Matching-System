from sqlalchemy import select

from ..database.connection import SessionLocal
from ..models import Job, Resume
from .matching_service import (
    calculate_hybrid_score,
    calculate_similarity,
    calculate_skill_match,
)


def main():
    db = SessionLocal()

    try:
        resume = db.scalar(
            select(Resume)
            .order_by(Resume.id.desc())
        )

        if resume is None:
            print("No resume found.")
            return

        jobs = db.scalars(
            select(Job)
            .order_by(Job.id)
        ).all()

        if not jobs:
            print("No jobs found.")
            return

        resume_skills = resume.skills or []

        print(f"Resume: {resume.filename}")
        print(f"Resume skills: {len(resume_skills)}")
        print()

        results = []

        for job in jobs:
            semantic_score = calculate_similarity(
                resume.extracted_text or "",
                job.description,
            )

            skill_score = calculate_skill_match(
                resume_skills,
                job.required_skills or [],
            )

            hybrid_score = calculate_hybrid_score(
                semantic_score,
                skill_score,
            )

            results.append(
                {
                    "title": job.title,
                    "semantic": semantic_score,
                    "skill": skill_score,
                    "hybrid": hybrid_score,
                }
            )

        results.sort(
            key=lambda item: item["hybrid"],
            reverse=True,
        )

        print("Hybrid Job Matching Results")
        print("-" * 70)

        for rank, result in enumerate(results, start=1):
            print(
                f"{rank}. {result['title']}\n"
                f"   Semantic: {result['semantic']:.4f}\n"
                f"   Skill:    {result['skill']:.4f}\n"
                f"   Hybrid:   {result['hybrid']:.4f}\n"
            )

    finally:
        db.close()


if __name__ == "__main__":
    main()