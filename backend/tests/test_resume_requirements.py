from backend.app.services.resume_requirements import analyze_requirements
from backend.app.services import resume_requirements as requirements_service
from backend.tests.test_resume_versions_api import client, _user, _profile, _resume, _headers, JOB_DESCRIPTION


def sections(*texts):
    return [{'heading':'Skills','items':[{'text':text} for text in texts]}]


def test_aliases_are_not_related_technology_inference():
    source = 'Built Python services with FastAPI.\nDeveloped REST endpoints.\nUsed SQL.'
    report = analyze_requirements('Required: Python, FastAPI, REST APIs, PostgreSQL, Docker, Kubernetes, CI/CD.', source, sections(*source.splitlines()), sections(*source.splitlines()))
    rows = {row['name']:row for row in report['requirements']}
    assert rows['rest apis']['status'] == 'present'
    for skill in ['postgresql','docker','kubernetes','ci/cd']:
        assert rows[skill]['status'] == 'not_evidenced'
    assert rows['python']['importance'] == 'required'


def test_confirmation_is_distinguishable_and_coverage_not_inflated_by_repetition():
    evidence = [{'heading':'Skills','items':[{'text':'Used PostgreSQL in my project.','support_status':'user_confirmed'}]}]
    report = analyze_requirements('PostgreSQL PostgreSQL PostgreSQL preferred', 'Used SQL.', evidence, sections('Used PostgreSQL in my project.'))
    assert report['current_coverage'] == {'matched':1,'total':1,'percent':100.0}
    assert report['original_coverage']['percent'] == 0
    assert report['requirements'][0]['evidence'][0]['status'] == 'user_confirmed'


def test_negative_and_learning_mentions_are_not_supported_skills():
    report = analyze_requirements('Docker and Kubernetes required', 'Not experienced with Docker.\nLearning Kubernetes.', sections('Not experienced with Docker.', 'Learning Kubernetes.'), sections('Not experienced with Docker.', 'Learning Kubernetes.'))
    assert all(row['status'] == 'ambiguous' for row in report['requirements'])
    assert report['current_coverage']['matched'] == 0


def test_missing_and_skipped_candidate_responses_are_persisted_without_counting_as_coverage():
    facts=[
        {'text':'No verified Docker experience','candidate_status':'missing'},
        {'text':'Skipped requirement: Kubernetes','candidate_status':'skipped'},
        {'text':'Currently learning PostgreSQL','candidate_status':'currently_learning'},
    ]
    report=analyze_requirements(
        'Docker Kubernetes PostgreSQL required','Python SQL',
        sections('Python SQL'),sections('Python SQL'),confirmed_facts=facts,
    )
    rows={row['name']:row for row in report['requirements']}
    assert rows['docker']['status']=='missing'
    assert rows['kubernetes']['status']=='skipped'
    assert rows['postgresql']['status']=='currently_learning'
    assert report['current_coverage']['matched']==0


def test_missing_responses_are_saved_as_metadata_not_candidate_evidence():
    from backend.app.api.resume_versions import _preview_inputs
    from backend.app.database.connection import SessionLocal
    from backend.app.schemas.resume_version import ResumeDraftRequest
    from backend.app.services.resume_generation import evidence_inventory
    from backend.tests.test_resume_versions_api import _profile, _resume, _user, JOB_DESCRIPTION

    user=_user(); _profile(user); resume_id=_resume(user)
    payload=ResumeDraftRequest.model_validate({
        'source_resume_id':resume_id,
        'job_description':JOB_DESCRIPTION,
        'confirmed_facts':[
            {'text':'No verified Docker experience','section':'Skills','confirmed':True,'candidate_status':'missing'},
            {'text':'PostgreSQL: Built a synthetic inventory service using PostgreSQL queries.',
             'section':'Skills','confirmed':True,'candidate_status':'has_skill',
             'supporting_quotes':['Built a synthetic inventory service using PostgreSQL queries.']},
        ],
    })
    with SessionLocal() as db:
        draft=_preview_inputs(db,user,payload)[3]
    texts=[item['text'] for section in draft['sections'] for item in section['items']]
    assert 'No verified Docker experience' not in texts
    assert 'PostgreSQL: Built a synthetic inventory service using PostgreSQL queries.' in texts
    assert any(fact['candidate_status']=='missing' for fact in draft['confirmed_facts'])
    evidence=evidence_inventory(draft['sections'])
    assert all('Docker' not in item['text'] for item in evidence)
    assert any('PostgreSQL' in item['text'] for item in evidence)


