# --------------------------------------------------------------------------
# Testcases of runserver without a virtual environment: continuing with
# "the current Python" must run that interpreter's uvicorn, not whatever
# uvicorn is first on PATH, and say so plainly when it has none.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
import sys
from pathlib import Path
from typing import Iterator, Optional
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import _current_python_has_uvicorn, fastkit_cli

HAS_UVICORN = "fastapi_fastkit.cli._current_python_has_uvicorn"


@pytest.fixture
def runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[CliRunner]:
    monkeypatch.chdir(tmp_path)
    with patch(
        "fastapi_fastkit.core.settings.FastkitConfig.USER_WORKSPACE", str(tmp_path)
    ):
        yield CliRunner()


def _flat(text: str) -> str:
    return " ".join(re.sub(r"[─-╿]", " ", text).split())


def _fastkit_project(root: Path, package_manager: Optional[str] = "pdm") -> None:
    (root / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n\n'
        "[tool.fastapi-fastkit]\nmanaged = true\n"
        f'package_manager = "{package_manager}"\napp_module = "main:app"\n',
        encoding="utf-8",
    )
    (root / "main.py").write_text(
        "from fastapi import FastAPI\n\napp = FastAPI()\n", encoding="utf-8"
    )


class TestCurrentPythonFallback:
    def test_runs_the_current_interpreters_uvicorn(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        _fastkit_project(tmp_path)

        with (
            patch("fastapi_fastkit.cli.subprocess.run") as run,
            patch(HAS_UVICORN, return_value=True),
        ):
            run.return_value.returncode = 0
            result = runner.invoke(fastkit_cli, ["runserver"], input="y\n")

        assert result.exit_code == 0, result.output
        command = run.call_args.args[0]
        assert command[:4] == [sys.executable, "-m", "uvicorn", "main:app"]
        assert "Using the Python that runs fastkit" in _flat(result.output)

    def test_missing_uvicorn_exits_1_with_directions(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        _fastkit_project(tmp_path, "pdm")

        with (
            patch("fastapi_fastkit.cli.subprocess.run") as run,
            patch(HAS_UVICORN, return_value=False),
        ):
            result = runner.invoke(fastkit_cli, ["runserver"], input="y\n")

        assert result.exit_code == 1, result.output
        output = _flat(result.output)
        assert "uvicorn is not installed for the Python that runs fastkit" in output
        assert "pdm config --local venv.in_project true" in output
        assert "fastkit runserver" in output
        assert "Starting FastAPI server" not in output
        run.assert_not_called()

    def test_messages_do_not_name_fastkits_own_interpreter(
        self, runner: CliRunner, tmp_path: Path
    ) -> None:
        _fastkit_project(tmp_path, "uv")

        with (
            patch("fastapi_fastkit.cli.subprocess.run"),
            patch(HAS_UVICORN, return_value=False),
        ):
            result = runner.invoke(fastkit_cli, ["runserver"], input="y\n")

        output = result.output.replace("\n", "")
        assert sys.executable not in output
        assert os.path.dirname(sys.executable) not in output

    def test_plain_directory_without_uvicorn_exits_1(self, runner: CliRunner) -> None:
        Path("main.py").write_text("app = None\n", encoding="utf-8")

        with (
            patch("fastapi_fastkit.cli.subprocess.run") as run,
            patch(HAS_UVICORN, return_value=False),
        ):
            result = runner.invoke(fastkit_cli, ["runserver"], input="y\n")

        assert result.exit_code == 1, result.output
        output = _flat(result.output)
        assert "not a FastAPI-fastkit project" in output
        assert "continue with the current Python" in output
        assert "uvicorn is not installed" in output
        assert "-m pip install -r requirements.txt" in output
        run.assert_not_called()

    def test_plain_directory_declined_still_exits_0(self, runner: CliRunner) -> None:
        with (
            patch("fastapi_fastkit.cli.subprocess.run") as run,
            patch(HAS_UVICORN) as has_uvicorn,
        ):
            result = runner.invoke(fastkit_cli, ["runserver"], input="n\n")

        assert result.exit_code == 0, result.output
        assert "not a FastAPI-fastkit project" in _flat(result.output)
        run.assert_not_called()
        has_uvicorn.assert_not_called()


@pytest.mark.parametrize(("spec", "expected"), [(None, False), (MagicMock(), True)])
def test_current_python_has_uvicorn(spec: Optional[MagicMock], expected: bool) -> None:
    with patch(
        "fastapi_fastkit.cli.importlib.util.find_spec", return_value=spec
    ) as find_spec:
        assert _current_python_has_uvicorn() is expected

    find_spec.assert_called_once_with("uvicorn")
