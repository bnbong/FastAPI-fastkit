# --------------------------------------------------------------------------
# Testcases of the single-file project rule behind the addroute refusal: a
# root-level main.py is a single-file project only when no other
# application package sits beside it.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path

import pytest

from fastapi_fastkit.backend import main as backend
from fastapi_fastkit.backend.route_generators import (
    SingleFileProjectError,
    is_single_file_project,
    plan_new_route,
)

FASTKIT_PYPROJECT = (
    '[project]\nname = "demo"\nversion = "0.1.0"\n\n'
    '[tool.fastapi-fastkit]\nmanaged = true\napp_module = "main:app"\n'
)


def _root_main_project(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text(FASTKIT_PYPROJECT, encoding="utf-8")
    (root / "main.py").write_text(
        "from fastapi import FastAPI\n\napp = FastAPI()\n", encoding="utf-8"
    )
    tests = root / "tests"
    tests.mkdir()
    (tests / "test_main.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    return root


def _single_file(project: Path) -> bool:
    layout = backend.resolve_project_layout(str(project))
    return is_single_file_project(str(project), layout)


def _write(path: Path, content: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.mark.parametrize("package", ["routes", "routers", "app", "src", "service"])
def test_root_main_with_an_application_package_is_modular(
    tmp_path: Path, package: str
) -> None:
    project = _root_main_project(tmp_path / "proj")
    _write(project / package / "__init__.py")
    _write(project / package / "items.py", "router = None\n")

    assert not _single_file(project)
    # addroute plans the route as it did before single-file projects existed
    plan = plan_new_route(str(project), "users")
    assert plan.details


def test_namespace_package_counts(tmp_path: Path) -> None:
    project = _root_main_project(tmp_path / "proj")
    _write(project / "app" / "routers" / "items.py", "router = None\n")

    assert not _single_file(project)


@pytest.mark.parametrize("package", ["api", "domains"])
def test_route_package_counts_even_when_empty(tmp_path: Path, package: str) -> None:
    project = _root_main_project(tmp_path / "proj")
    (project / package).mkdir()

    assert not _single_file(project)


def _tooling(project: Path) -> None:
    """Directories beside main.py that are not application packages."""
    _write(project / ".venv" / "lib" / "site.py")
    _write(project / "myenv" / "pyvenv.cfg", "home = /usr/bin\n")
    _write(project / "myenv" / "lib" / "site.py")
    _write(project / "__pycache__" / "main.cpython-312.pyc")
    _write(project / ".pytest_cache" / "README.md")
    _write(project / "docs" / "conf.py")
    _write(project / "scripts" / "run.sh")
    _write(project / "scripts" / "helper.py")
    _write(project / "build" / "lib" / "main.py")
    _write(project / "dist" / "demo.tar.gz")
    _write(project / "demo.egg-info" / "PKG-INFO")
    _write(project / "static-files" / "gen.py")
    _write(project / "static" / "style.css")
    _write(project / "class" / "x.py")


def test_tooling_directories_do_not_make_it_modular(tmp_path: Path) -> None:
    project = _root_main_project(tmp_path / "proj")
    _tooling(project)

    assert _single_file(project)
    with pytest.raises(SingleFileProjectError):
        plan_new_route(str(project), "users")


def test_package_without_python_code_does_not_count(tmp_path: Path) -> None:
    project = _root_main_project(tmp_path / "proj")
    _write(project / "templates" / "index.html")
    _write(project / "data" / "nested" / "items.json")

    assert _single_file(project)


def test_unreadable_project_dir_has_no_packages(tmp_path: Path) -> None:
    layout = {
        "main": str(tmp_path / "missing" / "main.py"),
        "package_dir": str(tmp_path / "missing"),
    }

    assert is_single_file_project(str(tmp_path / "missing"), layout)
