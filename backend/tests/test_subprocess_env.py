import os
from pathlib import Path

from backend.tests.process_helpers import python_subprocess_env


def test_subprocess_environment_preserves_python_and_ci_context():
    inherited = {
        "PATH": "runner-tools",
        "VIRTUAL_ENV": "runner-venv",
        "PYTHONHOME": "runner-python-home",
        "PYTHONPATH": os.pathsep.join(("workspace-extra", "ci-support")),
        "DATABASE_URL": "sqlite:///temporary.db",
        "JWT_SECRET_KEY": "ci-test-secret",
    }

    child = python_subprocess_env(
        Path("repo"),
        unset=("DATABASE_URL",),
        overrides={"JWT_SECRET_KEY": "isolated-test-secret"},
        base_env=inherited,
    )

    assert child["PATH"] == inherited["PATH"]
    assert child["VIRTUAL_ENV"] == inherited["VIRTUAL_ENV"]
    assert child["PYTHONHOME"] == inherited["PYTHONHOME"]
    assert child["PYTHONPATH"].split(os.pathsep) == [
        "repo",
        "workspace-extra",
        "ci-support",
    ]
    assert "DATABASE_URL" not in child
    assert child["JWT_SECRET_KEY"] == "isolated-test-secret"
