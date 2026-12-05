# --------------------------------------------------------------------------
# Testcases of the output helpers the init tests rely on: they must read
# Rich output in every box style (square boxes on a legacy Windows
# console, as on the Windows CI runners) and wherever a long path wraps
# the text.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
from pathlib import Path
from typing import Iterator
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.interactive import summary as product_summary
from fastapi_fastkit.backend.interactive.summary import (
    ProjectSummary,
    render_project_summary,
)
from fastapi_fastkit.utils import main as utils_main

from .init_helpers import flat, run_init, summary_rows

SUMMARY = ProjectSummary(
    project_name="api",
    template="fastapi-default",
    location="/work/api",
    package_manager="uv",
)


@pytest.fixture(params=[False, True], ids=["default-box", "legacy-windows-box"])
def legacy_windows(request: pytest.FixtureRequest) -> Iterator[bool]:
    """Render fastkit's console with and without rich's legacy Windows
    box substitution (rounded / heavy-head boxes become square ones)."""
    with patch.object(utils_main.console, "legacy_windows", request.param):
        yield request.param


def test_summary_rows_reads_every_box_style(
    legacy_windows: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    # given
    render_project_summary(SUMMARY)
    output = capsys.readouterr().out
    assert ("┏" not in output) is legacy_windows  # the box style really differs

    # then: the header row is not a setting
    expected = [setting for setting, _ in product_summary.summary_rows(SUMMARY)]
    assert "Setting" not in expected
    assert summary_rows(output) == expected


def test_flat_removes_square_box_borders() -> None:
    output = "┌──── Error ────┐\n│ one  │\n├──────┤\n│ two  │\n└──────┘\n"

    assert flat(output) == "Error one two"


@pytest.mark.usefixtures("legacy_windows")
def test_flat_reads_a_message_wherever_a_long_path_wraps_it(tmp_path: Path) -> None:
    # given: config names of every length move the wrap point through the
    # message that follows the path
    message = "Invalid author email format: 'broken'"
    raw_matches = 0
    for length in range(1, 80):
        name = f"{'c' * length}.json"
        (tmp_path / name).write_text(
            json.dumps({"project_name": "demo", "author_email": "broken"}),
            encoding="utf-8",
        )

        # when
        result = run_init(tmp_path, ["--config", name, "--no-venv"])

        # then: the whole message is printed, readable once flattened
        assert result.exit_code == 1
        assert message in flat(result.output), (length, result.output)
        raw_matches += message in result.output
    # some lengths split the message across lines in the raw output
    assert raw_matches < 79
