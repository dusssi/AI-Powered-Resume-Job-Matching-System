"""Real-browser candidate-to-recruiter workflow against an isolated PostgreSQL database."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

import pymupdf
import requests
from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[2]
API_URL = os.getenv("E2E_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
FRONTEND_URL = os.getenv("E2E_FRONTEND_BASE_URL", "http://127.0.0.1:4173").rstrip("/")
PASSWORD = "CareerMatch-E2E-2026!"
REQUEST_TIMEOUT = 30


def _request(method: str, path: str, **kwargs):
    response = requests.request(
        method,
        f"{API_URL}{path}",
        timeout=REQUEST_TIMEOUT,
        **kwargs,
    )
    response.raise_for_status()
    return response


def _register_user(name: str, email: str) -> int:
    response = _request(
        "POST",
        "/auth/register",
        json={"name": name, "email": email, "password": PASSWORD},
    )
    return int(response.json()["user"]["user_id"])


def _login_api(email: str) -> tuple[int, str]:
    payload = _request(
        "POST",
        "/auth/login",
        json={"email": email, "password": PASSWORD},
    ).json()
    return int(payload["user"]["user_id"]), payload["access_token"]


def _provision_role(
    target_user_id: int,
    role: str,
    reason: str,
    *,
    actor_user_id: int | None = None,
    bootstrap_operator: str | None = None,
) -> None:
    command = [
        sys.executable,
        str(ROOT / "backend" / "scripts" / "provision_role.py"),
        "--target-user-id",
        str(target_user_id),
        "--role",
        role,
        "--reason",
        reason,
    ]
    if actor_user_id is not None:
        command.extend(["--actor-user-id", str(actor_user_id)])
    elif bootstrap_operator:
        command.extend(["--bootstrap-operator", bootstrap_operator])
    else:
        raise AssertionError("Role provisioning requires an explicit actor.")
    subprocess.run(
        command,
        cwd=ROOT,
        env=os.environ.copy(),
        check=True,
        capture_output=True,
        text=True,
    )


def _create_test_accounts_and_job() -> dict:
    suffix = uuid.uuid4().hex[:10]
    admin_email = f"admin-{suffix}@example.com"
    recruiter_email = f"recruiter-{suffix}@example.com"
    candidate_email = f"candidate-{suffix}@example.com"

    admin_id = _register_user("E2E Admin", admin_email)
    _provision_role(
        admin_id,
        "admin",
        "Create the first administrator for an isolated browser E2E database.",
        bootstrap_operator="GitHub Actions isolated browser E2E",
    )

    recruiter_id = _register_user("E2E Recruiter", recruiter_email)
    _provision_role(
        recruiter_id,
        "recruiter",
        "Provision the recruiter account for an isolated browser E2E workflow.",
        actor_user_id=admin_id,
    )

    _register_user("Jordan E2E Candidate", candidate_email)

    _recruiter_id, recruiter_token = _login_api(recruiter_email)
    candidate_id, candidate_token = _login_api(candidate_email)

    job = _request(
        "POST",
        "/recruiter/jobs",
        headers={"Authorization": f"Bearer {recruiter_token}"},
        json={
            "title": "Python Backend Engineer E2E",
            "description": (
                "Build and maintain Python backend services using FastAPI and "
                "PostgreSQL. Write automated tests, review API contracts, and "
                "operate containerized services with Docker."
            ),
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "preferred_skills": ["Docker", "React"],
            "company": "CareerMatch E2E Labs",
            "location": "Remote",
            "work_mode": "remote",
            "employment_type": "full_time",
            "is_blind": False,
            "is_active": True,
        },
    ).json()

    return {
        "candidate_email": candidate_email,
        "candidate_id": candidate_id,
        "candidate_token": candidate_token,
        "recruiter_email": recruiter_email,
        "job_id": int(job["id"]),
        "job_title": job["title"],
    }


def _sample_resume_pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    resume_text = """Jordan E2E Candidate
Gurugram, Haryana
Professional Summary
Software engineer with three years of experience building Python APIs, backend services, and data-driven applications.
Skills
Python, FastAPI, PostgreSQL, React, Docker, Git, REST APIs, automated testing.
Work Experience
Backend Engineer at Example Labs, January 2023 to Present.
Built and maintained REST APIs using Python and FastAPI. Designed PostgreSQL data models and automated test suites.
Education
Bachelor of Computer Applications, 2023.
Projects
Built a resume and job matching platform using Python, FastAPI, PostgreSQL, React, and Docker.
"""
    page.insert_textbox(
        pymupdf.Rect(60, 60, 540, 760),
        resume_text,
        fontsize=11,
        fontname="helv",
        lineheight=1.25,
    )
    payload = document.tobytes()
    document.close()
    return payload


def _review_all_extracted_facts(resume_id: int, token: str) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    evidence = _request(
        "GET",
        f"/resumes/{resume_id}/facts",
        headers=headers,
    ).json()

    for fact in evidence.get("facts", []):
        if fact.get("review_status") != "unreviewed":
            continue
        action = (
            "uncertain"
            if fact.get("extraction_status") == "evidence_missing"
            else "confirm"
        )
        _request(
            "PATCH",
            f"/resumes/facts/{fact['id']}",
            headers=headers,
            json={"action": action, "expected_revision": fact["revision"]},
        )


def test_candidate_can_apply_and_recruiter_can_review_in_a_real_browser():
    """Exercise registration-backed identities, resume review, application and recruiter status."""
    scenario = _create_test_accounts_and_job()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        candidate_page = None
        recruiter_page = None
        try:
            candidate_page = browser.new_page()
            candidate_page.set_default_timeout(60_000)

            candidate_page.goto(f"{FRONTEND_URL}/login")
            candidate_page.get_by_label("Email").fill(scenario["candidate_email"])
            candidate_page.get_by_label("Password").fill(PASSWORD)
            candidate_page.get_by_role("button", name="Sign in").click()
            expect(candidate_page).to_have_url(re.compile(r"/upload-resume$"))

            candidate_page.locator("#resume").set_input_files(
                {
                    "name": "Jordan-E2E-Candidate.pdf",
                    "mimeType": "application/pdf",
                    "buffer": _sample_resume_pdf(),
                }
            )
            candidate_page.get_by_role(
                "button", name="Upload & Find Jobs"
            ).click()
            expect(candidate_page).to_have_url(
                re.compile(r"/resume-evidence/\d+$"),
                timeout=120_000,
            )
            expect(
                candidate_page.get_by_role(
                    "heading", name="Review extracted facts"
                )
            ).to_be_visible()

            resume_id = int(candidate_page.url.rsplit("/", 1)[-1])
            _review_all_extracted_facts(
                resume_id,
                scenario["candidate_token"],
            )
            candidate_page.reload()
            expect(
                candidate_page.get_by_role(
                    "heading", name="Review extracted facts"
                )
            ).to_be_visible()

            candidate_page.goto(
                f"{FRONTEND_URL}/resume-lab?job_posting_id={scenario['job_id']}"
            )
            source_resume = candidate_page.get_by_label("Source resume")
            expect(source_resume).to_have_value(str(resume_id), timeout=60_000)
            analyze = candidate_page.get_by_role(
                "button", name="Analyze and generate draft"
            )
            expect(analyze).to_be_enabled()
            analyze.click()
            expect(
                candidate_page.get_by_role(
                    "heading", name="ATS-style comparison"
                )
            ).to_be_visible(timeout=120_000)

            candidate_page.get_by_role(
                "button", name="Save new version"
            ).click()
            expect(
                candidate_page.get_by_role(
                    "button", name="Approve this version"
                )
            ).to_be_visible(timeout=60_000)

            acknowledgement = candidate_page.get_by_role("checkbox")
            if acknowledgement.count():
                acknowledgement.first.check()

            candidate_page.get_by_role(
                "button", name="Approve this version"
            ).click()
            expect(
                candidate_page.get_by_text(
                    "This resume version is approved and ready to apply."
                )
            ).to_be_visible(timeout=60_000)

            candidate_page.get_by_role(
                "button", name="Apply with approved version"
            ).click()
            expect(
                candidate_page.get_by_text(
                    "Application added to your tracker. Track its status in Applications."
                )
            ).to_be_visible(timeout=60_000)

            candidate_page.goto(f"{FRONTEND_URL}/applications")
            expect(
                candidate_page.get_by_role("heading", name="Applications")
            ).to_be_visible()
            expect(
                candidate_page.get_by_role(
                    "cell", name=scenario["job_title"], exact=True
                )
            ).to_be_visible(timeout=60_000)
            expect(
                candidate_page.get_by_label(
                    f"Change {scenario['job_title']} status"
                )
            ).to_have_value("applied")

            recruiter_page = browser.new_page()
            recruiter_page.set_default_timeout(60_000)
            recruiter_page.goto(f"{FRONTEND_URL}/login")
            recruiter_page.get_by_label("Email").fill(scenario["recruiter_email"])
            recruiter_page.get_by_label("Password").fill(PASSWORD)
            recruiter_page.get_by_role("button", name="Sign in").click()
            expect(recruiter_page).to_have_url(re.compile(r"/recruiter$"))

            recruiter_page.goto(
                f"{FRONTEND_URL}/recruiter/jobs/{scenario['job_id']}?tab=applications"
            )
            expect(
                recruiter_page.get_by_role(
                    "heading", name=scenario["job_title"]
                )
            ).to_be_visible()
            expect(
                recruiter_page.get_by_role(
                    "heading", name="Jordan E2E Candidate", exact=True
                )
            ).to_be_visible(timeout=60_000)
            expect(
                recruiter_page.get_by_role("button", name="Mark interview")
            ).to_be_visible()
            recruiter_page.get_by_role(
                "button", name="Mark interview"
            ).click()
            expect(
                recruiter_page.get_by_text("Application status updated.")
            ).to_be_visible(timeout=60_000)

            candidate_page.goto(f"{FRONTEND_URL}/applications")
            expect(
                candidate_page.get_by_label(
                    f"Change {scenario['job_title']} status"
                )
            ).to_have_value("interview", timeout=60_000)
        except Exception:
            Path("test-results").mkdir(parents=True, exist_ok=True)
            if candidate_page is not None and not candidate_page.is_closed():
                candidate_page.screenshot(
                    path="test-results/candidate-browser-failure.png",
                    full_page=True,
                )
            if recruiter_page is not None and not recruiter_page.is_closed():
                recruiter_page.screenshot(
                    path="test-results/recruiter-browser-failure.png",
                    full_page=True,
                )
            raise
        finally:
            browser.close()
