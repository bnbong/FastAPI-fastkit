# --------------------------------------------------------------------------
# Testcases of the unattended ``fastkit init --config`` path: it must never
# prompt, and every failure must show up in the exit status.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

import click
import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import _init_from_config, fastkit_cli
from fastapi_fastkit.core.settings import FastkitConfig

CONFIG: Dict[str, Any] = {
    "project_name": "unattended-app",
    "author": "bnbong",
    "author_email": "bbbong9@gmail.com",
    "description": "created without a terminal",
    "package_manager": "pip",
    "architecture_preset": "minimal",
    "all_dependencies": ["fastapi", "uvicorn"],
}


def _write_config(directory: Path, config: Dict[str, Any]) -> Path:
    path = directory / "fastkit.config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def _run_fastkit(
    cwd: Path, *args: str, utf8_override: bool = True
) -> "subprocess.CompletedProcess[str]":
    """Run the real CLI in a child process with stdin closed.

    ``FastkitConfig.USER_WORKSPACE`` is the process working directory, so
    ``cwd`` is where the project gets written.

    :param utf8_override: Force UTF-8 console I/O in the child. Without it
        the child keeps the platform's console encoding (cp1252 on Windows
        runners), which the CLI itself must survive.
    """
    env = dict(os.environ)
    if utf8_override:
        # Rich prints emoji; keep a Windows console code page from choking on them.
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
    else:
        for key in ("PYTHONIOENCODING", "PYTHONUTF8"):
            env.pop(key, None)
    return subprocess.run(
        [sys.executable, "-m", "fastapi_fastkit", *args],
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=300,
    )


class TestConfigInitWithClosedStdin:
    """Subprocess runs: no terminal attached, nothing may be asked."""

    def test_valid_config_creates_project_folder(self, tmp_path: Path) -> None:
        # given
        config_path = _write_config(tmp_path, CONFIG)

        # when
        result = _run_fastkit(
            tmp_path, "init", "--config", str(config_path), "--no-venv"
        )

        # then
        assert result.returncode == 0, result.stdout
        assert "Aborted" not in result.stdout
        project_path = tmp_path / "unattended-app"
        assert project_path.is_dir(), result.stdout
        assert (project_path / "pyproject.toml").is_file() or (
            project_path / "setup.py"
        ).is_file()

    def test_valid_config_with_yes_flag_succeeds(self, tmp_path: Path) -> None:
        # given
        config_path = _write_config(tmp_path, CONFIG)

        # when
        result = _run_fastkit(
            tmp_path, "init", "--config", str(config_path), "--yes", "--no-venv"
        )

        # then
        assert result.returncode == 0, result.stdout
        assert (tmp_path / "unattended-app").is_dir()

    def test_missing_required_key_fails_without_project(self, tmp_path: Path) -> None:
        # given
        config = dict(CONFIG)
        config.pop("author_email")
        config_path = _write_config(tmp_path, config)

        # when
        result = _run_fastkit(
            tmp_path, "init", "--config", str(config_path), "--no-venv"
        )

        # then
        assert result.returncode != 0
        assert "author_email" in result.stdout
        assert not (tmp_path / "unattended-app").exists()

    def test_existing_project_directory_fails(self, tmp_path: Path) -> None:
        # given
        config_path = _write_config(tmp_path, CONFIG)
        existing = tmp_path / "unattended-app"
        existing.mkdir()
        (existing / "keep.txt").write_text("user data", encoding="utf-8")

        # when
        result = _run_fastkit(
            tmp_path, "init", "--config", str(config_path), "--no-venv"
        )

        # then
        assert result.returncode != 0
        assert "already exists" in result.stdout
        assert sorted(os.listdir(existing)) == ["keep.txt"]

    def test_dry_run_writes_nothing(self, tmp_path: Path) -> None:
        # given
        config_path = _write_config(tmp_path, CONFIG)

        # when
        result = _run_fastkit(
            tmp_path, "init", "--config", str(config_path), "--dry-run"
        )

        # then
        assert result.returncode == 0, result.stdout
        assert "Files that would be created" in result.stdout
        assert os.listdir(tmp_path) == ["fastkit.config.json"]


