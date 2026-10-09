from datetime import date

import pytest
from pydantic import ValidationError

from backend.app.schemas.profile import (
    CertificationIn,
    CertificationPatch,
    Domain,
    EducationIn,
    EducationPatch,
    ExperienceIn,
    ExperiencePatch,
    ExperienceLevel,
    PreferencesUpdate,
    ProfileBasicsUpdate,
    ProfileOut,
    ProjectIn,
    ProjectPatch,
    SkillFromResumeIn,
    SkillIn,
    SkillPatch,
    SkillSuggestionOut,
    WorkMode,
    merge_patch,
)
from backend.app.utils.text import normalize_skill_name

VALID_EXPERIENCE = dict(
    employment_type="full_time",
    company="Acme",
    title="Sales Executive",
    start_date="2022-01-01",
)


def errors(exc_info) -> str:
    return str(exc_info.value)


# --- shared normalizer -----------------------------------------------

def test_there_is_a_single_normalizer_implementation():
    import backend.app.models.profile as models
    import backend.app.schemas.profile as schemas

    assert models.normalize_skill_name is normalize_skill_name
    assert schemas.normalize_skill_name is normalize_skill_name


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("  Python ", "python"),
        ("Machine   Learning", "machine learning"),
        ("C++", "c++"),
        ("C#", "c#"),
        (".NET", ".net"),
        ("Node.JS", "node.js"),
        ("\uff30\uff59\uff54\uff48\uff4f\uff4e", "python"),
        ("Stra\u00dfe", "strasse"),
        ("Customer\tSupport\n", "customer support"),
    ],
)
def test_normalize_skill_name(raw, expected):
    assert normalize_skill_name(raw) == expected
    assert normalize_skill_name(expected) == expected  # idempotent


# --- unknown / ownership fields --------------------------------------

@pytest.mark.parametrize(
    "model,payload",
    [
        (ProfileBasicsUpdate, {}),
        (PreferencesUpdate, {}),
        (EducationIn, {"institution": "X"}),
        (ExperienceIn, VALID_EXPERIENCE),
        (SkillIn, {"name": "SQL"}),
        (ProjectIn, {"name": "P"}),
        (CertificationIn, {"name": "C"}),
        (SkillFromResumeIn, {"resume_id": 1, "skills": ["sql"]}),
    ],
)
@pytest.mark.parametrize(
    "forbidden",
    ["id", "user_id", "profile_id", "source", "source_resume_id", "bogus"],
)
def test_unknown_and_ownership_fields_are_rejected(model, payload, forbidden):
    model.model_validate(payload)  # baseline is valid

    with pytest.raises(ValidationError) as exc:
        model.model_validate({**payload, forbidden: 1})

    assert "extra_forbidden" in errors(exc)


@pytest.mark.parametrize(
    "model,payload",
    [
        (EducationPatch, {"institution": "X"}),
        (ExperiencePatch, {"title": "T"}),
        (SkillPatch, {"name": "SQL"}),
        (ProjectPatch, {"name": "P"}),
        (CertificationPatch, {"name": "C"}),
    ],
)
@pytest.mark.parametrize("forbidden", ["id", "user_id", "profile_id", "source"])
def test_patch_models_reject_ownership_fields(model, payload, forbidden):
    with pytest.raises(ValidationError) as exc:
        model.model_validate({**payload, forbidden: 1})

    assert "extra_forbidden" in errors(exc)


# --- text, urls, phone -----------------------------------------------

def test_text_is_cleaned_and_empty_becomes_none():
    data = ProfileBasicsUpdate(
        headline="  Senior   Accountant \n", current_city="   "
    )

    assert data.headline == "Senior Accountant"
    assert data.current_city is None


def test_multiline_text_keeps_paragraphs():
    data = ProfileBasicsUpdate(
        professional_summary="Line one.  \r\n\r\n\r\n\r\nLine   two.\n"
    )

    assert data.professional_summary == "Line one.\n\nLine two."


