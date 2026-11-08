"""Run the real Sprint 3 SQL migrations against an ephemeral PostgreSQL database.

This intentionally creates only the pre-existing tables required by the additive
migration chain. It never reads production credentials or connects to Supabase.
"""
from __future__ import annotations

import os
from pathlib import Path

import psycopg
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "migrations"
DATABASE_URL = os.environ["POSTGRES_TEST_URL"]


def expect_error(connection, error_type, statement, params=None):
    with connection.transaction():
        try:
            connection.execute(statement, params)
        except error_type:
            return
        raise AssertionError(f"Expected {error_type.__name__}: {statement}")


def main() -> None:
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        # Minimal representation of tables that pre-date the ATS migrations.
        connection.execute("""
            CREATE TABLE users (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255),
                email VARCHAR(255) UNIQUE,
                password_hash VARCHAR(255)
            );
            CREATE TABLE resumes (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE
            );
            CREATE TABLE job_postings (
                id SERIAL PRIMARY KEY
            );
        """)

        for filename in (
            "20261107_ats_resume_applications.sql",
            "20261107_resume_applications_lifecycle.sql",
            "20261108_saved_opportunities_without_resume.sql",
        ):
            sql = (MIGRATIONS / filename).read_text(encoding="utf-8")
            connection.execute(sql)
            print(f"PASS applied {filename}")

        user_id = connection.execute(
            "INSERT INTO users(name,email,password_hash) VALUES ('Candidate','candidate@example.test','test') RETURNING id"
        ).fetchone()[0]
        other_user_id = connection.execute(
            "INSERT INTO users(name,email,password_hash) VALUES ('Other','other@example.test','test') RETURNING id"
        ).fetchone()[0]
        resume_id = connection.execute(
            "INSERT INTO resumes(user_id) VALUES (%s) RETURNING id", (user_id,)
        ).fetchone()[0]
        posting_id = connection.execute(
            "INSERT INTO job_postings DEFAULT VALUES RETURNING id"
        ).fetchone()[0]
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
                job_title, status, saved_at
            ) VALUES (%s, NULL, %s, %s, 'Engineer', 'saved', CURRENT_TIMESTAMP)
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
            "SELECT id, status, resume_version_id, saved_at FROM applications WHERE id=%s",
            (saved_id,),
        ).fetchone()
        assert row[0] == saved_id and row[1] == "applied" and row[2] == version_id and row[3]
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

        print("PostgreSQL Sprint 3 migration integration: ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
