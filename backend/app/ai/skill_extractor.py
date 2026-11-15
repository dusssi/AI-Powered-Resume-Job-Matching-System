import re

# spaCy (``en_core_web_sm``) is loaded lazily so that importing this module
# — or only the controlled vocabulary — never requires the ML stack. The
# test-suite stubs ML modules; new callers should prefer
# :func:`match_skill_vocabulary`, which is pure regex and always available.
_nlp = None


def _load_spacy():
    global _nlp
    if _nlp is None:
        import spacy

        _nlp = spacy.load("en_core_web_sm")
    return _nlp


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


_SKILL_PATTERNS = tuple(
    (skill, re.compile(r"(?<!\w)" + re.escape(skill) + r"(?!\w)"))
    for skill in SKILL_VOCABULARY
)


def match_skill_vocabulary(text: str) -> list[str]:
    """Return the controlled-vocabulary skills present in ``text``.

    Pure regex over the normalised text; no spaCy or any ML dependency.
    """

    normalized_text = re.sub(
        r"\s+",
        " ",
        str(text or "").lower(),
    )
    return sorted(
        skill
        for skill, pattern in _SKILL_PATTERNS
        if pattern.search(normalized_text)
    )


def extract_skills(text: str) -> list[str]:
    """
    Extract technical skills from text.

    spaCy is used for NLP processing, while the controlled
    vocabulary provides domain-specific skill recognition.
    """

    doc = _load_spacy()(text)

    normalized_text = re.sub(
        r"\s+",
        " ",
        doc.text.lower(),
    )

    found_skills = set()

    for skill, pattern in _SKILL_PATTERNS:
        if pattern.search(normalized_text):
            found_skills.add(skill)

    return sorted(found_skills)
