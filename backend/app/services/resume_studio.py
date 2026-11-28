"""Versioned studio renderer. Complete text, shared measured lines, explicit page breaks."""
from hashlib import sha256
from io import BytesIO
import re
import zipfile
import xml.etree.ElementTree as ET
from copy import deepcopy
import pymupdf
from .resume_templates import TEMPLATES
from .resume_layout import RenderResult, FONT_FILES
from .resume_docx import DocxResult, _package, W, DOCUMENT_RELS_XML
from .resume_pdf import ResumePdfOverflow


def studio_settings(template_id, design=None):
    from ..schemas.resume_version import ResumeDesign
    template = TEMPLATES[template_id]
    defaults = {'accent': template.get('color', '245C45'), 'font_family': template.get('font_family', 'sans')}
    return ResumeDesign(**{**defaults, **(design or {})}).model_dump()


def _font(family, bold=False):
    if family == 'serif':
        return pymupdf.Font(fontfile=str(FONT_FILES['bold' if bold else 'regular']))
    return pymupdf.Font(('cobo' if bold else 'cour') if family == 'mono' else ('hebo' if bold else 'helv'))


def _wrap(text, font, size, width):
    lines = []
    for paragraph in str(text).splitlines() or ['']:
        line = ''
        for word in paragraph.split():
            # Long URLs/identifiers wrap at character boundaries instead of clipping.
            while font.text_length(word, fontsize=size) > width:
                cut = 1
                while cut < len(word) and font.text_length(word[:cut+1], fontsize=size) <= width:
                    cut += 1
                if line:
                    lines.append(line); line = ''
                lines.append(word[:cut]); word = word[cut:]
            trial = (line + ' ' + word).strip()
            if line and font.text_length(trial, fontsize=size) > width:
                lines.append(line); line = word
            else:
                line = trial
        if line:
            lines.append(line)
    return lines


