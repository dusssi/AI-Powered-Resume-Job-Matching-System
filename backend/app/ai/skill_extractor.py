import re

import spacy

nlp = spacy.load("en_core_web_sm")


SKILL_VOCABULARY = {
    "python",
    "java",
    "javascript",
    "typescript",
    "c",
    "c++",
    "c#",
    "sql",
    "html",
    "css",
    "react",
    "react.js",
    "node.js",
    "express",
    "fastapi",
    "django",
    "flask",
    "android",
    "android studio",
    "kotlin",
    "machine learning",
    "deep learning",
    "artificial intelligence",
    "natural language processing",
    "nlp",
    "computer vision",
    "tensorflow",
    "pytorch",
    "scikit-learn",
    "pandas",
    "numpy",
    "opencv",
    "spacy",
    "sentence-bert",
    "bert",
    "faiss",
    "postgresql",
    "mysql",
    "mongodb",
    "git",
    "github",
    "docker",
    "rest api",
    "rest apis",
}


def extract_skills(text: str) -> list[str]:
    """
    Extract technical skills from resume text.

    spaCy is used for NLP processing, while the controlled
    vocabulary provides domain-specific skill recognition.
    """

    doc = nlp(text)

    normalized_text = re.sub(r"\s+", " ", doc.text.lower())

    found_skills = set()

    for skill in SKILL_VOCABULARY:
        pattern = r"(?<!\w)" + re.escape(skill) + r"(?!\w)"

        if re.search(pattern, normalized_text):
            found_skills.add(skill)

    return sorted(found_skills)