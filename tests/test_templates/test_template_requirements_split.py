# --------------------------------------------------------------------------
# Templates with a Docker image keep runtime and development requirements
# apart: requirements.txt (installed by the image) holds runtime pins only,
# requirements-dev.txt adds the dev group's tools on top of it.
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

TEMPLATES = ["fastapi-sqlmodel", "fastapi-auth-jwt", "fastapi-llm-agent"]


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
    pins: Dict[str, str] = {}
    for line in _requirement_lines(text):
        assert "==" in line, line
        name, version = line.split("==", 1)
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


@pytest.mark.parametrize("template", TEMPLATES)
def test_requirements_txt_holds_runtime_packages_only(template: str) -> None:
    pyproject = _pyproject(template)
    pins = _pins(_read(template, "requirements.txt-tpl"))
    dev_names = {_name(dep) for dep in pyproject["dev"]}

    assert not dev_names & set(pins)
    assert {_name(dep) for dep in pyproject["runtime"]} <= set(pins)


@pytest.mark.parametrize("template", TEMPLATES)
def test_requirements_dev_txt_adds_the_dev_group_to_requirements_txt(
    template: str,
) -> None:
    text = _read(template, "requirements-dev.txt-tpl")
    pins = _pins(text)

    assert text.splitlines()[0] == "-r requirements.txt"
    assert text.endswith("\n")
    for dep in _pyproject(template)["dev"]:
        name, floor = dep.split(">=", 1)
        assert pins.get(_name(name)) == floor, dep
    assert set(pins) == {_name(dep) for dep in _pyproject(template)["dev"]}


@pytest.mark.parametrize("template", TEMPLATES)
def test_dockerfile_installs_requirements_txt_only(template: str) -> None:
    dockerfile = _read(template, "Dockerfile-tpl")

    assert "COPY requirements.txt ." in dockerfile
    assert "pip install --no-cache-dir -r requirements.txt" in dockerfile
    assert "requirements-dev" not in dockerfile


@pytest.mark.parametrize("template", TEMPLATES)
def test_readme_installs_requirements_dev_txt_for_development(template: str) -> None:
    readme = _read(template, "README.md-tpl")

    assert "├── requirements-dev.txt\n" in readme
    assert "install -r requirements-dev.txt" in readme
