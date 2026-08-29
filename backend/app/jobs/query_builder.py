from backend.app.ai.skill_extractor import extract_skills


ROLE_RULES = [
    # AI / ML
    ({"machine learning", "deep learning", "pytorch", "tensorflow"}, "Machine Learning Engineer"),
    ({"artificial intelligence", "generative ai", "llm"}, "AI Engineer"),

    # Data
    ({"data analysis", "power bi", "tableau", "excel"}, "Data Analyst"),
    ({"pyspark", "spark", "airflow"}, "Data Engineer"),
    ({"data science"}, "Data Scientist"),

    # Mobile
    ({"android", "kotlin", "android studio"}, "Android Developer"),

    # Frontend
    ({"react", "react.js", "angular", "vue", "next.js"}, "Frontend Developer"),

    # Backend
    ({"fastapi", "django", "flask", "spring boot", "express"}, "Backend Developer"),

    # Programming-language based fallback
    ({"python"}, "Python Developer"),
    ({"java"}, "Java Developer"),
    ({"javascript"}, "JavaScript Developer"),
    ({"typescript"}, "TypeScript Developer"),
]


def build_job_query(resume_text: str) -> str:
    """
    Build a role-aware job search query from resume text.

    More specific roles are checked before generic
    programming-language roles.
    """

    skills = set(extract_skills(resume_text))

    if not skills:
        return "Software Developer"

    for required_skills, role in ROLE_RULES:
        if skills.intersection(required_skills):
            return role

    first_skill = sorted(skills)[0]

    return f"{first_skill} Developer"