"""API tests for the Candidate Profile router (Stage 2, PR 2A).

These build a *minimal* FastAPI app that mounts only the profile router.
Importing ``backend.app.main`` would pull in the resume/matching routers
and therefore spaCy / SentenceTransformer / FAISS, which the scoped suite
must never require. JWT auth is exercised by minting tokens directly for
users seeded into the temporary SQLite database.

PR 2A scope only: options, the parent profile (GET/PUT /profile/me),
preferences (GET/PUT), and POST/PATCH/DELETE for education, experience,
projects and certifications. Collections are read via GET /profile/me.
Skill routes are PR 2B and are asserted absent here.
"""

import time
import uuid
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.profile import router as profile_router
from backend.app.database.connection import SessionLocal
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
        session.expunge(user)
        return user
    finally:
        session.close()


def _auth(user: User) -> dict:
    token = create_access_token(user_id=user.id, email=user.email)
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------
# Options + parent profile
# ---------------------------------------------------------------------

def test_profile_requires_authentication(client):
    assert client.get("/profile/me").status_code == 401


def test_options_returns_vocabularies_and_limits(client):
    user = _seed_user()
    r = client.get("/profile/options", headers=_auth(user))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["domains"] == [
        "technology", "finance", "sales", "marketing", "hr", "operations",
        "education", "healthcare", "design", "customer_support", "other",
    ]
    assert body["work_modes"] == ["onsite", "hybrid", "remote"]
    assert "entry" in body["experience_levels"]
    assert "full_time" in body["employment_types"]
    assert body["skill_categories"] == ["technical", "soft", "domain"]
    assert body["skill_proficiencies"] == [
        "beginner", "intermediate", "advanced", "expert",
    ]
    limits = body["limits"]
    assert limits["max_education"] == 20
    assert limits["max_experience"] == 30
    assert limits["max_projects"] == 30
    assert limits["max_certifications"] == 30
    assert limits["max_preferred_roles"] == 10
    assert limits["url_max"] == 500


def test_get_profile_404_when_absent(client):
    user = _seed_user()
    r = client.get("/profile/me", headers=_auth(user))
    assert r.status_code == 404
    assert r.json()["detail"] == "Profile not found."


