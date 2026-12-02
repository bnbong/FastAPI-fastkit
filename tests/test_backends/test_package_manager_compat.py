# --------------------------------------------------------------------------
# Testcases of how fastkit copes with the user's package manager setup:
# Poetry releases too old for the generated pyproject.toml, PDM configured
# to keep environments outside the project, and templates whose
# pyproject.toml has only sub-tables of [tool.poetry] / [tool.pdm].
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import subprocess
import tomllib
from pathlib import Path
from typing import Any, List
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.backend.main import check_package_manager_supported
from fastapi_fastkit.backend.package_managers import PdmManager, PoetryManager
from fastapi_fastkit.backend.package_managers.pdm_manager import (
    PDM_IN_PROJECT_ENV_VAR,
    pdm_environment,
)
from fastapi_fastkit.backend.package_managers.pdm_manager import (
    prepare_template_pyproject as prepare_pdm_pyproject,
)
from fastapi_fastkit.backend.package_managers.poetry_manager import (
    parse_poetry_version,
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
from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import FastkitConfig

POETRY_RUN = "fastapi_fastkit.backend.package_managers.poetry_manager.subprocess.run"
BASE_RUN = "fastapi_fastkit.backend.package_managers.base.subprocess.run"
PDM_RUN = "fastapi_fastkit.backend.package_managers.pdm_manager.subprocess.run"

APP_PYPROJECT = """[project]
name = "demo"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["fastapi"]
"""


def _completed(stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["poetry"], 0, stdout=stdout, stderr="")


def _poetry_says(output: str) -> MagicMock:
    """A ``subprocess.run`` stand-in for ``poetry --version``."""
    return MagicMock(return_value=_completed(output))


def _parsed(text: str) -> Any:
    return tomllib.loads(text)


def _flat(text: str) -> str:
    return " ".join(
        "".join(" " if 0x2500 <= ord(c) <= 0x257F else c for c in text).split()
    )


# ----------------------------------------------------------------------
# Poetry version
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("Poetry (version 1.7.1)\n", (1, 7, 1)),
        ("Poetry (version 2.5.2)\n", (2, 5, 2)),
        ("Poetry version 1.1.15\n", (1, 1, 15)),
        ("Poetry (version 2.0.0b1)\n", (2, 0, 0)),
        ("Poetry (version 1.8.0.dev0)\n", (1, 8, 0)),
        ("Poetry (version 2.1)\n", (2, 1, 0)),
        ("\x1b[39;1mPoetry\x1b[39;22m (version \x1b[36m2.1.3\x1b[39m)\n", (2, 1, 3)),
        ("2.1.3\n", (2, 1, 3)),
        (
            "The currently activated Python version 3.9.1 is not supported\n"
            "Poetry (version 2.1.0)\n",
            (2, 1, 0),
        ),
        ("Warning: something odd\r\nPoetry (version 1.5.0)\r\n", (1, 5, 0)),
    ],
)
def test_parse_poetry_version(output: str, expected: tuple[int, int, int]) -> None:
    assert parse_poetry_version(output) == expected


@pytest.mark.parametrize(
    "output",
    ["", "\n", "Poetry (version unknown)\n", "something\nelse\n", "Poetry\n"],
)
def test_unreadable_poetry_version_is_none(output: str) -> None:
    assert parse_poetry_version(output) is None


class TestPoetryCheckSupported:
    def test_poetry_1_is_refused_with_directions(self, tmp_path: Path) -> None:
        manager = PoetryManager(str(tmp_path))

        with patch(POETRY_RUN, _poetry_says("Poetry (version 1.7.1)\n")):
            assert manager.is_available()
            with pytest.raises(BackendExceptions) as raised:
                manager.check_supported()

        message = str(raised.value)
        assert "Poetry 1.7.1 is installed" in message
        assert "Poetry 2.0 or later" in message
        assert "poetry self update" in message
        assert "--package-manager" in message
        assert "Nothing was created" in message

    @pytest.mark.parametrize(
        "output", ["Poetry (version 2.0.0)\n", "Poetry (version 2.5.2)\n"]
    )
    def test_poetry_2_is_accepted(self, tmp_path: Path, output: str) -> None:
        manager = PoetryManager(str(tmp_path))

        with patch(POETRY_RUN, _poetry_says(output)):
            manager.check_supported()

    def test_version_is_probed_once(self, tmp_path: Path) -> None:
        manager = PoetryManager(str(tmp_path))
        run = _poetry_says("Poetry (version 2.5.2)\n")

        with patch(POETRY_RUN, run):
            assert manager.is_available()
            manager.check_supported()

        run.assert_called_once()
        assert run.call_args.kwargs["encoding"] == "utf-8"
        assert run.call_args.kwargs["errors"] == "replace"

    def test_unreadable_version_warns_and_continues(self, tmp_path: Path) -> None:
        manager = PoetryManager(str(tmp_path))

        with (
            patch(POETRY_RUN, _poetry_says("Poetry (version unknown)\n")),
            patch(
                "fastapi_fastkit.backend.package_managers.poetry_manager.print_warning"
            ) as warn,
        ):
            manager.check_supported()

        warn.assert_called_once()
        assert "Could not tell which Poetry version" in warn.call_args.args[0]
        assert "continuing anyway" in warn.call_args.args[0]

    @pytest.mark.parametrize(
        "error",
        [
            FileNotFoundError("poetry"),
            subprocess.CalledProcessError(1, ["poetry"]),
            subprocess.TimeoutExpired(["poetry"], 1),
        ],
    )
    def test_missing_poetry_is_not_checked(
        self, tmp_path: Path, error: Exception
    ) -> None:
        manager = PoetryManager(str(tmp_path))

        with patch(POETRY_RUN, side_effect=error):
            assert not manager.is_available()
            manager.check_supported()


