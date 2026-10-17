"""API tests for the Candidate Profile skill endpoints (Stage 2, PR 2B).

Like ``test_profile_api.py`` these mount only the profile router on a
throwaway FastAPI app, so the suite never imports the ML stack. JWT auth
is real (tokens minted with the application's own encoder) and the
database is the temporary SQLite file configured by ``conftest.py``.

Covered behaviour: the seven approved routes, authentication, ownership
and the uniform 404, server-controlled provenance, duplicate detection
(409), the 100-skill cap, resume suggestions, explicit and atomic
from-resume confirmation, provenance reset on genuine renames, and the
source-resume deletion contract.
"""

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.api.profile import router as profile_router
from backend.app.database.connection import SessionLocal
from backend.app.models import (
    CandidateProfile,
    ProfileSkill,
    Resume,
    User,
)
from backend.app.services.security import create_access_token


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(profile_router)
    return TestClient(app)


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

def _seed_user(name: str = "Test User") -> User:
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


def _seed_resume(user: User, skills) -> Resume:
    session = SessionLocal()

    try:
        resume = Resume(
            user_id=user.id,
            filename="resume.pdf",
            file_path=f"/tmp/{uuid.uuid4().hex}.pdf",
            extracted_text="sample resume text",
            skills=skills,
        )
        session.add(resume)
        session.commit()
        session.refresh(resume)
        session.expunge(resume)
        return resume
    finally:
        session.close()


def _seed_skills(user: User, names) -> None:
    """Insert skills directly, creating the profile if needed."""

    session = SessionLocal()

    try:
        profile = session.scalar(
            select(CandidateProfile).where(
                CandidateProfile.user_id == user.id
            )
        )

        if profile is None:
            profile = CandidateProfile(user_id=user.id)
            session.add(profile)
            session.flush()

        for name in names:
            session.add(
                ProfileSkill(
                    profile_id=profile.id,
                    name=name,
                    category="technical",
                    source="candidate",
                )
            )

        session.commit()
    finally:
        session.close()


def _count_skills(user: User) -> int:
    session = SessionLocal()

    try:
        profile_id = session.scalar(
            select(CandidateProfile.id).where(
                CandidateProfile.user_id == user.id
            )
        )

        if profile_id is None:
            return 0

        return session.scalar(
            select(func.count())
            .select_from(ProfileSkill)
            .where(ProfileSkill.profile_id == profile_id)
        )
    finally:
        session.close()


def _delete_resume(resume_id: int) -> None:
    session = SessionLocal()

    try:
        resume = session.get(Resume, resume_id)
        session.delete(resume)
        session.commit()
    finally:
        session.close()


