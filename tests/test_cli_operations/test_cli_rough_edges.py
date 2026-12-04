# --------------------------------------------------------------------------
# Testcases of the CLI's first-run behaviour: top-level help, template
# order, unknown template names, runserver without a virtual environment
# and deleteproject exit statuses.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
import sys
from pathlib import Path
from typing import Iterator, List, Optional
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import (
    TEMPLATE_DISPLAY_ORDER,
    _venv_setup_commands,
    available_templates,
    fastkit_cli,
)
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.utils.platform import venv_python

TEMPLATE_ROOT = FastkitConfig().FASTKIT_TEMPLATE_ROOT

IDENTITY = [
    "--author",
    "bnbong",
    "--author-email",
    "bbbong9@gmail.com",
    "--description",
    "rough edges",
    "--package-manager",
    "pip",
]


def _flat(text: str) -> str:
    """Output with panel borders and line wrapping removed."""
    return " ".join(re.sub(r"[─-╿]", " ", text).split())


def _fastkit_project(root: Path, package_manager: Optional[str] = "uv") -> Path:
    """A minimal fastkit project without a virtual environment."""
    root.mkdir(parents=True, exist_ok=True)
    manager_line = f'package_manager = "{package_manager}"\n' if package_manager else ""
    (root / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n\n'
        "[tool.fastapi-fastkit]\nmanaged = true\n"
        f'template = "fastapi-default"\n{manager_line}'
        'app_module = "main:app"\n',
        encoding="utf-8",
    )
    (root / "main.py").write_text(
        "from fastapi import FastAPI\n\napp = FastAPI()\n", encoding="utf-8"
    )
    return root


@pytest.fixture
def runner(tmp_path: Path) -> Iterator[CliRunner]:
    previous = os.getcwd()
    os.chdir(tmp_path)
    try:
        yield CliRunner()
    finally:
        os.chdir(previous)


class TestTopLevelHelp:
    def test_help_says_what_the_tool_does_and_where_to_start(
        self, runner: CliRunner
    ) -> None:
        result = runner.invoke(fastkit_cli, ["--help"])

        assert result.exit_code == 0
        assert "operation group" not in result.output
        assert "Create FastAPI projects from templates" in result.output
        assert "Start here:" in result.output
        for command in ("fastkit init", "runserver", "addroute", "doctor"):
            assert command in result.output

    def test_every_command_is_still_listed(self, runner: CliRunner) -> None:
        result = runner.invoke(fastkit_cli, ["--help"])

        for command in (
            "addroute",
            "deleteproject",
            "doctor",
            "echo",
            "init",
            "list-features",
            "list-templates",
            "runserver",
            "startdemo",
        ):
            assert f"  {command} " in result.output


class TestTemplateOrder:
    def test_known_templates_follow_the_display_order(self, tmp_path: Path) -> None:
        # given: directories created in an order unrelated to the display order
        for name in (
            "fastapi-mcp",
            "zz-custom",
            "fastapi-default",
            "aa-custom",
            "fastapi-hello",
            "modules",
            "__pycache__",
        ):
            (tmp_path / name).mkdir()
        (tmp_path / "README.md").write_text("not a template", encoding="utf-8")

        # when
        names = available_templates(str(tmp_path))

        # then: simplest first, unknown templates appended alphabetically
        assert names == [
            "fastapi-hello",
            "fastapi-default",
            "fastapi-mcp",
            "aa-custom",
            "zz-custom",
        ]

    def test_missing_template_root_has_no_templates(self, tmp_path: Path) -> None:
        assert available_templates(str(tmp_path / "missing")) == []

    def test_bundled_templates_are_all_ordered_explicitly(self) -> None:
        bundled = available_templates(TEMPLATE_ROOT)

        assert bundled, "no bundled templates found"
        assert all(name in TEMPLATE_DISPLAY_ORDER for name in bundled)
        assert bundled == [n for n in TEMPLATE_DISPLAY_ORDER if n in bundled]

    def test_list_templates_prints_in_display_order(self, runner: CliRunner) -> None:
        result = runner.invoke(fastkit_cli, ["list-templates"])

        assert result.exit_code == 0
        bundled = available_templates(TEMPLATE_ROOT)
        positions = [result.output.index(name + " ") for name in bundled]
        assert positions == sorted(positions)


