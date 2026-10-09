"""API tests for the Candidate Profile router (Stage 2, PR 2A).

These build a *minimal* FastAPI app that mounts only the profile router.
Importing ``backend.app.main`` would pull in the resume/matching routers
and therefore spaCy / SentenceTransformer / FAISS, which the scoped suite
must never require. JWT auth is exercised by minting tokens directly for
users seeded into the temporary SQLite database.
"""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.profile import router as profile_router
from backend.app.database.connection import SessionLocal
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.security import create_access_token


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(profile_router)
    return TestClient(app)


def _seed_user(name: str = "Test User") -> User:
    """Create and return a committed user in an isolated session.

    The session is closed before returning so no read transaction is held
    open against the file-based SQLite database while the TestClient's
    worker threads perform writes.
    """

    session = SessionLocal()
    try:
        user = User(
            name=name,
            email=f"user-{uuid.uuid4().hex}@example.test",
            password_hash="not-a-real-hash",
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        # Detach so attribute access works after close().
        session.expunge(user)
        return user
    finally:
        session.close()


def _auth(user: User) -> dict:
    token = create_access_token(user_id=user.id, email=user.email)
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------
# Auth + parent profile
# ---------------------------------------------------------------------

def test_profile_requires_authentication(client):
    assert client.get("/profile").status_code == 401


def test_get_profile_404_when_absent(client):
    user = _seed_user()
    r = client.get("/profile", headers=_auth(user))
    assert r.status_code == 404
    assert r.json()["detail"] == "Profile not found."


def test_put_basics_creates_and_returns_profile(client):
    user = _seed_user()
    r = client.put(
        "/profile/basics",
        headers=_auth(user),
        json={
            "headline": "Backend Engineer",
            "professional_summary": "I build APIs.",
            "current_city": "Rohtak",
            "current_country": "India",
            "phone": "+91 99999 88888",
            "experience_level": "mid",
            "total_experience_years": 4.5,
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["headline"] == "Backend Engineer"
    assert body["experience_level"] == "mid"
    assert body["total_experience_years"] == 4.5
    assert body["user_id"] == user.id
    assert "completeness" in body


def test_empty_basics_is_zero_completeness_with_all_sections_missing(client):
    user = _seed_user()
    client.put("/profile/basics", headers=_auth(user), json={})
    r = client.get("/profile", headers=_auth(user))
    assert r.status_code == 200
    comp = r.json()["completeness"]
    assert comp["percent"] == 0
    assert set(comp["missing_sections"]) == {
        "basics",
        "preferences",
        "experience",
        "education",
        "skills",
        "projects",
        "certifications",
    }


def test_completeness_endpoint_matches_profile(client):
    user = _seed_user()
    client.put(
        "/profile/basics",
        headers=_auth(user),
        json={"headline": "X", "experience_level": "entry"},
    )
    r = client.get("/profile/completeness", headers=_auth(user))
    assert r.status_code == 200
    assert r.json()["percent"] < 83
    assert "skills" in r.json()["missing_sections"]


def test_full_profile_scores_the_83_ceiling(client):
    user = _seed_user()
    h = _auth(user)

    assert client.put(
        "/profile/basics",
        headers=h,
        json={
            "headline": "Full Stack Dev",
            "professional_summary": "Summary.",
            "current_city": "Rohtak",
            "current_country": "India",
            "phone": "+91 90000 00000",
            "experience_level": "senior",
            "total_experience_years": 6,
        },
    ).status_code == 200

    assert client.put(
        "/profile/preferences",
        headers=h,
        json={
            "preferred_domains": ["technology"],
            "preferred_roles": ["Backend Engineer"],
            "preferred_work_modes": ["remote"],
            "career_goals": "Grow into staff engineering.",
        },
    ).status_code == 200

    assert client.post(
        "/profile/experience",
        headers=h,
        json={
            "employment_type": "full_time",
            "company": "Acme",
            "title": "Engineer",
            "start_date": "2020-01-01",
            "is_current": True,
        },
    ).status_code == 201

    assert client.post(
        "/profile/education",
        headers=h,
        json={"institution": "NIT", "degree": "B.Tech", "is_ongoing": False},
    ).status_code == 201

    for name in ["python", "sql", "docker", "fastapi", "postgres"]:
        assert client.post(
            "/profile/skills", headers=h, json={"name": name}
        ).status_code == 201

    assert client.post(
        "/profile/projects", headers=h, json={"name": "ResumeMatch"}
    ).status_code == 201

    assert client.post(
        "/profile/certifications",
        headers=h,
        json={"name": "AWS CCP"},
    ).status_code == 201

    r = client.get("/profile/completeness", headers=h)
    assert r.status_code == 200
    body = r.json()
    # Temporary, documented ceiling: a fully complete profile is 83%, not 100%.
    assert body["percent"] == 83
    assert body["missing_sections"] == []


# ---------------------------------------------------------------------
# Education CRUD + uniform 404
# ---------------------------------------------------------------------

def test_education_crud(client):
    user = _seed_user()
    h = _auth(user)

    created = client.post(
        "/profile/education",
        headers=h,
        json={"institution": "NIT", "degree": "B.Tech", "grade": "9.0"},
    )
    assert created.status_code == 201
    edu = created.json()
    assert edu["institution"] == "NIT"

    assert client.get("/profile/education", headers=h).json() == [edu]

    patched = client.patch(
        f"/profile/education/{edu['id']}", headers=h, json={"grade": "9.2"}
    )
    assert patched.status_code == 200
    assert patched.json()["grade"] == "9.2"

    assert client.get(
        f"/profile/education/{edu['id']}", headers=h
    ).json()["grade"] == "9.2"

    assert client.delete(
        f"/profile/education/{edu['id']}", headers=h
    ).status_code == 204
    assert client.get("/profile/education", headers=h).json() == []


def test_education_validation_422(client):
    user = _seed_user()
    h = _auth(user)
    # institution is required.
    assert client.post(
        "/profile/education", headers=h, json={"degree": "B.Tech"}
    ).status_code == 422
    # end_date before start_date is rejected.
    assert client.post(
        "/profile/education",
        headers=h,
        json={
            "institution": "NIT",
            "start_date": "2022-01-01",
            "end_date": "2020-01-01",
        },
    ).status_code == 422


def test_uniform_404_for_item_operations(client):
    """Missing / already-deleted / foreign / no-profile all return one 404."""

    owner = _seed_user("Owner")
    other = _seed_user("Other")
    owner_h = _auth(owner)
    other_h = _auth(other)

    # Owner creates an education item (this also creates owner's profile).
    edu = client.post(
        "/profile/education",
        headers=owner_h,
        json={"institution": "NIT"},
    ).json()
    edu_id = edu["id"]

    # (a) caller has no profile -> 404 "Not found."
    no_profile = client.patch(
        f"/profile/education/{edu_id}", headers=other_h, json={"grade": "x"}
    )
    assert no_profile.status_code == 404
    assert no_profile.json()["detail"] == "Not found."

    # (b) id does not exist -> 404 "Not found."
    missing = client.patch(
        "/profile/education/999999", headers=owner_h, json={"grade": "x"}
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Not found."

    # (c) foreign-owned item (other now has a profile, still not the owner)
    client.post(
        "/profile/education", headers=other_h, json={"institution": "Other Uni"}
    )
    foreign = client.patch(
        f"/profile/education/{edu_id}", headers=other_h, json={"grade": "x"}
    )
    assert foreign.status_code == 404
    assert foreign.json()["detail"] == "Not found."

    # (d) already-deleted item
    client.delete(f"/profile/education/{edu_id}", headers=owner_h)
    deleted = client.patch(
        f"/profile/education/{edu_id}", headers=owner_h, json={"grade": "x"}
    )
    assert deleted.status_code == 404
    assert deleted.json()["detail"] == "Not found."

    # All four responses are byte-for-byte identical.
    assert (
        no_profile.json() == missing.json() == foreign.json() == deleted.json()
    )

    # DELETE uses the same uniform 404.
    assert client.delete(
        "/profile/education/999999", headers=owner_h
    ).status_code == 404


def test_list_endpoints_require_a_profile(client):
    user = _seed_user()
    r = client.get("/profile/education", headers=_auth(user))
    assert r.status_code == 404
    assert r.json()["detail"] == "Profile not found."


# ---------------------------------------------------------------------
# Skills: uniqueness, provenance, suggestions
# ---------------------------------------------------------------------

def test_skill_duplicate_is_409(client):
    user = _seed_user()
    h = _auth(user)
    assert client.post(
        "/profile/skills", headers=h, json={"name": "Python"}
    ).status_code == 201
    # Same normalized name -> conflict.
    dup = client.post("/profile/skills", headers=h, json={"name": " python "})
    assert dup.status_code == 409


def test_skill_patch_rename_and_conflict(client):
    user = _seed_user()
    h = _auth(user)
    a = client.post("/profile/skills", headers=h, json={"name": "Python"}).json()
    b = client.post("/profile/skills", headers=h, json={"name": "SQL"}).json()

    renamed = client.patch(
        f"/profile/skills/{a['id']}", headers=h, json={"name": "Go"}
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Go"

    # Renaming onto an existing skill is a 409.
    clash = client.patch(
        f"/profile/skills/{a['id']}", headers=h, json={"name": "sql"}
    )
    assert clash.status_code == 409
    assert b["id"] != a["id"]


def test_confirm_skills_from_resume_is_owned_and_idempotent(client):
    user = _seed_user()
    h = _auth(user)

    session = SessionLocal()
    resume = Resume(
        user_id=user.id,
        filename="r.pdf",
        file_path="/tmp/r.pdf",
        extracted_text="text",
        skills=["Python", "Docker"],
    )
    session.add(resume)
    session.commit()
    session.refresh(resume)
    session.expunge(resume)
    session.close()

    created = client.post(
        "/profile/skills/from-resume",
        headers=h,
        json={"resume_id": resume.id, "skills": ["Python", "Docker"]},
    )
    assert created.status_code == 201
    names = sorted(s["name"] for s in created.json())
    assert names == ["Docker", "Python"]
    assert all(s["source"] == "resume_confirmed" for s in created.json())
    assert all(s["source_resume_id"] == resume.id for s in created.json())

    # Second call is idempotent: nothing new is created.
    again = client.post(
        "/profile/skills/from-resume",
        headers=h,
        json={"resume_id": resume.id, "skills": ["Python", "Docker"]},
    )
    assert again.status_code == 201
    assert again.json() == []

    # A resume the caller does not own -> 404.
    other = _seed_user("Other")
    assert client.post(
        "/profile/skills/from-resume",
        headers=_auth(other),
        json={"resume_id": resume.id, "skills": ["Kubernetes"]},
    ).status_code == 404


def test_skill_suggestions_exclude_profile_and_dedupe(client):
    user = _seed_user()
    h = _auth(user)

    session = SessionLocal()
    resume = Resume(
        user_id=user.id,
        filename="r.pdf",
        file_path="/tmp/r.pdf",
        extracted_text="text",
        skills=["Python", "SQL", "python"],
    )
    session.add(resume)
    session.commit()
    session.refresh(resume)
    session.expunge(resume)
    session.close()

    # Profile already has "python"; suggestions must exclude it and dedupe.
    client.post("/profile/skills", headers=h, json={"name": "python"})

    r = client.get("/profile/skills/suggestions", headers=h)
    assert r.status_code == 200
    suggestions = r.json()
    assert [s["name"] for s in suggestions] == ["SQL"]
    assert suggestions[0]["resume_id"] == resume.id
    assert suggestions[0]["source"] == "resume"


# ---------------------------------------------------------------------
# Preferences round-trip (nested JSON)
# ---------------------------------------------------------------------

def test_preferences_round_trip(client):
    user = _seed_user()
    h = _auth(user)
    payload = {
        "preferred_domains": ["technology", "finance"],
        "preferred_roles": ["Backend Engineer"],
        "preferred_locations": [
            {"city": "Rohtak", "country": "India"},
            {"city": "Bengaluru", "country": "India"},
        ],
        "preferred_work_modes": ["remote", "hybrid"],
        "open_to_relocation": True,
        "career_goals": "Staff engineer.",
    }
    r = client.put("/profile/preferences", headers=h, json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["preferred_domains"] == ["technology", "finance"]
    assert body["open_to_relocation"] is True
    assert body["preferred_locations"][0]["city"] == "Rohtak"
    assert body["preferred_work_modes"] == ["remote", "hybrid"]