def layout_studio(content, name, contacts):
    template_id = content['template_metadata']['id']
    template = TEMPLATES[template_id]
    settings = studio_settings(template_id, content.get('design'))
    width, height = (595.276, 841.89) if settings['page_size'] == 'A4' else (612, 792)
    margin = settings['margin']; usable = width - 2 * margin
    fonts = {False: _font(settings['font_family']), True: _font(settings['font_family'], True)}
    style = template.get('style')
    page = 0; y = margin; records = []
    def add(text, size, bold=False, color='222222', gap=0, kind='body', x=None,
            width=None, column=None, start_y=None, start_page=0):
        nonlocal page, y
        font = fonts[bold]
        if any(not font.has_glyph(ord(c)) for c in text if not c.isspace()):
            raise ResumePdfOverflow({'status': 'unsupported_glyph', 'message': 'The chosen font cannot represent this text. Select another font; no content has been removed.'})
        lines = _wrap(text, font, size, width or usable)
        local_y = y if start_y is None else start_y
        local_page = page if start_y is None else start_page
        local_y += gap
        for line in lines:
            leading = size * settings['line_spacing']
            if local_y + leading > height - margin:
                local_page += 1; local_y = margin
            record={'page': local_page, 'x': x if x is not None else margin,
                'width': width or usable, 'y': local_y + size, 'size': size,
                'bold': bold, 'color': color, 'text': line, 'kind': kind,
                'leading': leading}
            if column:
                record['column'] = column
            records.append(record)
            local_y += leading
        if start_y is None:
            page = local_page
            y = local_y
        return local_y, local_page
    if style == 'elegant_sidebar':
        sidebar_width = settings['sidebar_width']
        right_x = margin + sidebar_width + 18
        right_width = usable - sidebar_width - 18
        red, green, blue = (int(settings['sidebar_color'][index:index+2], 16) for index in (0, 2, 4))
        sidebar_text = 'FFFFFF' if (0.2126*red + 0.7152*green + 0.0722*blue) < 145 else '222222'
        name_bottom, name_page = add(name, 23, True, settings['accent'], kind='name',
            x=right_x, width=right_width, column='right', start_y=margin)
        contact_bottom, contact_page = margin, 0
        for contact in contacts:
            contact_bottom, contact_page = add(contact, settings['font_size'],
                color=sidebar_text, gap=2, kind='contact', x=margin,
                width=sidebar_width, column='left', start_y=contact_bottom,
                start_page=contact_page)
        y = max(name_bottom, contact_bottom)
        page = max(name_page, contact_page)
    else:
        add(name, 23, True, settings['accent'], kind='name')
        for contact in contacts:
            add(contact, settings['font_size'], gap=2, kind='contact')
    sections = content.get('sections', [])
    order = settings['section_order']
    sections = sorted(enumerate(sections), key=lambda pair: order.index(pair[1]['heading']) if pair[1]['heading'] in order else len(order) + pair[0])
    if style in ('executive_columns', 'elegant_sidebar'):
        sidebar_width = settings['sidebar_width']
        left_x = margin
        right_x = margin + sidebar_width + 18
        right_width = usable - sidebar_width - 18
        left_keys = {'Skills', 'SKILLS', 'Education', 'EDUCATION', 'Certifications', 'CERTIFICATIONS', 'Skills & Interests'}
        left_y = y
        right_y = y
        column_pages = {'left': page, 'right': page}
        def add_column(text, size, column, bold=False, color='222222', gap=0, kind='body'):
            nonlocal left_y, right_y
            font = fonts[bold]
            if any(not font.has_glyph(ord(c)) for c in text if not c.isspace()):
                raise ResumePdfOverflow({'status': 'unsupported_glyph', 'message': 'The chosen font cannot represent this text. Select another font; no content has been removed.'})
            column_x = left_x if column == 'left' else right_x
            column_width = sidebar_width if column == 'left' else right_width
            column_y = left_y if column == 'left' else right_y
            column_page = column_pages[column]
            lines = _wrap(text, font, size, column_width)
            column_y += gap
            for line in lines:
                leading = size * settings['line_spacing']
                if column_y + leading > height - margin:
                    column_page += 1
                    column_y = margin
                records.append({'page': column_page, 'column': column, 'x': column_x,
                    'width': column_width, 'y': column_y + size, 'size': size,
                    'bold': bold, 'color': color, 'text': line, 'kind': kind, 'leading': leading})
                column_y += leading
            if column == 'left':
                left_y = column_y
            else:
                right_y = column_y
            column_pages[column] = column_page
        for _, section in sections:
            if section['heading'] in settings['hidden_sections']:
                continue
            assigned = settings['column_assignment'].get(section['heading'])
            column = assigned or ('left' if section['heading'] in left_keys else 'right')
            heading = section['heading'].upper()
            heading_color = settings['accent']
            if style == 'elegant_sidebar' and column == 'left':
                red, green, blue = (int(settings['sidebar_color'][index:index+2], 16) for index in (0, 2, 4))
                heading_color = 'FFFFFF' if (0.2126*red + 0.7152*green + 0.0722*blue) < 145 else '222222'
            add_column(heading, settings['font_size'] + 1, column, True, heading_color, gap=14, kind='heading')
            for item in section.get('items', []):
                body_color = '222222'
                if style == 'elegant_sidebar' and column == 'left':
                    red, green, blue = (int(settings['sidebar_color'][index:index+2], 16) for index in (0, 2, 4))
                    body_color = 'FFFFFF' if (0.2126*red + 0.7152*green + 0.0722*blue) < 145 else '222222'
                add_column(item['text'], settings['font_size'], column, color=body_color, gap=4)
        page = max(column_pages.values())
        if settings['layout'] == 'one_page' and page > 0:
            raise ResumePdfOverflow({'status': 'overflow', 'page_count': page+1, 'message': 'Content exceeds one page. Select multi-page or reduce spacing; nothing was removed.'})
    else:
        for _, section in sections:
            if section['heading'] in settings['hidden_sections']:
                continue
            heading = section['heading'] if style == 'minimal' else section['heading'].upper()
            add(heading, settings['font_size'] + 1, True, settings['accent'], gap=14, kind='heading')
            for item in section.get('items', []):
                add(item['text'], settings['font_size'], gap=4)
    if settings['layout'] == 'one_page' and page > 0:
        raise ResumePdfOverflow({'status': 'overflow', 'page_count': page+1, 'message': 'Content exceeds one page. Select multi-page or reduce spacing; nothing was removed.'})
    return records, settings, (width, height), fonts


