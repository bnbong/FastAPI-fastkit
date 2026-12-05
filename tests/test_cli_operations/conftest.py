# --------------------------------------------------------------------------
# Fixtures shared by the CLI tests.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import Iterator
from unittest.mock import patch

import pytest

#: Where ``fastkit init`` asks whether a human is at the terminal.
INIT_TERMINAL = "fastapi_fastkit.commands.init.stdin_is_interactive"


@pytest.fixture
def terminal() -> Iterator[None]:
    """Make ``fastkit init`` see a terminal, so CliRunner input answers it."""
    with patch(INIT_TERMINAL, return_value=True):
        yield


@pytest.fixture
def no_prompts() -> Iterator[None]:
    """Fail the test on any prompt: commands without a terminal never ask."""

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError(f"prompted without a terminal: {args!r}")

    with (
        patch("click.prompt", side_effect=refuse),
        patch("click.confirm", side_effect=refuse),
        patch("rich.console.Console.input", side_effect=refuse),
        patch("click.termui.visible_prompt_func", side_effect=refuse),
    ):
        yield
