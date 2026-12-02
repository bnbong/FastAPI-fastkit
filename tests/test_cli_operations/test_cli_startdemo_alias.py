# --------------------------------------------------------------------------
# Testcases of ``fastkit startdemo`` as the alias of ``init --template``:
# one pointer line on stderr, before any prompt, and nothing else changed.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from pathlib import Path

from click.testing import CliRunner, Result

from fastapi_fastkit.cli import fastkit_cli

NOTE = (
    "Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-mcp'. "
    "startdemo keeps working."
)


def _invoke(tmp_path: Path, *args: str, answers: str = "") -> Result:
    previous = os.getcwd()
    os.chdir(tmp_path)
    try:
        return CliRunner().invoke(fastkit_cli, ["startdemo", *args], input=answers)
    finally:
        os.chdir(previous)


def test_note_once_on_stderr_before_the_first_prompt(tmp_path: Path) -> None:
    # when: name, author, email, description, package manager, proceed, folder
    result = _invoke(
        tmp_path,
        "fastapi-mcp",
        "--no-venv",
        answers="demo\nAnn\nann@example.com\nd\nuv\ny\ny\n",
    )

    # then
    assert result.exit_code == 0, result.output
    stderr = result.stderr
    stdout = result.stdout
    assert stderr.count(NOTE) == 1
    assert NOTE not in stdout
    combined = result.output
    assert combined.index(NOTE) < combined.index("Enter the project name")
    assert (tmp_path / "demo").is_dir()


def test_default_template_names_fastapi_default(tmp_path: Path) -> None:
    result = _invoke(
        tmp_path, "--dry-run", answers="demo\nAnn\nann@example.com\nd\nuv\ny\n"
    )

    assert "init --template fastapi-default" in result.stderr


def test_no_note_for_an_unknown_template(tmp_path: Path) -> None:
    result = _invoke(tmp_path, "fastapi-nope")

    assert result.exit_code == 1
    assert "Note:" not in result.output
    assert "does not exist" in result.output


def test_no_note_with_help(tmp_path: Path) -> None:
    result = _invoke(tmp_path, "--help")

    assert result.exit_code == 0
    assert "Note:" not in result.output
    assert "Alias of 'fastkit init --template'" in result.output
