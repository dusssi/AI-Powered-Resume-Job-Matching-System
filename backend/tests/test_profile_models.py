import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable

from backend.app.database.connection import Base, engine
from backend.app.models import (
    CandidateProfile,
    Job,
    ProfileCertification,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
    ProfileSkill,
    Resume,
    User,
)
from backend.tests.process_helpers import python_subprocess_env

REPO_ROOT = Path(__file__).resolve().parents[2]

PROFILE_TABLES = {
    "candidate_profiles",
    "profile_education",
    "profile_experience",
    "profile_skills",
    "profile_projects",
    "profile_certifications",
}
CHILD_TABLES = PROFILE_TABLES - {"candidate_profiles"}


def _fk(table: str, column: str) -> dict:
    for fk in inspect(engine).get_foreign_keys(table):
        if fk["constrained_columns"] == [column]:
            return fk
    raise AssertionError(f"No FK on {table}.{column}")


def _profile_with_children(db, user, resume=None) -> CandidateProfile:
    profile = CandidateProfile(user_id=user.id, headline="Analyst")
    profile.education.append(ProfileEducation(institution="State University"))
    profile.experience.append(
        ProfileExperience(
            employment_type="internship",
            company="Acme",
            title="Intern",
            start_date=date(2024, 1, 1),
        )
    )
    profile.skills.append(
        ProfileSkill(
            name="Excel",
            category="technical",
            source="resume_confirmed" if resume else "candidate",
            source_resume_id=resume.id if resume else None,
        )
    )
    profile.projects.append(ProfileProject(name="Budget model", skills=["excel"]))
    profile.certifications.append(ProfileCertification(name="CFA Level 1"))
    db.add(profile)
    db.commit()
    return profile


def _count(db, table: str) -> int:
    return db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()


# --- metadata -------------------------------------------------------

def test_all_profile_tables_are_registered_and_created():
    assert PROFILE_TABLES <= set(Base.metadata.tables)
    assert PROFILE_TABLES <= set(inspect(engine).get_table_names())


def test_existing_tables_are_unchanged():
    expected = {
        # ``role`` was added for FR-02 (role-based access);
        # every pre-existing column is preserved.
        "users": {"id", "name", "email", "password_hash", "role", "created_at"},
        "resumes": {
            "id", "user_id", "filename", "file_path",
            "extracted_text", "skills", "uploaded_at",
        },
        "jobs": {
            "id", "title", "description", "required_skills", "created_at",
        },
    }

    for table, columns in expected.items():
        # Additive migrations may introduce new columns, but must preserve
        # every pre-existing column.
        assert columns <= set(Base.metadata.tables[table].columns.keys())

    # Models are untouched too: no relationship back to the profile.
    assert not hasattr(User, "profile")
    assert not hasattr(Resume, "profile_skills")
    assert Job.__tablename__ == "jobs"


def test_excluded_v1_fields_are_absent():
    columns = set(Base.metadata.tables["candidate_profiles"].columns.keys())

    assert not {c for c in columns if "salary" in c or "notice" in c}
    assert "phone" in columns
    assert Base.metadata.tables["candidate_profiles"].c.phone.nullable


def test_profile_user_id_is_unique_not_null_foreign_key():
    column = Base.metadata.tables["candidate_profiles"].c.user_id

    assert not column.nullable
    assert column.unique
    assert _fk("candidate_profiles", "user_id")["referred_table"] == "users"


@pytest.mark.parametrize("table", sorted(CHILD_TABLES))
def test_child_profile_fk_cascades(table):
    fk = _fk(table, "profile_id")

    assert fk["referred_table"] == "candidate_profiles"
    assert fk["options"].get("ondelete") == "CASCADE"


def test_source_resume_fk_is_set_null_and_nullable():
    fk = _fk("profile_skills", "source_resume_id")

    assert fk["referred_table"] == "resumes"
    assert fk["options"].get("ondelete") == "SET NULL"
    assert Base.metadata.tables["profile_skills"].c.source_resume_id.nullable


