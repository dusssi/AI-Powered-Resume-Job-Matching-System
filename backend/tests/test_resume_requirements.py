from backend.app.services.resume_requirements import analyze_requirements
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


def test_supported_opportunity_and_empty_requirements():
    report = analyze_requirements('Python preferred', 'Python', sections('Python'), sections('SQL'))
    assert report['requirements'][0]['status'] == 'supported_not_mentioned'
    assert analyze_requirements('', '', [], [])['current_coverage']['percent'] is None


def test_requirement_api_is_owner_scoped_and_rejects_unsupported_content():
    owner = _user(); other = _user(); _profile(owner); resume_id = _resume(owner)
    payload = {'source_resume_id':resume_id, 'job_description':JOB_DESCRIPTION}
    assert client.post('/resume-versions/requirements', headers=_headers(other), json=payload).status_code == 404
    response = client.post('/resume-versions/requirements', headers=_headers(owner), json=payload)
    assert response.status_code == 200, response.text
    assert response.headers['cache-control'] == 'no-store'
    payload['sections'] = [{'heading':'Skills','items':[{'text':'Invented Kubernetes certification'}]}]
    assert client.post('/resume-versions/requirements', headers=_headers(owner), json=payload).status_code == 422


def test_hidden_content_does_not_inflate_visible_coverage():
    owner = _user(); _profile(owner); resume_id = _resume(owner)
    payload = {'source_resume_id':resume_id,'job_description':'Python is required for this backend developer position.'}
    before = client.post('/resume-versions/requirements',headers=_headers(owner),json=payload).json()
    from backend.tests.test_resume_versions_api import _preview
    headings = [section['heading'] for section in _preview(owner,resume_id).json()['sections']]
    payload['design'] = {'hidden_sections':headings}
    after = client.post('/resume-versions/requirements',headers=_headers(owner),json=payload).json()
    assert before['current_coverage']['matched'] > 0
    assert after['current_coverage']['matched'] == 0
