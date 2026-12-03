# --------------------------------------------------------------------------
# Testcases of the guided ``fastkit init`` in a terminal: every level through
# the default path, the customise step, re-asked questions and the summary.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from pathlib import Path
from typing import List

import pytest

from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.generation.levels import level_ids
from fastapi_fastkit.utils.main import read_fastkit_metadata

from .init_helpers import flat, run_init, summary_rows, tree

pytestmark = pytest.mark.usefixtures("terminal")

PRODUCTION_FEATURES = [
    "database:PostgreSQL",
    "authentication:JWT",
    "testing:Coverage",
    "migrations:Alembic",
    "logging:structured",
    "tooling:ruff",
    "tooling:github-actions",
    "deployment:Docker",
    "deployment:docker-compose",
]


def _default_answers(level_id: str) -> List[str]:
    """Answers for the default path: name, level number, database, no, create."""
    catalog = load_catalog()
    level = catalog.level(level_id)
    answers = ["demo", str(level_ids().index(level_id) + 1)]
    if level.asks_database:
        answers.append("")  # Enter keeps the level's database
    answers += ["n", ""]  # no customising; create
    return answers


def _without_next_level_step(readme: bytes) -> bytes:
    """A level project's README without its ``next_level`` step, which a
    ``--template`` project does not have; fails when the step is missing."""
    text = load_catalog().guide["next_level"]
    step = re.compile(
        rb"^\d+\. " + re.escape(text.encode()) + rb"\r?\n\r?\n"
        rb" +```bash\r?\n +fastkit init --level [a-z-]+\r?\n +```\r?\n",
        re.MULTILINE,
    )
    stripped, count = step.subn(b"", readme)
    assert count == 1, readme.decode()
    return stripped


def _template_of(level_id: str) -> str:
    catalog = load_catalog()
    level = catalog.level(level_id)
    if level.template is not None:
        return level.template
    assert level.preset is not None
    return catalog.preset(level.preset).template


@pytest.mark.parametrize("level_id", level_ids())
def test_every_level_through_the_default_path(level_id: str, tmp_path: Path) -> None:
    # when
    result = run_init(tmp_path, ["--no-venv"], _default_answers(level_id))

    # then
    assert result.exit_code == 0, result.output
    project = tmp_path / "demo"
    metadata = read_fastkit_metadata(str(project))
    assert metadata["template"] == _template_of(level_id)
    level = load_catalog().level(level_id)
    if level.preset is not None:
        assert metadata["preset"] == level.preset
    if level_id == "production":
        assert metadata["features"] == PRODUCTION_FEATURES
    else:
        assert metadata.get("features", []) == []

    rows = summary_rows(result.output)
    expected = ["Project name", "Level", "Template"]
    if level.asks_database:
        expected.append("Database")
    expected += ["Features", "Author", "Package manager", "Location", "Environment"]
    assert rows == expected
    output = flat(result.output)
    assert "To start your project" not in output
    assert "Next steps 1. Go to the project folder. cd demo" in output
    assert "fastkit runserver" in output


@pytest.mark.parametrize("level_id", ["hello", "single-file", "layered", "domain"])
def test_untouched_levels_equal_the_template(level_id: str, tmp_path: Path) -> None:
    # given
    by_level = tmp_path / "level"
    by_template = tmp_path / "template"
    by_level.mkdir()
    by_template.mkdir()

    # when
    from_level = run_init(by_level, ["--no-venv"], _default_answers(level_id))
    from_template = run_init(
        by_template,
        ["--template", _template_of(level_id), "--project-name", "demo", "--no-venv"],
        ["n", ""],
    )

    # then: template mode, byte for byte (pyproject's metadata may differ in
    # the recorded preset only; the level's README has one more next step)
    assert from_level.exit_code == 0, from_level.output
    assert from_template.exit_code == 0, from_template.output
    left = tree(by_level / "demo")
    right = tree(by_template / "demo")
    assert left.keys() == right.keys()
    for path in left:
        if path in ("pyproject.toml", "README.md"):
            continue
        assert left[path] == right[path], path
    next_level = load_catalog().guide["next_level"].encode()
    assert next_level not in right["README.md"]
    assert _without_next_level_step(left["README.md"]) == right["README.md"]
    assert "None added: the template's own code and tests" in flat(from_level.output)