class TestStartdemoUnknownTemplate:
    def test_refused_before_any_prompt(self, runner: CliRunner) -> None:
        # No input at all: a prompt would abort instead of the refusal.
        result = runner.invoke(fastkit_cli, ["startdemo", "fastapi-defualt"])

        output = _flat(result.output)
        assert result.exit_code == 1
        assert "Enter the project name" not in output
        assert "Enter the author name" not in output
        assert "Template 'fastapi-defualt' does not exist." in output
        assert "Did you mean 'fastapi-default'?" in output
        assert "fastkit list-templates" in output

    def test_no_internal_path_is_shown(self, runner: CliRunner) -> None:
        result = runner.invoke(fastkit_cli, ["startdemo", "no-such-template"])

        flat = _flat(result.output)
        assert result.exit_code == 1
        assert "Template path" not in flat
        assert "fastapi_project_template" not in flat
        assert "Did you mean" not in flat
        assert "fastkit list-templates" in flat

    def test_bare_stem_suggests_the_full_name(self, runner: CliRunner) -> None:
        result = runner.invoke(fastkit_cli, ["startdemo", "domain-starter"])

        assert result.exit_code == 1
        assert "Did you mean 'fastapi-domain-starter'?" in _flat(result.output)

    def test_template_root_subdirectory_is_not_a_template(
        self, runner: CliRunner
    ) -> None:
        result = runner.invoke(
            fastkit_cli, ["startdemo", "modules", "--project-name", "demo", *IDENTITY]
        )

        assert result.exit_code == 1
        assert "does not exist" in _flat(result.output)


class TestStartdemoTemplatePathLine:
    def _dry_run(self, runner: CliRunner, *extra: str) -> str:
        result = runner.invoke(
            fastkit_cli,
            [
                *extra,
                "startdemo",
                "fastapi-default",
                "--project-name",
                "demo",
                *IDENTITY,
                "--dry-run",
                "-y",
            ],
        )
        assert result.exit_code == 0, result.output
        return result.output

    def test_hidden_without_debug(self, runner: CliRunner) -> None:
        output = self._dry_run(runner)

        assert "Deploying FastAPI project using 'fastapi-default'" in output
        assert "Template path" not in output

    def test_shown_with_debug(self, runner: CliRunner) -> None:
        output = self._dry_run(runner, "--debug")

        assert "Template path:" in output


