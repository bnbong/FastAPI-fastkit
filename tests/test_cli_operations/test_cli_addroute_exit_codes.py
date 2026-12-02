# --------------------------------------------------------------------------
# Testcases of ``fastkit addroute`` exit statuses: refusals and failures
# exit with 1 like ``init`` and ``startdemo``; declining the confirmation and
# a preview (including "nothing to do") exit with 0.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.exceptions import BackendExceptions
from tests.test_backends.test_route_generators import make_project, snapshot


def _flat(text: str) -> str:
    """Output with panel borders and line wrapping removed."""
    return " ".join(re.sub(r"[─-╿]", " ", text).split())


def _run_closed_stdin(cwd: Path, *args: str) -> "subprocess.CompletedProcess[str]":
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return subprocess.run(
        [sys.executable, "-m", "fastapi_fastkit", *args],
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=120,
    )


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    make_project(tmp_path, preset="minimal")
    monkeypatch.chdir(tmp_path)
    return tmp_path


class TestAddrouteRefusalsExit1:
    def test_invalid_route_name(self, project: Path) -> None:
        before = snapshot(project)
        result = CliRunner().invoke(fastkit_cli, ["addroute", "1orders", "."])

        assert result.exit_code == 1, result.output
        assert "not a valid Python identifier" in _flat(result.output)
        assert snapshot(project) == before

    def test_keyword_route_name(self, project: Path) -> None:
        result = CliRunner().invoke(fastkit_cli, ["addroute", "import", "."])

        assert result.exit_code == 1, result.output
        assert "Python keyword" in _flat(result.output)

    def test_invalid_entity(self, project: Path) -> None:
        before = snapshot(project)
        result = CliRunner().invoke(
            fastkit_cli, ["addroute", "orders", ".", "--entity", "order"]
        )

        assert result.exit_code == 1, result.output
        assert "PascalCase" in _flat(result.output)
        assert snapshot(project) == before

    def test_invalid_entity_in_preview(self, project: Path) -> None:
        result = CliRunner().invoke(
            fastkit_cli,
            ["addroute", "orders", ".", "--entity", "class", "--dry-run"],
        )

        assert result.exit_code == 1, result.output

    def test_not_a_fastkit_project(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)
        result = CliRunner().invoke(fastkit_cli, ["addroute", "orders", "."])

        assert result.exit_code == 1, result.output
        assert "not a FastAPI-fastkit project" in _flat(result.output)

    def test_missing_project_directory(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)
        with patch(
            "fastapi_fastkit.core.settings.FastkitConfig.USER_WORKSPACE",
            str(tmp_path),
        ):
            result = CliRunner().invoke(
                fastkit_cli, ["addroute", "orders", "no-such-project"]
            )

        assert result.exit_code == 1, result.output
        assert "does not exist" in _flat(result.output)

    def test_planning_failure(self, project: Path) -> None:
        # A fastkit project whose source package is gone cannot be planned.
        shutil.rmtree(project / "src")
        result = CliRunner().invoke(fastkit_cli, ["addroute", "orders", "."])

        assert result.exit_code == 1, result.output
        assert "Error during route addition" in _flat(result.output)

    def test_planning_failure_in_preview(self, project: Path) -> None:
        with patch(
            "fastapi_fastkit.cli.plan_new_route",
            side_effect=BackendExceptions("Unknown route layout: 'flat'"),
        ):
            result = CliRunner().invoke(
                fastkit_cli, ["addroute", "orders", ".", "--diff"]
            )

        assert result.exit_code == 1, result.output
        assert "Unknown route layout" in _flat(result.output)

    def test_write_failure(self, project: Path) -> None:
        with patch(
            "fastapi_fastkit.cli.add_new_route",
            side_effect=BackendExceptions("disk full"),
        ):
            result = CliRunner().invoke(
                fastkit_cli, ["addroute", "orders", "."], input="Y\n"
            )

        assert result.exit_code == 1, result.output
        assert "disk full" in _flat(result.output)

    def test_unknown_layout_option_is_a_usage_error(self, project: Path) -> None:
        result = CliRunner().invoke(
            fastkit_cli, ["addroute", "orders", ".", "--layout", "flat"]
        )

        # Click rejects a value outside --layout's choices as a usage error.
        assert result.exit_code == 2, result.output
        assert "flat" in result.output

    def test_confirmation_at_end_of_input_aborts(self, project: Path) -> None:
        before = snapshot(project)
        result = CliRunner().invoke(fastkit_cli, ["addroute", "orders", "."])

        assert result.exit_code == 1, result.output
        assert "Aborted" in result.output
        assert "Error during route addition" not in result.output
        assert snapshot(project) == before


class TestAddrouteNonErrorsExit0:
    def test_declined_confirmation(self, project: Path) -> None:
        before = snapshot(project)
        result = CliRunner().invoke(
            fastkit_cli, ["addroute", "orders", "."], input="N\n"
        )

        assert result.exit_code == 0, result.output
        assert "Operation cancelled" in _flat(result.output)
        assert snapshot(project) == before

    @pytest.mark.parametrize("flag", ["--dry-run", "--diff"])
    def test_preview(self, project: Path, flag: str) -> None:
        result = CliRunner().invoke(fastkit_cli, ["addroute", "orders", ".", flag])

        assert result.exit_code == 0, result.output
        assert "no files were written" in _flat(result.output)

    def test_nothing_to_do(self, project: Path) -> None:
        runner = CliRunner()
        assert (
            runner.invoke(
                fastkit_cli, ["addroute", "orders", "."], input="Y\n"
            ).exit_code
            == 0
        )

        result = runner.invoke(fastkit_cli, ["addroute", "orders", "."])

        assert result.exit_code == 0, result.output
        assert "nothing to do" in _flat(result.output)


class TestAddrouteWithClosedStdin:
    def test_invalid_route_name_exits_1(self, project: Path) -> None:
        result = _run_closed_stdin(project, "addroute", "1orders", ".")

        assert result.returncode == 1, result.stdout
        assert "not a valid Python identifier" in _flat(result.stdout)
        assert "Traceback" not in result.stdout

    def test_not_a_fastkit_project_exits_1(self, tmp_path: Path) -> None:
        result = _run_closed_stdin(tmp_path, "addroute", "orders", ".")

        assert result.returncode == 1, result.stdout
        assert "not a FastAPI-fastkit project" in _flat(result.stdout)

    def test_confirmation_without_terminal_is_not_success(self, project: Path) -> None:
        before = snapshot(project)
        result = _run_closed_stdin(project, "addroute", "orders", ".")

        assert result.returncode == 1, result.stdout
        assert "Traceback" not in result.stdout
        assert snapshot(project) == before

    def test_preview_exits_0(self, project: Path) -> None:
        result = _run_closed_stdin(project, "addroute", "orders", ".", "--dry-run")

        assert result.returncode == 0, result.stdout
        assert "no files were written" in _flat(result.stdout)