def test_production_customised(tmp_path: Path) -> None:
    """The customise answers of the design's sample session (b)."""
    # given
    answers = [
        "shop",
        "5",  # production
        "",  # database: PostgreSQL
        "y",  # customise features
        "",  # authentication: JWT (bundle)
        "",  # background tasks
        "",  # caching
        "",  # monitoring
        "",  # logging: structured (bundle)
        "",  # testing: Coverage
        "",  # migrations: Alembic (bundle)
        "1",  # utilities: Rate-Limiting
        "1,2,3",  # tooling: ruff, pre-commit, github-actions
        "",  # deployment: docker-compose (bundle)
        "",  # custom packages
        "",  # package manager: uv
        "Jane Doe",
        "jane@example.com",
        "Online shop API",
        "",  # new folder
        "",  # create
    ]

    # when
    result = run_init(tmp_path, ["--no-venv"], answers)

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "Your choice (Enter keeps 1,3; 0 for none):" in output
    assert "Select deployment option [2]:" in output
    assert "Select migration tool [1]:" in output
    assert (
        "Authentication: JWT; Testing: Coverage; Utilities: Rate-Limiting; "
        "Migrations: Alembic; Developer tooling: ruff, pre-commit, "
        "github-actions; Logging: structured; Deployment: Docker, docker-compose"
    ) in output
    metadata = read_fastkit_metadata(str(tmp_path / "shop"))
    assert "utilities:Rate-Limiting" in metadata["features"]
    assert "tooling:pre-commit" in metadata["features"]
    pyproject = (tmp_path / "shop" / "pyproject.toml").read_text(encoding="utf-8")
    assert "Online shop API" in pyproject
    assert "jane@example.com" in pyproject


def test_customise_enter_everywhere_equals_no(tmp_path: Path) -> None:
    """Customise defaults are the "No" answer: Enter through them changes nothing."""
    # given
    said_no = tmp_path / "no"
    pressed_enter = tmp_path / "enter"
    said_no.mkdir()
    pressed_enter.mkdir()
    enter_answers = ["demo", "5", "", "y"] + [""] * 17

    # when
    first = run_init(said_no, ["--no-venv"], ["demo", "5", "", "n", ""])
    second = run_init(pressed_enter, ["--no-venv"], enter_answers)

    # then
    assert first.exit_code == 0, first.output
    assert second.exit_code == 0, second.output
    assert tree(said_no / "demo") == tree(pressed_enter / "demo")


def test_single_file_with_sqlite_uses_features_mode(tmp_path: Path) -> None:
    # when: level 2, database 5 (SQLite)
    result = run_init(tmp_path, ["--no-venv"], ["demo", "2", "5", "n", ""])

    # then
    assert result.exit_code == 0, result.output
    metadata = read_fastkit_metadata(str(tmp_path / "demo"))
    assert metadata["preset"] == "single-module"
    assert "database:SQLite" in metadata["features"]
    assert "Database SQLite" in flat(result.output)


def test_template_dialogue(tmp_path: Path) -> None:
    # when
    result = run_init(
        tmp_path, ["--template", "fastapi-sqlmodel", "--no-venv"], ["notes", "", ""]
    )

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "⚡ Create a FastAPI project" in output
    assert "Customise package manager and project details? [y/N]:" in output
    assert "Select a level" not in output
    assert "fastapi-sqlmodel (FastAPI SQLModel)" in output
    # no Features row: the template is copied as it is
    assert summary_rows(result.output) == [
        "Project name",
        "Template",
        "Dependencies",
        "Author",
        "Package manager",
        "Location",
        "Environment",
    ]
    assert read_fastkit_metadata(str(tmp_path / "notes"))["template"] == (
        "fastapi-sqlmodel"
    )


def test_rule_error_is_asked_again(tmp_path: Path) -> None:
    """FastAPI-Users needs SQL: with MongoDB the question comes back."""
    # given: domain, MongoDB, customise, FastAPI-Users (3) then JWT (1)
    answers = ["demo", "4", "3", "y", "3", "1"] + [""] * 16

    # when
    result = run_init(tmp_path, ["--no-venv"], answers)

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "'FastAPI-Users' needs a SQL database" in output
    assert output.count("Select authentication method") == 2
    metadata = read_fastkit_metadata(str(tmp_path / "demo"))
    assert "authentication:JWT" in metadata["features"]


def test_invalid_level_is_asked_again(tmp_path: Path) -> None:
    # when
    result = run_init(
        tmp_path, ["--no-venv"], ["demo", "9", "nope", "LAYERED", "", "n", ""]
    )

    # then
    assert result.exit_code == 0, result.output
    assert flat(result.output).count("Enter a number from 1 to 5 or a level name.") == 2
    assert read_fastkit_metadata(str(tmp_path / "demo"))["preset"] == (
        "classic-layered"
    )


