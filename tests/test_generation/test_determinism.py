# --------------------------------------------------------------------------
# Equal specs give equal trees.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
from pathlib import Path
from typing import Dict, Tuple

import pytest

from fastapi_fastkit.backend.doctor.known import KNOWN_EXAMPLE_SECRETS
from fastapi_fastkit.generation import (
    GenerationSpec,
    ProjectInfo,
    default_secret_factory,
    generate,
    seeded_secret_factory,
)
from fastapi_fastkit.utils.platform import is_windows

SPECS = {
    "features": GenerationSpec(
        ProjectInfo("same", "me", "me@example.com", "twice"),
        "fastapi-domain-starter",
        preset="domain-starter",
        features={
            "database": "PostgreSQL",
            "authentication": "JWT",
            "migrations": "Alembic",
            "testing": "Coverage",
            "tooling": ("ruff", "github-actions"),
            "deployment": ("Docker", "docker-compose"),
        },
        dependency_files="generated",
        package_manager="uv",
    ),
    "template": GenerationSpec(ProjectInfo("same"), "fastapi-auth-jwt"),
}

_SECRET_LINE = re.compile(rb"(?m)^SECRET_KEY=.*$")


def _snapshot(root: Path) -> Dict[str, Tuple[bytes, bool]]:
    snapshot = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            executable = (not is_windows()) and os.access(path, os.X_OK)
            snapshot[path.relative_to(root).as_posix()] = (
                path.read_bytes(),
                executable,
            )
    return snapshot


@pytest.mark.parametrize("name", sorted(SPECS))
def test_seeded_runs_produce_identical_trees(name: str, tmp_path: Path) -> None:
    # when
    first = generate(
        SPECS[name], tmp_path / "a", secret_factory=seeded_secret_factory("t")
    )
    second = generate(
        SPECS[name], tmp_path / "b", secret_factory=seeded_secret_factory("t")
    )

    # then
    assert _snapshot(tmp_path / "a") == _snapshot(tmp_path / "b")
    assert first.files == second.files
    assert first.messages == second.messages


@pytest.mark.parametrize("name", sorted(SPECS))
def test_default_runs_differ_only_in_env_secret_values(
    name: str, tmp_path: Path
) -> None:
    # when
    generate(SPECS[name], tmp_path / "a")
    generate(SPECS[name], tmp_path / "b")

    # then
    a, b = _snapshot(tmp_path / "a"), _snapshot(tmp_path / "b")
    assert a.keys() == b.keys()
    differing = {path for path in a if a[path] != b[path]}
    assert differing == {".env"}
    masked = [_SECRET_LINE.sub(b"SECRET_KEY=", tree[".env"][0]) for tree in (a, b)]
    assert masked[0] == masked[1]


def test_seeded_factory_has_the_shape_of_a_real_secret() -> None:
    # given
    factory = seeded_secret_factory("seed")
    values = [factory() for _ in range(5)]

    # then
    assert len(set(values)) == 5
    assert seeded_secret_factory("seed")() == values[0]
    for value in values:
        assert len(value) == len(default_secret_factory()) == 43
        assert re.fullmatch(r"[A-Za-z0-9_-]{43}", value)
        assert value not in KNOWN_EXAMPLE_SECRETS
    assert seeded_secret_factory("other")() != values[0]
