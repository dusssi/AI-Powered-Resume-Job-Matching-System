from types import SimpleNamespace
import pytest
from backend.app.services import resume_generation as service
from backend.tests.test_resume_versions_api import client, _user, _profile, _resume, _headers, JOB_DESCRIPTION

SOURCE=[{'heading':'Projects','items':[{'text':'Built Python REST endpoints with FastAPI. Used SQL in a backend project.'}]}]
PROPOSAL={'sections':[{'heading':'Professional Summary','items':[{'text':'Backend developer building REST endpoints with Python, FastAPI and SQL.','evidence_ids':['0']}]},{'heading':'Projects','items':[{'text':'Implemented Python backend endpoints using FastAPI and SQL.','evidence_ids':['0']}]}]}


def model(monkeypatch, payload):
    monkeypatch.setattr(service,'structured_completion',lambda *args:(service.GeneratedResume.model_validate(payload),'synthetic-model'))


def test_semantic_generation_requires_confirmation_and_preserves_citations(monkeypatch):
    model(monkeypatch,PROPOSAL)
    result=service.generate_resume(SOURCE,{'job_description':'Python REST APIs'})
    assert result['source']=='ai'
    assert len(result['sections'])==2
    assert all(item['requires_confirmation'] for section in result['sections'] for item in section['items']
               if item.get('generation_status') != 'original_preserved')
    assert result['sections'][0]['items'][0]['evidence'][0]['text']==SOURCE[0]['items'][0]['text']


def test_fabricated_technology_and_metrics_are_excluded(monkeypatch):
    model(monkeypatch,{'sections':[{'heading':'Professional Summary','items':[{'text':'Built Python REST endpoints with FastAPI. Used SQL in a backend project.','evidence_ids':['0']},{'text':'Deployed PostgreSQL and Docker for 500 users.','evidence_ids':['0']}]}]})
    result=service.generate_resume(SOURCE,{})
    assert len(result['excluded'])==1
    assert len(result['sections'][0]['items'])==1


def test_unknown_citations_fail_closed(monkeypatch):
    model(monkeypatch,{'sections':[{'heading':'Professional Summary','items':[{'text':'Python developer','evidence_ids':['invented']}]}]})
    with pytest.raises(service.ProviderResponseError):service.generate_resume(SOURCE,{})


def test_scope_cannot_replace_another_section(monkeypatch):
    model(monkeypatch,PROPOSAL)
    with pytest.raises(service.ProviderResponseError):service.generate_resume(SOURCE,{},scope='Projects')


def test_omitted_original_sections_are_retained_and_labelled(monkeypatch):
    model(monkeypatch, {'sections': [PROPOSAL['sections'][0]]})
    result = service.generate_resume(SOURCE, {})
    project = next(s for s in result['sections'] if s['heading'] == 'Projects')
    assert project['items'][0]['text'] == SOURCE[0]['items'][0]['text']
    assert project['items'][0]['generation_status'] == 'original_preserved'


def test_omitted_original_items_are_retained_inside_generated_sections(monkeypatch):
    source = [{'heading':'Projects','items':[
        {'text':'Built Python REST endpoints with FastAPI.'},
        {'text':'Used SQL in a backend project.'},
    ]}]
    model(monkeypatch, {'sections':[
        {'heading':'Professional Summary','items':[
            {'text':'Backend developer building Python REST endpoints with FastAPI.','evidence_ids':['0']}
        ]},
        {'heading':'Projects','items':[
            {'text':'Implemented Python REST endpoints with FastAPI.','evidence_ids':['0']}
        ]},
    ]})
    result=service.generate_resume(source,{},validation_sections=source)
    project=next(section for section in result['sections'] if section['heading']=='Projects')
    assert any(item['text']=='Used SQL in a backend project.' and item['generation_status']=='original_preserved' for item in project['items'])


@pytest.mark.parametrize('body', [{}, {'choices': []}, {'choices': [{'message': {'content': ''}}]},
                                  {'choices': [{'message': {'content': 'not JSON'}}]}])
def test_invalid_provider_responses_fail_closed(monkeypatch, body):
    monkeypatch.setattr(service, 'OpenRouterProvider', lambda: SimpleNamespace(base_url='https://example.test', api_key='fake', model='test'))
    calls = []
    def respond(*args, **kwargs):
        calls.append(kwargs)
        return SimpleNamespace(status_code=200, json=lambda: body)
    monkeypatch.setattr(service.requests, 'post', respond)
    with pytest.raises(service.ProviderResponseError):
        service.generate_resume(SOURCE, {})
    assert len(calls) == 2


