"""Editorial catalog. Prices describe access, never a promise of a credential.

Official evidence reviewed 2026-11-23. Unknown values remain unknown; durations
describe learning time, not examination time. Difficulty and skill tags are
CareerMatch editorial classifications. Recheck provider terms before enrolling.
"""


def resource(key, title, provider, url, skills, access, certificate, credential,
             *, minutes=None, kind="course", note="", evidence=None, certificate_evidence=None):
    return dict(key=key, title=title, provider=provider, url=url, skills=skills,
                access_price=access, certificate_price=certificate,
                certification_type=credential, duration_minutes=minutes,
                difficulty="beginner", type=kind, pricing_note=note,
                access_evidence_url=evidence or url,
                certificate_evidence_url=certificate_evidence or evidence or url,
                verified_on="2026-11-23")


CATALOG = [
    resource("kaggle-python", "Python", "Kaggle Learn",
             "https://www.kaggle.com/learn/python", ["python"], "free", "free",
             "completion", minutes=300,
             evidence="https://www.kaggle.com/learn/python/certificate"),
    resource("cs50-python", "CS50's Introduction to Programming with Python", "Harvard CS50",
             "https://cs50.harvard.edu/python/", ["python"], "free", "free",
             "completion", evidence="https://cs50.harvard.edu/python/courses/",
             note="Free CS50 certificate after meeting requirements; edX verified certificate is separate."),
    resource("edx-python", "CS50's Introduction to Programming with Python (verified track)", "edX",
             "https://www.edx.org/learn/python/harvard-university-cs50-s-introduction-to-programming-with-python",
             ["python"], "mixed", "paid", "completion",
             evidence="https://cs50.harvard.edu/python/courses/",
             note="Free audit option; paid verified certificate. Check current enrollment terms and local checkout."),
    resource("cs50-project", "CS50 Python Final Project", "Harvard CS50",
             "https://cs50.harvard.edu/python/project/", ["python"], "free", "none",
             "none", kind="project", note="A hands-on course project, not a standalone certification."),
    resource("udemy-python", "The Complete Python Bootcamp From Zero to Hero in Python", "Udemy",
             "https://www.udemy.com/course/complete-python-bootcamp/", ["python"], "paid", "included",
             "completion", minutes=1343,
             certificate_evidence="https://support.udemy.com/hc/en-us/articles/14291607637015-Certificates-of-Completion-Frequently-Asked-Questions",
             note="Completion certificate included with the paid course; not professional accreditation. Regional and promotional prices vary."),
    resource("coursera-it", "Google IT Support Professional Certificate", "Coursera",
             "https://www.coursera.org/professional-certificates/google-it-support",
             ["networking", "linux", "technical support"], "paid", "included", "professional",
             note="Subscription after a limited trial; credential included on completion. Check regional prices and aid eligibility. Not the separate CompTIA exam certification."),
    resource("fcc-web", "Responsive Web Design", "freeCodeCamp",
             "https://www.freecodecamp.org/learn/2022/responsive-web-design/",
             ["html", "css"], "free", "free", "completion"),
    resource("microsoft-cloud", "Introduction to Cloud Infrastructure: Describe cloud concepts", "Microsoft Learn",
             "https://learn.microsoft.com/en-us/training/paths/microsoft-azure-fundamentals-describe-cloud-concepts/",
             ["azure", "cloud computing"], "free", "none", "none", kind="learning_path",
             note="Training path; the Azure Fundamentals exam is separate."),
    resource("azure-fundamentals", "Microsoft Certified: Azure Fundamentals", "Microsoft Learn",
             "https://learn.microsoft.com/en-us/credentials/certifications/azure-fundamentals/",
             ["azure", "cloud computing"], "paid", "paid", "professional", kind="certification",
             note="Exam pricing depends on the country or region. This entry is an exam, not a course."),
    resource("aws-builder", "AWS Skill Builder", "AWS Skill Builder",
             "https://aws.amazon.com/training/digital/", ["aws", "cloud computing"], "mixed", "unknown",
             "unknown", kind="collection", note="Free digital courses and paid subscriptions/labs; credentials vary by activity."),
    resource("aws-practitioner", "AWS Certified Cloud Practitioner", "AWS Skill Builder",
             "https://aws.amazon.com/certification/certified-cloud-practitioner/",
             ["aws", "cloud computing"], "paid", "paid", "professional", kind="certification",
             note="Paid certification exam; training is separate. Taxes and local pricing may vary."),
    resource("google-cloud", "Associate Cloud Engineer Certification learning path", "Google Cloud Skills Boost",
             "https://www.skills.google/paths/11", ["google cloud", "cloud computing"], "mixed", "unknown",
             "badge", kind="learning_path", evidence="https://www.skills.google/subscriptions",
             note="Limited free credits and paid lab access. Activity badges are not the separate professional exam certification."),
    resource("nptel-python", "Programming, Data Structures And Algorithms Using Python", "NPTEL / SWAYAM",
             "https://nptel.ac.in/courses/106106145", ["python", "data structures", "algorithms"],
             "free", "paid", "completion", evidence="https://swayam.gov.in/faq",
             note="Archived learning content. Optional paid certificate exams require an eligible active scheduled run; availability is not guaranteed."),
]
BY_KEY = {item["key"]: item for item in CATALOG}

PATHS = [
    dict(key="python-developer", title="Python developer", skills=["python"],
         resource_keys=["kaggle-python", "cs50-python", "cs50-project"]),
    dict(key="cloud-engineer", title="Cloud engineer", skills=["cloud computing", "aws", "azure", "google cloud"],
         resource_keys=["microsoft-cloud", "aws-builder", "google-cloud"]),
    dict(key="web-developer", title="Web developer", skills=["html", "css"], resource_keys=["fcc-web"]),
]
