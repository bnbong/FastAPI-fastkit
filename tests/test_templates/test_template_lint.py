# --------------------------------------------------------------------------
# Generated projects pass the linters and formatters their own configuration
# names: black and isort for every template and preset, and ruff (when it is
# installed) with the ``[tool.ruff]`` block every template except
# ``fastapi-hello`` ships. That block is exactly what ``init``'s ruff option
# writes, so choosing ruff later changes nothing.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import importlib.util
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.backend.project_builder.config_generator import get_environment
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    GenerationSpec,
    ProjectInfo,
    generate,
    seeded_secret_factory,
)

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)

#: A single-file starter with no tool configuration at all.
UNCONFIGURED = {"fastapi-hello"}

PROJECT = ProjectInfo("lintapp", "bnbong", "bbbong9@gmail.com", "lint test")

#: Feature-rich selection that runs without external services.
RICH_FEATURES: Dict[str, Any] = {
    "database": "SQLite",
    "authentication": "JWT",
    "testing": "Coverage",
    "migrations": "Alembic",
    "logging": "structured",
    "utilities": ("CORS", "Rate-Limiting", "WebSocket", "Pagination"),
    "tooling": ("ruff", "pre-commit", "github-actions", "makefile", "devcontainer"),
    "deployment": ("Docker", "docker-compose"),
}

#: Many features at once, so fragments sharing a concept meet (their concept
#: comments are de-duplicated) and every wiring runs in one ``main.py``.
EVERYTHING_FEATURES: Dict[str, Any] = {
    "database": "PostgreSQL",
    "authentication": "Session-based",
    "async_tasks": "Celery",
    "caching": "Redis",
    "monitoring": "OpenTelemetry",
    "utilities": ("Rate-Limiting", "WebSocket"),
    "migrations": "Alembic",
    "logging": "structured",
    "tooling": ("ruff", "pre-commit", "github-actions", "devcontainer", "makefile"),
    "deployment": ("Docker", "docker-compose"),
}


def _templates() -> List[str]:
    return sorted(
        d.name
        for d in TEMPLATE_ROOT.iterdir()
        if d.is_dir() and d.name not in {"__pycache__", "modules"}
    )


def _presets() -> List[str]:
    return [preset.id for preset in load_catalog().presets]


def _spec(kind: str, name: str) -> GenerationSpec:
    if kind == "template":
        return GenerationSpec(PROJECT, name)
    preset = load_catalog().preset(name)
    return GenerationSpec(
        PROJECT,
        preset.template,
        preset=preset.id,
        features=EVERYTHING_FEATURES if kind == "everything" else RICH_FEATURES,
        dependency_files="generated",
    )


_PROJECTS = (
    [("template", t) for t in _templates()]
    + [("preset", p) for p in _presets()]
    + [("everything", p) for p in _presets()]
)


@pytest.fixture(scope="module", params=_PROJECTS, ids=lambda p: f"{p[0]}-{p[1]}")
def project(request: pytest.FixtureRequest, tmp_path_factory: Any) -> Path:
    kind, name = request.param
    target = tmp_path_factory.mktemp(f"{kind}-{name}") / "lintapp"
    generate(_spec(kind, name), target, secret_factory=seeded_secret_factory("lint"))
    return Path(target)


def _run(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", *args],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )


def _ruff_installed() -> bool:
    return importlib.util.find_spec("ruff") is not None


def test_black_accepts_the_generated_project(project: Path) -> None:
    result = _run(project, "black", "--check", ".")

    assert result.returncode == 0, result.stdout + result.stderr


def test_isort_accepts_the_generated_project(project: Path) -> None:
    result = _run(project, "isort", "--check-only", ".")

    assert result.returncode == 0, result.stdout + result.stderr


def test_ruff_check_accepts_the_generated_project(project: Path) -> None:
    if not _ruff_installed():
        pytest.skip("ruff is not installed")

    result = _run(project, "ruff", "check", "--no-cache", ".")

    assert result.returncode == 0, result.stdout + result.stderr


def test_ruff_format_accepts_the_generated_project(project: Path) -> None:
    if not _ruff_installed():
        pytest.skip("ruff is not installed")

    result = _run(project, "ruff", "format", "--no-cache", "--check", ".")

    assert result.returncode == 0, result.stdout + result.stderr


def _rendered_ruff_table() -> Dict[str, Any]:
    snippet = (
        get_environment()
        .get_template("tooling/ruff_toml.j2")
        .render(package_dir="src", pkg="src")
    )
    table: Dict[str, Any] = tomllib.loads(snippet)["tool"]["ruff"]
    return table


def _template_tool_tables(template: str) -> Dict[str, Any]:
    text = (TEMPLATE_ROOT / template / "pyproject.toml-tpl").read_text("utf-8")
    tables: Dict[str, Any] = tomllib.loads(text).get("tool", {})
    return tables


@pytest.mark.parametrize("template", sorted(set(_templates()) - UNCONFIGURED))
def test_template_ships_the_ruff_block_of_the_init_option(template: str) -> None:
    assert _template_tool_tables(template)["ruff"] == _rendered_ruff_table()


@pytest.mark.parametrize("template", sorted(UNCONFIGURED))
def test_hello_ships_no_tool_configuration(template: str) -> None:
    tables = _template_tool_tables(template)

    assert not {"ruff", "black", "isort", "mypy"} & set(tables)


def test_single_module_is_a_package_with_the_layered_tool_settings() -> None:
    """isort and ``mypy src`` need the profile and an importable package."""
    single = _template_tool_tables("fastapi-single-module")
    layered = _template_tool_tables("fastapi-default")

    assert (TEMPLATE_ROOT / "fastapi-single-module/src/__init__.py-tpl").is_file()
    for table in ("black", "isort", "mypy"):
        assert single[table] == layered[table], table
    assert single["isort"]["profile"] == "black"