class TestCheckPackageManagerSupported:
    def test_old_poetry_raises(self, tmp_path: Path) -> None:
        with patch(POETRY_RUN, _poetry_says("Poetry (version 1.8.5)\n")):
            with pytest.raises(BackendExceptions, match="Poetry 1.8.5"):
                check_package_manager_supported(str(tmp_path), "poetry")

    def test_missing_manager_is_left_to_auto_detection(self, tmp_path: Path) -> None:
        with patch(POETRY_RUN, side_effect=FileNotFoundError("poetry")):
            check_package_manager_supported(str(tmp_path), "poetry")

    def test_other_managers_accept_any_version(self, tmp_path: Path) -> None:
        with patch(
            "fastapi_fastkit.backend.package_managers.uv_manager.UvManager"
            ".is_available",
            return_value=True,
        ):
            check_package_manager_supported(str(tmp_path), "uv")


def _options(package_manager: str, with_venv: bool) -> ScaffoldOptions:
    return ScaffoldOptions(
        project_name="demo-app",
        author="bnbong",
        author_email="bbbong9@gmail.com",
        description="package manager compat",
        package_manager=package_manager,
        template="fastapi-hello",
        with_venv=with_venv,
        with_install=with_venv,
    )


class TestScaffolderStopsOnOldPoetry:
    def test_nothing_is_created(self, tmp_path: Path) -> None:
        settings = FastkitConfig()
        settings.USER_WORKSPACE = str(tmp_path)

        with (
            patch(POETRY_RUN, _poetry_says("Poetry (version 1.7.1)\n")),
            patch(
                "fastapi_fastkit.backend.scaffolder.create_venv_with_manager"
            ) as venv,
        ):
            with pytest.raises(BackendExceptions, match="Poetry 1.7.1"):
                ProjectScaffolder(settings, _options("poetry", True)).run()

        venv.assert_not_called()
        assert os.listdir(tmp_path) == []

    def test_no_venv_does_not_probe_poetry(self, tmp_path: Path) -> None:
        settings = FastkitConfig()
        settings.USER_WORKSPACE = str(tmp_path)

        with patch(POETRY_RUN) as run:
            result = ProjectScaffolder(settings, _options("poetry", False)).run()

        run.assert_not_called()
        assert Path(result.project_dir, "pyproject.toml").is_file()

    def test_cli_exits_1_with_the_message(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)

        with patch(POETRY_RUN, _poetry_says("Poetry (version 1.7.1)\n")):
            result = CliRunner().invoke(
                fastkit_cli,
                [
                    "startdemo",
                    "fastapi-hello",
                    "--project-name",
                    "demo-app",
                    "--author",
                    "bnbong",
                    "--author-email",
                    "bbbong9@gmail.com",
                    "--description",
                    "compat",
                    "--package-manager",
                    "poetry",
                    "-y",
                ],
                input="y\n",
            )

        assert result.exit_code == 1, result.output
        output = _flat(result.output)
        assert "Poetry 1.7.1 is installed" in output
        assert "Poetry 2.0 or later" in output
        assert not (tmp_path / "demo-app").exists()


# ----------------------------------------------------------------------
# PDM and venv.in_project
# ----------------------------------------------------------------------


