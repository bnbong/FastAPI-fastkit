# --------------------------------------------------------------------------
# Tests of how a template's pyproject.toml is prepared for Poetry and PDM:
# the generated project must install with ``poetry install`` / ``pdm
# install`` although the templates are applications run from the project
# directory (``fastapi-hello`` has no package at all), and the virtual
# environment commands must be ones current Poetry and PDM accept.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import sys
import tomllib
from pathlib import Path
from typing import Any, List
from unittest.mock import Mock, patch

import pytest

from fastapi_fastkit.backend.main import prepare_dependency_file_for_manager
from fastapi_fastkit.backend.package_managers import PdmManager, PoetryManager
from fastapi_fastkit.backend.package_managers.pdm_manager import (
    prepare_template_pyproject as prepare_pdm_pyproject,
)
from fastapi_fastkit.backend.package_managers.poetry_manager import (
    prepare_template_pyproject as prepare_poetry_pyproject,
)
from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    append_tool_table,
    append_tool_table_to_file,
)
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import FastkitConfig

APP_PYPROJECT = """[project]
name = "demo"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["fastapi"]
"""

PACKAGED_PYPROJECT = APP_PYPROJECT + """
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
"""


def _parsed(path: Path) -> Any:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _generate(tmp_path: Path, template: str, package_manager: str) -> Path:
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(tmp_path)
    options = ScaffoldOptions(
        project_name="demo-app",
        author="bnbong",
        author_email="bbbong9@gmail.com",
        description="package manager testcase project",
        package_manager=package_manager,
        template=template,
        with_venv=False,
        with_install=False,
    )
    return Path(ProjectScaffolder(settings, options).run().project_dir)


# ----------------------------------------------------------------------
# append_tool_table
# ----------------------------------------------------------------------


class TestAppendToolTable:
    def test_appends_the_table_after_a_blank_line(self) -> None:
        updated = append_tool_table(APP_PYPROJECT, "poetry", ["package-mode = false"])

        assert updated == APP_PYPROJECT + "\n[tool.poetry]\npackage-mode = false\n"

    def test_adds_the_missing_final_newline_first(self) -> None:
        updated = append_tool_table(APP_PYPROJECT.rstrip("\n"), "pdm", ["x = 1"])

        assert updated == APP_PYPROJECT + "\n[tool.pdm]\nx = 1\n"

    def test_empty_file_gets_only_the_table(self) -> None:
        assert append_tool_table("", "pdm", ["x = 1"]) == "[tool.pdm]\nx = 1\n"

    def test_existing_tool_table_is_left_alone(self) -> None:
        content = APP_PYPROJECT + '\n[tool.poetry]\nname = "demo"\n'

        assert append_tool_table(content, "poetry", ["package-mode = false"]) is None

    def test_existing_tool_sub_table_does_not_count_as_the_table(self) -> None:
        content = APP_PYPROJECT + "\n[tool.poetry.dependencies]\nfastapi = '*'\n"

        updated = append_tool_table(content, "poetry", ["package-mode = false"])

        assert updated == (
            APP_PYPROJECT + "\n[tool.poetry]\npackage-mode = false\n\n"
            "[tool.poetry.dependencies]\nfastapi = '*'\n"
        )

    def test_build_system_stops_it_only_when_asked(self) -> None:
        assert (
            append_tool_table(
                PACKAGED_PYPROJECT,
                "pdm",
                ["distribution = false"],
                only_without_build_system=True,
            )
            is None
        )
        assert append_tool_table(PACKAGED_PYPROJECT, "pdm", ["x = 1"]) is not None

    def test_invalid_toml_raises(self) -> None:
        with pytest.raises(PyprojectMergeError):
            append_tool_table("[project\n", "pdm", ["x = 1"])


