"""DOCX parity tests (docs/resume-template-reference.md §7, AC-21…AC-26).

The DOCX is generated from the same laid-out model as the PDF, so these tests
assert the WordprocessingML that carries the reference geometry: A4 page size and
margins, Caladea at the real type scale, bordered headings, hanging-indent
bullets, right-aligned dates at the type-area edge, the canonical section order,
one-page enforcement and byte determinism.
"""
from __future__ import annotations

from io import BytesIO
import uuid
import zipfile
import xml.etree.ElementTree as ET

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.resume_versions import router
from backend.app.database.connection import SessionLocal
from backend.app.models.profile import CandidateProfile, ProfileEducation, ProfileSkill
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.resume_docx import (
    BULLET_HANGING_TWIPS,
    BULLET_LEFT_TWIPS,
    LEFT_MARGIN_TWIPS,
    PAGE_HEIGHT_TWIPS,
    PAGE_WIDTH_TWIPS,
    TAB_RIGHT_TWIPS,
    docx_text,
    render_reference_docx,
)
from backend.app.services.resume_layout import ResumeLayoutError
from backend.app.services.security import create_access_token

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
app = FastAPI()
app.include_router(router)
client = TestClient(app)

JOB_DESCRIPTION = "Required skills: Python, FastAPI, and SQL. Build backend systems."
RESUME_TEXT = (
    "EDUCATION\n"
    "Example Institute of Technology, Pune\n"
    "Master of Computer Applications (Artificial Intelligence)\n"
    "Expected Jun 2027\n"
    "EXPERIENCE\n"
    "Backend Engineering Intern, Example Analytics\n"
    "May 2024 - Jun 2024\n"
    "Built Python APIs for internal reporting.\n"
    "SKILLS\n"
    "Python, FastAPI, SQL\n"
)

DOCUMENT = {
    "name": "Dushyant Sharma",
    "contact_lines": ["Hisar, Haryana, India", "dushyant@example.test | +91 90000 00000"],
    "sections": [
        {"heading": "EDUCATION", "items": [
            {"text": "Example Institute of Technology", "kind": "primary", "date": "2021 – 2025"},
            {"text": "MCA, Artificial Intelligence", "kind": "secondary"},
        ]},
        {"heading": "PROFESSIONAL SUMMARY", "items": [
            {
                "text": (
                    "Backend engineer with Python and FastAPI experience building "
                    "resume matching services."
                ),
                "kind": "paragraph",
            },
        ]},
        {"heading": "WORK EXPERIENCE", "items": [
            {"text": "Software Engineer | Acme Corp", "kind": "primary", "date": "2024 – Present"},
            {"text": "Built a FastAPI service that ranks jobs for 10,000 candidates."},
            {"text": "Cut p95 latency from 850 ms to 210 ms with query caching."},
        ]},
        {"heading": "SKILLS & INTERESTS", "items": [
            {"text": "Languages: Python, JavaScript"},
            {"text": "Interests: chess, long-distance running"},
        ]},
    ],
}


def _render(document=None, **kwargs):
    return render_reference_docx(document or DOCUMENT, **kwargs)


def _document_xml(payload: bytes) -> ET.Element:
    with zipfile.ZipFile(BytesIO(payload)) as archive:
        return ET.fromstring(archive.read("word/document.xml"))


def _paragraphs(payload: bytes) -> list[ET.Element]:
    return _document_xml(payload).findall(".//w:body/w:p", NS)


def _paragraph_text(paragraph: ET.Element) -> str:
    return "".join(node.text or "" for node in paragraph.iter(f"{{{W}}}t"))