def test_unicode_text_is_allowed():
    data = ProfileBasicsUpdate(
        headline="Ingénieur logiciel \u2013 \u4e2d\u6587 \u0939\u093f\u0928\u094d\u0926\u0940",
        current_city="S\u00e3o Paulo",
    )

    assert "\u4e2d\u6587" in data.headline


def test_control_characters_are_rejected():
    with pytest.raises(ValidationError):
        ProfileBasicsUpdate(headline="bad\x00text")

    with pytest.raises(ValidationError):
        ProfileBasicsUpdate(professional_summary="bad\x07text")


def test_length_limits():
    ProfileBasicsUpdate(headline="x" * 150, professional_summary="y" * 2000)

    with pytest.raises(ValidationError):
        ProfileBasicsUpdate(headline="x" * 151)

    with pytest.raises(ValidationError):
        ProfileBasicsUpdate(professional_summary="y" * 2001)


@pytest.mark.parametrize(
    "url",
    [
        "https://linkedin.com/in/someone",
        "http://localhost:8000/path?x=1",
        "https://example.co.in/",
        "HTTPS://Example.com",
    ],
)
def test_valid_urls_are_accepted_unmodified(url):
    assert ProfileBasicsUpdate(portfolio_url=url).portfolio_url == url


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "ftp://example.com",
        "example.com",
        "https://",
        "https://exa mple.com",
        "https://example.com:notaport",
        "https://example.com/" + "a" * 500,
    ],
)
def test_invalid_urls_are_rejected(url):
    with pytest.raises(ValidationError):
        ProfileBasicsUpdate(github_url=url)


@pytest.mark.parametrize(
    "phone",
    [
        "+91 98765 43210",
        "(555) 123-4567",
        "+44 20 7946 0958",
        "555.123.4567 x123",
        "+1 555 123 4567 ext. 89",
        "9876543210",
    ],
)
def test_international_phone_formats_are_accepted(phone):
    assert ProfileBasicsUpdate(phone=phone).phone == phone


@pytest.mark.parametrize(
    "phone", ["12345", "abc", "+91 98765 43210 98765", "call me", "1" * 31]
)
def test_invalid_phones_are_rejected(phone):
    with pytest.raises(ValidationError):
        ProfileBasicsUpdate(phone=phone)


def test_years_of_experience_bounds_and_rounding():
    assert ProfileBasicsUpdate(total_experience_years=2.56).total_experience_years == 2.6
    assert ProfileBasicsUpdate(total_experience_years=0).total_experience_years == 0

    for bad in (-0.1, 61):
        with pytest.raises(ValidationError):
            ProfileBasicsUpdate(total_experience_years=bad)


# --- enums -----------------------------------------------------------

def test_enums_accept_friendly_spellings():
    prefs = PreferencesUpdate(
        preferred_domains=["Customer Support", " HR ", "customer-support"],
        preferred_work_modes=["Remote", "hybrid"],
    )

    assert prefs.preferred_domains == [Domain.customer_support, Domain.hr]
    assert prefs.preferred_work_modes == [WorkMode.remote, WorkMode.hybrid]
    assert ProfileBasicsUpdate(experience_level="Senior").experience_level is ExperienceLevel.senior


def test_all_target_domains_are_supported():
    expected = {
        "technology", "finance", "sales", "marketing", "hr", "operations",
        "education", "healthcare", "design", "customer_support", "other",
    }

    assert {d.value for d in Domain} == expected
    assert {m.value for m in WorkMode} == {"onsite", "hybrid", "remote"}


@pytest.mark.parametrize(
    "payload",
    [
        {"preferred_domains": ["astrology"]},
        {"preferred_work_modes": ["office"]},
    ],
)
def test_unknown_enum_values_are_rejected(payload):
    with pytest.raises(ValidationError):
        PreferencesUpdate(**payload)


# --- preferences -----------------------------------------------------

def test_preferences_defaults_replace_semantics():
    prefs = PreferencesUpdate()

    assert prefs.preferred_domains == []
    assert prefs.preferred_roles == []
    assert prefs.preferred_locations == []
    assert prefs.preferred_work_modes == []
    assert prefs.open_to_relocation is False


