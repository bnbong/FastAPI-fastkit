# --------------------------------------------------------------------------
# Testcases for CLI behaviour that differs between operating systems and
# console setups, simulated on any OS: legacy console encodings, non-UTF-8
# locales, a missing stdin, read-only files on delete, and the exit status of
# an in-place deploy (user cancel vs. real failure).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Dict, List
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import _offer_config_save, fastkit_cli

FASTKIT_PYPROJECT = """[project]
name = "proj"
description = "[FastAPI-fastkit templated] demo"

[tool.fastapi-fastkit]
managed = true
"""


def _child_env(**overrides: str) -> Dict[str, str]:
    env = dict(os.environ)
    for key in ("PYTHONUTF8", "PYTHONIOENCODING", "PYTHONLEGACYWINDOWSSTDIO"):
        env.pop(key, None)
    env.update(overrides)
    return env


def _run(
    cwd: Path, env: Dict[str, str], *args: str
) -> "subprocess.CompletedProcess[str]":
    """Run ``python -m fastapi_fastkit`` with stdin closed."""
    return subprocess.run(
        [sys.executable, "-m", "fastapi_fastkit", *args],
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        # Decode leniently: the point is that the child does not crash.
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=120,
    )


class TestLegacyConsoleEncoding:
    """A cp1252 console (windows-latest's default) cannot encode emoji."""

    @pytest.mark.parametrize(
        ("args", "returncode"),
        [
            (["list-templates"], 0),
            (["deleteproject", "does-not-exist"], 1),
            (["init", "--config", "missing.json"], 1),
            (["--version"], 0),
            (["--help"], 0),
        ],
    )
    def test_no_unicode_encode_error(
        self, tmp_path: Path, args: List[str], returncode: int
    ) -> None:
        # when
        result = _run(
            tmp_path, _child_env(PYTHONIOENCODING="cp1252", PYTHONUTF8="0"), *args
        )

        # then
        assert "UnicodeEncodeError" not in result.stdout, result.stdout
        assert "Traceback" not in result.stdout, result.stdout
        assert result.returncode == returncode, result.stdout


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX locale variables")
class TestNonUtf8Locale:
    """An ASCII / C locale must not break reading the bundled templates."""

    def test_list_templates(self, tmp_path: Path) -> None:
        # given
        env = _child_env(
            LC_ALL="C",
            LANG="C",
            PYTHONCOERCECLOCALE="0",
            PYTHONUTF8="0",
            # Output encoding is covered above; this isolates file reading.
            PYTHONIOENCODING="utf-8",
        )

        # when
        result = _run(tmp_path, env, "list-templates")

        # then
        assert result.returncode == 0, result.stdout
        assert "UnicodeDecodeError" not in result.stdout
        assert "fastapi-default" in result.stdout


class TestMissingStdin:
    """``sys.stdin is None`` (pythonw, some service runners) never prompts."""

    def test_offer_config_save_skips_the_question(self, tmp_path: Path) -> None:
        with (
            patch("fastapi_fastkit.utils.platform.sys.stdin", None),
            patch("fastapi_fastkit.cli.click.confirm") as confirm,
        ):
            _offer_config_save({"project_name": "x"}, None)

        confirm.assert_not_called()
        assert list(tmp_path.iterdir()) == []

    def test_in_place_overwrite_refuses_without_asking(self, tmp_path: Path) -> None:
        # given: nobody can be asked, and --yes was not given
        from fastapi_fastkit.backend.scaffolder import (
            ProjectScaffolder,
            ScaffoldCancelled,
            ScaffoldOptions,
        )
        from fastapi_fastkit.core.exceptions import BackendExceptions
        from fastapi_fastkit.core.settings import FastkitConfig

        settings = FastkitConfig()
        (tmp_path / "README.md").write_text("mine")
        options = ScaffoldOptions(
            project_name="demo",
            author="a",
            author_email="a@example.com",
            description="d",
            package_manager="pip",
            template="fastapi-empty",
            create_project_folder=False,
            with_venv=False,
            with_install=False,
        )

        # when
        with (
            patch.object(FastkitConfig, "USER_WORKSPACE", str(tmp_path)),
            patch("fastapi_fastkit.utils.platform.sys.stdin", None),
            patch("fastapi_fastkit.backend.scaffolder.click.confirm") as confirm,
        ):
            with pytest.raises(BackendExceptions, match="--yes") as exc_info:
                ProjectScaffolder(settings, options)._confirm_overwrites()

        # then: a failure (non-zero exit), not a user cancel (exit 0)
        assert not isinstance(exc_info.value, ScaffoldCancelled)
        assert "1 existing file(s)" in str(exc_info.value)
        confirm.assert_not_called()
        assert (tmp_path / "README.md").read_text() == "mine"


