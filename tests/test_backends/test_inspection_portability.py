# --------------------------------------------------------------------------
# Testcases for the inspection pipeline's Windows code paths, simulated on any
# OS: the venv interpreter location, running ``scripts/test.sh`` without a
# POSIX exec, stopping the smoke-test server without SIGKILL / killpg, and
# PATH composition.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import signal
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from fastapi_fastkit.backend.inspection import smoke as smoke_module
from fastapi_fastkit.backend.inspection import strategies as strategies_module
from fastapi_fastkit.backend.inspection.context import InspectionContext

WINDOWS = "fastapi_fastkit.utils.platform.is_windows"


def _context(tmp_path: Path, windows: bool) -> InspectionContext:
    """A context whose venv follows the requested OS layout on disk."""
    venv = tmp_path / "venv"
    if windows:
        interpreter = venv / "Scripts" / "python.exe"
    else:
        interpreter = venv / "bin" / "python"
    interpreter.parent.mkdir(parents=True)
    interpreter.write_text("")
    return InspectionContext(
        template_path=tmp_path,
        temp_dir=str(tmp_path),
        template_config={"app_module": "src.main:app"},
        venv_path=str(venv),
    )


class TestVenvInterpreter:
    def test_windows_interpreter_has_exe_suffix(self, tmp_path: Path) -> None:
        ctx = _context(tmp_path, windows=True)
        with patch(WINDOWS, return_value=True):
            assert ctx.python_executable() == str(
                tmp_path / "venv" / "Scripts" / "python.exe"
            )

    def test_smoke_test_finds_the_windows_interpreter(self, tmp_path: Path) -> None:
        # given: only Scripts\python.exe exists, as on Windows
        ctx = _context(tmp_path, windows=True)

        # when: Popen is reached (and fails), so the interpreter was found
        with (
            patch(WINDOWS, return_value=True),
            patch.object(
                smoke_module.subprocess, "Popen", side_effect=OSError("stop here")
            ) as popen,
        ):
            result = smoke_module.check_smoke_test(ctx)

        # then
        assert result is False
        assert popen.call_args[0][0][0] == str(
            tmp_path / "venv" / "Scripts" / "python.exe"
        )
        assert not any("no virtual environment" in error for error in ctx.errors)


def _completed(*_args: Any, **_kwargs: Any) -> "subprocess.CompletedProcess[str]":
    return subprocess.CompletedProcess(["x"], 0, "", "")


class TestTestScriptOnWindows:
    def _with_script(self, tmp_path: Path) -> InspectionContext:
        scripts = tmp_path / "scripts"
        scripts.mkdir()
        (scripts / "test.sh").write_text("#!/bin/sh\npytest\n")
        return _context(tmp_path, windows=True)

    def test_without_bash_runs_pytest_instead(self, tmp_path: Path) -> None:
        # given
        ctx = self._with_script(tmp_path)

        # when
        with (
            patch(WINDOWS, return_value=True),
            patch.object(strategies_module, "is_windows", return_value=True),
            patch.object(strategies_module, "windows_bash", return_value=None),
            patch("subprocess.run", side_effect=_completed) as mock_run,
        ):
            result = strategies_module.StandardStrategy(ctx).run()

        # then: the script is never executed directly (WinError 193)
        assert result is True
        command = mock_run.call_args[0][0]
        assert command[:3] == [
            str(tmp_path / "venv" / "Scripts" / "python.exe"),
            "-m",
            "pytest",
        ]

    def test_with_git_bash_runs_the_script_through_it(self, tmp_path: Path) -> None:
        # given
        ctx = self._with_script(tmp_path)
        bash = r"C:\Program Files\Git\bin\bash.exe"

        # when
        with (
            patch(WINDOWS, return_value=True),
            patch.object(strategies_module, "is_windows", return_value=True),
            patch.object(strategies_module, "windows_bash", return_value=bash),
            patch("subprocess.run", side_effect=_completed) as mock_run,
        ):
            result = strategies_module.StandardStrategy(ctx).run()

        # then
        assert result is True
        assert mock_run.call_args[0][0] == [
            bash,
            str(tmp_path / "scripts" / "test.sh"),
        ]

    def test_path_puts_the_venv_scripts_dir_first(self, tmp_path: Path) -> None:
        # given
        ctx = _context(tmp_path, windows=True)

        # when
        with (
            patch(WINDOWS, return_value=True),
            patch.dict(os.environ, {"PATH": "existing"}),
            patch("subprocess.run", side_effect=_completed) as mock_run,
        ):
            strategies_module.StandardStrategy(ctx).run()

        # then
        assert mock_run.call_args.kwargs["env"]["PATH"] == os.pathsep.join(
            [str(tmp_path / "venv" / "Scripts"), "existing"]
        )


class TestWindowsBash:
    def test_missing_bash(self) -> None:
        with patch.object(strategies_module.shutil, "which", return_value=None):
            assert strategies_module.windows_bash() is None

    def test_wsl_launcher_is_rejected(self, tmp_path: Path) -> None:
        system_root = tmp_path / "Windows"
        wsl = system_root / "System32" / "bash.exe"
        with (
            patch.object(strategies_module.shutil, "which", return_value=str(wsl)),
            patch.dict(os.environ, {"SystemRoot": str(system_root)}),
        ):
            assert strategies_module.windows_bash() is None

    def test_git_bash_is_accepted(self, tmp_path: Path) -> None:
        git_bash = tmp_path / "Git" / "bin" / "bash.exe"
        with (
            patch.object(strategies_module.shutil, "which", return_value=str(git_bash)),
            patch.dict(os.environ, {"SystemRoot": str(tmp_path / "Windows")}),
        ):
            assert strategies_module.windows_bash() == str(git_bash)

    def test_bash_on_another_drive_is_accepted(self, tmp_path: Path) -> None:
        # given: paths ``commonpath`` cannot compare (``D:\Git`` vs ``C:\Windows``
        # on Windows; an absolute vs a relative path stands in for that here)
        git_bash = tmp_path / "Git" / "bin" / "bash.exe"
        with (
            patch.object(strategies_module.shutil, "which", return_value=str(git_bash)),
            patch.dict(os.environ, {"SystemRoot": "Windows"}),
        ):
            # when / then: it cannot be the System32 WSL launcher
            assert strategies_module.windows_bash() == str(git_bash)


class TestTerminateWithoutPosixSignals:
    """Windows has neither ``signal.SIGKILL`` nor ``os.killpg``."""

    def test_falls_back_to_terminate_and_kill(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # given
        monkeypatch.delattr(signal, "SIGKILL", raising=False)
        monkeypatch.delattr(os, "killpg", raising=False)
        process = MagicMock()
        process.pid = 43210
        process.poll.return_value = None
        process.wait.side_effect = [subprocess.TimeoutExpired("uvicorn", 5), 0]

        # when
        smoke_module._terminate(process)

        # then
        process.terminate.assert_called_once()
        process.kill.assert_called_once()