def test_preferences_are_deduplicated_preserving_order():
    prefs = PreferencesUpdate(
        preferred_domains=["finance", "sales", "finance"],
        preferred_roles=["Analyst", "analyst", " Account  Manager "],
        preferred_locations=[
            {"city": "Pune", "country": "India"},
            {"city": "pune", "country": "INDIA"},
            {"country": "Germany"},
        ],
    )

    assert prefs.preferred_domains == [Domain.finance, Domain.sales]
    assert prefs.preferred_roles == ["Analyst", "Account Manager"]
    assert len(prefs.preferred_locations) == 2


def test_preference_list_caps():
    PreferencesUpdate(preferred_roles=[f"role {i}" for i in range(10)])

    with pytest.raises(ValidationError):
        PreferencesUpdate(preferred_roles=[f"role {i}" for i in range(11)])

    with pytest.raises(ValidationError):
        PreferencesUpdate(
            preferred_locations=[{"city": f"c{i}"} for i in range(11)]
        )


def test_empty_location_and_blank_role_are_rejected():
    with pytest.raises(ValidationError):
        PreferencesUpdate(preferred_locations=[{"city": "  "}])

    with pytest.raises(ValidationError):
        PreferencesUpdate(preferred_roles=["  "])


def test_free_text_roles_are_not_restricted_to_a_vocabulary():
    prefs = PreferencesUpdate(
        preferred_roles=["Revenue Operations Analyst", "Clinical Data Manager"]
    )

    assert len(prefs.preferred_roles) == 2


# --- education / experience ------------------------------------------

def test_education_dates_and_future_expected_graduation():
    EducationIn(
        institution="State U",
        start_date="2023-08-01",
        end_date="2099-05-01",
        is_ongoing=True,
    )

    with pytest.raises(ValidationError):
        EducationIn(
            institution="State U",
            start_date="2023-08-01",
            end_date="2020-05-01",
        )


def test_experience_requires_core_fields():
    with pytest.raises(ValidationError) as exc:
        ExperienceIn(company="Acme")

    for field in ("employment_type", "title", "start_date"):
        assert field in errors(exc)


def test_experience_date_rules():
    ExperienceIn(**VALID_EXPERIENCE, is_current=True)
    ExperienceIn(**VALID_EXPERIENCE, end_date="2023-01-01")

    with pytest.raises(ValidationError):
        ExperienceIn(**VALID_EXPERIENCE, end_date="2021-12-31")

    with pytest.raises(ValidationError):
        ExperienceIn(**VALID_EXPERIENCE, is_current=True, end_date="2023-01-01")


def test_internship_and_all_employment_types():
    for kind in ("full_time", "part_time", "internship", "contract", "freelance", "volunteer"):
        assert ExperienceIn(**{**VALID_EXPERIENCE, "employment_type": kind})


# --- skills ----------------------------------------------------------

def test_skill_defaults_and_categories():
    skill = SkillIn(name="  Stakeholder   Management ", category="soft")

    assert skill.name == "Stakeholder Management"
    assert SkillIn(name="SQL").category.value == "technical"
    assert SkillIn(name="GAAP", category="domain").category.value == "domain"

    with pytest.raises(ValidationError):
        SkillIn(name="SQL", category="hobby")


def test_skill_name_limits_and_symbols():
    for name in ("C++", "C#", ".NET", "Node.js", "R"):
        assert SkillIn(name=name).name == name

    with pytest.raises(ValidationError):
        SkillIn(name="x" * 81)

    with pytest.raises(ValidationError):
        SkillIn(name="   ")


def test_skill_from_resume_dedupes_by_normalized_name():
    body = SkillFromResumeIn(resume_id=3, skills=["Python", " python ", "SQL"])

    assert body.skills == ["Python", "SQL"]

    with pytest.raises(ValidationError):
        SkillFromResumeIn(resume_id=0, skills=["sql"])

    with pytest.raises(ValidationError):
        SkillFromResumeIn(resume_id=1, skills=[])


