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


# Original single-column layouts; legacy IDs retain their historical renderer.
for template_id, name, accent, style, font in [
    ('modern_professional', 'Modern Professional', '245C45', 'rule', 'sans'),
    ('classic_ats', 'Classic ATS', '222222', 'classic', 'serif'),
    ('developer_ats', 'Developer ATS', '3155A4', 'technical', 'mono'),
    ('executive_blue', 'Executive Blue', '203864', 'banner', 'sans'),
    ('minimal_elegant', 'Minimal Elegant', '424842', 'minimal', 'serif'),
    ('creative_modern', 'Creative Modern', '713F67', 'sidebar', 'sans'),
]:
    TEMPLATES[template_id] = {'id': template_id, 'name': name, 'revision': 1,
        'color': accent, 'style': style, 'font_family': font, 'ats_friendly': True,
        'renderer': 'studio-v1'}

# Genuine layout variants. IDs are additive and never replace legacy renderers.
TEMPLATES.update({
    'executive_two_column': {
        'id': 'executive_two_column', 'name': 'Executive Two-Column',
        'revision': 1, 'color': '245C45', 'style': 'executive_columns',
        'font_family': 'sans', 'ats_friendly': True, 'renderer': 'studio-v1',
    },
    'professional_single_column_ats': {
        'id': 'professional_single_column_ats', 'name': 'Professional Single-Column ATS',
        'revision': 1, 'color': '222222', 'style': 'ats_columns',
        'font_family': 'sans', 'ats_friendly': True, 'renderer': 'studio-v1',
    },
    'elegant_professional_sidebar': {
        'id': 'elegant_professional_sidebar', 'name': 'Elegant Professional Sidebar',
        'revision': 1, 'color': '713F67', 'style': 'elegant_sidebar',
        'font_family': 'serif', 'ats_friendly': True, 'renderer': 'studio-v1',
    },
})


def template_metadata(template_id: str = DEFAULT_TEMPLATE_ID) -> dict:
    try:
        template = TEMPLATES[template_id]
    except KeyError as exc:
        raise ValueError("Unsupported resume template.") from exc
    if not template.get("renderer"):
        return {key: template[key] for key in ("id", "name", "revision")}
    return {
        key: value
        for key, value in template.items()
        if key in {"id", "name", "revision", "color", "style", "font_family", "ats_friendly", "renderer"}
    }


def template_id_from_content(content: dict) -> str:
    metadata = content.get("template_metadata")
    if metadata is None:
        return DEFAULT_TEMPLATE_ID
    template_id = metadata.get("id") if isinstance(metadata, dict) else None
    if template_id not in TEMPLATES:
        raise ValueError("Saved resume version has unsupported template metadata.")
    return template_id