def test_ddl_compiles_for_postgresql_with_expected_actions():
    dialect = postgresql.dialect()
    ddl = "\n".join(
        str(CreateTable(Base.metadata.tables[name]).compile(dialect=dialect))
        for name in sorted(PROFILE_TABLES)
    )

    assert ddl.count("ON DELETE CASCADE") == 6  # user_id + 5 children
    assert "ON DELETE SET NULL" in ddl
    assert "UNIQUE (profile_id, normalized_name)" in ddl


def test_sqlite_foreign_keys_are_enforced(db):
    assert db.execute(text("PRAGMA foreign_keys")).scalar_one() == 1

    db.add(CandidateProfile(user_id=999_999))

    with pytest.raises(IntegrityError):
        db.commit()


# --- unique constraints ----------------------------------------------

def test_one_profile_per_user(db, user):
    db.add(CandidateProfile(user_id=user.id))
    db.commit()

    db.add(CandidateProfile(user_id=user.id))

    with pytest.raises(IntegrityError):
        db.commit()


def test_skill_names_are_normalized_automatically(db, user):
    profile = CandidateProfile(user_id=user.id)
    profile.skills.append(
        ProfileSkill(name="  Node.JS  ", category="technical")
    )
    db.add(profile)
    db.commit()

    assert profile.skills[0].name == "Node.JS"
    assert profile.skills[0].normalized_name == "node.js"


def test_explicit_inconsistent_normalized_name_is_overridden(db, user):
    profile = CandidateProfile(user_id=user.id)
    profile.skills.append(
        ProfileSkill(name="SQL", normalized_name="wrong", category="technical")
    )
    db.add(profile)
    db.commit()

    assert profile.skills[0].normalized_name == "sql"


def test_renaming_a_skill_updates_normalized_name(db, user):
    profile = CandidateProfile(user_id=user.id)
    skill = ProfileSkill(name="Java", category="technical")
    profile.skills.append(skill)
    db.add(profile)
    db.commit()

    skill.name = "  JavaScript "
    db.commit()

    assert skill.normalized_name == "javascript"


@pytest.mark.parametrize("duplicate", ["python", "PYTHON", "  Python  ", "\uff30\uff39\uff34\uff28\uff2f\uff2e"])
def test_duplicate_skill_in_same_profile_is_rejected(db, user, duplicate):
    profile = CandidateProfile(user_id=user.id)
    profile.skills.append(ProfileSkill(name="Python", category="technical"))
    db.add(profile)
    db.commit()

    db.add(ProfileSkill(profile_id=profile.id, name=duplicate, category="technical"))

    with pytest.raises(IntegrityError):
        db.commit()


def test_punctuated_skills_are_distinct(db, user):
    profile = CandidateProfile(user_id=user.id)
    for name in ("C", "C++", "C#", ".NET"):
        profile.skills.append(ProfileSkill(name=name, category="technical"))
    db.add(profile)
    db.commit()

    assert len({s.normalized_name for s in profile.skills}) == 4


def test_same_skill_allowed_in_different_profiles(db, make_user):
    for owner in (make_user(), make_user()):
        profile = CandidateProfile(user_id=owner.id)
        profile.skills.append(ProfileSkill(name="Negotiation", category="soft"))
        db.add(profile)

    db.commit()

    assert _count(db, "profile_skills") == 2


# --- defaults and relationships --------------------------------------

def test_defaults_and_children_ordering(db, user):
    profile = CandidateProfile(user_id=user.id)
    profile.education.append(ProfileEducation(institution="B", sort_order=2))
    profile.education.append(ProfileEducation(institution="A", sort_order=1))
    db.add(profile)
    db.commit()
    db.refresh(profile)

    assert profile.preferred_domains == []
    assert profile.preferred_roles == []
    assert profile.preferred_locations == []
    assert profile.preferred_work_modes == []
    assert profile.open_to_relocation is False
    assert profile.created_at is not None and profile.updated_at is not None
    assert [e.institution for e in profile.education] == ["A", "B"]
    assert profile.skills == [] and profile.projects == []


def test_json_preferences_round_trip(db, user):
    profile = CandidateProfile(
        user_id=user.id,
        preferred_domains=["finance", "sales"],
        preferred_locations=[{"city": "Pune", "country": "India"}],
    )
    db.add(profile)
    db.commit()
    db.expire_all()

    saved = db.scalar(select(CandidateProfile))

    assert saved.preferred_domains == ["finance", "sales"]
    assert saved.preferred_locations == [{"city": "Pune", "country": "India"}]


