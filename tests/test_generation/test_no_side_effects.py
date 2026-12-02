# --------------------------------------------------------------------------
# generate() runs without subprocesses, tool lookups, prompts, console
# output or network access.
#
# Every such entry point is replaced by a function that fails the test, and
# generation is run for every template, every preset with two feature-rich
# selections, every stack list and every package manager. A second test
# checks statically that the generation package does not import click, rich
# or subprocess itself.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import os
import shutil
import socket
import subprocess
import tomllib
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

import click
import pytest
import rich.console

import fastapi_fastkit.generation as generation_package
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import GenerationSpec, ProjectInfo, generate

MANAGERS = ["pip", "uv", "pdm", "poetry"]

RICH_FEATURES: Dict[str, Any] = {
    "database": "SQLite",
    "authentication": "JWT",
    "testing": "Coverage",
    "migrations": "Alembic",
    "logging": "structured",
    "tooling": ("ruff", "pre-commit", "github-actions", "makefile", "devcontainer"),
    "deployment": ("Docker", "docker-compose"),
}

#: The dependency lists of fastkit 1.x's stack question (stack mode stays
#: part of the generation API).
STACKS: Dict[str, List[str]] = {
    "minimal": ["fastapi", "uvicorn", "pydantic", "pydantic-settings"],
    "standard": [
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "alembic",
        "pytest",
        "pydantic",
        "pydantic-settings",
    ],
    "full": [
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "alembic",
        "pytest",
        "redis",
        "celery",
        "pydantic",
        "pydantic-settings",
    ],
}

SERVICE_FEATURES: Dict[str, Any] = {
    "database": "PostgreSQL",
    "async_tasks": "Celery",
    "caching": "Redis",
    "monitoring": "Prometheus",
    "testing": "Basic",
}


def _forbidden(name: str) -> Any:
    def fail(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError(f"generate() must not call {name}")

    return fail


@pytest.fixture(autouse=True)
def forbid_side_effects(monkeypatch: pytest.MonkeyPatch) -> None:
    for module, names in (
        (subprocess, ("run", "Popen", "call", "check_call", "check_output")),
        (shutil, ("which",)),
        (os, ("system",)),
        (click, ("echo", "secho", "prompt", "confirm")),
        (urllib.request, ("urlopen",)),
    ):
        for name in names:
            monkeypatch.setattr(module, name, _forbidden(f"{module.__name__}.{name}"))
    for name in ("print", "input", "status"):
        monkeypatch.setattr(rich.console.Console, name, _forbidden(f"Console.{name}"))
    monkeypatch.setattr(socket.socket, "connect", _forbidden("socket.connect"))


def _templates() -> List[str]:
    root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
    return sorted(
        d.name for d in root.iterdir() if (d / "pyproject.toml-tpl").is_file()
    )


def _check(result: Any) -> None:
    assert result.files
    assert result.messages
    tomllib.loads(Path(result.project_dir, "pyproject.toml").read_text("utf-8"))


@pytest.mark.parametrize("template", _templates())
def test_template_mode(template: str, tmp_path: Path) -> None:
    spec = GenerationSpec(ProjectInfo("side-effects", "me", "me@example.com"), template)

    _check(generate(spec, tmp_path / "p"))


@pytest.mark.parametrize("features", [RICH_FEATURES, SERVICE_FEATURES])
@pytest.mark.parametrize("preset", PresetLayoutStrategist.supported_presets())
def test_features_mode(preset: str, features: Dict[str, Any], tmp_path: Path) -> None:
    spec = GenerationSpec(
        ProjectInfo("side-effects"),
        PresetLayoutStrategist(preset).base_template,
        preset=preset,
        features=features,
        dependency_files="generated",
    )

    _check(generate(spec, tmp_path / "p"))


@pytest.mark.parametrize("stack", sorted(STACKS))
def test_stack_mode(stack: str, tmp_path: Path) -> None:
    spec = GenerationSpec(
        ProjectInfo("side-effects"),
        "fastapi-single-module",
        dependency_files="generated",
        extra_dependencies=tuple(STACKS[stack]),
    )

    _check(generate(spec, tmp_path / "p"))


@pytest.mark.parametrize("manager", MANAGERS)
def test_every_package_manager(manager: str, tmp_path: Path) -> None:
    features = generate(
        GenerationSpec(
            ProjectInfo("side-effects"),
            "fastapi-domain-starter",
            preset="domain-starter",
            features=RICH_FEATURES,
            dependency_files="generated",
            package_manager=manager,
        ),
        tmp_path / "features",
    )
    stack = generate(
        GenerationSpec(
            ProjectInfo("side-effects"),
            "fastapi-single-module",
            dependency_files="generated",
            package_manager=manager,
            extra_dependencies=tuple(STACKS["full"]),
        ),
        tmp_path / "stack",
    )
    template = generate(
        GenerationSpec(
            ProjectInfo("side-effects"), "fastapi-default", package_manager=manager
        ),
        tmp_path / "template",
    )

    for result in (features, stack, template):
        _check(result)
        assert result.metadata["package_manager"] == manager


def test_generation_package_imports_no_click_rich_or_subprocess() -> None:
    package_dir = Path(generation_package.__file__).parent
    forbidden = {"click", "rich", "subprocess"}
    offenders = []
    for path in sorted(package_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            else:
                continue
            for name in names:
                if name.split(".")[0] in forbidden:
                    offenders.append(f"{path.name}: {name}")
    assert offenders == []
    assert len(list(package_dir.glob("*.py"))) >= 6


def test_the_guard_catches_a_tool_probe(tmp_path: Path) -> None:
    """Sanity check: probing an installed tool trips the fixture."""
    from fastapi_fastkit.backend.package_managers import UvManager

    with pytest.raises(AssertionError, match="must not call"):
        UvManager(str(tmp_path)).is_available()
