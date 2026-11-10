"""Run the real SQL migrations against a disposable PostgreSQL database.

This intentionally creates only the pre-existing tables required by the additive
migration chain. It never reads production credentials.
"""
from __future__ import annotations

import os
from pathlib import Path

import psycopg
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation
from apply_migrations import apply_migrations, validate_migration_target
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
DATABASE_URL = os.environ["POSTGRES_TEST_URL"]
TEST_DATABASE_NAME = "careermatch_test"


def expect_error(connection, error_type, statement, params=None):
    try:
        with connection.transaction():
            connection.execute(statement, params)
    except error_type:
        return
    raise AssertionError(f"Expected {error_type.__name__}: {statement}")


def main() -> None:
    target = make_url(DATABASE_URL)
    if target.database != TEST_DATABASE_NAME:
        raise RuntimeError(
            f"PostgreSQL verification only permits the dedicated {TEST_DATABASE_NAME!r} database."
        )
    validate_migration_target(
        target.database,
        os.getenv("CAREERMATCH_MIGRATIONS_ALLOW_APPLY"),
        os.getenv("CAREERMATCH_MIGRATIONS_EXPECTED_DATABASE"),
    )
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        existing = connection.execute(
            "SELECT to_regclass('public.schema_migrations') "
            "IS NOT NULL OR to_regclass('public.users') IS NOT NULL"
        ).fetchone()[0]
        if existing:
            raise RuntimeError(
                "The PostgreSQL verification script requires a fresh disposable database."
            )
        apply_migrations(connection)

        user_id = connection.execute(
            "INSERT INTO users(name,email,password_hash) VALUES ('Candidate','candidate@example.test','test') RETURNING id"
        ).fetchone()[0]
        other_user_id = connection.execute(
            "INSERT INTO users(name,email,password_hash) VALUES ('Other','other@example.test','test') RETURNING id"
        ).fetchone()[0]
        conversation_id = connection.execute(
            "INSERT INTO copilot_conversations (user_id, title) VALUES (%s, %s) RETURNING id",
            (user_id, "Migration context-source check"),
        ).fetchone()[0]
        context_payload = '[{"tool_name":"get_resume_summary","label":"Your resume","status":"available"}]'
        connection.execute(
            "INSERT INTO copilot_messages (conversation_id, role, content, context_sources) "
            "VALUES (%s, 'assistant', 'Context summary test', %s::json)",
            (conversation_id, context_payload),
        )
        stored_context = connection.execute(
            "SELECT context_sources FROM copilot_messages WHERE conversation_id=%s",
            (conversation_id,),
        ).fetchone()[0]
        assert stored_context == [{"tool_name": "get_resume_summary", "label": "Your resume", "status": "available"}]
        print("PASS Copilot context-source summaries persist as JSON")

        token_version = connection.execute(
            "SELECT token_version FROM users WHERE id=%s", (user_id,)
        ).fetchone()[0]
        assert token_version == 0
        reset_hash = "a" * 64
        connection.execute(
            "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at) "
            "VALUES (%s, %s, CURRENT_TIMESTAMP + INTERVAL '30 minutes')",
            (user_id, reset_hash),
        )
        stored_reset = connection.execute(
            "SELECT user_id, token_hash, used_at FROM password_reset_tokens WHERE token_hash=%s",
            (reset_hash,),
        ).fetchone()
        assert stored_reset == (user_id, reset_hash, None)
        print("PASS auth token-version and password-reset token schema")

        resume_id = connection.execute(
            """
            INSERT INTO resumes(user_id, filename, file_path)
            VALUES (%s, 'resume.pdf', '/tmp/resume.pdf')
            RETURNING id
            """,
            (user_id,),
        ).fetchone()[0]
        posting_id = connection.execute(
            """
            INSERT INTO job_postings (
                recruiter_id, title, description, created_at, updated_at
            ) VALUES (%s, 'Engineer', 'Test description', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            RETURNING id
            """,
            (other_user_id, ),
        ).fetchone()[0]
        connection.execute(
            "UPDATE job_postings SET preferred_skills=%s::jsonb WHERE id=%s",
            ('["Kubernetes", "Terraform"]', posting_id),
        )
        preferred = connection.execute(
            "SELECT preferred_skills FROM job_postings WHERE id=%s", (posting_id,)
        ).fetchone()[0]
        assert preferred == ["Kubernetes", "Terraform"]
        print("PASS required and preferred skills persist separately")
        target_key = f"posting:{posting_id}"

        version_id = connection.execute(
            """
            INSERT INTO resume_versions (
                user_id, source_resume_id, job_posting_id, job_target_key,
                job_title, job_description, version_number, variant_name,
                content, analysis, approval_status, approved_at
            ) VALUES (
                %s, %s, %s, %s, 'Engineer', 'Test description', 1, 'Default',
                '{}'::jsonb, '{}'::jsonb, 'approved', CURRENT_TIMESTAMP
            ) RETURNING id
            """,
            (user_id, resume_id, posting_id, target_key),
        ).fetchone()[0]

        saved_id = connection.execute(
            """
            INSERT INTO applications (
                user_id, resume_version_id, job_target_key, job_posting_id,
                job_title, status, saved_at, notes, status_history
            ) VALUES (
                %s, NULL, %s, %s, 'Engineer', 'saved', CURRENT_TIMESTAMP,
                'Keep these notes', '[{"status":"saved"}]'::jsonb
            )
            RETURNING id
            """,
            (user_id, target_key, posting_id),
        ).fetchone()[0]
        print("PASS saved opportunity accepts NULL resume_version_id")

        connection.execute(
            """
            UPDATE applications
            SET resume_version_id = %s, status = 'applied',
                submitted_at = CURRENT_TIMESTAMP
            WHERE id = %s
            """,
            (version_id, saved_id),
        )
        row = connection.execute(
            "SELECT id, status, resume_version_id, saved_at, notes, status_history "
            "FROM applications WHERE id=%s",
            (saved_id,),
        ).fetchone()
        assert row[0] == saved_id and row[1] == "applied" and row[2] == version_id
        assert row[3] and row[4] == "Keep these notes"
        assert row[5] == [{"status": "saved"}]

        connection.execute(
            "UPDATE applications SET status='submitted' WHERE id=%s", (saved_id,)
        )
        connection.execute(
            "UPDATE applications SET status='in_review' WHERE id=%s", (saved_id,)
        )
        legacy_status = connection.execute(
            "SELECT status, saved_at, notes FROM applications WHERE id=%s",
            (saved_id,),
        ).fetchone()
        assert legacy_status == ("in_review", row[3], "Keep these notes")
        print("PASS application history fields and legacy statuses remain supported")
        print("PASS saved row converts in place and preserves saved_at")

        expect_error(
            connection,
            CheckViolation,
            """
            INSERT INTO applications (
                user_id, resume_version_id, job_target_key, job_posting_id,
                job_title, status
            ) VALUES (%s, NULL, %s, %s, 'Invalid', 'applied')
            """,
            (user_id, target_key, posting_id),
        )
        print("PASS non-saved application requires a resume version")

        expect_error(
            connection,
            UniqueViolation,
            """
            INSERT INTO applications (
                user_id, resume_version_id, job_target_key, job_posting_id,
                job_title, status
            ) VALUES (%s, %s, %s, %s, 'Duplicate', 'applied')
            """,
            (user_id, version_id, target_key, posting_id),
        )
        print("PASS duplicate candidate/job application is rejected")

        expect_error(
            connection,
            ForeignKeyViolation,
            """
            INSERT INTO applications (
                user_id, resume_version_id, job_target_key, job_posting_id,
                job_title, status
            ) VALUES (%s, %s, %s, %s, 'Cross-owner', 'applied')
            """,
            (other_user_id, version_id, target_key, posting_id),
        )
        print("PASS cross-candidate resume-version ownership is rejected")

        # A second saved row for the same candidate/job is also forbidden.
        expect_error(
            connection,
            UniqueViolation,
            """
            INSERT INTO applications (
                user_id, resume_version_id, job_target_key, job_posting_id,
                job_title, status
            ) VALUES (%s, NULL, %s, %s, 'Duplicate saved', 'saved')
            """,
            (user_id, target_key, posting_id),
        )
        print("PASS duplicate saved opportunity is rejected")

        second_posting_id = connection.execute(
            """
            INSERT INTO job_postings (
                recruiter_id, title, description, created_at, updated_at
            ) VALUES (%s, 'Another Engineer', 'Test description', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            RETURNING id
            """,
            (other_user_id,),
        ).fetchone()[0]
        second_target_key = f"posting:{second_posting_id}"
        second_version_id = connection.execute(
            """
            INSERT INTO resume_versions (
                user_id, source_resume_id, job_posting_id, job_target_key,
                job_title, job_description, version_number, variant_name,
                content, analysis, approval_status, approved_at
            ) VALUES (
                %s, %s, %s, %s, 'Another Engineer', 'Test description',
                1, 'Default', '{}'::jsonb, '{}'::jsonb, 'approved',
                CURRENT_TIMESTAMP
            ) RETURNING id
            """,
            (user_id, resume_id, second_posting_id, second_target_key),
        ).fetchone()[0]
        second_application_id = connection.execute(
            """
            INSERT INTO applications (
                user_id, resume_version_id, job_target_key, job_posting_id,
                job_title, status
            ) VALUES (%s, %s, %s, %s, 'Another Engineer', 'applied')
            RETURNING id
            """,
            (user_id, second_version_id, second_target_key, second_posting_id),
        ).fetchone()[0]
        default_consent = connection.execute(
            "SELECT profile_sharing_enabled FROM applications WHERE id=%s",
            (second_application_id,),
        ).fetchone()[0]
        assert default_consent is False
        connection.execute(
            "UPDATE applications SET profile_sharing_enabled=TRUE, "
            "profile_sharing_updated_at=CURRENT_TIMESTAMP WHERE id=%s",
            (second_application_id,),
        )
        connection.execute(
            "INSERT INTO application_profile_consent_events "
            "(application_id,candidate_user_id,job_posting_id,enabled) "
            "VALUES (%s,%s,%s,TRUE)",
            (second_application_id, user_id, second_posting_id),
        )
        consent = connection.execute(
            "SELECT a.profile_sharing_enabled, e.enabled, e.candidate_user_id, "
            "e.job_posting_id FROM applications a "
            "JOIN application_profile_consent_events e ON e.application_id=a.id "
            "WHERE a.id=%s",
            (second_application_id,),
        ).fetchone()
        assert consent == (True, True, user_id, second_posting_id)
        print("PASS application profile consent defaults off and records exact-job grant")
        references = connection.execute(
            "SELECT blind_reference FROM applications WHERE id IN (%s, %s)",
            (saved_id, second_application_id),
        ).fetchall()
        assert len(references) == 2 and references[0][0] != references[1][0]
        print("PASS candidate blind references differ across postings")

        expect_error(
            connection,
            UniqueViolation,
            """
            UPDATE applications SET blind_reference=%s WHERE id=%s
            """,
            (references[0][0], second_application_id),
        )
        print("PASS duplicate blind references are rejected")

        connection.execute(
            "SELECT set_config('careermatch.role_actor_label', %s, false)",
            ("integration bootstrap operator",),
        )
        connection.execute(
            "SELECT set_config('careermatch.role_change_reason', %s, false)",
            ("Initial administrator bootstrap",),
        )
        connection.execute(
            "UPDATE users SET role='admin' WHERE id=%s", (other_user_id,)
        )
        bootstrap_audit = connection.execute(
            """
            SELECT previous_role, new_role, actor_user_id, actor_label, reason
            FROM user_role_audit
            WHERE target_user_id=%s
            ORDER BY id DESC
            LIMIT 1
            """,
            (other_user_id,),
        ).fetchone()
        assert bootstrap_audit == (
            "candidate",
            "admin",
            None,
            "integration bootstrap operator",
            "Initial administrator bootstrap",
        )
        connection.execute(
            "SELECT set_config('careermatch.role_actor_id', %s, false)",
            (str(user_id),),
        )
        connection.execute(
            "SELECT set_config('careermatch.role_change_reason', %s, false)",
            ("Integration test provisioning",),
        )
        expect_error(
            connection,
            psycopg.errors.RaiseException,
            "UPDATE users SET role='recruiter' WHERE id=%s",
            (user_id,),
        )
        connection.execute(
            "SELECT set_config('careermatch.role_actor_id', %s, false)",
            (str(other_user_id),),
        )
        connection.execute(
            "UPDATE users SET role='recruiter' WHERE id=%s", (user_id,)
        )
        audit = connection.execute(
            """
            SELECT previous_role, new_role, actor_user_id, reason
            FROM user_role_audit
            WHERE target_user_id=%s
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()
        assert audit == ("candidate", "recruiter", other_user_id, "Integration test provisioning")
        print("PASS role changes are audited and non-admin actors are rejected")

        role_target = "custom:" + "a" * 64
        role_version_id = connection.execute(
            """
            INSERT INTO resume_versions (
                user_id, source_resume_id, job_posting_id, external_job_id,
                target_mode, target_role, job_target_key, job_title,
                job_description, version_number, variant_name, content, analysis
            ) VALUES (
                %s, %s, NULL, NULL, 'role', 'Data Analyst', %s,
                'Data Analyst', '', 1, 'Role draft', '{}'::jsonb, '{}'::jsonb
            ) RETURNING id
            """,
            (user_id, resume_id, role_target),
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO resume_versions (
                user_id, source_resume_id, job_posting_id, external_job_id,
                target_mode, target_role, job_target_key, job_title,
                job_description, version_number, variant_name, content, analysis
            ) VALUES (
                %s, %s, NULL, NULL, 'description', 'Data Analyst', %s,
                'Data Analyst', %s, 1, 'Pasted JD draft', '{}'::jsonb, '{}'::jsonb
            )
            """,
            (user_id, resume_id, "custom:" + "b" * 64, "A verified job description with at least thirty characters."),
        )
        print("PASS role-only and pasted-description resume targets persist in PostgreSQL")

        expect_error(
            connection,
            UniqueViolation,
            """
            INSERT INTO resume_versions (
                user_id, source_resume_id, job_posting_id, external_job_id,
                target_mode, target_role, job_target_key, job_title,
                job_description, version_number, variant_name, content, analysis
            ) VALUES (
                %s, %s, NULL, NULL, 'role', 'Data Analyst', %s,
                'Data Analyst', '', 1, 'Duplicate role draft', '{}'::jsonb, '{}'::jsonb
            )
            """,
            (user_id, resume_id, role_target),
        )
        print("PASS custom-target version numbers remain unique")

        expect_error(
            connection,
            CheckViolation,
            """
            INSERT INTO resume_versions (
                user_id, source_resume_id, job_posting_id, external_job_id,
                target_mode, target_role, job_target_key, job_title,
                job_description, version_number, variant_name, content, analysis
            ) VALUES (
                %s, %s, NULL, NULL, 'role', '', 'custom:invalid',
                'Invalid', '', 1, 'Invalid target', '{}'::jsonb, '{}'::jsonb
            )
            """,
            (user_id, resume_id),
        )
        print("PASS malformed custom targets are rejected by PostgreSQL constraints")

        expect_error(
            connection,
            CheckViolation,
            """
            INSERT INTO applications (
                user_id, resume_version_id, job_target_key, job_title, status
            ) VALUES (%s, NULL, %s, 'Role only', 'saved')
            """,
            (user_id, role_target),
        )
        assert role_version_id > 0
        print("PASS role-only targets cannot enter the job application tracker")

        fact_id = connection.execute(
            """
            INSERT INTO resume_facts (
                user_id, source_resume_id, fact_key, category, field_name,
                extracted_value, extraction_method, confidence, review_status
            ) VALUES (%s, %s, 'fact-key-1', 'skill', 'skill_or_technology',
                'Python', 'test', NULL, 'unreviewed') RETURNING id
            """,
            (user_id, resume_id),
        ).fetchone()[0]
        assert fact_id > 0
        expect_error(
            connection,
            UniqueViolation,
            """
            INSERT INTO resume_facts (
                user_id, source_resume_id, fact_key, category, field_name,
                extracted_value, extraction_method
            ) VALUES (%s, %s, 'fact-key-1', 'skill', 'skill_or_technology', 'Python', 'test')
            """,
            (user_id, resume_id),
        )
        expect_error(
            connection,
            ForeignKeyViolation,
            """
            INSERT INTO resume_facts (
                user_id, source_resume_id, fact_key, category, field_name,
                extracted_value, extraction_method
            ) VALUES (%s, %s, 'foreign-owner-fact', 'skill', 'skill_or_technology', 'Python', 'test')
            """,
            (other_user_id, resume_id),
        )
        print("PASS resume fact uniqueness and composite owner/resume constraint")

        conflict_id = connection.execute(
            """
            INSERT INTO resume_conflicts (
                user_id, source_resume_id, conflict_key, conflict_type, title,
                competing_values
            ) VALUES (%s, %s, 'conflict-key-1', 'profile_resume_difference',
                'Profile and resume differ', '[{"source":"resume","value":"Engineer"}]'::jsonb)
            RETURNING id
            """,
            (user_id, resume_id),
        ).fetchone()[0]
        assert conflict_id > 0
        expect_error(
            connection,
            ForeignKeyViolation,
            """
            INSERT INTO resume_conflicts (
                user_id, source_resume_id, conflict_key, conflict_type, title,
                competing_values
            ) VALUES (%s, %s, 'foreign-owner-conflict', 'profile_resume_difference',
                'Profile and resume differ', '[]'::jsonb)
            """,
            (other_user_id, resume_id),
        )
        print("PASS resume conflict ownership constraints")

        analysis_id = connection.execute(
            """
            INSERT INTO skill_gap_analyses (
                user_id, resume_id, requested_external_id, status, job,
                requirement_source, methodology, priority_methodology,
                matched_skills, missing_skills, underrepresented_skills,
                candidate_skills, skill_assessments, candidate_skill_count,
                job_skill_count, summary
            ) VALUES (
                %s, %s, 'IN-TEST-1', 'ok', '{\"external_id\":\"IN-TEST-1\"}'::jsonb,
                'job_description_skills', 'test', 'test', '[]'::jsonb, '[]'::jsonb,
                '[]'::jsonb, '[]'::jsonb, '[]'::jsonb, 0, 0, 'test snapshot'
            ) RETURNING id
            """,
            (user_id, resume_id),
        ).fetchone()[0]
        assert analysis_id > 0
        expect_error(
            connection,
            UniqueViolation,
            """
            INSERT INTO skill_gap_analyses (
                user_id, resume_id, requested_external_id, status,
                matched_skills, missing_skills, underrepresented_skills,
                candidate_skills, skill_assessments, summary
            ) VALUES (%s, %s, 'IN-TEST-1', 'ok', '[]'::jsonb, '[]'::jsonb,
                '[]'::jsonb, '[]'::jsonb, '[]'::jsonb, 'duplicate')
            """,
            (user_id, resume_id),
        )
        expect_error(
            connection,
            ForeignKeyViolation,
            """
            INSERT INTO skill_gap_analyses (
                user_id, resume_id, requested_external_id, status,
                matched_skills, missing_skills, underrepresented_skills,
                candidate_skills, skill_assessments, summary
            ) VALUES (%s, %s, 'IN-FOREIGN-1', 'ok', '[]'::jsonb, '[]'::jsonb,
                '[]'::jsonb, '[]'::jsonb, '[]'::jsonb, 'foreign owner')
            """,
            (other_user_id, resume_id),
        )
        print("PASS skill-gap snapshots are unique per owner/resume/job and reject cross-owner links")

        print("PostgreSQL migration integration: ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
