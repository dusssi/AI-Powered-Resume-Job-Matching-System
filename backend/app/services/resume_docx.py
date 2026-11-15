"""Reference-parity DOCX writer (docs/resume-template-reference.md §7).

The PDF is the canonical artefact; this module renders the *same* laid-out
content into WordprocessingML so a DOCX download matches the preview:

* A4 `w:pgSz` 11 906 × 16 838 twips and the §3 margins;
* Caladea (`w:rFonts` ascii/hAnsi/cs) at the real type scale - name 24 pt,
  contacts 11.05 pt, headings and body 10.45 pt;
* uppercase, bold, 10.45 pt headings with a 0.48 pt bottom border instead of a
  drawn rule;
* hanging-indent bullets at 18 pt / 36 pt (`w:ind` left/hanging);
* a right-aligned tab stop at the type-area right edge for dates;
* one page: the approved fit ladder runs exactly as it does for the PDF and a
  document that cannot fit raises ``ResumeLayoutError`` (HTTP 422).

The writer is pure and deterministic: identical input produces byte-identical
output, because every part is emitted in a fixed order with no timestamps.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
import re
import zipfile
import xml.etree.ElementTree as ET

from .resume_layout import (
    Adjustment,
    BODY_LEADING,
    BOTTOM_MARGIN_PT,
    CONTENT_WIDTH_PT,
    HEADING_SIZE,
    PAGE_HEIGHT_PT,
    PAGE_WIDTH_PT,
    RULE_THICKNESS_PT,
    SECTION_GAP,
    FIRST_SECTION_GAP,
    RULE_TO_ENTRY,
    SIDE_MARGIN_PT,
    TOP_MARGIN_PT,
    ResumeLayoutError,
    _Block,
    _document_blocks,
    _positions,
    _apply_condensation,
    fit_header,
    limit_summary,
    normalise_content,
    text_width,
)

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

FONT_FAMILY = "Caladea"
BULLET_LEFT_TWIPS = 720   # 36 pt hanging-indent text position
BULLET_HANGING_TWIPS = 360  # 18 pt bullet glyph inset
TAB_RIGHT_TWIPS = round(CONTENT_WIDTH_PT * 20)
BORDER_SIZE_EIGHTHS = max(1, round(RULE_THICKNESS_PT * 8))


def _twips(points: float) -> int:
    return int(round(points * 20))


def _half_points(points: float) -> int:
    return int(round(points * 2))


PAGE_WIDTH_TWIPS = _twips(PAGE_WIDTH_PT)      # 11906
PAGE_HEIGHT_TWIPS = _twips(PAGE_HEIGHT_PT)    # 16838
LEFT_MARGIN_TWIPS = _twips(SIDE_MARGIN_PT)    # 1372
TOP_MARGIN_TWIPS = _twips(TOP_MARGIN_PT)      # 1169
BOTTOM_MARGIN_TWIPS = _twips(BOTTOM_MARGIN_PT)  # 1188


@dataclass
class DocxResult:
    docx: bytes
    adjustments: list[Adjustment] = field(default_factory=list)
    leading_pt: float = BODY_LEADING
    tier: int = 1
    page_count: int = 1

    @property
    def sha256(self) -> str:
        return sha256(self.docx).hexdigest()

    @property
    def adjustments_payload(self) -> list[dict]:
        return [item.as_dict() for item in self.adjustments]


def _q(tag: str) -> str:
    return f"{{{W}}}{tag}"


def _append_run(runs: list[tuple[str, str]], text: str, style: str) -> None:
    if not text:
        return
    if runs and runs[-1][1] == style:  # same style: merge
        runs[-1] = (runs[-1][0] + text, style)
    else:
        runs.append((text, style))


def _block_runs(block: _Block, *, with_date: bool = True) -> list[tuple[str, str]]:
    runs: list[tuple[str, str]] = []
    for index, line in enumerate(block.lines):
        if index:
            _append_run(runs, " ", "regular")
        for text, style in line:
            _append_run(runs, text, style)
    if with_date and block.date:
        _append_run(runs, "\t", "regular")
        _append_run(runs, block.date, block.date_style)
    return runs


def _ordered_paragraphs(placed: list[dict]) -> list[tuple[_Block, str]]:
    """Collapse placed lines back into paragraphs, preserving document order.

    Consecutive summary lines (role ``paragraph``) become a single paragraph;
    every other block is already one paragraph.
    """

    paragraphs: list[tuple[_Block, str]] = []
    seen: set[int] = set()
    for entry in placed:
        block: _Block = entry["block"]
        if id(block) in seen:
            if block.role == "paragraph":
                previous_block, previous_text = paragraphs[-1]
                paragraphs[-1] = (
                    previous_block,
                    f"{previous_text} {entry['line'][0][0]}".strip(),
                )
            continue
        seen.add(id(block))
        if block.role == "paragraph":
            paragraphs.append((block, " ".join(text for text, _ in block.lines[0])))
        else:
            paragraphs.append((block, ""))
    return paragraphs


def _run_properties(
    run: ET.Element,
    *,
    style: str,
    size_pt: float,
) -> None:
    properties = ET.SubElement(run, _q("rPr"))
    ET.SubElement(properties, _q("rFonts"), {
        _q("ascii"): FONT_FAMILY,
        _q("hAnsi"): FONT_FAMILY,
        _q("cs"): FONT_FAMILY,
    })
    if "bold" in style:
        ET.SubElement(properties, _q("b"))
        ET.SubElement(properties, _q("bCs"))
    if "italic" in style:
        ET.SubElement(properties, _q("i"))
        ET.SubElement(properties, _q("iCs"))
    ET.SubElement(properties, _q("color"), {_q("val"): "000000"})
    ET.SubElement(properties, _q("sz"), {_q("val"): str(_half_points(size_pt))})
    ET.SubElement(properties, _q("szCs"), {_q("val"): str(_half_points(size_pt))})


def _add_run(paragraph: ET.Element, text: str, *, style: str, size_pt: float) -> None:
    run = ET.SubElement(paragraph, _q("r"))
    _run_properties(run, style=style, size_pt=size_pt)
    node = ET.SubElement(run, _q("t"), {XML_SPACE: "preserve"})
    node.text = text


def _paragraph_properties(
    paragraph: ET.Element,
    *,
    role: str,
    before_pt: float = 0.0,
    after_pt: float = 0.0,
    centred: bool = False,
    bullet: bool = False,
    right_tab: bool = False,
    heading_rule: bool = False,
    keep_next: bool = False,
) -> None:
    properties = ET.SubElement(paragraph, _q("pPr"))
    if keep_next:
        ET.SubElement(properties, _q("keepNext"))
    if heading_rule:
        borders = ET.SubElement(properties, _q("pBdr"))
        ET.SubElement(borders, _q("bottom"), {
            _q("val"): "single",
            _q("sz"): str(BORDER_SIZE_EIGHTHS),
            _q("space"): "1",
            _q("color"): "000000",
        })
    if bullet:
        numbering = ET.SubElement(properties, _q("numPr"))
        ET.SubElement(numbering, _q("ilvl"), {_q("val"): "0"})
        ET.SubElement(numbering, _q("numId"), {_q("val"): "1"})
    if right_tab or bullet:
        tabs = ET.SubElement(properties, _q("tabs"))
        if right_tab:
            ET.SubElement(tabs, _q("tab"), {
                _q("val"): "right", _q("pos"): str(TAB_RIGHT_TWIPS),
            })
    ET.SubElement(properties, _q("spacing"), {
        _q("before"): str(_twips(before_pt)),
        _q("after"): str(_twips(after_pt)),
        _q("line"): str(_twips(BODY_LEADING)),
        _q("lineRule"): "exact",
    })
    indent: dict[str, str] = {}
    if bullet:
        indent = {
            _q("left"): str(BULLET_LEFT_TWIPS),
            _q("hanging"): str(BULLET_HANGING_TWIPS),
        }
    ET.SubElement(properties, _q("ind"), indent)
    ET.SubElement(properties, _q("jc"), {
        _q("val"): "center" if centred else "left",
    })
    ET.SubElement(properties, _q("contextualSpacing"), {_q("val"): "0"})


def _estimated_height_pt(paragraphs: list[tuple[_Block, str]]) -> float:
    """Conservative single-page estimate for the re-wrapped Word paragraphs."""

    height = 0.0
    previous_role = ""
    seen_section = False
    for block, text in paragraphs:
        content = text or "".join(run for run, _ in _block_runs(block))
        width = CONTENT_WIDTH_PT
        if block.role in {"bullet", "cert"}:
            width -= 36.0
        elif block.role == "entry" and block.date:
            width -= text_width(block.date, "regular", HEADING_SIZE) + 18.0
        lines = max(1, len(_wrap_for_estimate(content, width)))
        if block.role == "name":
            height += lines * block.size
        elif block.role == "contact":
            height += lines * block.size
        elif block.role == "heading":
            height += (FIRST_SECTION_GAP if not seen_section else SECTION_GAP) + RULE_TO_ENTRY
            seen_section = True
        else:
            if previous_role == "heading":
                pass
            elif block.role == "entry":
                height += 24.6 * (0.0 if previous_role == "heading" else 1.0)
            elif block.role == "secondary":
                height += 12.3
            else:
                height += 12.9
            height += lines * BODY_LEADING
        previous_role = block.role
    return height


def _wrap_for_estimate(text: str, width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and text_width(candidate, "regular", HEADING_SIZE) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _document_xml(paragraphs: list[tuple[_Block, str]]) -> bytes:
    ET.register_namespace("w", W)
    document = ET.Element(_q("document"))
    body = ET.SubElement(document, _q("body"))

    for block, text in paragraphs:
        paragraph = ET.SubElement(body, _q("p"))
        role = block.role
        runs = _block_runs(block, with_date=role == "entry")
        if role == "paragraph" and text:
            runs = [(text, "regular")]
        bullet = role in {"bullet", "cert"}
        _paragraph_properties(
            paragraph,
            role=role,
            centred=role in {"name", "contact"},
            bullet=bullet,
            right_tab=role == "entry" and bool(block.date),
            heading_rule=role == "heading",
            keep_next=role == "heading",
            before_pt=(
                0.0 if role in {"name", "paragraph"}
                else 24.6 if role == "entry"
                else 12.3 if role == "secondary"
                else 12.9 if role in {"bullet", "cert", "label"}
                else 0.0
            ),
            after_pt=(
                RULE_TO_ENTRY if role == "heading"
                else 14.0 if role == "name"
                else 4.0 if role == "contact"
                else 0.0
            ),
        )
        if not runs:
            _add_run(paragraph, "", style="regular", size_pt=HEADING_SIZE)
        for run_text, style in runs:
            size = (
                block.size if role in {"name", "contact"}
                else HEADING_SIZE
            )
            _add_run(paragraph, run_text, style=style, size_pt=size)

    section = ET.SubElement(body, _q("sectPr"))
    ET.SubElement(section, _q("pgSz"), {
        _q("w"): str(PAGE_WIDTH_TWIPS),
        _q("h"): str(PAGE_HEIGHT_TWIPS),
        _q("orient"): "portrait",
    })
    ET.SubElement(section, _q("pgMar"), {
        _q("top"): str(TOP_MARGIN_TWIPS),
        _q("right"): str(_twips(SIDE_MARGIN_PT)),
        _q("bottom"): str(BOTTOM_MARGIN_TWIPS),
        _q("left"): str(LEFT_MARGIN_TWIPS),
        _q("header"): "0",
        _q("footer"): "0",
        _q("gutter"): "0",
    })
    ET.SubElement(section, _q("cols"), {_q("space"): "0"})
    return ET.tostring(document, encoding="utf-8", xml_declaration=True)


NUMBERING_XML = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:numbering xmlns:w="{W}">
  <w:abstractNum w:abstractNumId="0">
    <w:multiLevelType w:val="singleLevel"/>
    <w:lvl w:ilvl="0">
      <w:start w:val="1"/>
      <w:numFmt w:val="bullet"/>
      <w:lvlText w:val="\u2022"/>
      <w:lvlJc w:val="left"/>
      <w:pPr>
        <w:ind w:left="{BULLET_LEFT_TWIPS}" w:hanging="{BULLET_HANGING_TWIPS}"/>
      </w:pPr>
      <w:rPr>
        <w:rFonts w:ascii="{FONT_FAMILY}" w:hAnsi="{FONT_FAMILY}" w:cs="{FONT_FAMILY}"/>
        <w:sz w:val="{_half_points(HEADING_SIZE)}"/>
      </w:rPr>
    </w:lvl>
  </w:abstractNum>
  <w:num w:numId="1">
    <w:abstractNumId w:val="0"/>
  </w:num>
</w:numbering>
"""