class TestAppendToolTableToFile:
    def test_keeps_crlf_line_endings(self, tmp_path: Path) -> None:
        path = tmp_path / "pyproject.toml"
        path.write_bytes(APP_PYPROJECT.replace("\n", "\r\n").encode("utf-8"))

        assert append_tool_table_to_file(path, "poetry", ["package-mode = false"])

        raw = path.read_bytes()
        assert raw.endswith(b"\r\n\r\n[tool.poetry]\r\npackage-mode = false\r\n")
        assert raw.count(b"\n") == raw.count(b"\r\n")

    def test_drops_a_utf8_bom(self, tmp_path: Path) -> None:
        path = tmp_path / "pyproject.toml"
        path.write_bytes(b"\xef\xbb\xbf" + APP_PYPROJECT.encode("utf-8"))

        assert append_tool_table_to_file(path, "pdm", ["x = 1"])

        assert _parsed(path)["tool"]["pdm"] == {"x": 1}

    def test_missing_file_is_not_created(self, tmp_path: Path) -> None:
        path = tmp_path / "pyproject.toml"

        assert not append_tool_table_to_file(path, "pdm", ["x = 1"])
        assert not path.exists()

    def test_invalid_file_is_left_unchanged(self, tmp_path: Path) -> None:
        path = tmp_path / "pyproject.toml"
        path.write_text("[project\n", encoding="utf-8")

        assert not append_tool_table_to_file(path, "pdm", ["x = 1"])
        assert path.read_text(encoding="utf-8") == "[project\n"

    def test_file_with_the_table_is_unchanged(self, tmp_path: Path) -> None:
        path = tmp_path / "pyproject.toml"
        content = APP_PYPROJECT + "\n[tool.pdm]\ndistribution = true\n"
        path.write_text(content, encoding="utf-8")

        assert not append_tool_table_to_file(path, "pdm", ["distribution = false"])
        assert path.read_text(encoding="utf-8") == content


# ----------------------------------------------------------------------
# Per-manager preparation
# ----------------------------------------------------------------------