def render_studio_pdf(content, *, name, contacts):
    records, settings, (width, height), fonts = layout_studio(content, name, contacts)
    style = TEMPLATES[content['template_metadata']['id']].get('style', 'rule')
    accent = tuple(int(settings['accent'][i:i+2], 16)/255 for i in (0,2,4))
    doc = pymupdf.open()
    for number in range(max((r['page'] for r in records), default=0)+1):
        page = doc.new_page(width=width, height=height)
        for bold, font in fonts.items():
            page.insert_font(fontname='StudioBold' if bold else 'StudioBody', fontbuffer=font.buffer)
        if style in ('executive_columns', 'elegant_sidebar'):
            sidebar_x = settings['margin'] + settings['sidebar_width']
            header_bottom = max(
                (record['y'] + record['leading'] for record in records
                 if record['page'] == number and 'column' not in record),
                default=settings['margin'],
            )
            if style == 'elegant_sidebar':
                sidebar = tuple(int(settings['sidebar_color'][i:i+2], 16)/255 for i in (0,2,4))
                sidebar_top = 0 if number == 0 else settings['margin']
                page.draw_rect(pymupdf.Rect(0, sidebar_top, settings['sidebar_width'] + settings['margin'], height),
                               color=sidebar, fill=sidebar)
            else:
                page.draw_line((sidebar_x, header_bottom + 12), (sidebar_x, height-settings['margin']),
                               color=accent, width=.8)
        elif style == 'sidebar':
            page.draw_rect(pymupdf.Rect(16, 20, 22, height-20), color=accent, fill=accent)
        elif style == 'banner':
            page.draw_rect(pymupdf.Rect(0, 0, width, 12), color=accent, fill=accent)
        for r in [v for v in records if v['page'] == number]:
            color = tuple(int(r['color'][i:i+2], 16)/255 for i in (0,2,4))
            page.insert_text((r['x'], r['y']), r['text'], fontsize=r['size'], fontname='StudioBold' if r['bold'] else 'StudioBody', color=color)
            if r['kind'] == 'heading' and style in ('rule','classic','technical','ats_columns'):
                page.draw_line((r['x'],r['y']+2),(width-settings['margin'],r['y']+2),color=accent,width=.6)
            if r['kind'] == 'contact':
                for match in re.finditer(r'https?://[^\s|]+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', r['text']):
                    value=match.group(); font=fonts[r['bold']]
                    x=r['x']+font.text_length(r['text'][:match.start()], fontsize=r['size'])
                    end=x+font.text_length(value,fontsize=r['size'])
                    page.insert_link({'kind':pymupdf.LINK_URI,'from':pymupdf.Rect(x,r['y']-r['size'],end,r['y']+2),'uri':value if value.startswith('http') else 'mailto:'+value})
    payload = doc.tobytes(garbage=4, deflate=True, no_new_id=True); count=len(doc); doc.close()
    return RenderResult(pdf=payload,page_count=count,adjustments=[],sha256=sha256(payload).hexdigest(),leading_pt=settings['font_size']*settings['line_spacing'])


