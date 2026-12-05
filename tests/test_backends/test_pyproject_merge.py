# --------------------------------------------------------------------------
# pyproject.toml merging done by the package managers.
#
# Templates ship a complete pyproject.toml. The uv / PDM / Poetry managers
# must keep the template's requires-python, [tool.*] tables and the
# [tool.fastapi-fastkit] marker when they write their dependencies into it.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
import tomllib
from contextlib import ExitStack
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import Mock, patch

import pytest

from fastapi_fastkit.backend.main import generate_dependency_file_with_manager
from fastapi_fastkit.backend.package_managers.base import BasePackageManager
from fastapi_fastkit.backend.package_managers.pdm_manager import PdmManager
from fastapi_fastkit.backend.package_managers.pip_manager import PipManager
from fastapi_fastkit.backend.package_managers.poetry_manager import PoetryManager
from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    declared_requires_python,
    ensure_requires_python,
    merge_pyproject_tables,
    replace_project_dependencies,
    replace_project_version,
    split_toml_tables,
    toml_string,
    update_pep621_pyproject,
)
from fastapi_fastkit.backend.package_managers.uv_manager import UvManager
from fastapi_fastkit.core.settings import (
    DEFAULT_POETRY_PYTHON,
    DEFAULT_PYTHON_VERSION,
    DEFAULT_REQUIRES_PYTHON,
)

TEMPLATE_PYPROJECT = """\
# leading comment
[project]
name = "demo"
version = "0.1.0"
description = "[FastAPI-fastkit templated] demo"
requires-python = ">=3.13"
dependencies = [
    "fastapi>=0.1",
    "redis[hiredis]",
]

[project.optional-dependencies]
dev = ["pytest"]

[dependency-groups]
dev = [
    "pytest>=8",
    "httpx",
]

[tool.fastapi-fastkit]
managed = true

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src"]

[tool.black]
line-length = 88
target-version = ["py312"]
exclude = '''
/(
    \\.git
[not-a-table]
)/
'''

[tool.isort]
profile = "black"

[tool.mypy]
python_version = "3.12"

[tool.pytest.ini_options]
testpaths = ["tests"]
"""

DEPENDENCIES = [
    "fastapi",
    "uvicorn[standard]>=0.30",
    'tomli; python_version < "3.11"',
]

KEPT_TOOL_TABLES = ("black", "isort", "mypy", "pytest", "fastapi-fastkit", "hatch")


def _load(path: Path) -> Dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------------
# Low-level helpers
# ------------------------------------------------------------------


class TestSplitTomlTables:
    def test_round_trips_and_ignores_headers_inside_multiline_strings(self) -> None:
        blocks = split_toml_tables(TEMPLATE_PYPROJECT)

        assert "".join(text for _, text in blocks) == TEMPLATE_PYPROJECT
        names = [name for name, _ in blocks]
        assert names[0] is None
        assert "not-a-table" not in names
        assert names.count("tool.black") == 1
        assert "tool.pytest.ini_options" in names

    def test_escaped_quotes_do_not_end_a_multiline_string(self) -> None:
        # given: ``\"""`` inside a basic multi-line string is an escaped quote
        # followed by two quotes, so the header-looking lines stay inside it
        content = (
            '[project]\nname = "x"\n'
            'description = """a \\""" [not.a.table]\n[still.not]"""\n'
            'dependencies = ["old"]\n'
        )

        # when
        names = [name for name, _ in split_toml_tables(content)]
        updated = replace_project_dependencies(content, ["new"])

        # then
        assert names == [None, "project"]
        assert updated is not None
        data = tomllib.loads(updated)
        assert data["project"]["dependencies"] == ["new"]
        assert (
            data["project"]["description"]
            == tomllib.loads(content)["project"]["description"]
        )

    def test_headers_tomllib_cannot_parse_alone_are_still_split(self) -> None:
        # given: header lines that only the fallback pattern understands (the
        # caller handles text that is not valid TOML)
        content = "[tool.my key]\nx = 1\n[[ tool . other key ]]\ny = 2\n[tool.ok]\n"

        # when
        blocks = split_toml_tables(content)

        # then: names are normalised and the text still round-trips
        assert [name for name, _ in blocks] == [
            None,
            "tool.my key",
            "tool.other key",
            "tool.ok",
        ]
        assert "".join(text for _, text in blocks) == content