def test_skill_suggestion_is_always_labelled_resume():
    suggestion = SkillSuggestionOut(name="python", resume_id=1)

    assert suggestion.source == "resume"

    with pytest.raises(ValidationError):
        SkillSuggestionOut(name="python", resume_id=1, source="candidate")


# --- projects / certifications ---------------------------------------

def test_project_skills_deduped_and_url_validated():
    project = ProjectIn(name="Dashboard", skills=["Excel", "excel", "SQL"], url="https://x.dev")

    assert project.skills == ["Excel", "SQL"]

    with pytest.raises(ValidationError):
        ProjectIn(name="Dashboard", url="file:///etc/passwd")

    with pytest.raises(ValidationError):
        ProjectIn(name="P", start_date="2024-02-01", end_date="2024-01-01")


def test_certification_dates():
    CertificationIn(name="PMP", issue_date="2024-01-01", expiry_date="2027-01-01")
    CertificationIn(name="PMP", expiry_date="2027-01-01")  # lone date is fine

    with pytest.raises(ValidationError):
        CertificationIn(name="PMP", issue_date="2024-01-01", expiry_date="2023-01-01")


# --- PATCH: partial updates ------------------------------------------

def test_patch_accepts_a_single_field_and_tracks_what_was_sent():
    patch = ExperiencePatch(title="Senior Sales Executive")

    assert patch.model_fields_set == {"title"}
    assert patch.model_dump(exclude_unset=True) == {"title": "Senior Sales Executive"}


def test_empty_patch_is_rejected():
    for model in (EducationPatch, ExperiencePatch, SkillPatch, ProjectPatch, CertificationPatch):
        with pytest.raises(ValidationError):
            model()


def test_patch_null_clears_nullable_fields_but_not_required_ones():
    assert EducationPatch(degree=None).model_dump(exclude_unset=True) == {"degree": None}
    assert SkillPatch(proficiency=None).model_dump(exclude_unset=True) == {"proficiency": None}

    for model, field in [
        (EducationPatch, "institution"),
        (ExperiencePatch, "company"),
        (ExperiencePatch, "start_date"),
        (ExperiencePatch, "is_current"),
        (SkillPatch, "name"),
        (ProjectPatch, "name"),
        (ProjectPatch, "skills"),
        (CertificationPatch, "name"),
    ]:
        with pytest.raises(ValidationError) as exc:
            model(**{field: None})

        assert "cannot be null" in errors(exc), (model, field)


def test_patch_validates_individual_values():
    with pytest.raises(ValidationError):
        ExperiencePatch(company="x" * 201)

    with pytest.raises(ValidationError):
        ProjectPatch(url="ftp://x.y")

    with pytest.raises(ValidationError):
        SkillPatch(category="bogus")


def test_patch_with_only_one_date_does_not_fail_cross_field_rule():
    # Incomplete payload: the other date is unknown here, so it must not
    # be rejected by the patch model itself.
    ExperiencePatch(end_date=date(1999, 1, 1))
    ExperiencePatch(start_date=date(2030, 1, 1))
    EducationPatch(end_date=date(1999, 1, 1))
    CertificationPatch(expiry_date=date(1999, 1, 1))
    ExperiencePatch(is_current=True)


def test_patch_with_both_dates_present_is_checked():
    with pytest.raises(ValidationError):
        ExperiencePatch(start_date="2024-05-01", end_date="2024-01-01")

    with pytest.raises(ValidationError):
        ExperiencePatch(is_current=True, end_date="2024-01-01")

    with pytest.raises(ValidationError):
        CertificationPatch(issue_date="2024-05-01", expiry_date="2024-01-01")


STORED_EXPERIENCE = dict(
    id=7,  # extra stored keys are ignored by merge_patch
    profile_id=1,
    employment_type="full_time",
    company="Acme",
    title="Sales Executive",
    location=None,
    work_mode="hybrid",
    start_date=date(2022, 1, 1),
    end_date=date(2023, 6, 30),
    is_current=False,
    description=None,
    sort_order=0,
)


