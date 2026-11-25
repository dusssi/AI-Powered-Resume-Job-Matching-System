from types import SimpleNamespace
import json
import pytest
from backend.app.services import resume_suggestions as service
from backend.tests.test_resume_versions_api import client, _user, _resume, _profile, _headers, JOB_DESCRIPTION


def test_model_suggestions_preserve_facts_and_negation(monkeypatch):
    monkeypatch.setattr(service, "OpenRouterProvider", lambda: SimpleNamespace(base_url="https://example.test", api_key="fake", model="test"))
    proposals = [{"id": "0:0", "text": "Developed Python APIs.", "reason": "Use a professional action verb."},
                 {"id": "0:1", "text": "Led 100 engineers."},
                 {"id": "0:2", "text": "experienced with AWS"}]
    monkeypatch.setattr(service.requests, "post", lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: {"choices": [{"message": {"content": json.dumps({"suggestions": proposals})}}]}))
    result = service.suggest_improvements([{"heading": "Experience", "items": [
        {"text": "Built Python APIs."}, {"text": "Worked on APIs."}, {"text": "Not experienced with AWS"}]}], "Python developer")
    assert len(result["suggestions"]) == 1
    assert result["suggestions"][0]["evidence"] == "Built Python APIs."
    assert result["rejected_count"] == 2