class TestMergePyprojectTables:
    def test_replaces_owned_tables_and_keeps_the_rest(self) -> None:
        generated = '[build-system]\nrequires = ["poetry-core"]\n'

        merged = merge_pyproject_tables(TEMPLATE_PYPROJECT, generated)
        data = tomllib.loads(merged)

        assert data["build-system"] == {"requires": ["poetry-core"]}
        assert data["project"]["requires-python"] == ">=3.13"
        for tool in KEPT_TOOL_TABLES:
            assert tool in data["tool"]
        assert merged.startswith("# leading comment\n")
        # inserted where the replaced table was, before [tool.hatch...]
        assert merged.index("[build-system]") < merged.index("[tool.hatch")

    def test_keeps_sub_tables_of_owned_tables_unless_prefix_owned(self) -> None:
        existing = (
            '[tool.poetry]\nname = "x"\n\n[tool.poetry.dependencies]\na = "*"\n'
            '\n[tool.poetry.scripts]\nserve = "a:b"\n'
        )
        generated = '[tool.poetry]\nname = "y"\n'

        kept = tomllib.loads(merge_pyproject_tables(existing, generated))
        owned = tomllib.loads(
            merge_pyproject_tables(
                existing, generated, owned_prefixes=("tool.poetry.dependencies",)
            )
        )

        assert kept == {
            "tool": {
                "poetry": {
                    "name": "y",
                    "dependencies": {"a": "*"},
                    "scripts": {"serve": "a:b"},
                }
            }
        }
        assert owned == {"tool": {"poetry": {"name": "y", "scripts": {"serve": "a:b"}}}}

    def test_appends_when_nothing_is_replaced(self) -> None:
        merged = merge_pyproject_tables(
            "[tool.black]\nline-length = 88", "[a]\nb = 1\n"
        )

        assert tomllib.loads(merged) == {
            "tool": {"black": {"line-length": 88}},
            "a": {"b": 1},
        }

    def test_crlf_existing_file_gets_crlf_tables(self) -> None:
        merged = merge_pyproject_tables(
            "[tool.black]\r\nline-length = 88\r\n", "[build-system]\nrequires = []\n"
        )

        assert merged == (
            "[tool.black]\r\nline-length = 88\r\n\r\n[build-system]\r\nrequires = []\r\n"
        )

    def test_owned_prefix_replaces_arrays_of_tables(self) -> None:
        existing = (
            '[tool.poetry]\nname = "x"\n\n'
            '[[tool.poetry.source]]\nname = "a"\nurl = "u"\n'
        )
        generated = (
            '[tool.poetry]\nname = "y"\n\n'
            '[[tool.poetry.source]]\nname = "b"\nurl = "v"\n'
        )

        merged = merge_pyproject_tables(
            existing, generated, owned_prefixes=("tool.poetry.source",)
        )

        assert tomllib.loads(merged) == {
            "tool": {"poetry": {"name": "y", "source": [{"name": "b", "url": "v"}]}}
        }

    def test_invalid_existing_toml_raises(self) -> None:
        with pytest.raises(PyprojectMergeError):
            merge_pyproject_tables("[a]\nb = \n", "[c]\nd = 1\n")


