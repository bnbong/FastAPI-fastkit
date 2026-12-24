# --------------------------------------------------------------------------
# Every template keeps runtime and development requirements apart:
# requirements.txt (what a Docker image installs) holds runtime packages
# only, requirements-dev.txt adds the dev group's tools on top of it. Most
# templates pin the full runtime closure (freeze style); the Docker-based
# ones list their direct dependencies.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
import tomllib
from pathlib import Path
from typing import Dict, List

import pytest

from fastapi_fastkit.core.settings import FastkitConfig

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)

#: Templates with a Dockerfile; their files list direct dependencies.
DOCKER_TEMPLATES = ["fastapi-sqlmodel", "fastapi-auth-jwt", "fastapi-llm-agent"]

#: Templates whose requirements files pin the whole dependency closure
#: (``fastapi-hello`` lists its four direct dependencies with floors).
FREEZE_TEMPLATES = [
    "fastapi-default",
    "fastapi-domain-starter",
    "fastapi-single-module",
    "fastapi-custom-response",
    "fastapi-mcp",
    "fastapi-hello",
    "fastapi-report-worker",
]

TEMPLATES = DOCKER_TEMPLATES + FREEZE_TEMPLATES

#: Dev-group packages a runtime dependency also needs (fastapi-mcp's client
#: uses httpx), so they stay in requirements.txt.
RUNTIME_AS_WELL = {"fastapi-mcp": {"httpx"}}


def _canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _name(requirement: str) -> str:
    return _canonical(re.split(r"[<>=!~;\[ ]", requirement.strip(), maxsplit=1)[0])


def _requirement_lines(text: str) -> List[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith(("#", "-"))
    ]


def _pins(text: str) -> Dict[str, str]:
    """Package name -> version of ``name==version`` or ``name>=version`` lines."""
    pins: Dict[str, str] = {}
    for line in _requirement_lines(text):
        requirement = line.split(";", 1)[0].strip()
        operator = "==" if "==" in requirement else ">="
        assert operator in requirement, line
        name, version = requirement.split(operator, 1)
        pins[_name(name)] = version
    return pins


def _read(template: str, name: str) -> str:
    return (TEMPLATE_ROOT / template / name).read_text(encoding="utf-8")


def _pyproject(template: str) -> Dict[str, List[str]]:
    data = tomllib.loads(_read(template, "pyproject.toml-tpl"))
    return {
        "runtime": data["project"]["dependencies"],
        "dev": data["dependency-groups"]["dev"],
    }


def test_every_template_is_covered() -> None:
    templates = {
        d.name
        for d in TEMPLATE_ROOT.iterdir()
        if d.is_dir() and d.name not in {"__pycache__", "modules"}
    }

    assert templates == set(TEMPLATES)


@pytest.mark.parametrize("template", TEMPLATES)
def test_requirements_txt_holds_runtime_packages_only(template: str) -> None:
    pyproject = _pyproject(template)
    pins = _pins(_read(template, "requirements.txt-tpl"))
    dev_names = {_name(dep) for dep in pyproject["dev"]}

    assert not dev_names & set(pins) - RUNTIME_AS_WELL.get(template, set())
    assert {_name(dep) for dep in pyproject["runtime"]} <= set(pins)


@pytest.mark.parametrize("template", TEMPLATES)
def test_requirements_dev_txt_adds_the_dev_group_to_requirements_txt(
    template: str,
) -> None:
    text = _read(template, "requirements-dev.txt-tpl")
    pins = _pins(text)
    runtime_pins = _pins(_read(template, "requirements.txt-tpl"))
    dev_names = {_name(dep) for dep in _pyproject(template)["dev"]}

    assert text.splitlines()[0] == "-r requirements.txt"
    assert text.endswith("\n")
    assert not set(pins) & set(runtime_pins)
    for dep in _pyproject(template)["dev"]:
        name, floor = dep.split(">=", 1)
        assert {**runtime_pins, **pins}.get(_name(name)) == floor, dep
    if template in DOCKER_TEMPLATES:
        assert set(pins) == dev_names
    else:
        # The freeze-style files also pin the dev tools' own dependencies.
        assert dev_names - RUNTIME_AS_WELL.get(template, set()) <= set(pins)


@pytest.mark.parametrize("template", DOCKER_TEMPLATES)
def test_dockerfile_installs_requirements_txt_only(template: str) -> None:
    dockerfile = _read(template, "Dockerfile-tpl")

    assert "COPY requirements.txt ." in dockerfile
    assert "pip install --no-cache-dir -r requirements.txt" in dockerfile
    assert "requirements-dev" not in dockerfile


@pytest.mark.parametrize("template", TEMPLATES)
def test_readme_installs_requirements_dev_txt_for_development(template: str) -> None:
    readme = _read(template, "README.md-tpl")

    assert re.search(r"[├└]── requirements-dev\.txt\b", readme)
    assert "install -r requirements-dev.txt" in readme