def render_studio_docx(content, *, name, contacts):
    records, settings, (width, height), _fonts = layout_studio(content, name, contacts)
    q=lambda tag:'{'+W+'}'+tag
    root=ET.Element(q('document')); body=ET.SubElement(root,q('body'))
    family={'serif':'Caladea','sans':'Arial','mono':'Courier New'}[settings['font_family']]
    relations=ET.fromstring(DOCUMENT_RELS_XML)
    relation_ns='http://schemas.openxmlformats.org/package/2006/relationships'
    office_ns='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    link_number=0
    def add_paragraph(parent, record, previous_bottom, page_break=False, base_x=None):
        nonlocal link_number
        p=ET.SubElement(parent,q('p')); properties=ET.SubElement(p,q('pPr'))
        if page_break:
            ET.SubElement(properties,q('pageBreakBefore'))
        indent_twips=max(0,round((record['x']-(settings['margin'] if base_x is None else base_x))*20))
        if indent_twips:
            ET.SubElement(properties,q('ind'),{q('left'):str(indent_twips)})
        before=max(0,record['y']-record['size']-previous_bottom)
        ET.SubElement(properties,q('spacing'),{q('before'):str(round(before*20)),q('after'):'0',q('line'):str(round(record['leading']*20)),q('lineRule'):'exact'})
        if record['kind']=='heading':
            ET.SubElement(properties,q('keepNext'))
            if style=='ats_columns':
                borders=ET.SubElement(properties,q('pBdr'))
                ET.SubElement(borders,q('bottom'),{q('val'):'single',q('sz'):'6',
                    q('space'):'2',q('color'):settings['accent']})
        run=ET.SubElement(p,q('r')); rp=ET.SubElement(run,q('rPr'))
        ET.SubElement(rp,q('rFonts'),{q('ascii'):family,q('hAnsi'):family})
        ET.SubElement(rp,q('sz'),{q('val'):str(round(record['size']*2))})
        ET.SubElement(rp,q('color'),{q('val'):record['color']})
        if record['bold']: ET.SubElement(rp,q('b'))
        matches=list(re.finditer(r'https?://[^\s|]+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',record['text'])) if record['kind']=='contact' else []
        if matches:
            p.remove(run); offset=0
            for match in matches:
                if match.start()>offset:
                    segment=ET.SubElement(p,q('r'));segment.append(deepcopy(rp));ET.SubElement(segment,q('t'),{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=record['text'][offset:match.start()]
                link_number+=1; identifier=f'studioLink{link_number}';value=match.group()
                ET.SubElement(relations,'{'+relation_ns+'}Relationship',{'Id':identifier,'Type':office_ns+'/hyperlink','Target':value if value.startswith('http') else 'mailto:'+value,'TargetMode':'External'})
                link=ET.SubElement(p,q('hyperlink'),{'{'+office_ns+'}id':identifier})
                segment=ET.SubElement(link,q('r'));segment.append(deepcopy(rp));ET.SubElement(segment,q('t')).text=value
                offset=match.end()
            if offset<len(record['text']):
                segment=ET.SubElement(p,q('r'));segment.append(deepcopy(rp));ET.SubElement(segment,q('t'),{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=record['text'][offset:]
        else:
            ET.SubElement(run,q('t')).text=record['text']
        return record['y']-record['size']+record['leading']

    style=TEMPLATES[content['template_metadata']['id']].get('style')
    if style in ('executive_columns','elegant_sidebar'):
        grouped={}
        for record in records:
            grouped.setdefault(record['page'],[]).append(record)
        page_width_twips=round((width-2*settings['margin'])*20)
        left_twips=round(settings['sidebar_width']*20)
        right_twips=page_width_twips-left_twips
        for page_number in sorted(grouped):
            page_records=grouped[page_number]
            if page_number:
                breaker=ET.SubElement(body,q('p'));props=ET.SubElement(breaker,q('pPr'));ET.SubElement(props,q('pageBreakBefore'))
            for record in [item for item in page_records if 'column' not in item]:
                add_paragraph(body,record,settings['margin'])
            table=ET.SubElement(body,q('tbl')); table_props=ET.SubElement(table,q('tblPr'))
            ET.SubElement(table_props,q('tblW'),{q('w'):str(page_width_twips),q('type'):'dxa'})
            ET.SubElement(table_props,q('tblLayout'),{q('type'):'fixed'})
            grid=ET.SubElement(table,q('tblGrid'))
            ET.SubElement(grid,q('gridCol'),{q('w'):str(left_twips)})
            ET.SubElement(grid,q('gridCol'),{q('w'):str(right_twips)})
            row=ET.SubElement(table,q('tr'))
            for column,column_width in (('left',left_twips),('right',right_twips)):
                cell=ET.SubElement(row,q('tc')); cell_props=ET.SubElement(cell,q('tcPr'))
                ET.SubElement(cell_props,q('tcW'),{q('w'):str(column_width),q('type'):'dxa'})
                if column=='right':
                    cell_margins=ET.SubElement(cell_props,q('tcMar'))
                    ET.SubElement(cell_margins,q('left'),{q('w'):'360',q('type'):'dxa'})
                if style=='elegant_sidebar' and column=='left':
                    ET.SubElement(cell_props,q('shd'),{q('fill'):settings['sidebar_color']})
                bottom=settings['margin']
                base_x=settings['margin'] if column=='left' else settings['margin']+settings['sidebar_width']+18
                for record in [item for item in page_records if item.get('column')==column]:
                    bottom=add_paragraph(cell,record,bottom,base_x=base_x)
    else:
        previous_page=0; previous_bottom=settings['margin']
        for record in records:
            page_break=record['page'] != previous_page
            if page_break:
                previous_bottom=settings['margin']
            previous_bottom=add_paragraph(body,record,previous_bottom,page_break)
            previous_page=record['page']
    sect=ET.SubElement(body,q('sectPr'))
    ET.SubElement(sect,q('pgSz'),{q('w'):str(round(width*20)),q('h'):str(round(height*20))})
    ET.SubElement(sect,q('pgMar'),{q(k):str(round(settings['margin']*20)) for k in ('top','bottom','left','right')})
    xml=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    output=BytesIO()
    with zipfile.ZipFile(BytesIO(_package(xml))) as original, zipfile.ZipFile(output,'w') as archive:
        for info in original.infolist():
            data=ET.tostring(relations,encoding='utf-8',xml_declaration=True) if info.filename=='word/_rels/document.xml.rels' else original.read(info.filename)
            archive.writestr(info,data)
    page_count=max((record['page'] for record in records),default=0)+1
    return DocxResult(docx=output.getvalue(),page_count=page_count,leading_pt=settings['font_size']*settings['line_spacing'])