class TestProjectTableHelpers:
    def test_replace_dependencies_handles_extras_and_markers(self) -> None:
        updated = replace_project_dependencies(TEMPLATE_PYPROJECT, DEPENDENCIES)

        assert updated is not None
        data = tomllib.loads(updated)
        assert data["project"]["dependencies"] == DEPENDENCIES
        assert data["project"]["optional-dependencies"] == {"dev": ["pytest"]}

    def test_replace_dependencies_without_array(self) -> None:
        content = '[project]\nname = "x"\n\n[tool.black]\n'

        assert replace_project_dependencies(content, ["a"]) is None
        inserted = replace_project_dependencies(content, ["a"], insert_missing=True)
        assert inserted is not None
        assert tomllib.loads(inserted)["project"]["dependencies"] == ["a"]

    def test_replace_dependencies_without_project_table(self) -> None:
        content = "[tool.black]\nline-length = 88\n"

        assert replace_project_dependencies(content, ["a"]) is None
        assert replace_project_dependencies(content, ["a"], insert_missing=True) is None

    def test_replace_dependencies_refuses_a_dependencies_table(self) -> None:
        # given: valid TOML, but ``dependencies`` is a sub-table, not an array
        content = '[project]\nname = "x"\n\n[project.dependencies]\na = "1"\n'

        # when / then
        with pytest.raises(PyprojectMergeError, match="cannot edit safely"):
            replace_project_dependencies(content, ["b"])

    def test_update_pep621_without_project_table_merges(self) -> None:
        existing = "[tool.black]\nline-length = 88\n"
        generated = '[project]\nname = "p"\ndependencies = ["a"]\n'

        updated = update_pep621_pyproject(existing, generated, ["a"])

        assert tomllib.loads(updated) == {
            "tool": {"black": {"line-length": 88}},
            "project": {"name": "p", "dependencies": ["a"]},
        }
        assert updated.startswith(existing)

    def test_ensure_requires_python_keeps_template_value(self) -> None:
        assert ensure_requires_python(TEMPLATE_PYPROJECT) == TEMPLATE_PYPROJECT

    def test_ensure_requires_python_fills_default(self) -> None:
        content = '[project]\nname = "x"\n\n[tool.black]\nline-length = 88\n'

        data = tomllib.loads(ensure_requires_python(content))

        assert data["project"]["requires-python"] == DEFAULT_REQUIRES_PYTHON
        assert data["tool"]["black"] == {"line-length": 88}

    def test_declared_requires_python(self) -> None:
        assert declared_requires_python(TEMPLATE_PYPROJECT) == ">=3.13"
        poetry = '[tool.poetry.dependencies]\npython = "^3.12"\n'
        assert declared_requires_python(poetry) == "^3.12"
        assert declared_requires_python("[tool.black]\nx = 1\n") is None

    def test_update_pep621_without_existing_file(self) -> None:
        assert update_pep621_pyproject(None, "[x]\n", ["a"]) == "[x]\n"

    def test_toml_string_escapes_user_input(self) -> None:
        value = 'say "hi"\\ \n\tok\x01'

        assert tomllib.loads(f"v = {toml_string(value)}")["v"] == value


def test_shared_python_defaults() -> None:
    assert DEFAULT_PYTHON_VERSION == "3.12"
    assert DEFAULT_REQUIRES_PYTHON == ">=3.12"
    assert DEFAULT_POETRY_PYTHON == "^3.12"


# ------------------------------------------------------------------
# Package managers
# ------------------------------------------------------------------

PYPROJECT_MANAGERS = [UvManager, PdmManager, PoetryManager]


def _generate(manager_cls: type, project: Path) -> Dict[str, Any]:
    manager: BasePackageManager = manager_cls(str(project))
    manager.generate_dependency_file(
        DEPENDENCIES, "demo", 'Au "thor"', "a@example.com", 'A "quoted" project'
    )
    return _load(project / "pyproject.toml")


def _dependency_names(data: Dict[str, Any], manager_cls: type) -> List[str]:
    if manager_cls is PoetryManager:
        deps = data["tool"]["poetry"]["dependencies"]
        return sorted(name for name in deps if name != "python")
    return sorted(
        re.split(r"[\[;<>=~! ]", dep, maxsplit=1)[0]
        for dep in data["project"]["dependencies"]
    )