class TestPdmInProjectEnvironment:
    def test_forces_in_project_and_keeps_the_rest(self) -> None:
        with patch.dict(
            os.environ, {"FASTKIT_PROBE": "1", PDM_IN_PROJECT_ENV_VAR: "0"}
        ):
            env = pdm_environment()

        assert env[PDM_IN_PROJECT_ENV_VAR] == "true"
        assert env["FASTKIT_PROBE"] == "1"
        assert PDM_IN_PROJECT_ENV_VAR == "PDM_VENV_IN_PROJECT"

    def test_does_not_change_fastkits_own_environment(self) -> None:
        env_without = {
            k: v for k, v in os.environ.items() if k != PDM_IN_PROJECT_ENV_VAR
        }
        with patch.dict(os.environ, env_without, clear=True):
            pdm_environment()
            assert PDM_IN_PROJECT_ENV_VAR not in os.environ

    def test_venv_create_and_install_run_with_the_override(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "pyproject.toml").write_text(APP_PYPROJECT, encoding="utf-8")
        manager = PdmManager(str(tmp_path))

        with patch(BASE_RUN, return_value=_completed()) as run:
            venv_path = manager.create_virtual_environment()
            os.makedirs(venv_path)
            manager.install_dependencies(venv_path)

        assert venv_path == str(tmp_path / ".venv")
        commands: List[List[str]] = [call.args[0] for call in run.call_args_list]
        assert [command[1:3] for command in commands] == [
            ["venv", "create"],
            ["install"],
        ]
        for call in run.call_args_list:
            assert call.kwargs["env"][PDM_IN_PROJECT_ENV_VAR] == "true"
            assert call.kwargs["encoding"] == "utf-8"

    def test_add_and_init_run_with_the_override(self, tmp_path: Path) -> None:
        manager = PdmManager(str(tmp_path))

        with patch(PDM_RUN, return_value=_completed()) as run:
            manager.add_dependency("httpx", dev=True)
            manager.initialize_project("demo", "me", "me@example.com", "d")

        assert run.call_count == 2
        for call in run.call_args_list:
            assert call.kwargs["env"][PDM_IN_PROJECT_ENV_VAR] == "true"

    def test_other_managers_keep_the_inherited_environment(
        self, tmp_path: Path
    ) -> None:
        manager = PoetryManager(str(tmp_path))
        (tmp_path / "pyproject.toml").write_text(APP_PYPROJECT, encoding="utf-8")

        with patch(BASE_RUN, return_value=_completed()) as run:
            manager.install_dependencies("")

        assert "env" not in run.call_args.kwargs


# ----------------------------------------------------------------------
# [tool.poetry] / [tool.pdm] when only sub-tables exist
# ----------------------------------------------------------------------


POETRY_GROUP_ONLY = APP_PYPROJECT + """
# Tools for development
[tool.poetry.group.dev.dependencies]
pytest = "*"  # test runner
"""

PDM_SUB_TABLES_ONLY = APP_PYPROJECT + """
[tool.pdm.dev-dependencies]
test = ["pytest"]

[tool.pdm.scripts]
start = "uvicorn main:app"
"""