class TestPrepareTemplatePyproject:
    @pytest.mark.parametrize("content", [APP_PYPROJECT, PACKAGED_PYPROJECT])
    def test_poetry_installs_dependencies_only(
        self, tmp_path: Path, content: str
    ) -> None:
        (tmp_path / "pyproject.toml").write_text(content, encoding="utf-8")

        assert prepare_poetry_pyproject(tmp_path)

        data = _parsed(tmp_path / "pyproject.toml")
        assert data["tool"]["poetry"] == {"package-mode": False}
        assert data["project"]["dependencies"] == ["fastapi"]

    def test_pdm_skips_a_project_without_a_build_backend(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text(APP_PYPROJECT, encoding="utf-8")

        assert prepare_pdm_pyproject(tmp_path)

        assert _parsed(tmp_path / "pyproject.toml")["tool"]["pdm"] == {
            "distribution": False
        }

    def test_pdm_keeps_a_packaged_project_installable(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text(PACKAGED_PYPROJECT, encoding="utf-8")

        assert not prepare_pdm_pyproject(tmp_path)

        assert "tool" not in _parsed(tmp_path / "pyproject.toml")


class TestPrepareDependencyFileForManager:
    @pytest.mark.parametrize("manager", ["pip", "uv"])
    def test_pip_and_uv_need_nothing(self, tmp_path: Path, manager: str) -> None:
        (tmp_path / "pyproject.toml").write_text(APP_PYPROJECT, encoding="utf-8")

        prepare_dependency_file_for_manager(str(tmp_path), manager)

        assert (tmp_path / "pyproject.toml").read_text(
            encoding="utf-8"
        ) == APP_PYPROJECT

    @pytest.mark.parametrize(
        "manager, message",
        [
            ("poetry", "Set package-mode = false in pyproject.toml for Poetry"),
            ("PDM", "Set distribution = false in pyproject.toml for PDM"),
        ],
    )
    def test_reports_the_setting_it_added(
        self, tmp_path: Path, manager: str, message: str
    ) -> None:
        (tmp_path / "pyproject.toml").write_text(APP_PYPROJECT, encoding="utf-8")

        with patch("fastapi_fastkit.backend.main.print_info") as print_info:
            prepare_dependency_file_for_manager(str(tmp_path), manager)

        print_info.assert_called_once_with(message)

    def test_unchanged_file_prints_nothing(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text(PACKAGED_PYPROJECT, encoding="utf-8")

        with patch("fastapi_fastkit.backend.main.print_info") as print_info:
            prepare_dependency_file_for_manager(str(tmp_path), "pdm")

        print_info.assert_not_called()

    def test_unreadable_file_is_a_backend_error(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_bytes(b"[project]\nname = '\xff'\n")

        with pytest.raises(
            BackendExceptions, match="prepare pyproject.toml for Poetry"
        ):
            prepare_dependency_file_for_manager(str(tmp_path), "poetry")


# ----------------------------------------------------------------------
# Generated projects
# ----------------------------------------------------------------------


class TestGeneratedProjects:
    @pytest.mark.parametrize(
        "template", ["fastapi-hello", "fastapi-single-module", "fastapi-default"]
    )
    def test_poetry_project_is_dependency_only(
        self, tmp_path: Path, template: str
    ) -> None:
        project = _generate(tmp_path, template, "poetry")

        data = _parsed(project / "pyproject.toml")
        assert data["tool"]["poetry"] == {"package-mode": False}
        assert data["tool"]["fastapi-fastkit"]["package_manager"] == "poetry"

    def test_pdm_hello_project_is_not_a_distribution(self, tmp_path: Path) -> None:
        project = _generate(tmp_path, "fastapi-hello", "pdm")

        assert _parsed(project / "pyproject.toml")["tool"]["pdm"] == {
            "distribution": False
        }

    def test_pdm_packaged_template_is_left_alone(self, tmp_path: Path) -> None:
        project = _generate(tmp_path, "fastapi-default", "pdm")

        assert "pdm" not in _parsed(project / "pyproject.toml")["tool"]

    @pytest.mark.parametrize("manager", ["pip", "uv"])
    def test_pip_and_uv_projects_have_no_tool_table(
        self, tmp_path: Path, manager: str
    ) -> None:
        project = _generate(tmp_path, "fastapi-hello", manager)

        tool = _parsed(project / "pyproject.toml")["tool"]
        assert "poetry" not in tool and "pdm" not in tool


# ----------------------------------------------------------------------
# Poetry tables written by ``generate_dependency_file`` (interactive init)
# ----------------------------------------------------------------------


class TestPoetryDependencyFile:
    def test_template_without_build_system_gets_package_mode_false(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "pyproject.toml").write_text(APP_PYPROJECT, encoding="utf-8")

        PoetryManager(str(tmp_path)).generate_dependency_file(["fastapi>=0.115"])

        data = _parsed(tmp_path / "pyproject.toml")
        assert data["tool"]["poetry"]["package-mode"] is False
        assert "packages" not in data["tool"]["poetry"]
        assert "build-system" not in data

    def test_packaged_template_keeps_the_src_package(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text(PACKAGED_PYPROJECT, encoding="utf-8")

        PoetryManager(str(tmp_path)).generate_dependency_file(["fastapi>=0.115"])

        data = _parsed(tmp_path / "pyproject.toml")
        assert data["tool"]["poetry"]["packages"] == [{"include": "src"}]
        assert "package-mode" not in data["tool"]["poetry"]
        assert data["build-system"]["build-backend"] == "poetry.core.masonry.api"

    def test_new_file_is_a_packaged_project(self, tmp_path: Path) -> None:
        PoetryManager(str(tmp_path)).generate_dependency_file(["fastapi"])

        data = _parsed(tmp_path / "pyproject.toml")
        assert data["tool"]["poetry"]["packages"] == [{"include": "src"}]
        assert "build-system" in data


# ----------------------------------------------------------------------
# Virtual environment commands
# ----------------------------------------------------------------------


def _commands(mock_run: Mock) -> List[List[str]]:
    return [list(call.args[0]) for call in mock_run.call_args_list]


class TestVirtualEnvironmentCommands:
    @patch("subprocess.run")
    def test_poetry_creates_the_environment_with_env_use(
        self, mock_run: Mock, tmp_path: Path
    ) -> None:
        # given: no environment yet, so ``env info --path`` fails once
        (tmp_path / "pyproject.toml").write_text(APP_PYPROJECT, encoding="utf-8")
        missing, created, info = Mock(), Mock(), Mock()
        missing.returncode, missing.stdout = 1, ""
        created.returncode, created.stdout = 0, ""
        info.returncode, info.stdout = 0, "/envs/demo-py3.12\n"
        mock_run.side_effect = [missing, created, info]

        # when
        venv = PoetryManager(str(tmp_path)).create_virtual_environment()

        # then: ``poetry install --no-deps`` does not exist in any Poetry
        assert venv == "/envs/demo-py3.12"
        commands = _commands(mock_run)
        assert commands[1][-3:] == ["env", "use", sys.executable]
        assert not any("--no-deps" in command for command in commands)

    @patch("subprocess.run")
    def test_pdm_creates_the_in_project_environment(
        self, mock_run: Mock, tmp_path: Path
    ) -> None:
        mock_run.return_value = Mock(returncode=0, stdout="", stderr="")

        venv = PdmManager(str(tmp_path)).create_virtual_environment()

        # ``--name`` would create a named venv under PDM's central location
        assert venv == str(tmp_path / ".venv")
        (command,) = _commands(mock_run)
        assert command[-3:] == ["venv", "create", sys.executable]
        assert "--name" not in command