class TestRunserverWithoutVenv:
    @pytest.mark.parametrize(
        ("manager", "expected"),
        [
            ("uv", ["uv sync"]),
            ("pdm", ["pdm config --local venv.in_project true", "pdm install"]),
            (
                "poetry",
                [
                    "poetry config virtualenvs.in-project true --local",
                    "poetry install",
                ],
            ),
            (
                "pip",
                [
                    "python -m venv .venv",
                    f"{venv_python('.venv')} -m pip install -r requirements.txt",
                ],
            ),
            (
                None,
                [
                    "python -m venv .venv",
                    f"{venv_python('.venv')} -m pip install -r requirements.txt",
                ],
            ),
        ],
    )
    def test_setup_commands_follow_the_recorded_manager(
        self, tmp_path: Path, manager: Optional[str], expected: List[str]
    ) -> None:
        project = _fastkit_project(tmp_path / "p", manager)

        assert _venv_setup_commands(str(project)) == expected

    def test_fastkit_project_is_told_how_to_create_the_venv(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        # given
        project = _fastkit_project(tmp_path / "proj", "uv")
        os.chdir(project)

        # when
        with patch("fastapi_fastkit.cli.subprocess.run") as run:
            result = runner.invoke(fastkit_cli, ["runserver"], input="n\n")

        # then
        output = _flat(result.output)
        assert result.exit_code == 1
        assert "Is this a project deployed with Fastkit" not in output
        assert "not a FastAPI-fastkit project" not in output
        assert "has no virtual environment (.venv)" in output
        assert "uv sync" in output
        assert "fastkit runserver" in output
        run.assert_not_called()

    def test_fastkit_project_without_terminal_exits_1(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        os.chdir(_fastkit_project(tmp_path / "proj", "pdm"))

        with patch("fastapi_fastkit.cli.subprocess.run") as run:
            result = runner.invoke(fastkit_cli, ["runserver"])

        assert result.exit_code == 1
        assert "pdm install" in _flat(result.output)
        run.assert_not_called()

    def test_fastkit_project_can_continue_with_current_python(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        os.chdir(_fastkit_project(tmp_path / "proj", "uv"))

        with (
            patch("fastapi_fastkit.cli.subprocess.run") as run,
            patch("fastapi_fastkit.cli._current_python_has_uvicorn", return_value=True),
        ):
            run.return_value.returncode = 0
            result = runner.invoke(fastkit_cli, ["runserver"], input="y\n")

        assert result.exit_code == 0, result.output
        command = run.call_args.args[0]
        assert command[:4] == [sys.executable, "-m", "uvicorn", "main:app"]

    def test_plain_directory_is_reported_as_not_a_fastkit_project(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        with patch("fastapi_fastkit.cli.subprocess.run") as run:
            result = runner.invoke(fastkit_cli, ["runserver"], input="n\n")

        output = _flat(result.output)
        assert result.exit_code == 0
        assert "Virtual environment not found" in output
        assert "not a FastAPI-fastkit project" in output
        run.assert_not_called()


class TestDeleteprojectExitStatus:
    def test_missing_project_exits_1(self, runner: CliRunner) -> None:
        result = runner.invoke(fastkit_cli, ["deleteproject", "missing"], input="y\n")

        assert result.exit_code == 1
        assert "Project 'missing' does not exist" in _flat(result.output)

    def test_non_fastkit_directory_exits_1(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        (tmp_path / "plain").mkdir()

        result = runner.invoke(fastkit_cli, ["deleteproject", "plain"], input="y\n")

        assert result.exit_code == 1
        assert (tmp_path / "plain").exists()

    def test_declining_exits_0(self, runner: CliRunner, tmp_path: Path) -> None:
        project = _fastkit_project(tmp_path / "proj")

        result = runner.invoke(fastkit_cli, ["deleteproject", "proj"], input="n\n")

        assert result.exit_code == 0
        assert project.exists()

    def test_confirmed_deletion_exits_0(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        project = _fastkit_project(tmp_path / "proj")

        result = runner.invoke(fastkit_cli, ["deleteproject", "proj"], input="y\n")

        assert result.exit_code == 0
        assert not project.exists()

    def test_failed_deletion_exits_1(self, runner: CliRunner, tmp_path: Path) -> None:
        _fastkit_project(tmp_path / "proj")

        with patch(
            "fastapi_fastkit.cli.rmtree_force", side_effect=OSError("permission denied")
        ):
            result = runner.invoke(fastkit_cli, ["deleteproject", "proj"], input="y\n")

        assert result.exit_code == 1
        assert "Error during project deletion" in _flat(result.output)


class TestListTemplatesDescriptions:
    """Known templates show the catalog text; other directories their README."""

    def test_catalog_text_then_readme_heading_then_fallback(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        known = tmp_path / "fastapi-hello"
        known.mkdir()
        (known / "README.md-tpl").write_text("# Local heading\n", encoding="utf-8")
        custom = tmp_path / "fastapi-custom"
        custom.mkdir()
        (custom / "README.md-tpl").write_text("# Custom template\n", encoding="utf-8")
        bare = tmp_path / "fastapi-bare"
        bare.mkdir()
        (bare / "README.md-tpl").write_text("no heading\n", encoding="utf-8")

        with patch(
            "fastapi_fastkit.core.settings.FastkitConfig._FastkitConfig__get_template_root",
            return_value=tmp_path,
        ):
            result = runner.invoke(fastkit_cli, ["list-templates"])

        assert result.exit_code == 0
        output = result.output
        assert "Smallest FastAPI app" in output
        assert "Local heading" not in output
        assert "Custom template" in output
        assert "No description" in output
        # Catalog templates first, then unknown ones by name.
        assert (
            output.index("fastapi-hello")
            < output.index("fastapi-bare")
            < output.index("fastapi-custom")
        )
