# --------------------------------------------------------------------------
# The Module configures pytest env.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from io import StringIO
from typing import Generator

import pytest
from rich.console import Console

from fastapi_fastkit.commands import defaults as cli_defaults
from fastapi_fastkit.core.settings import FastkitConfig


@pytest.fixture(autouse=True)
def temp_dir(tmp_path_factory: pytest.TempPathFactory) -> Generator[str, None, None]:
    """
    Fixture that yields a fresh temporary workspace path for each test.

    A workspace shared by the whole session let tests depend on the order
    they ran in (a project another test left behind made ``startdemo``
    refuse to overwrite it, or ``addroute`` find the wrong project).

    ``tmp_path_factory`` is used instead of a fixed ``tests/temp_test_workspace``
    directory so parallel/concurrent test runs never share (or delete) each
    other's workspace, and so pytest — not a ``shutil.rmtree`` in teardown —
    owns the cleanup of the last few runs' artifacts.
    """
    yield str(tmp_path_factory.mktemp("fastkit_workspace"))


@pytest.fixture(autouse=True, scope="session")
def set_terminal_width() -> None:
    """
    Fixture to set the terminal width for tests.
    """
    os.environ["COLUMNS"] = str(FastkitConfig.TEST_DEFAULT_TERMINAL_WIDTH)


@pytest.fixture(autouse=True, scope="session")
def console() -> Generator[Console, None, None]:
    """
    Fixture to create a Console instance for tests.
    """
    yield Console(file=StringIO(), width=FastkitConfig.TEST_DEFAULT_TERMINAL_WIDTH)


@pytest.fixture(autouse=True)
def cli_machine_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Fixture that keeps ``fastkit init``'s machine defaults out of the tests.

    ``init`` reads the author from ``git config`` and picks uv when it is
    installed. Without this, results would depend on the developer's git
    identity and tools. Tests of the defaults themselves keep references
    to the real functions taken when their module is imported.
    """
    monkeypatch.setattr(cli_defaults, "git_identity", lambda: ("", ""))
    monkeypatch.setattr(cli_defaults, "default_package_manager", lambda: ("uv", ""))