def test_semantic_classification_uses_only_matching_evidence_and_candidate_status(monkeypatch):
    class Requirement:
        def __init__(self,name,excerpt):
            self.name=name;self.excerpt=excerpt;self.category='technology';self.importance='required'
    class Result:
        requirements=[Requirement('PostgreSQL','PostgreSQL required'),Requirement('Docker','Docker required')]
    monkeypatch.setattr('backend.app.services.resume_generation.structured_completion',lambda *args:(Result(),'synthetic'))
    report=requirements_service.analyze_semantic_requirements(
        'PostgreSQL required. Docker required.',{},
        evidence_sections=[{'items':[{'text':'Currently learning PostgreSQL','support_status':'user_confirmed'}]}],
        confirmed_facts=[{'text':'Currently learning PostgreSQL','candidate_status':'currently_learning'}],
    )
    rows={row['name']:row for row in report['semantic_requirements']}
    assert rows['PostgreSQL']['status']=='currently_learning'
    assert rows['Docker']['status']=='requires_confirmation'


def test_supported_opportunity_and_empty_requirements():
    report = analyze_requirements('Python preferred', 'Python', sections('Python'), sections('SQL'))
    assert report['requirements'][0]['status'] == 'supported_not_mentioned'
    assert analyze_requirements('', '', [], [])['current_coverage']['percent'] is None


def _mock_semantic_extraction(monkeypatch):
    monkeypatch.setattr(
        requirements_service, 'analyze_semantic_requirements',
        lambda description, report, **kwargs: {
            **report, 'semantic_status':'unavailable', 'semantic_requirements':[],
        },
    )


def test_requirement_api_is_owner_scoped_and_rejects_unsupported_content(monkeypatch):
    _mock_semantic_extraction(monkeypatch)
    owner = _user(); other = _user(); _profile(owner); resume_id = _resume(owner)
    payload = {'source_resume_id':resume_id, 'job_description':JOB_DESCRIPTION}
    assert client.post('/resume-versions/requirements', headers=_headers(other), json=payload).status_code == 404
    response = client.post('/resume-versions/requirements', headers=_headers(owner), json=payload)
    assert response.status_code == 200, response.text
    assert response.headers['cache-control'] == 'no-store'
    payload['sections'] = [{'heading':'Skills','items':[{'text':'Invented Kubernetes certification'}]}]
    assert client.post('/resume-versions/requirements', headers=_headers(owner), json=payload).status_code == 422


def test_hidden_content_does_not_inflate_visible_coverage(monkeypatch):
    _mock_semantic_extraction(monkeypatch)
    owner = _user(); _profile(owner); resume_id = _resume(owner)
    payload = {'source_resume_id':resume_id,'job_description':'Python is required for this backend developer position.'}
    before = client.post('/resume-versions/requirements',headers=_headers(owner),json=payload).json()
    from backend.tests.test_resume_versions_api import _preview
    headings = [section['heading'] for section in _preview(owner,resume_id).json()['sections']]
    payload['design'] = {'hidden_sections':headings}
    after = client.post('/resume-versions/requirements',headers=_headers(owner),json=payload).json()
    assert before['current_coverage']['matched'] > 0
    assert after['current_coverage']['matched'] == 0