def test_page_is_a4_with_the_reference_margins():
    root = _document_xml(_render().docx)
    geometry = root.find(".//w:sectPr/w:pgSz", NS)
    margins = root.find(".//w:sectPr/w:pgMar", NS)
    assert geometry is not None and margins is not None
    assert int(geometry.get(f"{{{W}}}w")) == PAGE_WIDTH_TWIPS == 11906
    assert int(geometry.get(f"{{{W}}}h")) == PAGE_HEIGHT_TWIPS == 16838
    assert int(margins.get(f"{{{W}}}left")) == LEFT_MARGIN_TWIPS == 1372
    assert int(margins.get(f"{{{W}}}right")) == 1372
    assert int(margins.get(f"{{{W}}}top")) == 1169
    assert int(margins.get(f"{{{W}}}bottom")) == 1188
    assert TAB_RIGHT_TWIPS == 9161


def test_every_run_uses_caladea_at_the_reference_type_scale():
    paragraphs = _paragraphs(_render().docx)
    sizes: dict[str, set[int]] = {}
    for paragraph in paragraphs:
        text = _paragraph_text(paragraph).strip()
        if not text:
            continue
        for run in paragraph.findall("w:r", NS):
            fonts = run.find("w:rPr/w:rFonts", NS)
            assert fonts is not None, text
            assert fonts.get(f"{{{W}}}ascii") == "Caladea"
            assert fonts.get(f"{{{W}}}hAnsi") == "Caladea"
            assert fonts.get(f"{{{W}}}cs") == "Caladea"
            size = int(run.find("w:rPr/w:sz", NS).get(f"{{{W}}}val"))
            role = "name" if text == "DUSHYANT SHARMA" else "body"
            sizes.setdefault(role, set()).add(size)

    assert sizes["name"] == {48}          # 24 pt
    assert 21 in sizes["body"]            # 10.45 pt body and headings
    assert 22 in sizes["body"]            # 11.05 pt contact lines


def test_headings_are_uppercase_bold_with_a_hairline_rule():
    paragraphs = _paragraphs(_render().docx)
    headings = [
        paragraph for paragraph in paragraphs
        if paragraph.find("w:pPr/w:pBdr/w:bottom", NS) is not None
    ]
    assert len(headings) == 4
    for heading in headings:
        text = _paragraph_text(heading)
        assert text == text.upper()
        assert heading.find("w:pPr/w:keepNext", NS) is not None
        assert heading.find("w:r/w:rPr/w:b", NS) is not None
        border = heading.find("w:pPr/w:pBdr/w:bottom", NS)
        assert border.get(f"{{{W}}}val") == "single"
        assert border.get(f"{{{W}}}sz") == "4"       # 0.48 pt = 4 eighth-points
        assert int(heading.find("w:r/w:rPr/w:sz", NS).get(f"{{{W}}}val")) == 21


def test_bullets_hang_at_18_and_36_points():
    payload = _render().docx
    numbered = [
        paragraph for paragraph in _paragraphs(payload)
        if paragraph.find("w:pPr/w:numPr", NS) is not None
    ]
    bullet_texts = [_paragraph_text(paragraph) for paragraph in numbered]
    assert any(text.startswith("Built a FastAPI service") for text in bullet_texts)
    for paragraph in numbered:
        assert paragraph.find("w:pPr/w:numPr/w:numId", NS).get(f"{{{W}}}val") == "1"
        indent = paragraph.find("w:pPr/w:ind", NS)
        assert int(indent.get(f"{{{W}}}left")) == BULLET_LEFT_TWIPS == 720
        assert int(indent.get(f"{{{W}}}hanging")) == BULLET_HANGING_TWIPS == 360

    with zipfile.ZipFile(BytesIO(payload)) as archive:
        numbering = archive.read("word/numbering.xml").decode("utf-8")
    assert "\u2022" in numbering
    assert f'w:left="{BULLET_LEFT_TWIPS}"' in numbering
    assert f'w:hanging="{BULLET_HANGING_TWIPS}"' in numbering