class TestToolSubTablesOnly:
    def test_poetry_group_gets_package_mode_in_the_parent_table(self) -> None:
        updated = append_tool_table(
            POETRY_GROUP_ONLY, "poetry", ["package-mode = false"]
        )

        assert updated is not None
        data = _parsed(updated)
        assert data["tool"]["poetry"]["package-mode"] is False
        assert data["tool"]["poetry"]["group"]["dev"]["dependencies"] == {"pytest": "*"}
        # inserted before the sub-table, with its comment still right above it
        assert updated == (
            APP_PYPROJECT
            + "\n[tool.poetry]\npackage-mode = false\n\n"
            + "# Tools for development\n"
            + "[tool.poetry.group.dev.dependencies]\n"
            + 'pytest = "*"  # test runner\n'
        )

    def test_pdm_dev_dependencies_and_scripts_get_distribution(self) -> None:
        updated = append_tool_table(
            PDM_SUB_TABLES_ONLY,
            "pdm",
            ["distribution = false"],
            only_without_build_system=True,
        )

        assert updated is not None
        pdm = _parsed(updated)["tool"]["pdm"]
        assert pdm["distribution"] is False
        assert pdm["dev-dependencies"] == {"test": ["pytest"]}
        assert pdm["scripts"] == {"start": "uvicorn main:app"}
        # every original line is still there, in order
        assert updated.replace("[tool.pdm]\ndistribution = false\n\n", "") == (
            PDM_SUB_TABLES_ONLY
        )

    def test_sub_table_as_the_first_table(self) -> None:
        updated = append_tool_table(
            '# header comment\n[tool.pdm.scripts]\nstart = "x"\n',
            "pdm",
            ["distribution = false"],
        )

        assert updated == (
            "[tool.pdm]\ndistribution = false\n\n"
            '# header comment\n[tool.pdm.scripts]\nstart = "x"\n'
        )

    def test_blank_line_is_added_after_a_table_without_one(self) -> None:
        updated = append_tool_table(
            '[tool.black]\nline-length = 88\n[tool.pdm.scripts]\nstart = "x"\n',
            "pdm",
            ["distribution = false"],
        )

        assert updated == (
            "[tool.black]\nline-length = 88\n\n"
            "[tool.pdm]\ndistribution = false\n\n"
            '[tool.pdm.scripts]\nstart = "x"\n'
        )

    def test_explicit_parent_table_is_the_owners(self) -> None:
        content = PDM_SUB_TABLES_ONLY.replace(
            "[tool.pdm.dev-dependencies]", "[tool.pdm]\n\n[tool.pdm.dev-dependencies]"
        )

        assert append_tool_table(content, "pdm", ["distribution = false"]) is None

    @pytest.mark.parametrize(
        "content",
        [
            APP_PYPROJECT
            + "\n[tool.poetry]\npackage-mode = true\n\n"
            + '[tool.poetry.group.dev.dependencies]\npytest = "*"\n',
            APP_PYPROJECT
            + '\n[tool.poetry.group.dev.dependencies]\npytest = "*"\n\n'
            + "[tool]\npoetry.package-mode = true\n",
        ],
    )
    def test_explicit_value_is_never_overwritten(self, content: str) -> None:
        assert append_tool_table(content, "poetry", ["package-mode = false"]) is None

    def test_parent_defined_by_dotted_keys_only_is_left_alone(self) -> None:
        content = APP_PYPROJECT + '\n[tool]\npdm.scripts.start = "x"\n'

        assert append_tool_table(content, "pdm", ["distribution = false"]) is None

    def test_build_system_still_wins(self) -> None:
        content = PDM_SUB_TABLES_ONLY + (
            '\n[build-system]\nrequires = ["pdm-backend"]\n'
            'build-backend = "pdm.backend"\n'
        )

        assert (
            append_tool_table(
                content,
                "pdm",
                ["distribution = false"],
                only_without_build_system=True,
            )
            is None
        )

    def test_crlf_file_keeps_its_line_endings(self, tmp_path: Path) -> None:
        path = tmp_path / "pyproject.toml"
        path.write_bytes(POETRY_GROUP_ONLY.replace("\n", "\r\n").encode("utf-8"))

        assert append_tool_table_to_file(path, "poetry", ["package-mode = false"])

        raw = path.read_bytes()
        assert raw.count(b"\n") == raw.count(b"\r\n")
        assert b"[tool.poetry]\r\npackage-mode = false\r\n\r\n# Tools" in raw
        assert _parsed(raw.decode("utf-8"))["tool"]["poetry"]["package-mode"] is False

    def test_bom_file_is_handled_as_before(self, tmp_path: Path) -> None:
        path = tmp_path / "pyproject.toml"
        path.write_bytes(b"\xef\xbb\xbf" + PDM_SUB_TABLES_ONLY.encode("utf-8"))

        assert append_tool_table_to_file(path, "pdm", ["distribution = false"])

        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf")
        assert _parsed(raw.decode("utf-8"))["tool"]["pdm"]["distribution"] is False

    def test_unsafe_edit_raises(self) -> None:
        # The inserted table may change nothing but its own key; when the
        # check finds another difference the edit is refused, not written.
        content = '[tool.pdm.scripts]\nstart = "x"\n'
        with patch(
            "fastapi_fastkit.backend.package_managers.pyproject._check_preserved",
            side_effect=PyprojectMergeError("changed"),
        ):
            with pytest.raises(PyprojectMergeError):
                append_tool_table(content, "pdm", ["distribution = false"])

    @pytest.mark.parametrize(
        ("prepare", "content", "tool", "key"),
        [
            (prepare_poetry_pyproject, POETRY_GROUP_ONLY, "poetry", "package-mode"),
            (prepare_pdm_pyproject, PDM_SUB_TABLES_ONLY, "pdm", "distribution"),
        ],
    )
    def test_template_preparation(
        self, tmp_path: Path, prepare: Any, content: str, tool: str, key: str
    ) -> None:
        (tmp_path / "pyproject.toml").write_text(content, encoding="utf-8")

        assert prepare(tmp_path) is True

        data = _parsed((tmp_path / "pyproject.toml").read_text(encoding="utf-8"))
        assert data["tool"][tool][key] is False
        # idempotent: the second run finds the parent table
        assert prepare(tmp_path) is False
