# --------------------------------------------------------------------------
# Testcases of the "Next steps" panel renderer.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import dataclasses
import io
from typing import List, Sequence

import pytest
from rich.console import Console

from fastapi_fastkit.backend.interactive.next_steps import (
    command_line,
    next_steps_panel,
    render_next_steps,
)
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.generation.guide import Command, Step

#: Every Unicode box-drawing character (rounded, heavy or square boxes).
BOX = frozenset(chr(code) for code in range(0x2500, 0x2580))

ACTIVATE = Command("source .venv/bin/activate", windows=".venv\\Scripts\\activate")


def _render(steps: Sequence[Step], width: int = 80, **kwargs: object) -> List[str]:
    out = io.StringIO()
    console = Console(file=out, width=width, color_system=None, legacy_windows=False)
    render_next_steps(steps, console=console, **kwargs)  # type: ignore[arg-type]
    return out.getvalue().splitlines()


def _inner(lines: List[str]) -> List[str]:
    """The panel's body lines without the borders (title and bottom rule out)."""
    body = []
    for line in lines[1:-1]:
        assert line[0] in BOX and line.rstrip()[-1] in BOX, line
        body.append(line[2:].rstrip()[:-1].rstrip())
    return body


def test_title_steps_commands_and_readme_line() -> None:
    lines = _render(
        [
            Step("open", "Go to the project folder.", (Command("cd demo"),)),
            Step("read", "Read `main.py`."),
        ]
    )

    assert "Next steps" in lines[0]
    assert _inner(lines) == [
        "1. Go to the project folder.",
        "     cd demo",
        "2. Read `main.py`.",
        "README.md lists the steps for a fresh checkout of the project.",
    ]


def test_without_readme_line() -> None:
    lines = _render([Step("run", "Run it.")], readme=False)

    assert _inner(lines) == ["1. Run it."]


def test_no_steps_prints_nothing() -> None:
    assert _render([]) == []


def test_catalog_text_is_not_markup() -> None:
    lines = _render([Step("x", "Keep [bold]this[/bold] and [link]", (Command("[x]"),))])

    assert _inner(lines)[:2] == ["1. Keep [bold]this[/bold] and [link]", "     [x]"]


def test_windows_lines_replace_their_command_only_on_windows() -> None:
    step = Step("activate", "Activate it.", (ACTIVATE, Command("pytest")))

    assert _inner(_render([step]))[1:3] == [
        "     source .venv/bin/activate",
        "     pytest",
    ]
    assert _inner(_render([step], windows=True))[1:3] == [
        "     .venv\\Scripts\\activate",
        "     pytest",
    ]


def test_command_line() -> None:
    assert command_line(ACTIVATE, windows=False) == "source .venv/bin/activate"
    assert command_line(ACTIVATE, windows=True) == ".venv\\Scripts\\activate"
    assert command_line(Command("pytest"), windows=True) == "pytest"


def test_long_text_wraps_under_its_first_word_at_80_columns() -> None:
    text = (
        "Read `src/app/main.py`, then `src/app/domains/items/`: `router.py`, "
        "`service.py` and `repository.py`."
    )

    lines = _render([Step("read", text)])

    assert all(len(line) <= 80 for line in lines)
    body = _inner(lines)
    assert body[0].startswith("1. Read")
    assert body[1].startswith("   ") and not body[1].startswith("    ")
    assert " ".join(part.strip() for part in body[:-1]) == f"1. {text}"


def test_ten_steps_keep_one_text_column() -> None:
    steps = [Step(str(n), f"Step {n}.") for n in range(1, 11)]

    body = _inner(_render(steps, readme=False))

    assert body[0] == "1.  Step 1."
    assert body[9] == "10. Step 10."


def test_translated_catalog_supplies_title_and_last_line() -> None:
    catalog = load_catalog()
    guide = dict(catalog.guide)
    guide.update(next_steps="[Weiter]", same_in_readme="Siehe README.md.")
    translated = dataclasses.replace(catalog, guide=guide)

    lines = _render([Step("run", "Los.")], catalog=translated)

    assert "[Weiter]" in lines[0]
    assert _inner(lines)[-1] == "Siehe README.md."


def test_panel_is_green_and_fits_its_content() -> None:
    panel = next_steps_panel([Step("run", "Run it.")])

    assert panel.border_style == "green"
    assert panel.expand is False


def test_prints_to_fastkits_console_by_default(
    capsys: pytest.CaptureFixture[str],
) -> None:
    render_next_steps([Step("run", "Run it.")])

    output = capsys.readouterr().out
    assert "Next steps" in output
    assert "1. Run it." in output
