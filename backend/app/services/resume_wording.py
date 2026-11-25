"""Conservative editorial equivalence, not an assertion of general entailment.

Only interchangeable resume action verbs and punctuation can change. All other
words, their order, negation, metrics and qualifications must remain identical.
"""
import re
from collections import Counter

_VERBS = {"built": "built", "developed": "built", "created": "built",
          "used": "used", "utilized": "used",
          "improved": "improved", "enhanced": "improved"}


def wording_signature(text):
    return [_VERBS.get(word.lower(), word.lower()) for word in
            re.findall(r"[\w]+(?:[+#]+|[./-][\w]+)*|[^\w\s.,;:!?]", text)]


def supported_rewording(text, source):
    return bool(text.strip()) and wording_signature(text) == wording_signature(source)


def supported_section_rewording(text, source, heading):
    """Permit organization only where complete independent units survive.

    Summary sentences retain every assertion; skills lists retain every entry.
    Cross-sentence references disable reordering to preserve their referents.
    """
    if supported_rewording(text, source):
        return True
    heading = heading.casefold()
    if 'summary' in heading:
        if re.search(r'\b(this|that|these|those|it|they|them|former|latter|however|therefore|then)\b', source, re.I):
            return False
        original = re.split(r'(?<=[.!?])\s+', source.strip())
        proposed = re.split(r'(?<=[.!?])\s+', text.strip())
    elif heading in ('skills', 'technical skills'):
        original = re.split(r'[,;\n]', source)
        proposed = re.split(r'[,;\n]', text)
        # Only flat, unqualified skill lists can be reordered.
        if re.search(r'\b(not|no|except|without|learning|beginner|advanced)\b|:', source, re.I):
            return False
    else:
        return False
    signatures = lambda parts: Counter(tuple(wording_signature(part)) for part in parts if part.strip())
    return len(original) > 1 and signatures(original) == signatures(proposed)

# Summary composition accepts only complete, independent source statements.
# It never establishes support using a bag of words or a second model's opinion.
def composition_evidence(text, sections):
    candidates = []
    for section in sections:
        heading = section['heading'].casefold()
        if not any(key in heading for key in ('summary', 'experience', 'project')):
            continue
        for item in section['items']:
            source = item['text'].strip()
            if re.search(r'\b(this|that|these|those|it|they|them|former|latter|however|therefore|then)\b', source, re.I):
                continue
            if 'summary' not in heading and not re.match(r'^(?:I\s+)?(?:built|developed|created|used|utilized|improved|enhanced|implemented|designed|tested|maintained|assisted|supported|worked|contributed|wrote)\b', source, re.I):
                continue
            signature = wording_signature(source)
            if signature:
                candidates.append((signature, item))
    target = wording_signature(text)
    paths = {0: []}
    for offset in range(len(target)):
        if offset not in paths:
            continue
        for signature, item in candidates:
            end = offset + len(signature)
            if target[offset:end] == signature and item not in paths[offset] and len(paths[offset]) < 6:
                paths.setdefault(end, paths[offset] + [item])
    return paths.get(len(target), []) if target else []