@pytest.mark.parametrize("manager_cls", PYPROJECT_MANAGERS)
class TestManagerKeepsTemplatePyproject:
    def test_template_tables_survive(self, manager_cls: type, tmp_path: Path) -> None:
        # given
        (tmp_path / "pyproject.toml").write_text(
            TEMPLATE_PYPROJECT, encoding="utf-8", newline="\n"
        )

        # when
        data = _generate(manager_cls, tmp_path)

        # then
        assert data["project"]["requires-python"] == ">=3.13"
        for tool in KEPT_TOOL_TABLES:
            assert tool in data["tool"], tool
        assert data["tool"]["fastapi-fastkit"] == {"managed": True}
        assert data["dependency-groups"]["dev"] == ["pytest>=8", "httpx"]
        assert data["tool"]["black"]["target-version"] == ["py312"]
        if manager_cls is PoetryManager:
            assert data["tool"]["poetry"]["dependencies"]["python"] == ">=3.13"
            assert data["tool"]["poetry"]["group"]["dev"]["dependencies"] == {
                "pytest": ">=8",
                "httpx": "*",
            }
            assert data["build-system"]["build-backend"] == "poetry.core.masonry.api"
        else:
            assert data["project"]["dependencies"] == DEPENDENCIES
            assert data["build-system"]["build-backend"] == "hatchling.build"
        assert _dependency_names(data, manager_cls) == ["fastapi", "tomli", "uvicorn"]

    def test_crlf_file_keeps_crlf(self, manager_cls: type, tmp_path: Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_bytes(TEMPLATE_PYPROJECT.replace("\n", "\r\n").encode())

        _generate(manager_cls, tmp_path)

        raw = pyproject.read_bytes()
        assert raw.count(b"\n") == raw.count(b"\r\n")

    def test_without_existing_file_uses_shared_floor(
        self, manager_cls: type, tmp_path: Path
    ) -> None:
        data = _generate(manager_cls, tmp_path)

        if manager_cls is PoetryManager:
            python = data["tool"]["poetry"]["dependencies"]["python"]
            assert python == DEFAULT_POETRY_PYTHON
            assert data["tool"]["poetry"]["description"] == 'A "quoted" project'
        else:
            assert data["project"]["requires-python"] == DEFAULT_REQUIRES_PYTHON
            assert data["project"]["description"] == 'A "quoted" project'
        assert _dependency_names(data, manager_cls) == ["fastapi", "tomli", "uvicorn"]

    def test_template_without_floor_gets_shared_floor(
        self, manager_cls: type, tmp_path: Path
    ) -> None:
        content = TEMPLATE_PYPROJECT.replace('requires-python = ">=3.13"\n', "")
        (tmp_path / "pyproject.toml").write_text(content, encoding="utf-8")

        data = _generate(manager_cls, tmp_path)

        if manager_cls is PoetryManager:
            python = data["tool"]["poetry"]["dependencies"]["python"]
            assert python == DEFAULT_POETRY_PYTHON
        else:
            assert data["project"]["requires-python"] == DEFAULT_REQUIRES_PYTHON

    def test_invalid_existing_file_is_backed_up_then_replaced(
        self, manager_cls: type, tmp_path: Path
    ) -> None:
        (tmp_path / "pyproject.toml").write_text("[project\nbroken", encoding="utf-8")

        with patch(
            "fastapi_fastkit.backend.package_managers.base.print_warning"
        ) as warning:
            data = _generate(manager_cls, tmp_path)

        assert _dependency_names(data, manager_cls) == ["fastapi", "tomli", "uvicorn"]
        backup = tmp_path / "pyproject.toml.bak"
        assert backup.read_text(encoding="utf-8") == "[project\nbroken"
        assert "pyproject.toml.bak" in warning.call_args.args[0]

    def test_existing_backup_is_not_overwritten(
        self, manager_cls: type, tmp_path: Path
    ) -> None:
        (tmp_path / "pyproject.toml").write_text("[broken", encoding="utf-8")
        (tmp_path / "pyproject.toml.bak").write_text("older", encoding="utf-8")

        _generate(manager_cls, tmp_path)

        assert (tmp_path / "pyproject.toml.bak").read_text(encoding="utf-8") == "older"
        assert (tmp_path / "pyproject.toml.bak.1").read_text(encoding="utf-8") == (
            "[broken"
        )

    def test_second_run_is_stable(self, manager_cls: type, tmp_path: Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(TEMPLATE_PYPROJECT, encoding="utf-8", newline="\n")

        _generate(manager_cls, tmp_path)
        first = pyproject.read_text(encoding="utf-8")
        _generate(manager_cls, tmp_path)

        assert pyproject.read_text(encoding="utf-8") == first


def test_poetry_minimal_pyproject_uses_shared_floor(tmp_path: Path) -> None:
    PoetryManager(str(tmp_path))._create_minimal_pyproject()

    data = _load(tmp_path / "pyproject.toml")
    assert data["tool"]["poetry"]["dependencies"]["python"] == DEFAULT_POETRY_PYTHON


# ------------------------------------------------------------------
# pip availability / auto-detection
# ------------------------------------------------------------------


class TestPipAvailability:
    @patch("fastapi_fastkit.backend.package_managers.base.subprocess.run")
    def test_available_without_host_pip_when_venv_can_bootstrap(
        self, mock_run: Mock, tmp_path: Path
    ) -> None:
        import subprocess

        def fake_run(command: List[str], **_: Any) -> Mock:
            if "pip" in command:
                raise subprocess.CalledProcessError(1, command)
            return Mock(returncode=0)

        mock_run.side_effect = fake_run

        assert PipManager(str(tmp_path)).is_available() is True
        probe = mock_run.call_args_list[-1].args[0]
        assert probe[-1] == "import ensurepip, venv"


@pytest.mark.parametrize("manager", ["pip", "uv", "pdm", "poetry"])
def test_dependency_file_rendering_never_probes(tmp_path: Path, manager: str) -> None:
    """The requested manager renders the files whether or not it is installed."""
    (tmp_path / "pyproject.toml").write_text(TEMPLATE_PYPROJECT, encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("stale==1.0\n", encoding="utf-8")

    with ExitStack() as stack:
        for cls in (PipManager, UvManager, PdmManager, PoetryManager):
            stack.enter_context(
                patch.object(cls, "is_available", side_effect=AssertionError("probed"))
            )
        generate_dependency_file_with_manager(str(tmp_path), DEPENDENCIES, manager)

    requirements = (tmp_path / "requirements.txt").read_text(encoding="utf-8")
    assert requirements.splitlines() == DEPENDENCIES


def test_dev_dependencies_go_to_requirements_dev_txt(tmp_path: Path) -> None:
    """With dev dependencies a non-pip manager also writes requirements-dev.txt."""
    (tmp_path / "pyproject.toml").write_text(TEMPLATE_PYPROJECT, encoding="utf-8")

    generate_dependency_file_with_manager(
        str(tmp_path), DEPENDENCIES, "uv", dev_dependencies=["pytest"]
    )

    assert (tmp_path / "requirements.txt").read_text(encoding="utf-8").splitlines() == (
        DEPENDENCIES
    )
    assert (tmp_path / "requirements-dev.txt").read_text(
        encoding="utf-8"
    ).splitlines() == ["-r requirements.txt", "pytest"]
    assert _load(tmp_path / "pyproject.toml")["dependency-groups"]["dev"] == ["pytest"]


# --------------------------------------------------------------------------
# replace_project_version (a config file's ``version``)
# --------------------------------------------------------------------------


class TestReplaceProjectVersion:
    def test_replaces_the_project_and_poetry_versions_only(self) -> None:
        content = (
            "[project]\n"
            'name = "p"\n'
            'version = "0.1.0"  # keep this comment\n'
            "\n"
            "[tool.poetry]\n"
            'version = "0.1.0"\n'
            "\n"
            "[tool.fastapi-fastkit]\n"
            'version = "2.0.0"\n'
        )

        updated = replace_project_version(content, "1.2.3")

        assert updated == content.replace('"0.1.0"  #', '"1.2.3"  #', 1).replace(
            '[tool.poetry]\nversion = "0.1.0"', '[tool.poetry]\nversion = "1.2.3"'
        )
        assert tomllib.loads(updated)["tool"]["fastapi-fastkit"]["version"] == "2.0.0"

    def test_adds_a_missing_project_version(self) -> None:
        updated = replace_project_version('[project]\nname = "p"\n', "1.0")

        assert tomllib.loads(updated)["project"] == {"name": "p", "version": "1.0"}

    def test_leaves_a_dynamic_version_and_poetry_without_one(self) -> None:
        content = (
            '[project]\nname = "p"\ndynamic = ["version"]\n\n'
            "[tool.poetry]\npackage-mode = false\n"
        )

        assert replace_project_version(content, "1.0") == content

    def test_keeps_crlf_line_endings(self) -> None:
        content = '[project]\r\nname = "p"\r\nversion = "0.1.0"\r\n'

        assert (
            replace_project_version(content, "2.0")
            == '[project]\r\nname = "p"\r\nversion = "2.0"\r\n'
        )

    def test_refuses_a_project_table_it_cannot_edit(self) -> None:
        with pytest.raises(PyprojectMergeError, match="standard table"):
            replace_project_version('project = {name = "p", version = "0.1"}\n', "1.0")
