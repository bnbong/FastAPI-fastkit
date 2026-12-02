# --------------------------------------------------------------------------
# Generated pyproject.toml across every template and package manager.
#
# ``init``-style generation (an explicit dependency list) makes the package
# manager write its dependencies into the template's pyproject.toml. The
# result must stay valid TOML, keep the template's Python floor (never the
# old hard-coded 3.8), its [tool.*] tables and the fastkit marker. No
# virtualenv is created and nothing is installed, so no network is needed;
# the manager binaries are reported available so the requested manager is
# the one exercised whatever is installed on the machine.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import os
import tomllib
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.settings import FastkitConfig

_MANAGERS = {
    "pip": "pip_manager.PipManager",
    "uv": "uv_manager.UvManager",
    "pdm": "pdm_manager.PdmManager",
    "poetry": "poetry_manager.PoetryManager",
}

_DEPENDENCIES = ["fastapi", "uvicorn[standard]", "pydantic-settings>=2.0"]


def _templates() -> List[str]:
    root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
    return sorted(
        d.name
        for d in root.iterdir()
        if d.is_dir() and (d / "pyproject.toml-tpl").is_file()
    )


def _template_pyproject(template: str) -> Dict[str, Any]:
    path = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT) / template / "pyproject.toml-tpl"
    return tomllib.loads(path.read_text(encoding="utf-8"))


def test_every_template_is_covered() -> None:
    assert len(_templates()) == 10


@pytest.mark.parametrize("manager", sorted(_MANAGERS))
@pytest.mark.parametrize("template", _templates())
def test_generated_pyproject_keeps_template_configuration(
    template: str, manager: str, tmp_path: Path
) -> None:
    # given
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(tmp_path)
    options = ScaffoldOptions(
        project_name="pyproject-app",
        author="bnbong",
        author_email="bbbong9@gmail.com",
        description="pyproject merge test",
        package_manager=manager,
        template=template,
        dependencies=list(_DEPENDENCIES),
        with_venv=False,
        with_install=False,
    )
    target = f"fastapi_fastkit.backend.package_managers.{_MANAGERS[manager]}"

    # when
    with patch(f"{target}.is_available", return_value=True):
        result = ProjectScaffolder(settings, options).run()

    # then
    pyproject = Path(result.project_dir) / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    template_data = _template_pyproject(template)

    floor = template_data["project"]["requires-python"]
    assert data["project"]["requires-python"] == floor
    assert "3.8" not in pyproject.read_text(encoding="utf-8")

    for tool in template_data.get("tool", {}):
        if tool == "fastapi-fastkit":
            continue
        assert data["tool"][tool] == template_data["tool"][tool], tool

    fastkit = data["tool"]["fastapi-fastkit"]
    assert fastkit["managed"] is True
    assert fastkit["template"] == template
    assert fastkit["package_manager"] == manager

    assert data["project"]["dependencies"] == sorted(_DEPENDENCIES)
    if "dependency-groups" in template_data:
        assert data["dependency-groups"] == template_data["dependency-groups"]

    if manager == "poetry":
        poetry_deps = data["tool"]["poetry"]["dependencies"]
        assert poetry_deps["python"] == floor
        assert {"fastapi", "uvicorn", "pydantic-settings"} <= set(poetry_deps)
    if manager != "pip":
        requirements = Path(result.project_dir) / "requirements.txt"
        lines = requirements.read_text(encoding="utf-8").splitlines()
        assert lines == sorted(_DEPENDENCIES)


_PRESETS = ["minimal", "single-module", "classic-layered", "domain-starter"]


@pytest.mark.parametrize("tooling", [["pre-commit"], ["ruff", "pre-commit"]])
@pytest.mark.parametrize("manager", sorted(_MANAGERS))
@pytest.mark.parametrize("preset", _PRESETS)
def test_config_generation_writes_one_valid_pyproject(
    preset: str, manager: str, tooling: List[str], tmp_path: Path
) -> None:
    """``init --config``: black/ruff tables are added once, never duplicated."""
    # given
    config = {
        "project_name": "cfgapp",
        "author": "bnbong",
        "author_email": "bbbong9@gmail.com",
        "description": "config pyproject test",
        "package_manager": manager,
        "preset": preset,
        "database": {"type": "SQLite"},
        "testing": "Basic",
        "tooling": tooling,
    }
    config_path = tmp_path / "fastkit.config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    target = f"fastapi_fastkit.backend.package_managers.{_MANAGERS[manager]}"
    previous = os.getcwd()
    os.chdir(tmp_path)

    # when
    try:
        with patch(f"{target}.is_available", return_value=True):
            result = CliRunner().invoke(
                fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
            )
    finally:
        os.chdir(previous)

    # then
    assert result.exit_code == 0, result.output
    text = (tmp_path / "cfgapp" / "pyproject.toml").read_text(encoding="utf-8")
    data = tomllib.loads(text)
    template = PresetLayoutStrategist(preset).base_template
    floor = _template_pyproject(template)["project"]["requires-python"]
    assert data["project"]["requires-python"] == floor
    assert text.count("[tool.black]") <= 1
    assert data["tool"]["fastapi-fastkit"]["preset"] == preset
    if "ruff" in tooling:
        assert text.count("[tool.ruff]") == 1
    else:
        assert data["tool"]["black"]["target-version"] == ["py312"]


@pytest.mark.parametrize("manager", sorted(_MANAGERS))
def test_requested_dev_packages_join_the_template_dev_group(
    manager: str, tmp_path: Path
) -> None:
    """``testing: Basic`` adds its tools to the dev group, never to runtime."""
    # given
    config = {
        "project_name": "devgroup",
        "author": "bnbong",
        "author_email": "bbbong9@gmail.com",
        "description": "dev group test",
        "package_manager": manager,
        "preset": "classic-layered",
        "testing": "Basic",
    }
    config_path = tmp_path / "fastkit.config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    previous = os.getcwd()
    os.chdir(tmp_path)

    # when
    try:
        result = CliRunner().invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )
    finally:
        os.chdir(previous)

    # then
    assert result.exit_code == 0, result.output
    project = tmp_path / "devgroup"
    data = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))
    template_dev = _template_pyproject("fastapi-default")["dependency-groups"]["dev"]
    added = ["httpx2", "pytest-asyncio"]
    assert "pytest" not in data["project"]["dependencies"]
    assert "pytest-asyncio" not in data["project"]["dependencies"]
    dev_lines = (project / "requirements-dev.txt").read_text().splitlines()
    assert dev_lines == ["-r requirements.txt", *template_dev, *added]
    runtime_lines = (project / "requirements.txt").read_text().splitlines()
    assert not {"pytest", "pytest-asyncio"} & set(runtime_lines)
    if manager in ("uv", "pdm"):
        assert data["dependency-groups"]["dev"] == [*template_dev, *added]
    if manager == "poetry":
        poetry_dev = data["tool"]["poetry"]["group"]["dev"]["dependencies"]
        assert set(added) <= set(poetry_dev)