# --- cascades --------------------------------------------------------

def test_orm_delete_of_profile_cascades_to_all_children(db, user):
    profile = _profile_with_children(db, user)

    assert all(_count(db, t) == 1 for t in CHILD_TABLES)

    db.delete(profile)
    db.commit()

    assert _count(db, "candidate_profiles") == 0
    assert all(_count(db, t) == 0 for t in CHILD_TABLES)
    assert _count(db, "users") == 1


def test_database_level_delete_cascades_to_all_children(db, user):
    _profile_with_children(db, user)

    db.execute(text("DELETE FROM candidate_profiles"))
    db.commit()

    assert all(_count(db, t) == 0 for t in CHILD_TABLES)


def test_removing_child_from_collection_deletes_it(db, user):
    profile = _profile_with_children(db, user)

    profile.certifications.clear()
    db.commit()

    assert _count(db, "profile_certifications") == 0
    assert _count(db, "profile_education") == 1


def test_deleting_one_profile_leaves_other_profiles_untouched(db, make_user):
    first, second = make_user(), make_user()
    first_profile = _profile_with_children(db, first)
    _profile_with_children(db, second)

    db.delete(first_profile)
    db.commit()

    assert _count(db, "candidate_profiles") == 1
    assert all(_count(db, t) == 1 for t in CHILD_TABLES)


def test_deleting_a_user_cascades_to_profile_and_children(db, user):
    _profile_with_children(db, user)

    db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user.id})
    db.commit()

    assert _count(db, "candidate_profiles") == 0
    assert all(_count(db, t) == 0 for t in CHILD_TABLES)


# --- resume reference ------------------------------------------------

def test_deleting_source_resume_nulls_reference_and_keeps_skill(
    db, user, make_resume
):
    resume = make_resume(user)
    _profile_with_children(db, user, resume=resume)

    skill = db.scalar(select(ProfileSkill))
    assert skill.source_resume_id == resume.id
    assert skill.source == "resume_confirmed"

    db.delete(resume)
    db.commit()
    db.expire_all()

    skill = db.scalar(select(ProfileSkill))

    assert skill is not None
    assert skill.source_resume_id is None
    assert skill.source == "resume_confirmed"
    assert _count(db, "resumes") == 0


def test_skill_cannot_reference_missing_resume(db, user):
    profile = CandidateProfile(user_id=user.id)
    profile.skills.append(
        ProfileSkill(name="SQL", category="technical", source_resume_id=424242)
    )
    db.add(profile)

    with pytest.raises(IntegrityError):
        db.commit()


def test_resume_reference_is_optional(db, user):
    profile = CandidateProfile(user_id=user.id)
    profile.skills.append(ProfileSkill(name="Empathy", category="soft"))
    db.add(profile)
    db.commit()

    assert profile.skills[0].source_resume_id is None
    assert profile.skills[0].source == "candidate"


# --- import isolation ------------------------------------------------

def test_profile_modules_do_not_import_ml_libraries():
    code = (
        "import os, sys, tempfile;"
        "os.environ['DATABASE_URL']='sqlite:///'+tempfile.mkdtemp()+'/x.db';"
        "os.environ['JWT_SECRET_KEY']='x';"
        "import backend.app.models.profile, backend.app.schemas.profile;"
        "bad=[m for m in ('spacy','sentence_transformers','faiss','torch') "
        "if m in sys.modules];"
        "print(','.join(bad)); sys.exit(1 if bad else 0)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        env=python_subprocess_env(
            REPO_ROOT,
            overrides={
                "DATABASE_URL": "sqlite:///:memory:",
                "JWT_SECRET_KEY": "profile-import-test-secret-with-more-than-32-chars",
            },
        ),
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_schemas_import_without_database_configuration():
    code = (
        "import sys;"
        "import backend.app.schemas.profile;"
        "sys.exit(1 if 'backend.app.database.connection' in sys.modules else 0)"
    )
    env = python_subprocess_env(REPO_ROOT, unset=("DATABASE_URL",))
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        env=env,
    )

    assert result.returncode == 0, result.stdout + result.stderr
