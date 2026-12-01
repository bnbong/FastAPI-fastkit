# --------------------------------------------------------------------------
# The generated ruff configuration must accommodate FastAPI.
#
# The generated lint config selects flake8-bugbear (``B``). Without marking
# FastAPI's ``Depends()`` / ``Query()`` / ... as immutable calls, B008 flags
# every endpoint signature and the project's own ruff pre-commit hook fails
# on a freshly generated project.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.backend.project_builder.config_generator import (
    DynamicConfigGenerator,
)

#: FastAPI callables that are meant to be called in argument defaults.
FASTAPI_PARAM_CALLS = (
    "fastapi.Body",
    "fastapi.Cookie",
    "fastapi.Depends",
    "fastapi.File",
    "fastapi.Form",
    "fastapi.Header",
    "fastapi.Path",
    "fastapi.Query",
    "fastapi.Security",
)

CONFIG: Dict[str, Any] = {
    "project_name": "P",
    "database": {"type": "None"},
    "tooling": ["ruff"],
}

SAMPLE_ROUTER = """\
from fastapi import APIRouter, Depends, Query

router = APIRouter()


class Service:
    pass


def get_service() -> Service:
    return Service()


# Mutable annotations on purpose: B008 skips parameters annotated with an
# immutable type, so these would not exercise the FastAPI accommodation.
@router.get("/")
def read(
    tags: list[str] | None = Query(default=None),
    service: Service = Depends(get_service),
) -> list[str]:
    return tags or []


def make_items():
    return []


def not_a_dependency(items: list[int] = make_items()) -> list[int]:
    return items
"""


def _immutable_calls(lint_table: Dict[str, Any]) -> List[str]:
    return lint_table["flake8-bugbear"]["extend-immutable-calls"]


def test_pyproject_ruff_config_marks_fastapi_calls_immutable(tmp_path: Path) -> None:
    # given
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "p"\n', encoding="utf-8")

    # when
    target = DynamicConfigGenerator(CONFIG, str(tmp_path)).apply_ruff_configuration()
    parsed = tomllib.loads(pyproject.read_text(encoding="utf-8"))

    # then
    assert target == "pyproject.toml"
    lint = parsed["tool"]["ruff"]["lint"]
    assert "B" in lint["select"]
    calls = _immutable_calls(lint)
    for name in FASTAPI_PARAM_CALLS:
        assert name in calls, name
    # B008 stays enabled for real mutable defaults: no blanket ignore.
    assert "B008" not in lint.get("ignore", [])
    assert "B" not in lint.get("ignore", [])


def test_standalone_ruff_toml_marks_fastapi_calls_immutable(tmp_path: Path) -> None:
    # given: no pyproject.toml, so a bare ruff.toml is written

    # when
    target = DynamicConfigGenerator(CONFIG, str(tmp_path)).apply_ruff_configuration()
    parsed = tomllib.loads((tmp_path / "ruff.toml").read_text(encoding="utf-8"))

    # then
    assert target == "ruff.toml"
    assert "tool" not in parsed
    calls = _immutable_calls(parsed["lint"])
    for name in FASTAPI_PARAM_CALLS:
        assert name in calls, name


@pytest.mark.skipif(shutil.which("ruff") is None, reason="ruff is not installed")
@pytest.mark.parametrize(
    "with_pyproject", [True, False], ids=["pyproject", "ruff.toml"]
)
def test_ruff_accepts_fastapi_defaults_but_flags_mutable_ones(
    tmp_path: Path, with_pyproject: bool
) -> None:
    # given
    if with_pyproject:
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "p"\n', encoding="utf-8"
        )
    DynamicConfigGenerator(CONFIG, str(tmp_path)).apply_ruff_configuration()
    (tmp_path / "router.py").write_text(SAMPLE_ROUTER, encoding="utf-8")

    # when
    result = subprocess.run(
        ["ruff", "check", "--no-cache", "--output-format", "concise", "router.py"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    # then: only the genuine call in a default is reported
    findings = [line for line in result.stdout.splitlines() if "router.py:" in line]
    assert len(findings) == 1, result.stdout + result.stderr
    assert "B008" in findings[0]
    assert "make_items" in findings[0]
