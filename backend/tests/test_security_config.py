import os
import subprocess
import sys

from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("supplied_secret", "expected_detail"),
    [
        ("weak-test-value", "JWT_SECRET_KEY must be at least 32 characters long"),
        (
            "change-me-to-a-long-random-secret",
            "JWT_SECRET_KEY must be replaced with a unique random secret",
        ),
        (
            "replace-this-placeholder-with-a-unique-random-secret",
            "JWT_SECRET_KEY must be replaced with a unique random secret",
        ),
    ],
)
def test_unsafe_jwt_secret_fails_closed_without_echoing_secret(
    supplied_secret, expected_detail
):
    result = subprocess.run(
        [sys.executable, "-c", "import backend.app.services.security"],
        cwd=REPO_ROOT,
        env={
            "PATH": os.environ.get("PATH", ""),
            "PYTHONPATH": str(REPO_ROOT),
            "JWT_SECRET_KEY": supplied_secret,
        },
        capture_output=True,
        text=True,
    )

    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert expected_detail in output
    assert supplied_secret not in output