class TestConfigInitWithoutUtf8Override:
    """Same unattended runs, but with the platform's own console encoding."""

    def test_valid_config_creates_project_folder(self, tmp_path: Path) -> None:
        # given
        config_path = _write_config(tmp_path, CONFIG)

        # when
        result = _run_fastkit(
            tmp_path,
            "init",
            "--config",
            str(config_path),
            "--no-venv",
            utf8_override=False,
        )

        # then
        assert result.returncode == 0, result.stdout
        assert "UnicodeEncodeError" not in result.stdout
        assert (tmp_path / "unattended-app").is_dir(), result.stdout

    def test_failure_is_reported_without_crashing(self, tmp_path: Path) -> None:
        # given
        config = dict(CONFIG)
        config.pop("author_email")
        config_path = _write_config(tmp_path, config)

        # when
        result = _run_fastkit(
            tmp_path,
            "init",
            "--config",
            str(config_path),
            "--no-venv",
            utf8_override=False,
        )

        # then
        assert result.returncode == 1, result.stdout
        assert "UnicodeEncodeError" not in result.stdout
        assert "author_email" in result.stdout


class TestConfigInitExitStatus:
    """CliRunner coverage for the remaining --config outcomes."""

    def setup_method(self) -> None:
        self.runner = CliRunner()
        self.current_workspace = os.getcwd()

    def teardown_method(self) -> None:
        os.chdir(self.current_workspace)

    @patch("fastapi_fastkit.cli.ask_create_project_folder")
    def test_config_never_asks_for_the_project_folder(
        self, mock_ask: MagicMock, tmp_path: Path
    ) -> None:
        # given
        mock_ask.side_effect = AssertionError("--config must not prompt")
        config_path = _write_config(tmp_path, CONFIG)
        os.chdir(tmp_path)

        # when
        result = self.runner.invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )

        # then
        assert result.exit_code == 0, result.output
        mock_ask.assert_not_called()
        assert (tmp_path / "unattended-app").is_dir()

    @patch("fastapi_fastkit.cli._select_package_manager")
    def test_config_without_package_manager_uses_default(
        self, mock_select: MagicMock, tmp_path: Path
    ) -> None:
        # given: package manager is optional in a config file
        mock_select.side_effect = AssertionError("--config must not prompt")
        config = dict(CONFIG)
        config.pop("package_manager")
        config_path = _write_config(tmp_path, config)
        os.chdir(tmp_path)

        # when
        result = self.runner.invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )

        # then
        assert result.exit_code == 0, result.output
        mock_select.assert_not_called()
        assert (tmp_path / "unattended-app").is_dir()

    def test_config_schema_error_exits_non_zero(self, tmp_path: Path) -> None:
        # given
        config_path = _write_config(tmp_path, dict(CONFIG, caching=["Redis"]))
        os.chdir(tmp_path)

        # when
        result = self.runner.invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )

        # then
        assert result.exit_code == 1
        assert not (tmp_path / "unattended-app").exists()

    def test_unreadable_config_exits_non_zero(self, tmp_path: Path) -> None:
        # given
        config_path = tmp_path / "fastkit.config.json"
        config_path.write_text("{not json", encoding="utf-8")
        os.chdir(tmp_path)

        # when
        result = self.runner.invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )

        # then
        assert result.exit_code == 1

    @patch("fastapi_fastkit.generation.pipeline.inject_project_metadata")
    def test_scaffold_failure_exits_non_zero_and_rolls_back(
        self, mock_inject: MagicMock, tmp_path: Path
    ) -> None:
        # given
        mock_inject.side_effect = RuntimeError("simulated generation failure")
        config_path = _write_config(tmp_path, CONFIG)
        os.chdir(tmp_path)

        # when
        result = self.runner.invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )

        # then
        assert result.exit_code == 1
        assert "Error during project creation" in result.output
        assert "simulated generation failure" in result.output
        assert not (tmp_path / "unattended-app").exists()

    def test_existing_project_directory_exits_non_zero(self, tmp_path: Path) -> None:
        # given
        config_path = _write_config(tmp_path, CONFIG)
        existing = tmp_path / "unattended-app"
        existing.mkdir()
        (existing / "keep.txt").write_text("mine", encoding="utf-8")
        os.chdir(tmp_path)

        # when
        result = self.runner.invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )

        # then: nothing was written into the existing directory
        assert result.exit_code == 1
        assert "already exists" in result.output
        assert os.listdir(existing) == ["keep.txt"]

    def test_dry_run_against_existing_directory_is_allowed(
        self, tmp_path: Path
    ) -> None:
        # given: a preview writes nothing, so an existing directory is fine
        config_path = _write_config(tmp_path, CONFIG)
        (tmp_path / "unattended-app").mkdir()
        os.chdir(tmp_path)

        # when
        result = self.runner.invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--dry-run"]
        )

        # then
        assert result.exit_code == 0, result.output
        assert os.listdir(tmp_path / "unattended-app") == []