STYLES_XML = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{W}">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="{FONT_FAMILY}" w:hAnsi="{FONT_FAMILY}" w:cs="{FONT_FAMILY}" w:eastAsia="{FONT_FAMILY}"/>
        <w:sz w:val="{_half_points(HEADING_SIZE)}"/>
        <w:szCs w:val="{_half_points(HEADING_SIZE)}"/>
        <w:color w:val="000000"/>
      </w:rPr>
    </w:rPrDefault>
    <w:pPrDefault>
      <w:pPr>
        <w:spacing w:line="{_twips(BODY_LEADING)}" w:lineRule="exact"/>
      </w:pPr>
    </w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:qFormat/>
  </w:style>
</w:styles>
"""

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>
</Types>
"""

ROOT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

DOCUMENT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>
</Relationships>
"""

#: Fixed zip member order keeps the output byte-stable across runs/platforms.
_ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def _package(document_xml: bytes) -> bytes:
    members = (
        ("[Content_Types].xml", CONTENT_TYPES_XML),
        ("_rels/.rels", ROOT_RELS_XML),
        ("word/document.xml", document_xml),
        ("word/styles.xml", STYLES_XML),
        ("word/numbering.xml", NUMBERING_XML),
        ("word/_rels/document.xml.rels", DOCUMENT_RELS_XML),
    )
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members:
            info = zipfile.ZipInfo(name, date_time=_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, payload.encode("utf-8") if isinstance(payload, str) else payload)
    return output.getvalue()


def render_reference_docx(
    document: dict,
    *,
    summary_line_limit: int | None = None,
    target: str = "",
) -> DocxResult:
    """Render the canonical A4 document as DOCX, enforcing the one-page fit."""

    normalised = normalise_content(document)
    summary_text = ""
    for section in normalised["sections"]:
        if section.get("key") == "summary":
            summary_text = " ".join(item["text"] for item in section["items"])
    if summary_line_limit is not None:
        summary_text, _reason = limit_summary(summary_text, summary_line_limit)

    adjustments: list[Adjustment] = []
    working = {
        "name": normalised["name"],
        "contact_lines": list(normalised["contact_lines"]),
        "sections": [dict(section) for section in normalised["sections"]],
    }

    # Same header contract as the PDF renderer: contacts wrap at field
    # boundaries, the name scales 24 -> 18 pt, and either is refused with a
    # typed error rather than emitted incomplete.
    working["contact_lines"], name_size, header_adjustments = fit_header(working)
    adjustments.extend(header_adjustments)

    ladder = ((1, BODY_LEADING, 1.0, False), (2, 12.6, 0.9, False), (3, 12.0, 0.8, True))
    placed: list[dict] = []
    paragraphs: list[tuple[_Block, str]] = []
    leading, tier = BODY_LEADING, 1
    for attempt, (tier, leading, gap_scale, condense) in enumerate(ladder, start=1):
        candidate = _apply_condensation(working, adjustments) if condense else working
        blocks = _document_blocks(
            candidate, summary_text=summary_text, name_size=name_size
        )
        placed = _positions(blocks, leading=leading, gap_scale=gap_scale)
        paragraphs = _ordered_paragraphs(placed)
        if _estimated_height_pt(paragraphs) <= (PAGE_HEIGHT_PT - TOP_MARGIN_PT - BOTTOM_MARGIN_PT):
            break
        if attempt == len(ladder):
            raise ResumeLayoutError(
                "Protected content does not fit on one A4 page.",
                details={
                    "status": "overflow",
                    "format": "docx",
                    "message": (
                        "The protected sections of this resume cannot fit on a single "
                        "A4 page without cutting essential information."
                    ),
                },
            )

    payload = _package(_document_xml(paragraphs))
    return DocxResult(docx=payload, adjustments=adjustments, leading_pt=leading, tier=tier)


def docx_text(payload: bytes) -> str:
    """Extract paragraph text from a DOCX produced by this module."""

    with zipfile.ZipFile(BytesIO(payload)) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = []
    for paragraph in root.iter(_q("p")):
        paragraphs.append("".join(node.text or "" for node in paragraph.iter(_q("t"))))
    return "\n".join(paragraphs)


def docx_sections(payload: bytes) -> list[str]:
    """Return the section headings in order (uppercase heading paragraphs)."""

    headings = []
    for line in docx_text(payload).splitlines():
        if re.fullmatch(r"[A-Z][A-Z &]+", line.strip()) and "\t" not in line:
            headings.append(line.strip())
    return headings