def test_existing_or_invalid_name_is_asked_again(tmp_path: Path) -> None:
    # given
    (tmp_path / "taken").mkdir()

    # when
    result = run_init(tmp_path, ["--no-venv"], ["taken", "1bad", "fresh", "", "n", ""])

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    # the path may be wrapped inside the error panel
    assert "'taken' already exists in" in output
    assert "Choose another name." in output
    assert "Invalid" in output or "cannot start with a number" in output
    assert (tmp_path / "fresh").is_dir()
    assert list((tmp_path / "taken").iterdir()) == []


def test_declined_confirmation_exits_zero(tmp_path: Path) -> None:
    # when
    result = run_init(tmp_path, ["--no-venv"], ["demo", "", "n", "n"])

    # then
    assert result.exit_code == 0
    assert "Project creation aborted!" in flat(result.output)
    assert list(tmp_path.iterdir()) == []


def test_yes_in_a_terminal_asks_only_the_name(tmp_path: Path) -> None:
    # when
    result = run_init(tmp_path, ["--no-venv", "-y", "--level", "production"], ["demo"])

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "Project name:" in output
    for question in ("Select database", "Customise", "Create the project?"):
        assert question not in output
    assert "⚡ Create a FastAPI project" not in output
    assert read_fastkit_metadata(str(tmp_path / "demo"))["features"] == (
        PRODUCTION_FEATURES
    )


def test_level_flag_skips_only_the_level_question(tmp_path: Path) -> None:
    # when
    result = run_init(
        tmp_path, ["--no-venv", "--level", "layered"], ["demo", "", "n", ""]
    )

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "Select a level" not in output
    assert "Select database" in output
    assert "Customise features?" in output


def test_customise_identity_and_folder(tmp_path: Path) -> None:
    # given: hello, customise: pip, a name, an invalid then empty email,
    # description, current directory
    answers = ["demo", "", "y", "1", "Ann", "bad-email", "", "About", "n", ""]

    # when
    result = run_init(tmp_path, ["--no-venv"], answers)

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "Invalid email format. Please enter a valid email address." in output
    assert "Author Ann " in output
    assert (tmp_path / "main.py").is_file() or (tmp_path / "src").is_dir()
    assert not (tmp_path / "demo").exists()
    metadata = read_fastkit_metadata(str(tmp_path))
    assert metadata["package_manager"] == "pip"


def test_git_identity_is_the_default_and_marked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    from fastapi_fastkit.commands import defaults

    monkeypatch.setattr(
        defaults, "git_identity", lambda: ("Jane Doe", "jane@example.com")
    )

    # when: accept the git values in the customise step
    result = run_init(
        tmp_path, ["--no-venv"], ["demo", "", "y", "", "", "", "", "", ""]
    )

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "Author name [Jane Doe]:" in output
    assert "Jane Doe <jane@example.com> (from git config)" in output


def test_changed_identity_is_not_marked_as_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi_fastkit.commands import defaults

    monkeypatch.setattr(
        defaults, "git_identity", lambda: ("Jane Doe", "jane@example.com")
    )

    result = run_init(
        tmp_path,
        ["--no-venv"],
        ["demo", "", "y", "", "Ann", "ann@example.com", "", "", ""],
    )

    assert result.exit_code == 0, result.output
    assert "Ann <ann@example.com> Package" in flat(result.output)


def test_package_manager_fallback_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi_fastkit.commands import defaults

    monkeypatch.setattr(
        defaults, "default_package_manager", lambda: ("pip", "uv is not installed")
    )

    result = run_init(tmp_path, ["--no-venv"], ["demo", "", "n", ""])

    assert result.exit_code == 0, result.output
    assert "pip (uv is not installed)" in flat(result.output)


def test_endless_invalid_answers_stop_the_command(tmp_path: Path) -> None:
    """Re-asked questions give up instead of looping forever."""
    # when: the project name is invalid every time
    result = run_init(tmp_path, ["--no-venv"], ["1bad"] * 30)

    # then
    assert result.exit_code == 1
    assert "No valid answer after 10 attempts" in flat(result.output)
    assert list(tmp_path.iterdir()) == []


def test_end_of_input_stops_the_command(tmp_path: Path) -> None:
    # when: the input ends after the name
    result = run_init(tmp_path, ["--no-venv"], ["demo"])

    # then
    assert result.exit_code == 1
    assert "A question got no answer (input ended or was interrupted)" in flat(
        result.output
    )
    assert list(tmp_path.iterdir()) == []


def test_end_of_input_in_a_multi_select_stops_the_command(tmp_path: Path) -> None:
    # when: the input ends at the utilities question
    answers = ["demo", "4", "", "y"] + [""] * 7

    result = run_init(tmp_path, ["--no-venv"], answers)

    assert result.exit_code == 1
    assert "Input ended before the question was answered" in flat(result.output)
    assert list(tmp_path.iterdir()) == []