def test_put_me_creates_and_returns_profile(client):
    user = _seed_user()
    r = client.put(
        "/profile/me",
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


# ---------------------------------------------------------------------
# Completeness (embedded in ProfileOut; dedicated route removed)
# ---------------------------------------------------------------------

def test_empty_me_is_zero_completeness_with_all_sections_missing(client):
    user = _seed_user()
    client.put("/profile/me", headers=_auth(user), json={})
    r = client.get("/profile/me", headers=_auth(user))
    assert r.status_code == 200
    comp = r.json()["completeness"]
    assert comp["percent"] == 0
    assert set(comp["missing_sections"]) == {
        "basics", "preferences", "experience", "education",
        "skills", "projects", "certifications",
    }


def test_completeness_route_removed_but_embedded(client):
    user = _seed_user()
    client.put("/profile/me", headers=_auth(user), json={"headline": "X"})
    # The dedicated /profile/completeness endpoint is not part of PR 2A.
    assert client.get("/profile/completeness", headers=_auth(user)).status_code == 404
    # Completeness is still available, embedded in the profile body.
    assert "completeness" in client.get("/profile/me", headers=_auth(user)).json()


def test_full_profile_scores_68_in_2a(client):
    """Achievable maximum before PR 2B adds skills (declared ceiling is 83)."""

    user = _seed_user()
    h = _auth(user)

    assert client.put(
        "/profile/me",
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
        "/profile/me/preferences",
        headers=h,
        json={
            "preferred_domains": ["technology"],
            "preferred_roles": ["Backend Engineer"],
            "preferred_work_modes": ["remote"],
            "career_goals": "Grow into staff engineering.",
        },
    ).status_code == 200

    assert client.post(
        "/profile/me/experience",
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
        "/profile/me/education",
        headers=h,
        json={"institution": "NIT", "degree": "B.Tech"},
    ).status_code == 201

    assert client.post(
        "/profile/me/projects", headers=h, json={"name": "ResumeMatch"}
    ).status_code == 201

    assert client.post(
        "/profile/me/certifications", headers=h, json={"name": "AWS CCP"}
    ).status_code == 201

    comp = client.get("/profile/me", headers=h).json()["completeness"]
    # 20 basics + 10 preferences + 15 experience + 12 education
    # + 8 projects + 3 certifications = 68; skills (15) is PR 2B.
    assert comp["percent"] == 68
    assert comp["missing_sections"] == ["skills"]


# ---------------------------------------------------------------------
# Preferences round-trip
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
    r = client.put("/profile/me/preferences", headers=h, json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["preferred_domains"] == ["technology", "finance"]
    assert body["open_to_relocation"] is True
    assert body["preferred_locations"][0]["city"] == "Rohtak"
    assert body["preferred_work_modes"] == ["remote", "hybrid"]

    # GET /profile/me/preferences returns the existing ProfileOut model.
    got = client.get("/profile/me/preferences", headers=h)
    assert got.status_code == 200
    assert got.json()["preferred_roles"] == ["Backend Engineer"]


def test_reads_require_a_profile(client):
    user = _seed_user()
    h = _auth(user)
    assert client.get("/profile/me", headers=h).status_code == 404
    assert client.get("/profile/me/preferences", headers=h).status_code == 404


# ---------------------------------------------------------------------
# Education CRUD (read via GET /profile/me)
# ---------------------------------------------------------------------

def test_education_crud(client):
    user = _seed_user()
    h = _auth(user)

    created = client.post(
        "/profile/me/education",
        headers=h,
        json={"institution": "NIT", "degree": "B.Tech", "grade": "9.0"},
    )
    assert created.status_code == 201
    edu_id = created.json()["id"]
    assert created.json()["institution"] == "NIT"

    # Read back through the parent profile.
    edu = client.get("/profile/me", headers=h).json()["education"]
    assert [e["id"] for e in edu] == [edu_id]
    assert edu[0]["grade"] == "9.0"

    patched = client.patch(
        f"/profile/me/education/{edu_id}", headers=h, json={"grade": "9.2"}
    )
    assert patched.status_code == 200
    assert patched.json()["grade"] == "9.2"

    assert client.delete(
        f"/profile/me/education/{edu_id}", headers=h
    ).status_code == 204
    assert client.get("/profile/me", headers=h).json()["education"] == []


def test_education_validation_422(client):
    user = _seed_user()
    h = _auth(user)
    assert client.post(
        "/profile/me/education", headers=h, json={"degree": "B.Tech"}
    ).status_code == 422
    assert client.post(
        "/profile/me/education",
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

    edu_id = client.post(
        "/profile/me/education", headers=owner_h, json={"institution": "NIT"}
    ).json()["id"]

    # (a) caller has no profile -> 404 "Not found."
    no_profile = client.patch(
        f"/profile/me/education/{edu_id}", headers=other_h, json={"grade": "x"}
    )
    assert no_profile.status_code == 404
    assert no_profile.json()["detail"] == "Not found."

    # (b) id does not exist -> 404 "Not found."
    missing = client.patch(
        "/profile/me/education/999999", headers=owner_h, json={"grade": "x"}
    )
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Not found."

    # (c) foreign-owned item (other now has a profile, still not the owner)
    client.post(
        "/profile/me/education", headers=other_h, json={"institution": "Other Uni"}
    )
    foreign = client.patch(
        f"/profile/me/education/{edu_id}", headers=other_h, json={"grade": "x"}
    )
    assert foreign.status_code == 404
    assert foreign.json()["detail"] == "Not found."

    # (d) already-deleted item
    client.delete(f"/profile/me/education/{edu_id}", headers=owner_h)
    deleted = client.patch(
        f"/profile/me/education/{edu_id}", headers=owner_h, json={"grade": "x"}
    )
    assert deleted.status_code == 404
    assert deleted.json()["detail"] == "Not found."

    # All four responses are byte-for-byte identical.
    assert no_profile.json() == missing.json() == foreign.json() == deleted.json()

    # DELETE uses the same uniform 404.
    assert client.delete(
        "/profile/me/education/999999", headers=owner_h
    ).status_code == 404


# ---------------------------------------------------------------------
# Skills are PR 2B: assert the routes are absent in PR 2A
# ---------------------------------------------------------------------

def test_skill_routes_absent_in_2a(client):
    user = _seed_user()
    h = _auth(user)
    client.put("/profile/me", headers=h, json={"headline": "X"})
    assert client.post("/profile/me/skills", headers=h, json={"name": "Python"}).status_code == 404
    assert client.get("/profile/me/skills", headers=h).status_code == 404
    assert client.get("/profile/me/skill-suggestions", headers=h).status_code == 404


# ---------------------------------------------------------------------
# Review-driven corrections: collection caps, no-store, updated_at
# ---------------------------------------------------------------------

def test_education_collection_cap(client):
    user = _seed_user()
    h = _auth(user)
    for i in range(20):
        r = client.post(
            "/profile/me/education", headers=h, json={"institution": f"Uni {i}"}
        )
        assert r.status_code == 201, r.text
    over = client.post(
        "/profile/me/education", headers=h, json={"institution": "One too many"}
    )
    assert over.status_code == 400
    assert over.json()["detail"] == "You can save at most 20 education entries."


def test_certifications_collection_cap(client):
    user = _seed_user()
    h = _auth(user)
    for i in range(30):
        r = client.post(
            "/profile/me/certifications", headers=h, json={"name": f"Cert {i}"}
        )
        assert r.status_code == 201, r.text
    over = client.post(
        "/profile/me/certifications", headers=h, json={"name": "Extra"}
    )
    assert over.status_code == 400
    assert over.json()["detail"] == "You can save at most 30 certifications entries."


def test_experience_patch_is_current_clears_end_date(client):
    user = _seed_user()
    h = _auth(user)
    exp = client.post(
        "/profile/me/experience",
        headers=h,
        json={
            "employment_type": "full_time",
            "company": "Acme",
            "title": "Engineer",
            "start_date": "2020-01-01",
            "end_date": "2021-01-01",
            "is_current": False,
        },
    ).json()
    assert exp["end_date"] == "2021-01-01"
    assert exp["is_current"] is False

    patched = client.patch(
        f"/profile/me/experience/{exp['id']}", headers=h, json={"is_current": True}
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["is_current"] is True
    # Setting is_current clears the stored end_date via the merge rule.
    assert body["end_date"] is None


def test_put_preferences_replaces_omitted_lists(client):
    user = _seed_user()
    h = _auth(user)
    client.put(
        "/profile/me/preferences",
        headers=h,
        json={
            "preferred_domains": ["technology", "finance"],
            "preferred_roles": ["Backend Engineer"],
            "preferred_work_modes": ["remote"],
            "open_to_relocation": True,
        },
    )
    # Replace with a minimal body: omitted lists must be cleared (PUT semantics).
    r = client.put("/profile/me/preferences", headers=h, json={"career_goals": "Focus."})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["preferred_domains"] == []
    assert body["preferred_roles"] == []
    assert body["preferred_work_modes"] == []
    assert body["preferred_locations"] == []
    assert body["open_to_relocation"] is False
    assert body["career_goals"] == "Focus."


def test_cache_control_no_store(client):
    user = _seed_user()
    h = _auth(user)
    client.put("/profile/me", headers=h, json={"headline": "X"})
    me = client.get("/profile/me", headers=h)
    assert me.status_code == 200
    assert me.headers["cache-control"] == "no-store"
    prefs = client.get("/profile/me/preferences", headers=h)
    assert prefs.status_code == 200
    assert prefs.headers["cache-control"] == "no-store"


def test_updated_at_changes_on_child_writes(client):
    user = _seed_user()
    h = _auth(user)
    client.put("/profile/me", headers=h, json={"headline": "X"})

    def _updated() -> datetime:
        raw = client.get("/profile/me", headers=h).json()["updated_at"]
        return datetime.fromisoformat(raw)

    t0 = _updated()
    time.sleep(0.05)
    edu = client.post(
        "/profile/me/education", headers=h, json={"institution": "NIT"}
    ).json()
    t1 = _updated()
    assert t1 > t0  # create bumps the parent timestamp

    time.sleep(0.05)
    client.patch(
        f"/profile/me/education/{edu['id']}", headers=h, json={"grade": "9.0"}
    )
    t2 = _updated()
    assert t2 > t1  # patch bumps it

    time.sleep(0.05)
    client.delete(f"/profile/me/education/{edu['id']}", headers=h)
    t3 = _updated()
    assert t3 > t2  # delete bumps it
