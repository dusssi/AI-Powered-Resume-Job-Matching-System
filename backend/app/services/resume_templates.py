"""Stable metadata and export styles for resume templates."""

DEFAULT_TEMPLATE_ID = "classic_professional"

TEMPLATES = {
    "classic_professional": {
        "id": "classic_professional",
        "name": "Classic Professional",
        "revision": 1,
        "font": "Georgia",
        "heading_font": "Georgia",
        "color": "222222",
        "body_color": "222222",
        "pdf_fonts": ("Times-Roman", "Times-Bold", "Times-Roman"),
    },
    "modern_minimal": {
        "id": "modern_minimal",
        "name": "Modern Minimal",
        "revision": 1,
        "font": "Aptos",
        "heading_font": "Aptos Display",
        "color": "203864",
        "body_color": "333333",
        "pdf_fonts": ("Helvetica", "Helvetica-Bold", "Helvetica"),
    },
    "tech_developer": {
        "id": "tech_developer",
        "name": "Tech & Developer",
        "revision": 1,
        "font": "Arial",
        "heading_font": "Consolas",
        "color": "3155A4",
        "body_color": "202938",
        "pdf_fonts": ("Helvetica-Bold", "Courier-Bold", "Helvetica"),
    },
}


def template_metadata(template_id: str = DEFAULT_TEMPLATE_ID) -> dict:
    try:
        template = TEMPLATES[template_id]
    except KeyError as exc:
        raise ValueError("Unsupported resume template.") from exc
    return {
        key: value
        for key, value in template.items()
        if key in {"id", "name", "revision"}
    }


def template_id_from_content(content: dict) -> str:
    metadata = content.get("template_metadata")
    if metadata is None:
        return DEFAULT_TEMPLATE_ID
    template_id = metadata.get("id") if isinstance(metadata, dict) else None
    if template_id not in TEMPLATES:
        raise ValueError("Saved resume version has unsupported template metadata.")
    return template_id
