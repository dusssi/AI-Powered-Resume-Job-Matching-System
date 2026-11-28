import io
import zipfile
import xml.etree.ElementTree as ET
import pymupdf
import pytest
from backend.app.services.resume_templates import TEMPLATES, template_metadata
from backend.app.services.resume_studio import render_studio_pdf, render_studio_docx, layout_studio
from backend.app.services.resume_pdf import ResumePdfOverflow
from backend.app.ai.skill_extractor import extract_skills
from backend.app.services.resume_extraction import extract_resume_fields


def test_language_boundaries_keep_distinct_skills():
    assert extract_skills('C++, Kotlin, SQL') == ['c++','kotlin','sql']
    assert extract_skills('C / C++ / C# / Kotlin / SQL') == ['c','c#','c++','kotlin','sql']
    assert extract_skills('cc++kotlinsql') == []  # Ambiguous text must not become inferred qualifications.


def test_extraction_preserves_source_and_dates_without_inference():
    text='candidate@example.com\nEDUCATION\nExample University 2024\nLANGUAGES\nEnglish\nCERTIFICATIONS\nCourse in SQL'
    result=extract_resume_fields(text)
    assert result['emails']==['candidate@example.com']
    assert result['sections'][1]['items'][0]['dates']==['2024']
    assert result['sections'][2]['heading']=='Languages'
    assert result['sections'][3]['items'][0]['text']=='Course in SQL'


def content(template,items=None):
    return {'template_metadata':template_metadata(template),'sections':[{'heading':'Experience','items':items or [{'text':'Built Python APIs with SQL.'}]}]}


@pytest.mark.parametrize('template',[k for k,v in TEMPLATES.items() if v.get('renderer')=='studio-v1'])
def test_six_templates_export_complete_selectable_text(template):
    data=content(template)
    pdf=render_studio_pdf(data,name='Synthetic Candidate',contacts=['candidate@example.com'])
    assert pdf.pdf==render_studio_pdf(data,name='Synthetic Candidate',contacts=['candidate@example.com']).pdf
    with pymupdf.open(stream=pdf.pdf,filetype='pdf') as doc:
        text=''.join(page.get_text() for page in doc)
        assert 'Built Python APIs with SQL.' in text
        assert 'Synthetic Candidate' in text
        assert doc[0].get_links()[0]['uri']=='mailto:candidate@example.com'
        for page in doc:
            for block in page.get_text('dict')['blocks']:
                if 'lines' in block:
                    for line in block['lines']:
                        assert line['bbox'][2]<=page.rect.width-20
                        assert line['bbox'][3]<=page.rect.height-20
    word=render_studio_docx(data,name='Synthetic Candidate',contacts=['candidate@example.com'])
    with zipfile.ZipFile(io.BytesIO(word.docx)) as archive:
        xml=archive.read('word/document.xml').decode()
        assert 'Built Python APIs with SQL.' in xml
        assert 'Synthetic Candidate' in xml


def test_multipage_preserves_content_and_one_page_refuses_overflow():
    data=content('modern_professional',[{'text':f'Built project number {i} with Python and SQL.'} for i in range(120)])
    data['design']={'page_size':'Letter'}
    pdf=render_studio_pdf(data,name='Synthetic Candidate',contacts=[])
    assert pdf.page_count>1
    with pymupdf.open(stream=pdf.pdf,filetype='pdf') as doc:
        assert round(doc[0].rect.width)==612
        assert 'project number 119' in ''.join(p.get_text() for p in doc)
    data['design']['layout']='one_page'
    with pytest.raises(ResumePdfOverflow):render_studio_pdf(data,name='Synthetic Candidate',contacts=[])