def test_merge_rejects_end_date_before_stored_start_date():
    patch = ExperiencePatch(end_date="2021-01-01")  # valid on its own

    with pytest.raises(ValidationError):
        merge_patch(patch, STORED_EXPERIENCE)


def test_merge_rejects_start_date_after_stored_end_date():
    patch = ExperiencePatch(start_date="2024-01-01")

    with pytest.raises(ValidationError):
        merge_patch(patch, STORED_EXPERIENCE)


def test_merge_accepts_valid_partial_update_and_keeps_other_values():
    merged = merge_patch(ExperiencePatch(title="Lead"), STORED_EXPERIENCE)

    assert isinstance(merged, ExperienceIn)
    assert merged.title == "Lead"
    assert merged.company == "Acme"
    assert merged.work_mode is WorkMode.hybrid
    assert merged.end_date == date(2023, 6, 30)


def test_merge_is_current_true_clears_stored_end_date():
    merged = merge_patch(ExperiencePatch(is_current=True), STORED_EXPERIENCE)

    assert merged.is_current is True
    assert merged.end_date is None


def test_merge_is_current_true_with_explicit_end_date_is_rejected():
    patch = ExperiencePatch.model_construct(
        _fields_set={"is_current", "end_date"},
        is_current=True,
        end_date=date(2024, 1, 1),
    )

    with pytest.raises(ValidationError):
        merge_patch(patch, STORED_EXPERIENCE)


def test_merge_setting_end_date_on_current_job_requires_unsetting_flag():
    current = {**STORED_EXPERIENCE, "is_current": True, "end_date": None}

    with pytest.raises(ValidationError):
        merge_patch(ExperiencePatch(end_date="2024-01-01"), current)

    merged = merge_patch(
        ExperiencePatch(is_current=False, end_date="2024-01-01"), current
    )

    assert merged.end_date == date(2024, 1, 1)


def test_merge_can_clear_a_nullable_field_with_null():
    current = {**STORED_EXPERIENCE, "location": "Pune"}
    merged = merge_patch(ExperiencePatch(location=None), current)

    assert merged.location is None


def test_merge_education_and_certification_cross_field_rules():
    stored_edu = dict(
        institution="U", start_date=date(2020, 1, 1), end_date=date(2024, 1, 1)
    )

    with pytest.raises(ValidationError):
        merge_patch(EducationPatch(end_date="2019-01-01"), stored_edu)

    # An ongoing course may keep an expected (future) end date.
    merged = merge_patch(EducationPatch(is_ongoing=True), stored_edu)
    assert merged.is_ongoing and merged.end_date == date(2024, 1, 1)

    stored_cert = dict(
        name="PMP", issue_date=date(2024, 1, 1), expiry_date=date(2027, 1, 1)
    )

    with pytest.raises(ValidationError):
        merge_patch(CertificationPatch(expiry_date="2023-01-01"), stored_cert)


def test_merge_skill_patch_validates_final_state():
    merged = merge_patch(
        SkillPatch(proficiency="expert"), {"name": "SQL", "category": "technical"}
    )

    assert merged.proficiency.value == "expert"


# --- responses -------------------------------------------------------

def test_profile_out_reads_orm_objects(db, user):
    from backend.app.models import CandidateProfile, ProfileSkill

    profile = CandidateProfile(
        user_id=user.id,
        experience_level="mid",
        total_experience_years=3.5,
        preferred_domains=["finance"],
        preferred_locations=[{"city": "Pune"}],
    )
    profile.skills.append(
        ProfileSkill(name="Excel", category="technical", source="resume_confirmed")
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)

    out = ProfileOut.model_validate(profile)

    assert out.user_id == user.id
    assert out.total_experience_years == 3.5
    assert out.preferred_domains == [Domain.finance]
    assert out.preferred_locations[0].city == "Pune"
    assert out.skills[0].source.value == "resume_confirmed"
    assert out.completeness is None
