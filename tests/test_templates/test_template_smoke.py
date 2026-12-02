# --------------------------------------------------------------------------
# Template smoke test, written to be meaningful on a Windows CI runner.
#
# Every template is generated without a virtualenv while text-mode writes
# behave as on Windows (a missing ``newline=`` turns "\n" into "\r\n", see
# tests/windows_sim). The generated project must then
#
# - contain no CRLF in any file,
# - compile every ``.py`` file,
# - point ``[tool.fastapi-fastkit].app_module`` at a file that exists,
# - ship a local ``.env`` with its own SECRET_KEY next to ``.env.example``.
#
# A full-feature ``init --config`` project is held to the same line-ending
# rule for every package manager and preset.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import os
import re
import tomllib
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
from click.testing import CliRunner

from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.settings import FastkitConfig
from tests.windows_sim import crlf_files, windows_newline_default

_SECRET_KEY_RE = re.compile(r"^[ \t]*(?:export[ \t]+)?SECRET_KEY[ \t]*=(.*)$", re.M)


def _templates() -> List[str]:
    root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
    return sorted(
        d.name
        for d in root.iterdir()
        if d.is_dir() and d.name not in {"__pycache__", "modules"}
    )


def _generate(template: str, workspace: Path, name: str = "smoke-app") -> Path:
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(workspace)
    options = ScaffoldOptions(
        project_name=name,
        author="bnbong",
        author_email="bbbong9@gmail.com",
        description="template smoke test",
        package_manager="pip",
        template=template,
        with_venv=False,
        with_install=False,
    )
    with windows_newline_default():
        result = ProjectScaffolder(settings, options).run()
    return Path(result.project_dir)


def _secret_key(path: Path) -> Optional[str]:
    match = _SECRET_KEY_RE.search(path.read_text(encoding="utf-8"))
    return match.group(1).strip() if match else None


def _app_module_file(project: Path) -> Path:
    pyproject = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))
    app_module = pyproject["tool"]["fastapi-fastkit"]["app_module"]
    module = app_module.split(":", 1)[0]
    return project.joinpath(*module.split(".")).with_suffix(".py")


@pytest.mark.parametrize("template", _templates())
def test_generated_template_is_portable(template: str, tmp_path: Path) -> None:
    # given / when
    project = _generate(template, tmp_path)

    # then: no CRLF anywhere, even with Windows' newline translation active
    assert crlf_files(project) == []

    # every Python file compiles
    for source in sorted(project.rglob("*.py")):
        compile(source.read_bytes(), str(source), "exec")

    # the recorded entrypoint exists
    main_file = _app_module_file(project)
    assert main_file.is_file(), f"app_module points at missing {main_file}"

    # the local .env carries its own key, never the example's
    example = project / ".env.example"
    env = project / ".env"
    if example.is_file():
        assert env.is_file()
        assert b"\r" not in env.read_bytes()
        example_key = _secret_key(example)
        if example_key is not None:
            key = _secret_key(env)
            assert key is not None and key != example_key
            assert len(key) >= 43


def test_two_generations_get_different_secret_keys(tmp_path: Path) -> None:
    first = _generate("fastapi-default", tmp_path / "one")
    second = _generate("fastapi-default", tmp_path / "two")

    first_key = _secret_key(first / ".env")
    second_key = _secret_key(second / ".env")
    assert first_key and second_key and first_key != second_key


FULL_CONFIG: Dict[str, Any] = {
    "project_name": "fullapp",
    "author": "bnbong",
    "author_email": "bbbong9@gmail.com",
    "description": "every feature at once",
    "database": {"type": "PostgreSQL"},
    "authentication": {"type": "JWT"},
    "async_tasks": {"type": "Celery"},
    "caching": {"type": "Redis"},
    "monitoring": "Prometheus",
    "logging": {"type": "structured"},
    "testing": "Advanced",
    "migrations": {"type": "Alembic"},
    "tooling": ["ruff", "pre-commit", "github-actions", "devcontainer", "makefile"],
    "deployment": ["Docker", "docker-compose"],
    "utilities": ["CORS", "Rate-Limiting", "WebSocket", "Pagination"],
}


#: Every preset once (with pip) and every other package manager once.
_CONFIG_MATRIX = [
    ("pip", preset) for preset in PresetLayoutStrategist.supported_presets()
]
_CONFIG_MATRIX += [(manager, "single-module") for manager in ("uv", "pdm", "poetry")]


@pytest.mark.parametrize("package_manager,preset", _CONFIG_MATRIX)
def test_full_feature_config_project_has_no_crlf(
    package_manager: str, preset: str, tmp_path: Path
) -> None:
    # given
    config = dict(FULL_CONFIG, package_manager=package_manager, preset=preset)
    config_path = tmp_path / "fastkit.config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    previous = os.getcwd()
    os.chdir(tmp_path)

    # when
    try:
        with windows_newline_default():
            result = CliRunner().invoke(
                fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
            )
    finally:
        os.chdir(previous)

    # then
    project = tmp_path / "fullapp"
    assert result.exit_code == 0, result.output
    assert project.is_dir(), result.output
    assert crlf_files(project) == []
    assert _app_module_file(project).is_file()