def test_suggestion_endpoint_owns_resume_and_rejects_unsupported_workspace(monkeypatch):
    owner, other = _user(), _user()
    _profile(owner)
    resume_id = _resume(owner)
    monkeypatch.setattr(service, "suggest_improvements", lambda sections, target: {"suggestions": [], "source": "ai"})
    payload = {"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION}
    assert client.post("/resume-versions/suggestions", headers=_headers(other), json=payload).status_code == 404
    response = client.post("/resume-versions/suggestions", headers=_headers(owner), json=payload)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload["sections"] = [{"heading": "Experience", "items": [{"text": "Invented executive qualification"}]}]
    assert client.post("/resume-versions/suggestions", headers=_headers(owner), json=payload).status_code == 422


def test_generated_rewording_survives_save_preview_and_approval():
    from backend.tests.test_resume_versions_api import _preview, _editable_sections
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    sections = _editable_sections(_preview(user, resume_id).json()["sections"])
    for section in sections:
        for item in section["items"]:
            item["text"] = item["text"].replace("Built Python APIs.", "Developed Python APIs.")
    payload = {"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION, "sections": sections}
    assert client.post("/resume-versions/preview.pdf", headers=_headers(user), json=payload).status_code == 200
    saved = client.post("/resume-versions", headers=_headers(user), json={**payload, "variant_name": "AI reviewed"})
    assert saved.status_code == 201, saved.text
    assert saved.json()["content"]["unsupported_count"] == 0
    version = saved.json()["id"]
    assert client.post(f"/resume-versions/{version}/approve", headers=_headers(user), json={"confirm_reviewed_statements": True}).status_code == 200
    assert client.get(f"/resume-versions/{version}/export/pdf", headers=_headers(user)).status_code == 200


@pytest.mark.parametrize("source,changed", [("Not experienced with AWS", "Experienced with AWS"), ("Built 2 APIs", "Built 20 APIs"), ("Used Python", "Used Python and AWS"), ("Assisted developers", "Led developers"), ("Improved by <5%", "Improved by >5%"), ("Change -2%", "Change 2%")])
def test_qualifications_cannot_be_added_or_strengthened(source, changed):
    from backend.app.services.resume_wording import supported_rewording
    assert not supported_rewording(changed, source)


@pytest.mark.parametrize("failure,status", [(service.ProviderTimeout(), 504), (service.ProviderUnavailable(), 503), (service.ProviderResponseError("raw sensitive provider body"), 502)])
def test_provider_errors_are_safe_and_leave_versions_unchanged(monkeypatch, failure, status):
    user = _user()
    _profile(user)
    resume_id = _resume(user)
    def fail(*args):
        raise failure
    monkeypatch.setattr(service, "suggest_improvements", fail)
    response = client.post("/resume-versions/suggestions", headers=_headers(user), json={"source_resume_id": resume_id, "job_description": JOB_DESCRIPTION})
    assert response.status_code == status
    assert "raw sensitive" not in response.text
    assert "unchanged" in response.text

@pytest.mark.parametrize('heading,source,changed', [
    ('Experience', 'Not experienced with AWS', 'experienced with AWS'),
    ('Professional Summary', 'Python developer.', 'Python developer who won awards.'),
    ('Professional Summary', 'Not a certified Python developer.', 'A certified Python developer.'),
])
def test_manual_edits_cannot_bypass_ai_grounding(heading, source, changed):
    from backend.app.services.resume_tailoring import validate_draft_sections
    result, warnings = validate_draft_sections(
        source_sections=[{'heading': heading, 'items': [{'text': source}]}],
        submitted_sections=[{'heading': heading, 'items': [{'text': changed}]}],
    )
    assert result['unsupported_count'] == 1
    assert warnings == [changed]

@pytest.mark.parametrize('heading,source,changed,accepted', [
    ('Skills', 'Python, SQL, FastAPI', 'SQL, FastAPI, Python', True),
    ('Skills', 'Python, SQL', 'Python, AWS', False),
    ('Skills', 'Not Python, SQL', 'SQL, Not Python', False),
    ('Professional Summary', 'Built APIs. Used SQL.', 'Utilized SQL. Developed APIs.', True),
    ('Professional Summary', 'Built APIs. They used SQL.', 'They used SQL. Built APIs.', False),
    ('Professional Summary', 'Built APIs. Used SQL.', 'Built APIs.', False),
])
def test_structural_suggestions_preserve_complete_facts(heading, source, changed, accepted):
    from backend.app.services.resume_wording import supported_section_rewording
    assert supported_section_rewording(changed, source, heading) is accepted

def test_truncated_provider_output_is_not_accepted(monkeypatch):
    monkeypatch.setattr(service, 'OpenRouterProvider', lambda: SimpleNamespace(base_url='https://example.test', api_key='fake', model='test'))
    def response(*args, **kwargs):
        assert kwargs['json']['reasoning']['effort'] == 'low'
        return SimpleNamespace(status_code=200, json=lambda: {'choices': [{'finish_reason': 'length', 'message': {'content': '{"suggestions": []}'}}]})
    monkeypatch.setattr(service.requests, 'post', response)
    with pytest.raises(service.ProviderResponseError):
        service.suggest_improvements([{'heading': 'Experience', 'items': [{'text': 'Built APIs.'}]}], 'Python developer')

@pytest.mark.parametrize('body', [{}, {'choices': []}, {'choices': [{'message': {'content': None}}]}, {'choices': [{'message': {'content': ''}}]}, {'choices': [{'message': {'content': '{invalid'}}]}, {'choices': [{'message': {'content': '{"suggestions":{}}'}}]}])
def test_empty_or_malformed_provider_payload_fails_closed(monkeypatch, body):
    monkeypatch.setattr(service, 'OpenRouterProvider', lambda: SimpleNamespace(base_url='https://example.test', api_key='fake', model='test'))
    monkeypatch.setattr(service.requests, 'post', lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: body))
    with pytest.raises(service.ProviderResponseError):
        service.suggest_improvements([{'heading':'Experience','items':[{'text':'Built APIs.'}]}], 'Developer')

@pytest.mark.parametrize('status', [401, 429, 500, 503])
def test_provider_http_failure_is_not_a_suggestion(monkeypatch, status):
    monkeypatch.setattr(service, 'OpenRouterProvider', lambda: SimpleNamespace(base_url='https://example.test', api_key='fake', model='test'))
    monkeypatch.setattr(service.requests, 'post', lambda *a, **k: SimpleNamespace(status_code=status))
    with pytest.raises(service.ProviderUnavailable):
        service.suggest_improvements([{'heading':'Experience','items':[{'text':'Built APIs.'}]}], 'Developer')

@pytest.mark.parametrize('proposed,accepted', [
    ('Developed Python APIs. Utilized SQL without production access.', True),
    ('Developed Python APIs. Utilized SQL with production access.', False),
    ('Developed Python APIs. Led a team.', False),
    ('Developed SQL APIs.', False),
])
def test_summary_composition_uses_whole_independent_facts(proposed, accepted):
    from backend.app.services.resume_wording import composition_evidence
    sections=[{'heading':'Experience','items':[{'text':'Built Python APIs.'},{'text':'Used SQL without production access.'}]}]
    assert bool(composition_evidence(proposed, sections)) is accepted


def test_summary_composition_preserves_cross_sentence_qualifiers():
    from backend.app.services.resume_wording import composition_evidence
    sections=[{'heading':'Experience','items':[{'text':'Built APIs. Only in a classroom.'},{'text':'They deployed it.'}]}]
    assert not composition_evidence('Built APIs.', sections)
    assert not composition_evidence('They deployed it.', sections)


def test_ai_summary_composition_and_order_validate_and_survive_resave(monkeypatch):
    from backend.tests.test_resume_versions_api import _preview, _editable_sections
    user=_user(); _profile(user); resume_id=_resume(user)
    preview=_preview(user,resume_id).json()
    sections=_editable_sections(preview['sections'])
    summary_index=next(i for i,s in enumerate(sections) if 'summary' in s['heading'].lower())
    original=sections[summary_index]['items'][0]['text']
    proposal='Developed Python APIs.'
    payload={'suggestions':[{'id':f'{summary_index}:0','text':proposal}], 'section_order':list(reversed([s['heading'] for s in sections]))}
    monkeypatch.setattr(service,'OpenRouterProvider',lambda: SimpleNamespace(base_url='https://example.test',api_key='fake',model='test'))
    monkeypatch.setattr(service.requests,'post',lambda *a,**k:SimpleNamespace(status_code=200,json=lambda:{'choices':[{'message':{'content':json.dumps(payload)}}]}))
    result=service.suggest_improvements(sections,'Python developer')
    assert result['suggestions'][0]['original']==original
    assert result['suggestions'][0]['evidence']=='Built Python APIs.'
    assert result['organization']['proposed']==payload['section_order']
    sections[summary_index]['items'][0]['text']=proposal
    saved=client.post('/resume-versions',headers=_headers(user),json={'source_resume_id':resume_id,'job_description':JOB_DESCRIPTION,'sections':sections,'template_id':'modern_professional','variant_name':'Synthesized summary'})
    assert saved.status_code==201,saved.text
    version=saved.json()['id']
    assert saved.json()['content']['unsupported_count']==0
    updated=client.put(f'/resume-versions/{version}',headers=_headers(user),json={'sections':sections,'template_id':'executive_blue'})
    assert updated.json()['content']['unsupported_count']==0
    assert client.post(f'/resume-versions/{version}/approve',headers=_headers(user),json={'confirm_reviewed_statements':True}).status_code==200
    for fmt in ('pdf','docx'):
        response=client.get(f'/resume-versions/{version}/export/{fmt}',headers=_headers(user))
        assert response.status_code==200,response.text


@pytest.mark.parametrize('content', ['```json\n{"suggestions": []}\n```', [{'type':'text','text':'{"suggestions": []}'}]])
def test_provider_text_blocks_and_json_fences_are_parsed_without_relaxing_evidence(monkeypatch, content):
    monkeypatch.setattr(service,'OpenRouterProvider',lambda:SimpleNamespace(base_url='https://example.test',api_key='fake',model='test'))
    monkeypatch.setattr(service.requests,'post',lambda *a,**k:SimpleNamespace(status_code=200,json=lambda:{'choices':[{'message':{'content':content}}]}))
    assert service.suggest_improvements([{'heading':'Experience','items':[{'text':'Built APIs.'}]}],'Developer')['suggestions']==[]


def test_invalid_response_retries_once_with_larger_budget(monkeypatch):
    monkeypatch.setattr(service, 'OpenRouterProvider', lambda: SimpleNamespace(base_url='https://example.test', api_key='fake', model='test'))
    budgets = []
    def response(*args, **kwargs):
        budgets.append(kwargs['json']['max_tokens'])
        content = '{truncated' if len(budgets) == 1 else '{"suggestions":[{"id":"0:0","text":"Developed APIs."}]}'
        return SimpleNamespace(status_code=200, json=lambda: {'choices':[{'finish_reason':'length' if len(budgets)==1 else 'stop','message':{'content':content}}]})
    monkeypatch.setattr(service.requests, 'post', response)
    result = service.suggest_improvements([{'heading':'Experience','items':[{'text':'Built APIs.'}]}], 'Developer')
    assert budgets == [4096, 8192]
    assert result['suggestions'][0]['improved'] == 'Developed APIs.'


def test_retry_does_not_relax_evidence_validation(monkeypatch):
    monkeypatch.setattr(service, 'OpenRouterProvider', lambda: SimpleNamespace(base_url='https://example.test', api_key='fake', model='test'))
    bodies = iter(['', '{"suggestions":[{"id":"0:0","text":"Led 200 engineers."}]}'])
    monkeypatch.setattr(service.requests, 'post', lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: {'choices':[{'message':{'content':next(bodies)}}]}))
    result = service.suggest_improvements([{'heading':'Experience','items':[{'text':'Built APIs.'}]}], 'Developer')
    assert result['suggestions'] == []
    assert result['rejected_count'] == 1
