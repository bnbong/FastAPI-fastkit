# --------------------------------------------------------------------------
# Help-text snapshots of the root command, ``init`` and ``startdemo``.
#
# The snapshot files are what users read and what the docs quote. After an
# intended change, rewrite them with FASTKIT_UPDATE_SNAPSHOTS=1.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from pathlib import Path
from typing import List

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import fastkit_cli

SNAPSHOTS = Path(__file__).parent / "snapshots"


def _help(args: List[str]) -> str:
    result = CliRunner().invoke(
        fastkit_cli, args, terminal_width=100, prog_name="fastkit"
    )
    assert result.exit_code == 0, result.output
    return result.output


@pytest.mark.parametrize(
    "name,args",
    [
        ("root", ["--help"]),
        ("init", ["init", "--help"]),
        ("startdemo", ["startdemo", "--help"]),
    ],
)
def test_help_matches_snapshot(name: str, args: List[str]) -> None:
    # given
    snapshot = SNAPSHOTS / f"{name}_help.txt"
    text = _help(args)

    # when / then
    if os.environ.get("FASTKIT_UPDATE_SNAPSHOTS") == "1":
        SNAPSHOTS.mkdir(exist_ok=True)
        snapshot.write_text(text, encoding="utf-8", newline="\n")
    expected = snapshot.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert text == expected


def test_init_help_hides_interactive() -> None:
    assert "--interactive" not in _help(["init", "--help"])