def test_entry_dates_sit_at_a_right_tab_on_the_type_area_edge():
    entries = [
        paragraph for paragraph in _paragraphs(_render().docx)
        if paragraph.find("w:pPr/w:tabs/w:tab", NS) is not None
    ]
    assert len(entries) == 2
    for paragraph in entries:
        tab = paragraph.find("w:pPr/w:tabs/w:tab", NS)
        assert tab.get(f"{{{W}}}val") == "right"
        assert int(tab.get(f"{{{W}}}pos")) == TAB_RIGHT_TWIPS
        text = _paragraph_text(paragraph)
        assert "\t" in text
        assert text.split("\t")[-1].strip() in {"2021 – 2025", "2024 – Present"}


def test_section_order_and_summary_paragraph_match_the_reference():
    text = docx_text(_render().docx)
    order = [
        line for line in text.splitlines()
        if line.strip() in {
            "EDUCATION", "PROFESSIONAL SUMMARY", "WORK EXPERIENCE",
            "LEADERSHIP", "SKILLS & INTERESTS", "CERTIFICATIONS", "PROJECTS",
        }
    ]
    assert order == ["EDUCATION", "PROFESSIONAL SUMMARY", "WORK EXPERIENCE", "SKILLS & INTERESTS"]

    summary = next(
        paragraph for paragraph in _paragraphs(_render().docx)
        if _paragraph_text(paragraph).startswith("Backend engineer with Python")
    )
    assert summary.find("w:pPr/w:numPr", NS) is None      # AC-22: no bullet glyph
    assert summary.find("w:pPr/w:ind", NS).get(f"{{{W}}}hanging") is None
    assert summary.find("w:pPr/w:tabs", NS) is None       # no date column


def test_overflow_is_refused_instead_of_producing_extra_pages():
    sections = []
    for index in range(40):
        sections.append({
            "heading": "WORK EXPERIENCE" if index == 0 else "PROJECTS",
            "items": [{"text": f"Role {index} | Company {index}", "kind": "primary",
                       "date": "2024 – Present"}] + [
                {"text": f"Delivered a long bullet number {bullet} for role {index} "
                         "with measurable and verifiable outcomes."}
                for bullet in range(4)
            ],
        })
    document = {"name": "Overflow Candidate", "contact_lines": ["Remote"], "sections": sections}
    with pytest.raises(ResumeLayoutError) as excinfo:
        render_reference_docx(document)
    assert excinfo.value.details["status"] == "overflow"
    assert excinfo.value.details["format"] == "docx"


def test_output_is_byte_stable_and_contains_no_generated_timestamps():
    first = _render()
    second = _render()
    assert first.docx == second.docx
    assert first.sha256 == second.sha256
    with zipfile.ZipFile(BytesIO(first.docx)) as archive:
        assert archive.namelist() == [
            "[Content_Types].xml",
            "_rels/.rels",
            "word/document.xml",
            "word/styles.xml",
            "word/numbering.xml",
            "word/_rels/document.xml.rels",
        ]
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist())


def test_only_supplied_facts_are_written():
    text = docx_text(_render().docx)
    assert "Dushyant Sharma".upper() in text
    assert "Example Institute of Technology" in text
    assert "Acme Corp" in text
    # Nothing invented and nothing from the reference PDF's original owner.
    for invented in ("Oracle", "Infosys", "Tata", "Wipro", "Deloitte"):
        assert invented not in text


# --- API ----------------------------------------------------------------


