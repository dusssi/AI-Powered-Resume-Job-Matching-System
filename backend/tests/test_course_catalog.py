from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend.app.api.learning import router as catalog_router
from backend.app.api.learning_progress import router as progress_router
from backend.app.schemas.course_catalog import CatalogQuery
from backend.app.services.course_catalog import recommend
from backend.tests.test_learning_progress_api import _seed_user, _auth


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(catalog_router)
    app.include_router(progress_router)
    return TestClient(app)


def test_gap_ranking_does_not_claim_known_skill_missing():
    result = recommend(CatalogQuery(job_description="Python and AWS required", skills=["python"]), ["Python"])
    assert result["missing_skills"] == ["aws"]
    assert result["recommendations"][0]["missing_skills"] == ["aws"]
    assert "absent" in result["recommendations"][0]["relevance"]


def test_free_course_does_not_imply_free_certificate():
    rows = recommend(CatalogQuery(access_price="free", certificate_price="paid"))["recommendations"]
    assert [r["key"] for r in rows] == ["nptel-python"]


def test_duration_filter_excludes_unknown():
    rows = recommend(CatalogQuery(max_duration_minutes=300))["recommendations"]
    assert [r["key"] for r in rows] == ["kaggle-python"]


def test_catalog_authorization_and_resume_ownership(client):
    assert client.post("/learning/catalog", json={}).status_code == 401
    assert client.post("/learning/catalog", json={}, headers=_auth(_seed_user("recruiter"))).status_code == 403
    headers = _auth(_seed_user())
    assert client.post("/learning/catalog", json={"resume_id": 999999}, headers=headers).status_code == 404
    response = client.post("/learning/catalog", json={"skills": ["Python"]}, headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["recommendations"][0]["skills"] == ["python"]


def test_multiple_courses_progress_and_catalog_integrity(client):
    headers = _auth(_seed_user())
    payload = {"skill": "Python", "resource_key": "kaggle-python"}
    saved = client.post("/learning/items", headers=headers, json=payload)
    assert saved.status_code == 201, saved.text
    item = saved.json()
    assert client.patch(f"/learning/items/{item['id']}", headers=headers, json={"status": "completed"}).status_code == 200
    assert client.post("/learning/items", headers=headers, json=payload).json()["status"] == "completed"
    assert client.post("/learning/items", headers=headers, json={"skill": "Python", "resource_key": "cs50-python"}).status_code == 201
    assert client.get("/learning/items", headers=headers).json()["item_count"] == 2
    assert client.post("/learning/items", headers=headers, json={"skill": "AWS", "resource_key": "kaggle-python"}).status_code == 422
    assert client.post("/learning/items", headers=headers, json={**payload, "resource_url": "https://example.com"}).status_code == 422
    assert client.post("/learning/items", headers=headers, json={**payload, "resource_key": "invented"}).status_code == 404


def test_path_save_is_idempotent_and_private(client):
    headers = _auth(_seed_user())
    for _ in range(2):
        response = client.post("/learning/paths/python-developer/save", headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["item_count"] == 3
    assert client.get("/learning/items", headers=headers).json()["item_count"] == 3
    assert client.get("/learning/items", headers=_auth(_seed_user())).json()["item_count"] == 0


def test_owned_job_context_and_combined_filters(client):
    from backend.tests.test_copilot_discovery import _resume, _match
    owner, other = _seed_user(), _seed_user()
    resume_id = _resume(owner, skills=["SQL"])
    _match(owner, resume_id, "learning-job", hybrid=0.5, semantic=0.5, skill=0.5)
    payload = {"resume_id": resume_id, "external_job_id": "learning-job",
               "provider": "Kaggle Learn", "skill": "Python", "difficulty": "beginner",
               "certification_type": "completion", "certificate_price": "free", "access_price": "free"}
    response = client.post("/learning/catalog", headers=_auth(owner), json=payload)
    assert response.status_code == 200, response.text
    rows = response.json()["recommendations"]
    assert len(rows) == 1
    assert rows[0]["key"] == "kaggle-python"
    assert rows[0]["missing_skills"] == ["python"]
    assert client.post("/learning/catalog", headers=_auth(other), json=payload).status_code == 404
    payload["external_job_id"] = "not-owned"
    assert client.post("/learning/catalog", headers=_auth(owner), json=payload).status_code == 404
