# --------------------------------------------------------------------------
# Testcases of ``fastkit startdemo`` exit statuses: refusals and failures
# exit with 1 like ``init``; declining a confirmation exits with 0.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import List
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.exceptions import BackendExceptions

IDENTITY = [
    "--author",
    "bnbong",
    "--author-email",
    "bbbong9@gmail.com",
    "--description",
    "exit status test",
    "--package-manager",
    "pip",
]


def _flat(text: str) -> str:
    """Output with panel borders and line wrapping removed."""
    return " ".join(re.sub(r"[\u2500-\u257f]", " ", text).split())


def _startdemo_args(template: str, name: str) -> List[str]:
    return ["startdemo", template, "--project-name", name, *IDENTITY]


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


class TestStartdemoRefusalsWithClosedStdin:
    def test_unknown_template(self, tmp_path: Path) -> None:
        result = _run_closed_stdin(tmp_path, *_startdemo_args("no-such", "demo"))

        assert result.returncode == 1, result.stdout
        assert "does not exist" in _flat(result.stdout)
        assert "Traceback" not in _flat(result.stdout)

    def test_invalid_project_name(self, tmp_path: Path) -> None:
        result = _run_closed_stdin(
            tmp_path, *_startdemo_args("fastapi-default", "1bad")
        )

        assert result.returncode == 1, result.stdout
        assert "Invalid project name" in _flat(result.stdout)
        assert not (tmp_path / "1bad").exists()

    def test_existing_project_directory(self, tmp_path: Path) -> None:
        (tmp_path / "taken").mkdir()
        (tmp_path / "taken" / "keep.txt").write_text("mine", encoding="utf-8")

        result = _run_closed_stdin(
            tmp_path, *_startdemo_args("fastapi-default", "taken")
        )

        assert result.returncode == 1, result.stdout
        assert "already exists" in _flat(result.stdout)
        assert os.listdir(tmp_path / "taken") == ["keep.txt"]

    def test_confirmation_without_terminal_is_not_success(self, tmp_path: Path) -> None:
        result = _run_closed_stdin(
            tmp_path, *_startdemo_args("fastapi-default", "nostdin")
        )

        assert result.returncode != 0, result.stdout
        assert not (tmp_path / "nostdin").exists()


class TestStartdemoExitCodes:
    @pytest.fixture(autouse=True)
    def _workspace(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(tmp_path)
        self.workspace = tmp_path

    def test_in_place_overwrite_without_terminal_exits_1(self) -> None:
        (self.workspace / "README.md").write_text("mine\n", encoding="utf-8")

        # proceed: yes; create a project folder: no (deploy in place)
        result = CliRunner().invoke(
            fastkit_cli,
            [*_startdemo_args("fastapi-default", "inplace"), "--no-venv"],
            input="y\nn\n",
        )

        assert result.exit_code == 1, result.output
        assert "--yes" in _flat(result.output)
        assert (self.workspace / "README.md").read_text(encoding="utf-8") == "mine\n"

    def test_declined_overwrite_exits_0(self) -> None:
        (self.workspace / "README.md").write_text("mine\n", encoding="utf-8")

        with patch(
            "fastapi_fastkit.backend.scaffolder.stdin_is_interactive",
            return_value=True,
        ):
            result = CliRunner().invoke(
                fastkit_cli,
                [*_startdemo_args("fastapi-default", "inplace"), "--no-venv"],
                input="y\nn\nn\n",
            )

        assert result.exit_code == 0, result.output
        assert "aborted" in _flat(result.output).lower()
        assert (self.workspace / "README.md").read_text(encoding="utf-8") == "mine\n"

    def test_declined_confirmation_exits_0(self) -> None:
        result = CliRunner().invoke(
            fastkit_cli, _startdemo_args("fastapi-default", "declined"), input="n\n"
        )

        assert result.exit_code == 0
        assert "Project creation aborted!" in _flat(result.output)
        assert not (self.workspace / "declined").exists()

    def test_generation_failure_exits_1(self) -> None:
        with patch(
            "fastapi_fastkit.commands.common.ProjectScaffolder.run",
            side_effect=BackendExceptions("disk full"),
        ):
            result = CliRunner().invoke(
                fastkit_cli,
                [*_startdemo_args("fastapi-default", "broken"), "--no-venv"],
                input="y\ny\n",
            )

        assert result.exit_code == 1
        assert "disk full" in _flat(result.output)

    def test_success_exits_0(self) -> None:
        result = CliRunner().invoke(
            fastkit_cli,
            [*_startdemo_args("fastapi-default", "works"), "--no-venv"],
            input="y\ny\n",
        )

        assert result.exit_code == 0, result.output
        assert (self.workspace / "works" / "pyproject.toml").is_file()
