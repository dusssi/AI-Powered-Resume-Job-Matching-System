"""Conservative section extraction: source excerpts, never inferred credentials."""
import re

HEADINGS = {
 'summary': 'Summary', 'professional summary': 'Summary', 'profile': 'Summary',
 'education': 'Education', 'academic qualifications': 'Education',
 'experience': 'Experience', 'work experience': 'Experience', 'internships': 'Experience',
 'projects': 'Projects', 'personal projects': 'Projects',
 'skills': 'Skills', 'technical skills': 'Skills', 'programming languages': 'Skills',
 'certifications': 'Certifications', 'certificates': 'Certifications', 'courses': 'Courses',
 'languages': 'Languages', 'contact': 'Contact', 'contact details': 'Contact',
}


def extract_resume_fields(text):
    sections = []
    current = {'heading': 'Unclassified source', 'items': []}
    for line_number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        heading = HEADINGS.get(line.rstrip(':').casefold())
        if heading:
            if current['items']:
                sections.append(current)
            current = {'heading': heading, 'items': []}
        else:
            current['items'].append({'text': line, 'source_line': line_number, 'provenance': 'source_excerpt',
                'dates': re.findall(r'\b(?:19|20)\d{2}\b', line)})
    if current['items']:
        sections.append(current)
    return {'sections': sections,
        'emails': list(dict.fromkeys(re.findall(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', text))),
        'links': list(dict.fromkeys(re.findall(r'https?://[^\s<>]+', text))),
        'phones': list(dict.fromkeys(m.group().strip() for m in re.finditer(r'(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)', text) if len(re.sub(r'\D', '', m.group())) >= 10)),
        'disclosure': 'Extracted source excerpts require your review. Dates are mentions, not inferred graduation or employment dates.'}