def _create_skill(client, headers, name="Python", **extra):
    response = client.post(
        "/profile/me/skills", headers=headers, json={"name": name, **extra}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _confirm(client, headers, resume_id, skills, **extra):
    return client.post(
        "/profile/me/skills/from-resume",
        headers=headers,
        json={"resume_id": resume_id, "skills": skills, **extra},
    )


# ---------------------------------------------------------------------
# Route contract
# ---------------------------------------------------------------------

EXPECTED_SKILL_OPERATIONS = {
    ("get", "/profile/me/skills"),
    ("post", "/profile/me/skills"),
    ("get", "/profile/me/skills/{item_id}"),
    ("patch", "/profile/me/skills/{item_id}"),
    ("delete", "/profile/me/skills/{item_id}"),
    ("get", "/profile/me/skill-suggestions"),
    ("post", "/profile/me/skills/from-resume"),
}


def test_skill_route_contract_is_exactly_seven_operations(client):
    spec = client.app.openapi()
    actual = {
        (method.lower(), path)
        for path, methods in spec["paths"].items()
        if path.startswith("/profile/me/skill")
        for method in methods
    }

    assert actual == EXPECTED_SKILL_OPERATIONS


@pytest.mark.parametrize(
    "method,path,kwargs",
    [
        ("get", "/profile/me/skills", {}),
        ("post", "/profile/me/skills", {"json": {"name": "Python"}}),
        ("get", "/profile/me/skills/1", {}),
        ("patch", "/profile/me/skills/1", {"json": {"proficiency": "expert"}}),
        ("delete", "/profile/me/skills/1", {}),
        (
            "get",
            "/profile/me/skill-suggestions",
            {"params": {"resume_id": 1}},
        ),
        (
            "post",
            "/profile/me/skills/from-resume",
            {"json": {"resume_id": 1, "skills": ["Python"]}},
        ),
    ],
)
def test_skill_endpoints_require_authentication(client, method, path, kwargs):
    assert getattr(client, method)(path, **kwargs).status_code == 401


# ---------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------

def test_create_list_get_update_delete_round_trip(client):
    user = _seed_user()
    headers = _auth(user)

    created = client.post(
        "/profile/me/skills",
        headers=headers,
        json={
            "name": "  Python  ",
            "category": "technical",
            "proficiency": "advanced",
        },
    )

    assert created.status_code == 201, created.text
    assert created.headers["cache-control"] == "no-store"
    body = created.json()
    skill_id = body["id"]

    assert body["name"] == "Python"
    assert body["category"] == "technical"
    assert body["proficiency"] == "advanced"
    assert body["source"] == "candidate"
    assert body["source_resume_id"] is None

    # POST auto-creates the profile, matching the PR 2A write contract.
    assert client.get("/profile/me", headers=headers).status_code == 200

    listed = client.get("/profile/me/skills", headers=headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [skill_id]
    assert listed.headers["cache-control"] == "no-store"

    fetched = client.get(f"/profile/me/skills/{skill_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json() == body

    patched = client.patch(
        f"/profile/me/skills/{skill_id}",
        headers=headers,
        json={
            "name": "Python 3",
            "category": "soft",
            "proficiency": "expert",
        },
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["name"] == "Python 3"
    assert patched.json()["category"] == "soft"
    assert patched.json()["proficiency"] == "expert"
    assert patched.json()["source"] == "candidate"

    deleted = client.delete(f"/profile/me/skills/{skill_id}", headers=headers)
    assert deleted.status_code == 204
    assert deleted.content == b""

    assert client.get(
        f"/profile/me/skills/{skill_id}", headers=headers
    ).status_code == 404
    assert client.get("/profile/me/skills", headers=headers).json() == []


def test_create_defaults_to_technical_without_proficiency(client):
    user = _seed_user()
    body = _create_skill(client, _auth(user), name="Empathy")

    assert body["category"] == "technical"
    assert body["proficiency"] is None


def test_list_is_ordered_by_id(client):
    user = _seed_user()
    headers = _auth(user)

    for name in ("Alpha", "Beta", "Gamma"):
        _create_skill(client, headers, name=name)

    names = [
        item["name"]
        for item in client.get("/profile/me/skills", headers=headers).json()
    ]
    assert names == ["Alpha", "Beta", "Gamma"]


def test_skill_request_validation(client):
    user = _seed_user()
    headers = _auth(user)

    assert client.post(
        "/profile/me/skills", headers=headers, json={"name": "x" * 81}
    ).status_code == 422
    assert client.post(
        "/profile/me/skills", headers=headers, json={"name": "   "}
    ).status_code == 422
    assert client.post(
        "/profile/me/skills",
        headers=headers,
        json={"name": "SQL", "category": "bogus"},
    ).status_code == 422

    skill_id = _create_skill(client, headers, name="SQL")["id"]

    assert client.patch(
        f"/profile/me/skills/{skill_id}", headers=headers, json={}
    ).status_code == 422
    assert client.patch(
        f"/profile/me/skills/{skill_id}",
        headers=headers,
        json={"name": None},
    ).status_code == 422


# ---------------------------------------------------------------------
# Duplicates (409)
# ---------------------------------------------------------------------

def test_duplicate_create_is_rejected_case_insensitively(client):
    user = _seed_user()
    headers = _auth(user)

    first = _create_skill(client, headers, name="Python")

    for duplicate in ("python", " python ", "PYTHON", "Ｐｙｔｈｏｎ"):
        response = client.post(
            "/profile/me/skills",
            headers=headers,
            json={"name": duplicate},
        )

        assert response.status_code == 409, duplicate
        assert response.json()["detail"] == (
            "This skill already exists in your profile."
        )

    listed = client.get("/profile/me/skills", headers=headers).json()
    assert [item["id"] for item in listed] == [first["id"]]


def test_punctuation_keeps_distinct_skills(client):
    user = _seed_user()
    headers = _auth(user)

    ids = {
        _create_skill(client, headers, name=name)["id"]
        for name in ("C", "C++", "C#", ".NET")
    }

    assert len(ids) == 4


def test_duplicate_rename_is_rejected_and_keeps_both_rows(client):
    user = _seed_user()
    headers = _auth(user)

    python = _create_skill(client, headers, name="Python")
    sql = _create_skill(client, headers, name="SQL")

    conflict = client.patch(
        f"/profile/me/skills/{sql['id']}",
        headers=headers,
        json={"name": "PYTHON"},
    )

    assert conflict.status_code == 409
    assert conflict.json()["detail"] == (
        "This skill already exists in your profile."
    )

    assert client.get(
        f"/profile/me/skills/{sql['id']}", headers=headers
    ).json()["name"] == "SQL"

    # A spelling-level edit of the same skill is not a conflict.
    renamed = client.patch(
        f"/profile/me/skills/{sql['id']}",
        headers=headers,
        json={"name": " sql "},
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "sql"

    listed = client.get("/profile/me/skills", headers=headers).json()
    assert [item["id"] for item in listed] == [python["id"], sql["id"]]


# ---------------------------------------------------------------------
# Server-controlled provenance
# ---------------------------------------------------------------------

@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Python", "source": "resume_confirmed"},
        {"name": "Python", "source_resume_id": 1},
    ],
)
def test_create_rejects_client_supplied_provenance(client, payload):
    user = _seed_user()
    response = client.post(
        "/profile/me/skills", headers=_auth(user), json=payload
    )
    assert response.status_code == 422


def test_patch_rejects_client_supplied_provenance(client):
    user = _seed_user()
    headers = _auth(user)
    skill_id = _create_skill(client, headers)["id"]

    for payload in (
        {"source": "resume_confirmed"},
        {"source_resume_id": 5},
    ):
        response = client.patch(
            f"/profile/me/skills/{skill_id}", headers=headers, json=payload
        )
        assert response.status_code == 422


def test_from_resume_rejects_client_supplied_provenance(client):
    user = _seed_user()
    resume = _seed_resume(user, ["Python"])

    response = client.post(
        "/profile/me/skills/from-resume",
        headers=_auth(user),
        json={
            "resume_id": resume.id,
            "skills": ["Python"],
            "source": "candidate",
        },
    )

    assert response.status_code == 422
    assert _count_skills(user) == 0


# ---------------------------------------------------------------------
# 100-skill cap
# ---------------------------------------------------------------------

def test_skill_cap_rejects_the_101st_skill(client):
    user = _seed_user()
    headers = _auth(user)
    _seed_skills(user, [f"Seed {i}" for i in range(100)])

    over = client.post(
        "/profile/me/skills", headers=headers, json={"name": "Overflow"}
    )

    assert over.status_code == 400
    assert over.json()["detail"] == (
        "You can save at most 100 skills entries."
    )
    assert _count_skills(user) == 100

    # Duplicate detection is reported before the cap.
    duplicate = client.post(
        "/profile/me/skills", headers=headers, json={"name": "Seed 1"}
    )
    assert duplicate.status_code == 409


# ---------------------------------------------------------------------
# Reads, uniform 404 and ownership
# ---------------------------------------------------------------------

def test_reads_require_a_profile_but_writes_create_one(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])

    assert client.get("/profile/me/skills", headers=headers).status_code == 404
    assert client.get(
        "/profile/me/skills", headers=headers
    ).json()["detail"] == "Profile not found."

    suggestions = client.get(
        "/profile/me/skill-suggestions",
        headers=headers,
        params={"resume_id": resume.id},
    )
    assert suggestions.status_code == 404
    assert suggestions.json()["detail"] == "Profile not found."

    for method, path, kwargs in (
        ("get", "/profile/me/skills/1", {}),
        ("patch", "/profile/me/skills/1", {"json": {"name": "X"}}),
        ("delete", "/profile/me/skills/1", {}),
    ):
        response = getattr(client, method)(path, headers=headers, **kwargs)
        assert response.status_code == 404
        assert response.json()["detail"] == "Not found."

    # Writes auto-create the profile, as in PR 2A.
    _create_skill(client, headers)
    assert client.get("/profile/me", headers=headers).status_code == 200


def test_second_writer_creates_profile_from_resume(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])

    response = _confirm(client, headers, resume.id, ["Python"])

    assert response.status_code == 200
    assert client.get("/profile/me", headers=headers).status_code == 200


def test_foreign_missing_and_deleted_skills_share_the_uniform_404(client):
    owner, other = _seed_user(), _seed_user()
    owner_h, other_h = _auth(owner), _auth(other)
    skill_id = _create_skill(client, owner_h)["id"]

    # (a) caller has no profile
    no_profile = client.get(
        "/profile/me/skills/999999", headers=other_h
    )

    # (b) foreign-owned skill (other now has a profile)
    client.put("/profile/me", headers=other_h, json={"headline": "X"})
    foreign = client.get(f"/profile/me/skills/{skill_id}", headers=other_h)

    # (c) missing id for the owner
    missing = client.get("/profile/me/skills/999999", headers=owner_h)

    # (d) already-deleted skill
    client.delete(f"/profile/me/skills/{skill_id}", headers=owner_h)
    deleted = client.get(f"/profile/me/skills/{skill_id}", headers=owner_h)

    for response in (no_profile, foreign, missing, deleted):
        assert response.status_code == 404
        assert response.json()["detail"] == "Not found."

    assert no_profile.json() == foreign.json() == missing.json() == deleted.json()

    # PATCH/DELETE use the same uniform 404.
    for method, kwargs in (
        ("patch", {"json": {"name": "Hijacked"}}),
        ("delete", {}),
    ):
        response = getattr(client, method)(
            "/profile/me/skills/999999", headers=other_h, **kwargs
        )
        assert response.status_code == 404
        assert response.json()["detail"] == "Not found."


def test_foreign_patch_and_delete_do_not_touch_the_owners_skill(client):
    owner, other = _seed_user(), _seed_user()
    owner_h, other_h = _auth(owner), _auth(other)
    client.put("/profile/me", headers=other_h, json={"headline": "X"})
    skill_id = _create_skill(client, owner_h, name="Python")["id"]

    assert client.patch(
        f"/profile/me/skills/{skill_id}",
        headers=other_h,
        json={"name": "Stolen"},
    ).status_code == 404
    assert client.delete(
        f"/profile/me/skills/{skill_id}", headers=other_h
    ).status_code == 404

    owner_view = client.get(
        f"/profile/me/skills/{skill_id}", headers=owner_h
    )
    assert owner_view.status_code == 200
    assert owner_view.json()["name"] == "Python"
    assert client.get("/profile/me/skills", headers=other_h).json() == []


# ---------------------------------------------------------------------
# Suggestions
# ---------------------------------------------------------------------

def test_suggestions_return_unconfirmed_resume_skills_only(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(
        user,
        ["Python", "SQL", " python ", "Docker", None, ""],
    )

    client.put("/profile/me", headers=headers, json={"headline": "X"})
    _create_skill(client, headers, name="sql")

    response = client.get(
        "/profile/me/skill-suggestions",
        headers=headers,
        params={"resume_id": resume.id},
    )

    assert response.status_code == 200, response.text
    assert response.json() == [
        {
            "name": "Python",
            "category": "technical",
            "source": "resume",
            "resume_id": resume.id,
        },
        {
            "name": "Docker",
            "category": "technical",
            "source": "resume",
            "resume_id": resume.id,
        },
    ]

    # Suggestions are read-only: only the manually created skill exists.
    assert _count_skills(user) == 1


def test_suggestions_shrink_after_confirmation(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python", "Docker"])

    client.put("/profile/me", headers=headers, json={"headline": "X"})
    _confirm(client, headers, resume.id, ["Python"])

    names = [
        item["name"]
        for item in client.get(
            "/profile/me/skill-suggestions",
            headers=headers,
            params={"resume_id": resume.id},
        ).json()
    ]

    assert names == ["Docker"]


def test_suggestions_for_resume_without_skills_are_empty(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, None)

    client.put("/profile/me", headers=headers, json={"headline": "X"})

    response = client.get(
        "/profile/me/skill-suggestions",
        headers=headers,
        params={"resume_id": resume.id},
    )

    assert response.status_code == 200
    assert response.json() == []


def test_suggestions_require_an_owned_resume(client):
    owner, other = _seed_user(), _seed_user()
    owner_h, other_h = _auth(owner), _auth(other)
    resume = _seed_resume(owner, ["Python"])

    client.put("/profile/me", headers=other_h, json={"headline": "X"})

    foreign = client.get(
        "/profile/me/skill-suggestions",
        headers=other_h,
        params={"resume_id": resume.id},
    )
    missing = client.get(
        "/profile/me/skill-suggestions",
        headers=other_h,
        params={"resume_id": 999999},
    )

    for response in (foreign, missing):
        assert response.status_code == 404
        assert response.json()["detail"] == "Resume not found."

    assert foreign.json() == missing.json()


def test_suggestions_require_a_valid_resume_id(client):
    user = _seed_user()
    headers = _auth(user)
    client.put("/profile/me", headers=headers, json={"headline": "X"})

    assert client.get(
        "/profile/me/skill-suggestions", headers=headers
    ).status_code == 422
    assert client.get(
        "/profile/me/skill-suggestions",
        headers=headers,
        params={"resume_id": 0},
    ).status_code == 422
    assert client.get(
        "/profile/me/skill-suggestions",
        headers=headers,
        params={"resume_id": "abc"},
    ).status_code == 422


# ---------------------------------------------------------------------
# From-resume confirmation
# ---------------------------------------------------------------------

def test_from_resume_confirms_selected_skills_with_provenance(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python", "SQL", "Docker"])

    response = _confirm(
        client, headers, resume.id, ["python", "Docker"], category="technical"
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert [item["name"] for item in body] == ["python", "Docker"]

    for item in body:
        assert item["source"] == "resume_confirmed"
        assert item["source_resume_id"] == resume.id
        assert item["category"] == "technical"
        assert item["proficiency"] is None

    assert client.get("/profile/me", headers=headers).status_code == 200
    assert _count_skills(user) == 2


def test_from_resume_is_idempotent(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python", "SQL"])

    first = _confirm(client, headers, resume.id, ["Python", "SQL"])
    assert first.status_code == 200

    profile_before = client.get("/profile/me", headers=headers).json()
    second = _confirm(client, headers, resume.id, ["SQL", "Python"])

    assert second.status_code == 200
    # The response follows the request order, so compare the id sets.
    assert {item["id"] for item in second.json()} == {
        item["id"] for item in first.json()
    }
    assert _count_skills(user) == 2

    # A no-op confirmation must not touch the profile's updated_at.
    profile_after = client.get("/profile/me", headers=headers).json()
    assert profile_after["updated_at"] == profile_before["updated_at"]


def test_from_resume_leaves_existing_manual_skills_untouched(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python", "SQL"])
    manual = _create_skill(client, headers, name="Python", category="soft")

    response = _confirm(client, headers, resume.id, ["Python", "SQL"])

    assert response.status_code == 200
    by_name = {item["name"]: item for item in response.json()}

    assert by_name["Python"]["id"] == manual["id"]
    assert by_name["Python"]["source"] == "candidate"
    assert by_name["Python"]["category"] == "soft"
    assert by_name["SQL"]["source"] == "resume_confirmed"
    assert by_name["SQL"]["source_resume_id"] == resume.id
    assert _count_skills(user) == 2


def test_from_resume_rejects_skills_not_on_the_resume_atomically(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])

    response = _confirm(
        client, headers, resume.id, ["Python", "Kubernetes"]
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "One or more selected skills are not present "
        "in the selected resume."
    )

    # Nothing was written and no profile was created.
    assert _count_skills(user) == 0
    assert client.get("/profile/me", headers=headers).status_code == 404


def test_from_resume_does_not_partially_write_a_batch(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python", "SQL"])

    response = _confirm(
        client, headers, resume.id, ["Python", "SQL", "Kubernetes"]
    )

    assert response.status_code == 400
    assert _count_skills(user) == 0


def test_from_resume_can_fill_exactly_to_the_cap(client):
    user = _seed_user()
    headers = _auth(user)
    _seed_skills(user, [f"Seed {i}" for i in range(98)])
    resume = _seed_resume(user, ["New A", "New B"])

    response = _confirm(client, headers, resume.id, ["New A", "New B"])

    assert response.status_code == 200, response.text
    assert _count_skills(user) == 100


def test_from_resume_cap_breach_writes_nothing(client):
    user = _seed_user()
    headers = _auth(user)
    _seed_skills(user, [f"Seed {i}" for i in range(99)])
    resume = _seed_resume(user, ["New A", "New B"])

    response = _confirm(client, headers, resume.id, ["New A", "New B"])

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "You can save at most 100 skills entries."
    )
    assert _count_skills(user) == 99

    # The batch would still be offered as suggestions.
    names = [
        item["name"]
        for item in client.get(
            "/profile/me/skill-suggestions",
            headers=headers,
            params={"resume_id": resume.id},
        ).json()
    ]
    assert names == ["New A", "New B"]


def test_from_resume_requires_an_owned_resume(client):
    owner, other = _seed_user(), _seed_user()
    resume = _seed_resume(owner, ["Python"])

    for resume_id in (resume.id, 999999):
        response = _confirm(
            client, _auth(other), resume_id, ["Python"]
        )
        assert response.status_code == 404
        assert response.json()["detail"] == "Resume not found."

    assert _count_skills(other) == 0
    # Ownership is checked before any profile is auto-created.
    assert client.get("/profile/me", headers=_auth(other)).status_code == 404


def test_from_resume_validates_the_body(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])

    assert client.post(
        "/profile/me/skills/from-resume",
        headers=headers,
        json={"resume_id": resume.id, "skills": []},
    ).status_code == 422
    assert client.post(
        "/profile/me/skills/from-resume",
        headers=headers,
        json={"resume_id": 0, "skills": ["Python"]},
    ).status_code == 422
    assert client.post(
        "/profile/me/skills/from-resume",
        headers=headers,
        json={"skills": ["Python"]},
    ).status_code == 422


def test_from_resume_dedupes_repeated_request_names(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])

    response = _confirm(
        client, headers, resume.id, ["Python", " python ", "PYTHON"]
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert _count_skills(user) == 1


def test_from_resume_applies_the_requested_category(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Empathy", "Python"])

    response = _confirm(
        client, headers, resume.id, ["Empathy"], category="soft"
    )

    assert response.status_code == 200
    assert response.json()[0]["category"] == "soft"


# ---------------------------------------------------------------------
# Provenance reset on genuine renames
# ---------------------------------------------------------------------

def test_genuine_rename_resets_resume_provenance(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])
    skill = _confirm(client, headers, resume.id, ["Python"]).json()[0]

    response = client.patch(
        f"/profile/me/skills/{skill['id']}",
        headers=headers,
        json={"name": "Python 3"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Python 3"
    assert response.json()["source"] == "candidate"
    assert response.json()["source_resume_id"] is None


@pytest.mark.parametrize("new_name", ["PYTHON", " python ", "Ｐｙｔｈｏｎ"])
def test_cosmetic_rename_preserves_resume_provenance(client, new_name):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])
    skill = _confirm(client, headers, resume.id, ["Python"]).json()[0]

    response = client.patch(
        f"/profile/me/skills/{skill['id']}",
        headers=headers,
        json={"name": new_name},
    )

    assert response.status_code == 200, response.text
    assert response.json()["source"] == "resume_confirmed"
    assert response.json()["source_resume_id"] == resume.id


def test_category_and_proficiency_updates_preserve_provenance(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])
    skill = _confirm(client, headers, resume.id, ["Python"]).json()[0]

    response = client.patch(
        f"/profile/me/skills/{skill['id']}",
        headers=headers,
        json={"category": "soft", "proficiency": "expert"},
    )

    assert response.status_code == 200
    assert response.json()["source"] == "resume_confirmed"
    assert response.json()["source_resume_id"] == resume.id


def test_rename_conflict_does_not_reset_provenance(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python", "SQL"])
    _confirm(client, headers, resume.id, ["Python"])
    sql = _confirm(client, headers, resume.id, ["SQL"]).json()[0]

    response = client.patch(
        f"/profile/me/skills/{sql['id']}",
        headers=headers,
        json={"name": "Python"},
    )

    assert response.status_code == 409
    unchanged = client.get(
        f"/profile/me/skills/{sql['id']}", headers=headers
    ).json()
    assert unchanged["name"] == "SQL"
    assert unchanged["source"] == "resume_confirmed"
    assert unchanged["source_resume_id"] == resume.id


# ---------------------------------------------------------------------
# Source-resume deletion
# ---------------------------------------------------------------------

def test_deleting_the_source_resume_keeps_the_skill_and_nulls_the_reference(
    client,
):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])
    skill = _confirm(client, headers, resume.id, ["Python"]).json()[0]

    _delete_resume(resume.id)

    kept = client.get(f"/profile/me/skills/{skill['id']}", headers=headers)

    assert kept.status_code == 200
    assert kept.json()["name"] == "Python"
    assert kept.json()["source"] == "resume_confirmed"
    assert kept.json()["source_resume_id"] is None


def test_suggestions_404_after_the_resume_is_deleted(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])
    client.put("/profile/me", headers=headers, json={"headline": "X"})
    _delete_resume(resume.id)

    response = client.get(
        "/profile/me/skill-suggestions",
        headers=headers,
        params={"resume_id": resume.id},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume not found."


def test_rename_after_source_resume_deletion_resets_provenance(client):
    user = _seed_user()
    headers = _auth(user)
    resume = _seed_resume(user, ["Python"])
    skill = _confirm(client, headers, resume.id, ["Python"]).json()[0]

    _delete_resume(resume.id)

    response = client.patch(
        f"/profile/me/skills/{skill['id']}",
        headers=headers,
        json={"name": "Python 3"},
    )

    assert response.status_code == 200
    assert response.json()["source"] == "candidate"
    assert response.json()["source_resume_id"] is None


# ---------------------------------------------------------------------
# Interaction with the existing completeness score
# ---------------------------------------------------------------------

def test_full_profile_with_five_skills_reaches_the_83_ceiling(client):
    user = _seed_user()
    headers = _auth(user)

    client.put(
        "/profile/me",
        headers=headers,
        json={
            "headline": "Full Stack Dev",
            "professional_summary": "Summary.",
            "current_city": "Rohtak",
            "current_country": "India",
            "phone": "+91 90000 00000",
            "experience_level": "senior",
            "total_experience_years": 6,
        },
    )
    client.put(
        "/profile/me/preferences",
        headers=headers,
        json={
            "preferred_domains": ["technology"],
            "preferred_roles": ["Backend Engineer"],
            "preferred_work_modes": ["remote"],
            "career_goals": "Grow into staff engineering.",
        },
    )
    client.post(
        "/profile/me/experience",
        headers=headers,
        json={
            "employment_type": "full_time",
            "company": "Acme",
            "title": "Engineer",
            "start_date": "2020-01-01",
            "is_current": True,
        },
    )
    client.post(
        "/profile/me/education",
        headers=headers,
        json={"institution": "NIT", "degree": "B.Tech"},
    )
    client.post(
        "/profile/me/projects", headers=headers, json={"name": "ResumeMatch"}
    )
    client.post(
        "/profile/me/certifications", headers=headers, json={"name": "AWS CCP"}
    )

    for name in ("Python", "SQL", "Docker", "Git", "Linux"):
        _create_skill(client, headers, name=name)

    completeness = client.get("/profile/me", headers=headers).json()[
        "completeness"
    ]

    assert completeness["percent"] == 83
    assert completeness["missing_sections"] == []