def _fastkit_project(root: Path) -> Path:
    project = root / "proj"
    project.mkdir()
    (project / "pyproject.toml").write_text(FASTKIT_PYPROJECT, encoding="utf-8")
    return project


class TestDeleteProjectReadOnlyFiles:
    def setup_method(self) -> None:
        self.runner = CliRunner()
        self.current_workspace = os.getcwd()

    def teardown_method(self) -> None:
        os.chdir(self.current_workspace)

    def _delete(self, workspace: Path) -> str:
        # USER_WORKSPACE is the working directory at invocation time.
        os.chdir(workspace)
        result = self.runner.invoke(fastkit_cli, ["deleteproject", "proj"], input="Y\n")
        return result.output

    def test_read_only_files_are_removed(self, tmp_path: Path) -> None:
        # given: read-only object files, as git leaves them
        project = _fastkit_project(tmp_path)
        objects = project / ".git" / "objects" / "ab"
        objects.mkdir(parents=True)
        blob = objects / "cdef"
        blob.write_bytes(b"blob")
        os.chmod(blob, stat.S_IREAD)

        # when
        output = self._delete(tmp_path)

        # then
        assert "deleted successfully" in output, output
        assert not project.exists()

    @pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
    def test_project_with_a_git_history_is_removed(self, tmp_path: Path) -> None:
        # given
        project = _fastkit_project(tmp_path)
        git_env = dict(
            os.environ,
            GIT_AUTHOR_NAME="t",
            GIT_AUTHOR_EMAIL="t@example.com",
            GIT_COMMITTER_NAME="t",
            GIT_COMMITTER_EMAIL="t@example.com",
        )
        for command in (
            ["git", "init", "-q"],
            ["git", "-c", "core.autocrlf=false", "add", "-A"],
            ["git", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "init"],
        ):
            subprocess.run(command, cwd=project, check=True, env=git_env)

        # when
        output = self._delete(tmp_path)

        # then
        assert "deleted successfully" in output, output
        assert not project.exists()