def test_professional_templates_place_content_in_real_columns_and_docx_tables():
    sections=[
        {'heading':'Skills','items':[{'text':'Python, FastAPI and SQL'}]},
        {'heading':'Experience','items':[{'text':'Built backend services with REST APIs.'}]},
    ]
    for template in ('executive_two_column','elegant_professional_sidebar'):
        data={'template_metadata':template_metadata(template),'sections':sections}
        records,settings,_page,_fonts=layout_studio(data,'Synthetic Candidate',['candidate@example.test'])
        skill=next(record for record in records if record['text']=='SKILLS')
        experience=next(record for record in records if record['text']=='EXPERIENCE')
        assert skill['column']=='left'
        assert experience['column']=='right'
        assert experience['x']>skill['x']+settings['sidebar_width']
        pdf=render_studio_pdf(data,name='Synthetic Candidate',contacts=['candidate@example.test'])
        with pymupdf.open(stream=pdf.pdf,filetype='pdf') as document:
            blocks=[block for block in document[0].get_text('dict')['blocks'] if 'lines' in block]
            skill_box=next(line['bbox'] for block in blocks for line in block['lines'] if 'SKILLS' in ''.join(span['text'] for span in line['spans']))
            experience_box=next(line['bbox'] for block in blocks for line in block['lines'] if 'EXPERIENCE' in ''.join(span['text'] for span in line['spans']))
            assert experience_box[0]>skill_box[0]+settings['sidebar_width']
        docx=render_studio_docx(data,name='Synthetic Candidate',contacts=['candidate@example.test'])
        with zipfile.ZipFile(io.BytesIO(docx.docx)) as archive:
            xml=ET.fromstring(archive.read('word/document.xml'))
            namespace={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
            assert len(xml.findall('.//w:tc',namespace)) == 2
            assert 'Built backend services with REST APIs.' in ''.join(xml.itertext())


def test_two_column_long_content_paginates_without_losing_either_column():
    sections=[
        {'heading':'Skills','items':[{'text':f'Credentialed skill detail {i} with Python and FastAPI.'} for i in range(90)]},
        {'heading':'Experience','items':[{'text':f'Project experience detail {i} with REST API development.'} for i in range(90)]},
    ]
    data={'template_metadata':template_metadata('executive_two_column'),'sections':sections}
    pdf=render_studio_pdf(data,name='Synthetic Candidate',contacts=[])
    assert pdf.page_count>1
    with pymupdf.open(stream=pdf.pdf,filetype='pdf') as document:
        assert 'Credentialed skill detail 89' in ''.join(page.get_text() for page in document)
        assert 'Project experience detail 89' in ''.join(page.get_text() for page in document)
    docx=render_studio_docx(data,name='Synthetic Candidate',contacts=[])
    assert docx.page_count==pdf.page_count
    with zipfile.ZipFile(io.BytesIO(docx.docx)) as archive:
        xml=ET.fromstring(archive.read('word/document.xml'))
        namespace={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        assert len(xml.findall('.//w:tbl',namespace))==pdf.page_count
        text=''.join(xml.itertext())
        assert 'Credentialed skill detail 89' in text
        assert 'Project experience detail 89' in text


def test_visibility_never_deletes_saved_content():
    data=content('classic_ats'); data['design']={'hidden_sections':['Experience']}
    render_studio_pdf(data,name='Synthetic Candidate',contacts=[])
    assert data['sections'][0]['items'][0]['text']=='Built Python APIs with SQL.'


def test_template_settings_persist_and_approved_versions_are_immutable():
    from backend.tests.test_resume_versions_api import client, _user, _resume, _profile, _headers, _preview, _editable_sections, JOB_DESCRIPTION
    user=_user(); _profile(user); resume=_resume(user)
    sections=_editable_sections(_preview(user,resume).json()['sections'])
    payload={'source_resume_id':resume,'job_description':JOB_DESCRIPTION,'sections':sections,'template_id':'executive_blue','design':{'page_size':'Letter'},'variant_name':'Studio version'}
    saved=client.post('/resume-versions',headers=_headers(user),json=payload)
    assert saved.status_code==201,saved.text
    version=saved.json()['id']
    assert saved.json()['content']['design']['page_size']=='Letter'
    preview=client.get(f'/resume-versions/{version}/preview.pdf',headers=_headers(user))
    assert preview.status_code==200,preview.text
    approved=client.post(f'/resume-versions/{version}/approve',headers=_headers(user),json={'confirm_reviewed_statements':True})
    assert approved.status_code==200,approved.text
    exported=client.get(f'/resume-versions/{version}/export/pdf',headers=_headers(user))
    assert exported.content==preview.content
    assert client.get(f'/resume-versions/{version}/export/docx',headers=_headers(user)).status_code==200
    assert client.put(f'/resume-versions/{version}',headers=_headers(user),json={'sections':sections,'template_id':'classic_ats'}).status_code==409


def test_draft_resave_does_not_launder_unsupported_claims():
    from backend.tests.test_resume_versions_api import client, _user, _resume, _profile, _headers, _preview, _editable_sections, JOB_DESCRIPTION
    user=_user(); _profile(user); resume=_resume(user)
    sections=_editable_sections(_preview(user,resume).json()['sections'])
    sections[-1]['items'].append({'text':'Invented executive award with 200 employees.'})
    saved=client.post('/resume-versions',headers=_headers(user),json={'source_resume_id':resume,'job_description':JOB_DESCRIPTION,'sections':sections,'variant_name':'Unverified'})
    version=saved.json()['id']
    updated=client.put(f'/resume-versions/{version}',headers=_headers(user),json={'sections':sections,'template_id':'creative_modern'})
    assert updated.status_code==200,updated.text
    assert updated.json()['content']['unsupported_count']>0
    assert client.post(f'/resume-versions/{version}/approve',headers=_headers(user),json={'confirm_reviewed_statements':True}).status_code==422


def test_confirmed_facts_have_distinct_provenance_and_require_explicit_confirmation():
    from backend.tests.test_resume_versions_api import client, _user, _resume, _profile, _headers, _preview, _editable_sections, JOB_DESCRIPTION
    user=_user(); _profile(user); resume=_resume(user)
    payload={'source_resume_id':resume,'job_description':JOB_DESCRIPTION,'confirmed_facts':[{'section':'Languages','text':'English','confirmed':False}]}
    assert client.post('/resume-versions/preview',headers=_headers(user),json=payload).status_code==422
    payload['confirmed_facts'][0]['confirmed']=True
    preview=client.post('/resume-versions/preview',headers=_headers(user),json=payload)
    assert preview.status_code==200,preview.text
    section=next(s for s in preview.json()['sections'] if s['heading']=='Languages')
    assert section['items'][0]['support_status']=='user_confirmed'
    payload.update({'variant_name':'Confirmed additions','sections':_editable_sections(preview.json()['sections']),'template_id':'classic_ats'})
    saved=client.post('/resume-versions',headers=_headers(user),json=payload)
    assert saved.status_code==201,saved.text
    item=next(s for s in saved.json()['content']['sections'] if s['heading']=='Languages')['items'][0]
    assert item['support_status']=='user_confirmed'
    assert item['evidence'][0]['source_type']=='user_confirmation'
    assert saved.json()['approval_status']=='draft'


def test_unsupported_claim_stays_blocked_across_autosave_template_and_ai_review():
    from backend.tests.test_resume_versions_api import client, _user, _resume, _profile, _headers, _preview, _editable_sections, JOB_DESCRIPTION
    user=_user(); _profile(user); resume=_resume(user)
    sections=_editable_sections(_preview(user,resume).json()['sections'])
    sections[-1]['items'].append({'text':'Led 200 engineers and earned an invented award.'})
    payload={'source_resume_id':resume,'job_description':JOB_DESCRIPTION,'sections':sections,'variant_name':'Blocked claim','template_id':'modern_professional'}
    saved=client.post('/resume-versions',headers=_headers(user),json=payload)
    assert saved.status_code==201,saved.text
    version=saved.json()['id']
    for template in ('classic_ats','creative_modern','developer_ats'):
        result=client.put(f'/resume-versions/{version}',headers=_headers(user),json={'sections':sections,'template_id':template,'design':{'hidden_sections':[sections[-1]['heading']]}})
        assert result.status_code==200,result.text
        assert result.json()['content']['unsupported_count']>0
        assert client.post(f'/resume-versions/{version}/approve',headers=_headers(user),json={'confirm_reviewed_statements':True}).status_code==422
    request={k:v for k,v in payload.items() if k!='variant_name'}
    assert client.post('/resume-versions/suggestions',headers=_headers(user),json=request).status_code==422
    assert client.post('/resume-versions/preview.pdf',headers=_headers(user),json=request).status_code==422
    assert client.get(f'/resume-versions/{version}/export/pdf',headers=_headers(user)).status_code==409