class TestPlainInitExitStatus:
    """Error paths of the prompt-driven ``init`` report failure too."""

    def setup_method(self) -> None:
        self.runner = CliRunner()
        self.current_workspace = os.getcwd()

    def teardown_method(self) -> None:
        os.chdir(self.current_workspace)

    @pytest.mark.parametrize("project_name", ["1bad-name", "class"])
    def test_invalid_project_name_exits_non_zero(
        self, project_name: str, tmp_path: Path
    ) -> None:
        # given
        os.chdir(tmp_path)
        args: List[str] = [
            "init",
            "--project-name",
            project_name,
            "--author",
            "bnbong",
            "--author-email",
            "bbbong9@gmail.com",
            "--description",
            "invalid name",
        ]

        # when
        result = self.runner.invoke(fastkit_cli, args)

        # then
        assert result.exit_code == 1
        assert "Invalid project name" in result.output
        assert os.listdir(tmp_path) == []

    def test_declining_creation_keeps_exit_status_zero(self, tmp_path: Path) -> None:
        # given
        os.chdir(tmp_path)

        # when
        result = self.runner.invoke(
            fastkit_cli,
            [
                "init",
                "--project-name",
                "declined-app",
                "--author",
                "bnbong",
                "--author-email",
                "bbbong9@gmail.com",
                "--description",
                "declined",
                "--package-manager",
                "pip",
            ],
            input="minimal\nn\n",
        )

        # then
        assert result.exit_code == 0, result.output
        assert "Project creation aborted!" in result.output
        assert not (tmp_path / "declined-app").exists()


class TestInitFromConfigGuards:
    """``_init_from_config`` refuses configurations it cannot generate from.

    The CLI validates a config file before it gets here, so these guards only
    fire for a caller that hands over an unvalidated mapping.
    """

    @staticmethod
    def _context(tmp_path: Path) -> click.Context:
        settings = FastkitConfig()
        settings.USER_WORKSPACE = str(tmp_path)
        return click.Context(fastkit_cli, obj={"settings": settings})

    def _run(self, tmp_path: Path, config: Dict[str, Any]) -> int:
        ctx = self._context(tmp_path)
        with ctx, pytest.raises(click.exceptions.Exit) as raised:
            _init_from_config(
                ctx,
                config,
                package_manager=None,
                dry_run=False,
                no_venv=True,
                no_install=True,
            )
        return raised.value.exit_code

    def test_missing_project_name_exits_non_zero(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # given
        config = {key: value for key, value in CONFIG.items() if key != "project_name"}

        # when
        exit_code = self._run(tmp_path, config)

        # then
        assert exit_code == 1
        assert "missing 'project_name'" in capsys.readouterr().out
        assert os.listdir(tmp_path) == []

    def test_invalid_feature_selection_exits_non_zero(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # given: no package list, so it is derived from an invalid selection
        config = {
            key: value for key, value in CONFIG.items() if key != "all_dependencies"
        }
        config["caching"] = ["Redis"]

        # when
        exit_code = self._run(tmp_path, config)

        # then
        assert exit_code == 1
        assert "Invalid project config" in capsys.readouterr().out
        assert os.listdir(tmp_path) == []