class TestInPlaceDeployExitStatus:
    """An in-place ``init`` exits 0 when the user cancels, 1 when it fails."""

    def setup_method(self) -> None:
        self.runner = CliRunner()
        self.current_workspace = os.getcwd()

    def teardown_method(self) -> None:
        os.chdir(self.current_workspace)

    ARGS = [
        "init",
        "--project-name",
        "inplace-app",
        "--author",
        "bnbong",
        "--author-email",
        "bbbong9@gmail.com",
        "--description",
        "in place",
        "--package-manager",
        "pip",
        "--no-venv",
    ]

    def test_declining_the_overwrite_prompt_exits_zero(self, tmp_path: Path) -> None:
        # given: a file the template would overwrite
        os.chdir(tmp_path)
        (tmp_path / "README.md").write_text("mine")

        # when: stack, proceed, deploy in place (no folder), refuse overwrite
        with patch(
            "fastapi_fastkit.backend.scaffolder.stdin_is_interactive",
            return_value=True,
        ):
            result = self.runner.invoke(
                fastkit_cli, self.ARGS, input="minimal\ny\nn\nn\n"
            )

        # then
        assert result.exit_code == 0, result.output
        assert "aborted by user" in result.output
        assert (tmp_path / "README.md").read_text(encoding="utf-8") == "mine"

    @patch("fastapi_fastkit.generation.pipeline.inject_project_metadata")
    def test_real_failure_exits_non_zero(
        self, mock_inject: MagicMock, tmp_path: Path
    ) -> None:
        # given
        mock_inject.side_effect = RuntimeError("simulated failure")
        os.chdir(tmp_path)

        # when: stack, proceed, deploy in place
        result = self.runner.invoke(
            fastkit_cli, [*self.ARGS, "--yes"], input="minimal\ny\nn\n"
        )

        # then
        assert result.exit_code == 1, result.output
        assert "simulated failure" in result.output

    def test_non_interactive_overwrite_without_yes_fails(self, tmp_path: Path) -> None:
        # given: a file the template would overwrite, and no terminal
        os.chdir(tmp_path)
        (tmp_path / "README.md").write_text("mine", encoding="utf-8")

        # when: stack, proceed, deploy in place; CliRunner's stdin is no tty
        with patch(
            "fastapi_fastkit.backend.scaffolder.stdin_is_interactive",
            return_value=False,
        ):
            result = self.runner.invoke(fastkit_cli, self.ARGS, input="minimal\ny\nn\n")

        # then: refused with a pointer to --yes, and nothing was written
        assert result.exit_code == 1, result.output
        assert "--yes" in result.output
        assert "aborted by user" not in result.output
        assert (tmp_path / "README.md").read_text(encoding="utf-8") == "mine"
        assert sorted(p.name for p in tmp_path.iterdir()) == ["README.md"]

    def test_non_interactive_overwrite_with_yes_proceeds(self, tmp_path: Path) -> None:
        # given
        os.chdir(tmp_path)
        (tmp_path / "README.md").write_text("mine", encoding="utf-8")

        # when
        with patch(
            "fastapi_fastkit.backend.scaffolder.stdin_is_interactive",
            return_value=False,
        ):
            result = self.runner.invoke(
                fastkit_cli, [*self.ARGS, "--yes"], input="minimal\ny\nn\n"
            )

        # then
        assert result.exit_code == 0, result.output
        assert (tmp_path / "README.md").read_text(encoding="utf-8") != "mine"
        assert (tmp_path / "pyproject.toml").is_file()

    def test_non_interactive_without_clashes_needs_no_yes(self, tmp_path: Path) -> None:
        # given: an empty directory, so nothing would be overwritten
        os.chdir(tmp_path)

        # when
        with patch(
            "fastapi_fastkit.backend.scaffolder.stdin_is_interactive",
            return_value=False,
        ):
            result = self.runner.invoke(fastkit_cli, self.ARGS, input="minimal\ny\nn\n")

        # then
        assert result.exit_code == 0, result.output
        assert (tmp_path / "pyproject.toml").is_file()

    def test_dry_run_is_unaffected(self, tmp_path: Path) -> None:
        # given
        os.chdir(tmp_path)
        (tmp_path / "README.md").write_text("mine", encoding="utf-8")

        # when
        with patch(
            "fastapi_fastkit.backend.scaffolder.stdin_is_interactive",
            return_value=False,
        ):
            result = self.runner.invoke(
                fastkit_cli, [*self.ARGS, "--dry-run"], input="minimal\ny\n"
            )

        # then
        assert result.exit_code == 0, result.output
        assert "--yes" not in result.output
        assert sorted(p.name for p in tmp_path.iterdir()) == ["README.md"]

    def test_config_init_always_creates_a_folder_and_needs_no_yes(
        self, tmp_path: Path
    ) -> None:
        # given: files in the working directory that share template names
        os.chdir(tmp_path)
        (tmp_path / "README.md").write_text("mine", encoding="utf-8")
        config = tmp_path / "fastkit.config.json"
        config.write_text(
            json.dumps(
                {
                    "project_name": "cfg-app",
                    "author": "bnbong",
                    "author_email": "bbbong9@gmail.com",
                    "description": "config run",
                    "package_manager": "pip",
                    "architecture_preset": "minimal",
                    "all_dependencies": ["fastapi", "uvicorn"],
                }
            ),
            encoding="utf-8",
        )

        # when
        with patch(
            "fastapi_fastkit.backend.scaffolder.stdin_is_interactive",
            return_value=False,
        ):
            result = self.runner.invoke(
                fastkit_cli, ["init", "--config", str(config), "--no-venv"]
            )

        # then
        assert result.exit_code == 0, result.output
        assert (tmp_path / "cfg-app" / "pyproject.toml").is_file()
        assert (tmp_path / "README.md").read_text(encoding="utf-8") == "mine"
