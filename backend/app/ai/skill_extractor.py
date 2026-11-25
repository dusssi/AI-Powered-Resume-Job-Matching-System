import re

import spacy


nlp = spacy.load("en_core_web_sm")


SKILL_VOCABULARY = {
    # Programming languages
    "python",
    "java",
    "javascript",
    "typescript",
    "c",
    "c++",
    "c#",
    "php",
    "ruby",
    "golang",
    "go",
    "scala",

    # Web development
    "html",
    "css",
    "react",
    "react.js",
    "next.js",
    "angular",
    "vue",
    "node.js",
    "express",
    "bootstrap",
    "tailwind",
    "jquery",

    # Backend / APIs
    "fastapi",
    "django",
    "flask",
    "spring",
    "spring boot",
    "rest apis",
    "api",
    "graphql",
    "microservices",

    # Android / Mobile
    "android",
    "android studio",
    "kotlin",
    "firebase",

    # Databases
    "sql",
    "postgresql",
    "mysql",
    "mongodb",
    "sqlite",
    "oracle",
    "redis",
    "elasticsearch",

    # AI / Machine Learning
    "machine learning",
    "deep learning",
    "artificial intelligence",
    "natural language processing",
    "nlp",
    "computer vision",
    "data science",
    "data analysis",
    "statistics",
    "tensorflow",
    "pytorch",
    "scikit-learn",
    "pandas",
    "numpy",
    "opencv",
    "spacy",
    "sentence-bert",
    "bert",
    "transformers",
    "llm",
    "generative ai",
    "faiss",

    # Data Engineering / Analytics
    "spark",
    "pyspark",
    "airflow",
    "tableau",
    "power bi",
    "excel",

    # Cloud
    "aws",
    "azure",
    "gcp",
    "google cloud",

    # DevOps / Tools
    "git",
    "github",
    "gitlab",
    "github actions",
    "docker",
    "kubernetes",
    "terraform",
    "jenkins",

    # Operating systems / scripting
    "linux",
    "windows",
    "bash",
}


def extract_skills(text: str) -> list[str]:
    """
    Extract technical skills from text.

    spaCy is used for NLP processing, while the controlled
    vocabulary provides domain-specific skill recognition.
    """

    doc = nlp(text)

    normalized_text = re.sub(
        r"\s+",
        " ",
        doc.text.lower(),
    )

    found_skills = set()

    for skill in SKILL_VOCABULARY:
        # Preserve language punctuation: C++ and C# are not evidence for C.
        pattern = r"(?<![\w+#])" + re.escape(skill) + r"(?![\w+#])"

        if re.search(pattern, normalized_text):
            found_skills.add(skill)

    return sorted(found_skills)