def test_provider_http_error_does_not_retry_or_return_a_resume(monkeypatch):
    monkeypatch.setattr(service, 'OpenRouterProvider', lambda: SimpleNamespace(base_url='https://example.test', api_key='fake', model='test'))
    calls = []
    def respond(*args, **kwargs):
        calls.append(kwargs)
        return SimpleNamespace(status_code=429)
    monkeypatch.setattr(service.requests, 'post', respond)
    with pytest.raises(service.ProviderUnavailable):
        service.generate_resume(SOURCE, {})
    assert len(calls) == 1


def test_owner_scope_and_generated_claims_do_not_self_validate(monkeypatch):
    owner=_user();other=_user();_profile(owner);resume=_resume(owner,text='Projects\n'+SOURCE[0]['items'][0]['text'])
    model(monkeypatch,PROPOSAL)
    payload={'source_resume_id':resume,'job_description':JOB_DESCRIPTION}
    assert client.post('/resume-versions/generate',headers=_headers(other),json=payload).status_code==404
    response=client.post('/resume-versions/generate',headers=_headers(owner),json=payload)
    assert response.status_code==200,response.text
    assert response.headers['cache-control']=='no-store'
    # No generated sentence is converted into evidence by the generation endpoint.
    sections=[{'heading':'Projects','items':[{'text':'Led a team of 50 engineers deploying Kubernetes.'}]}]
    saved=client.post('/resume-versions',headers=_headers(owner),json={**payload,'sections':sections,'variant_name':'Unconfirmed AI'})
    assert saved.status_code==201,saved.text
    assert saved.json()['content']['unsupported_count']>0
    assert client.post(f"/resume-versions/{saved.json()['id']}/approve",headers=_headers(owner),json={'confirm_reviewed_statements':True}).status_code==422


def test_malformed_generation_has_bounded_retry(monkeypatch):
    monkeypatch.setattr(service,'OpenRouterProvider',lambda:SimpleNamespace(base_url='https://example.test',api_key='fake',model='test'))
    calls=[]
    def respond(*args,**kwargs):
        calls.append(kwargs['json']['max_tokens'])
        return SimpleNamespace(status_code=200,json=lambda:{'choices':[{'finish_reason':'length','message':{'content':'{"sections":[]}'}}]})
    monkeypatch.setattr(service.requests,'post',respond)
    with pytest.raises(service.ProviderResponseError):service.generate_resume(SOURCE,{})
    assert calls==[8192,12288]


def test_confirmed_semantic_rewrite_persists_as_user_confirmation(monkeypatch):
    owner=_user();_profile(owner);resume=_resume(owner,text='Projects\n'+SOURCE[0]['items'][0]['text'])
    text=PROPOSAL['sections'][0]['items'][0]['text']
    payload={'source_resume_id':resume,'job_description':JOB_DESCRIPTION,'template_id':'modern_professional',
             'variant_name':'Reviewed generation','sections':[{'heading':'Professional Summary','items':[{'text':text}]}],
             'confirmed_facts':[{'section':'Professional Summary','text':text,'confirmed':True,'origin':'ai_review','supporting_quotes':[SOURCE[0]['items'][0]['text']]}]}
    saved=client.post('/resume-versions',headers=_headers(owner),json=payload)
    assert saved.status_code==201,saved.text
    assert saved.json()['content']['sections'][0]['items'][0]['support_status']=='user_confirmed'
    assert saved.json()['content']['confirmed_facts'][0]['origin']=='ai_review'
    version=saved.json()['id']
    assert client.post(f'/resume-versions/{version}/approve',headers=_headers(owner),json={'confirm_reviewed_statements':True}).status_code==200
    assert client.get(f'/resume-versions/{version}/export/pdf',headers=_headers(owner)).status_code==200
    assert client.put(f'/resume-versions/{version}',headers=_headers(owner),json={'sections':payload['sections']}).status_code==409


def test_summary_metadata_cannot_survive_removal_or_unsupported_edit():
    from backend.app.api.resume_versions import _validated_summary
    previous = {'text': 'Previously approved wording', 'status': 'grounded', 'evidence': [{'excerpt':'Old text'}]}
    assert _validated_summary({'sections': []}, previous)['status'] == 'needs_input'
    result = _validated_summary({'sections': [{'heading':'Professional Summary', 'items':[
        {'text':'Invented achievement', 'support_status':'unsupported', 'evidence':[]}]}]}, previous)
    assert result['status'] == 'needs_input'
    assert result['evidence'] == []
    assert result['text'] == 'Invented achievement'
