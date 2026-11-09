"""Helpers for subprocess tests that retain the active Python environment."""

import os
from collections.abc import Mapping, Sequence
from pathlib import Path


def python_subprocess_env(
    repo_root: Path,
    *,
    unset: Sequence[str] = (),
    overrides: Mapping[str, str] | None = None,
    base_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Return a child env with interpreter context and project imports intact.

    Only explicitly named variables are removed. In particular, PATH,
    VIRTUAL_ENV, Python installation paths, and other CI-provided settings
    remain inherited from the current process.
    """

    child_env = dict(os.environ if base_env is None else base_env)
    for name in unset:
        child_env.pop(name, None)

    existing_pythonpath = child_env.get("PYTHONPATH", "")
    pythonpath_entries = [str(repo_root)]
    if existing_pythonpath:
        pythonpath_entries.extend(
            entry for entry in existing_pythonpath.split(os.pathsep) if entry
        )
    child_env["PYTHONPATH"] = os.pathsep.join(pythonpath_entries)
    child_env.update(overrides or {})
    return child_env
