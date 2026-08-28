import pymupdf


def extract_text_from_pdf(file_path: str) -> str:
    """
    Extract text from all pages of a PDF resume.
    """

    document = pymupdf.open(file_path)

    extracted_text = []

    for page in document:
        text = page.get_text()
        if text:
            extracted_text.append(text)

    document.close()

    return "\n".join(extracted_text).strip()