def _user() -> User:
    session = SessionLocal()
    try:
        user = User(
            name="Resume Lab User",
            email=f"docx-{uuid.uuid4().hex}@example.test",
            password_hash="test-hash",
            role="candidate",
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user
    finally:
        session.close()


def _headers(user: User) -> dict[str, str]:
    return {"Authorization": "Bearer " + create_access_token(user_id=user.id, email=user.email)}


def _seed(user: User) -> int:
    session = SessionLocal()
    try:
        profile = CandidateProfile(
            user_id=user.id,
            headline="Backend engineer focused on Python and FastAPI",
            phone="+91-90000-00000",
            current_city="Hisar",
            current_country="India",
        )
        session.add(profile)
        session.flush()
        session.add(ProfileEducation(
            profile_id=profile.id,
            institution="Example Institute of Technology",
            degree="Master of Computer Applications",
            field_of_study="Artificial Intelligence",
        ))
        for name in ("Python", "SQL"):
            session.add(ProfileSkill(
                profile_id=profile.id, name=name,
                normalized_name=name.lower(), category="computer",
            ))
        resume = Resume(
            user_id=user.id, filename="candidate.pdf", file_path="/tmp/private.pdf",
            extracted_text=RESUME_TEXT, skills=["Python", "FastAPI"],
        )
        session.add(resume)
        session.commit()
        return resume.id
    finally:
        session.close()


def _approved_version(user: User, resume_id: int) -> int:
    preview = client.post(
        "/resume-versions/preview", headers=_headers(user),
        json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION},
    )
    assert preview.status_code == 200, preview.text
    saved = client.post(
        "/resume-versions", headers=_headers(user),
        json={
            "source_resume_id": resume_id,
            "job_description": JOB_DESCRIPTION,
            "variant_name": "Backend role",
            "sections": [
                {"heading": section["heading"],
                 "items": [{"text": item["text"]} for item in section["items"]]}
                for section in preview.json()["sections"]
            ],
        },
    )
    assert saved.status_code == 201, saved.text
    version_id = saved.json()["id"]
    approved = client.post(
        f"/resume-versions/{version_id}/approve", headers=_headers(user),
        json={"confirm_reviewed_statements": True},
    )
    assert approved.status_code == 200, approved.text
    return version_id


def test_approved_version_exports_a_single_page_a4_docx_with_summary():
    user = _user()
    resume_id = _seed(user)
    version_id = _approved_version(user, resume_id)

    response = client.get(f"/resume-versions/{version_id}/export/docx", headers=_headers(user))
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml"
    )
    assert response.headers["x-resume-pages"] == "1"
    assert len(response.headers["x-resume-sha256"]) == 64
    assert response.headers["x-resume-summary-source"] == "deterministic"

    payload = response.content
    root = _document_xml(payload)
    geometry = root.find(".//w:sectPr/w:pgSz", NS)
    assert int(geometry.get(f"{{{W}}}w")) == PAGE_WIDTH_TWIPS
    assert int(geometry.get(f"{{{W}}}h")) == PAGE_HEIGHT_TWIPS

    text = docx_text(payload)
    assert "PROFESSIONAL SUMMARY" in text
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    assert lines.index("EDUCATION") < lines.index("PROFESSIONAL SUMMARY")
    assert lines.index("PROFESSIONAL SUMMARY") < lines.index("WORK EXPERIENCE")
    assert "Example Institute of Technology" in text

    # The PDF for the same version stays available and consistent.
    pdf = client.get(f"/resume-versions/{version_id}/export/pdf", headers=_headers(user))
    assert pdf.status_code == 200
    assert pdf.headers["x-resume-pages"] == "1"


def test_unapproved_version_cannot_be_exported_as_docx():
    user = _user()
    resume_id = _seed(user)
    preview = client.post(
        "/resume-versions/preview", headers=_headers(user),
        json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION},
    )
    saved = client.post(
        "/resume-versions", headers=_headers(user),
        json={
            "source_resume_id": resume_id,
            "job_description": JOB_DESCRIPTION,
            "variant_name": "Draft",
            "sections": [
                {"heading": section["heading"],
                 "items": [{"text": item["text"]} for item in section["items"]]}
                for section in preview.json()["sections"]
            ],
        },
    )
    assert saved.status_code == 201, saved.text
    response = client.get(
        f"/resume-versions/{saved.json()['id']}/export/docx", headers=_headers(user),
    )
    assert response.status_code == 409
