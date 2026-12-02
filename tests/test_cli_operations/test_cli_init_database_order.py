# --------------------------------------------------------------------------
# Testcases of feature rules that depend on the database: a 2.0 config is
# judged on the selection its level generates (production bundles
# PostgreSQL), and in a terminal a level flag that needs a SQL database
# waits for the database question instead of failing before it.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
from pathlib import Path
from typing import Any, Dict

import pytest

from fastapi_fastkit.commands.init import _flag_error
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation.levels import ProjectChoice
from fastapi_fastkit.generation.spec import ProjectInfo
from fastapi_fastkit.utils.main import read_fastkit_metadata

from .init_helpers import flat, run_init

NEEDS_SQL = "Authentication 'FastAPI-Users' needs a SQL database"
FASTAPI_USERS = ["--feature", "authentication=FastAPI-Users"]

#: Database question answers (the option numbers of the database table).
POSTGRESQL = "1"
SQLITE = "5"
NO_DATABASE = "6"


def _write(tmp_path: Path, config: Dict[str, Any]) -> str:
    """Write the config into the workspace; its name relative to it (an
    absolute temp path would wrap inside the error panel)."""
    (tmp_path / "c.json").write_text(json.dumps(config), encoding="utf-8")
    return "c.json"


def _features(project: Path) -> Any:
    return read_fastkit_metadata(str(project))["features"]


# ----------------------------------------------------------------
# 1. init --config: rules on the level's selection
# ----------------------------------------------------------------


def test_production_config_without_database_takes_the_bundled_one(
    tmp_path: Path,
) -> None:
    # given: production bundles PostgreSQL; the file names no database
    path = _write(
        tmp_path,
        {
            "project_name": "demo",
            "level": "production",
            "authentication": "FastAPI-Users",
        },
    )

    # when
    result = run_init(tmp_path, ["--config", path, "--no-venv"])

    # then
    assert result.exit_code == 0, result.output
    features = _features(tmp_path / "demo")
    assert "database:PostgreSQL" in features
    assert "authentication:FastAPI-Users" in features


@pytest.mark.parametrize(
    "config",
    [
        {"level": "domain"},
        {"level": "production", "database": "None"},
        {"level": "production", "database": {"type": "MongoDB"}},
    ],
    ids=["domain-no-database", "production-none", "production-mongodb"],
)
def test_choice_config_with_a_real_rule_error_fails_once(
    tmp_path: Path, config: Dict[str, Any]
) -> None:
    # given
    path = _write(
        tmp_path,
        {"project_name": "demo", "authentication": "FastAPI-Users", **config},
    )

    # when
    result = run_init(tmp_path, ["--config", path, "--no-venv"])

    # then
    assert result.exit_code == 1
    output = flat(result.output)
    assert f"Invalid project config '{path}': {NEEDS_SQL}" in output
    assert output.count("needs a SQL database") == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["c.json"]


def test_choice_config_still_reports_unknown_values_on_the_raw_file(
    tmp_path: Path,
) -> None:
    # given: an unknown value next to a rule the level would satisfy
    path = _write(
        tmp_path,
        {
            "project_name": "demo",
            "level": "production",
            "authentication": "FastAPI-Users",
            "caching": "Memcached",
        },
    )

    # when
    result = run_init(tmp_path, ["--config", path, "--no-venv"])

    # then: reported by the raw-file validation, before "Loaded ..."
    assert result.exit_code == 1
    output = flat(result.output)
    assert f"Invalid project config '{path}':" in output
    assert "Memcached" in output
    assert "Loaded project configuration" not in output


def test_legacy_config_rule_error_is_unchanged(tmp_path: Path) -> None:
    # given: a 1.x config (no level / template) without a database
    path = _write(tmp_path, {"project_name": "demo", "authentication": "FastAPI-Users"})

    # when
    result = run_init(tmp_path, ["--config", path, "--no-venv"])

    # then: refused by the raw-file validation, as before
    assert result.exit_code == 1
    output = flat(result.output)
    assert f"Invalid project config '{path}': {NEEDS_SQL}" in output
    assert output.count("needs a SQL database") == 1
    assert "Loaded project configuration" not in output
    assert sorted(p.name for p in tmp_path.iterdir()) == ["c.json"]


# ----------------------------------------------------------------
# 2. Terminal: the database question comes before the rule check
# ----------------------------------------------------------------


@pytest.mark.usefixtures("terminal")
def test_level_flag_waits_for_the_database_question(tmp_path: Path) -> None:
    # given: SQLite, then create
    answers = [SQLITE, ""]

    # when
    result = run_init(
        tmp_path,
        ["--level", "domain", *FASTAPI_USERS, "--project-name", "demo", "--no-venv"],
        answers,
    )

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "Select database" in output
    assert NEEDS_SQL not in output
    features = _features(tmp_path / "demo")
    assert "database:SQLite" in features
    assert "authentication:FastAPI-Users" in features


@pytest.mark.usefixtures("terminal")
def test_flag_without_level_waits_for_the_database_question(tmp_path: Path) -> None:
    # given: domain, PostgreSQL, create
    answers = ["4", POSTGRESQL, ""]

    # when
    result = run_init(
        tmp_path, [*FASTAPI_USERS, "--project-name", "demo", "--no-venv"], answers
    )

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert output.count("Select a level") == 1
    assert NEEDS_SQL not in output
    features = _features(tmp_path / "demo")
    assert "database:PostgreSQL" in features
    assert "authentication:FastAPI-Users" in features


@pytest.mark.usefixtures("terminal")
def test_database_the_flags_cannot_use_is_asked_again(tmp_path: Path) -> None:
    # given: no database (refused), then SQLite, then create
    answers = [NO_DATABASE, SQLITE, ""]

    # when
    result = run_init(
        tmp_path,
        ["--level", "domain", *FASTAPI_USERS, "--project-name", "demo", "--no-venv"],
        answers,
    )

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert output.count("Select database") == 2
    assert output.count(NEEDS_SQL) == 1
    assert "database:SQLite" in _features(tmp_path / "demo")


@pytest.mark.usefixtures("terminal")
def test_refusing_every_usable_database_stops(tmp_path: Path) -> None:
    # when
    result = run_init(
        tmp_path,
        ["--level", "domain", *FASTAPI_USERS, "--project-name", "demo", "--no-venv"],
        [NO_DATABASE] * 30,
    )

    # then
    assert result.exit_code == 1
    output = flat(result.output)
    assert "No valid answer after 10 attempts" in output
    assert output.count("Select database") == 10
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("terminal")
def test_level_asked_for_flags_waits_for_the_database_too(tmp_path: Path) -> None:
    # given: hello (refused: no features), domain, SQLite, create
    answers = ["1", "4", SQLITE, ""]

    # when
    result = run_init(
        tmp_path, [*FASTAPI_USERS, "--project-name", "demo", "--no-venv"], answers
    )

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert output.count("Select a level") == 2
    assert "Level 'hello' takes no feature selections" in output
    assert NEEDS_SQL not in output
    assert "database:SQLite" in _features(tmp_path / "demo")


# ----------------------------------------------------------------
# 3. What no database answer can repair is still refused at once
# ----------------------------------------------------------------


@pytest.mark.usefixtures("terminal")
@pytest.mark.parametrize("database", ["None", "MongoDB"])
def test_explicit_database_rule_error_fails_before_any_question(
    tmp_path: Path, database: str
) -> None:
    # when
    result = run_init(
        tmp_path,
        ["--level", "domain", "--database", database, *FASTAPI_USERS, "--no-venv"],
    )

    # then
    assert result.exit_code == 1
    output = flat(result.output)
    assert NEEDS_SQL in output
    assert "Project name" not in output
    assert "Select" not in output


@pytest.mark.usefixtures("terminal")
@pytest.mark.parametrize(
    "args,message",
    [
        (["--feature", "authentication=Nope"], "Unknown 'authentication' option"),
        (["--level", "domain", "--feature", "nope=JWT"], "Unknown feature 'nope'"),
        (["--level", "hello", *FASTAPI_USERS], "Level 'hello' takes no feature"),
    ],
    ids=["unknown-value", "unknown-axis", "hello"],
)
def test_unrepairable_flags_fail_before_any_question(
    tmp_path: Path, args: list, message: str
) -> None:
    # when
    result = run_init(tmp_path, [*args, "--no-venv"])

    # then
    assert result.exit_code == 1
    output = flat(result.output)
    assert message in output
    assert "Select" not in output
    assert list(tmp_path.iterdir()) == []


# ----------------------------------------------------------------
# 4. Without a dialogue nothing changes
# ----------------------------------------------------------------


@pytest.mark.usefixtures("no_prompts")
def test_without_a_terminal_the_default_database_is_refused(tmp_path: Path) -> None:
    # when
    result = run_init(
        tmp_path,
        ["--level", "domain", *FASTAPI_USERS, "--project-name", "demo", "--no-venv"],
    )

    # then
    assert result.exit_code == 1
    assert NEEDS_SQL in flat(result.output)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("terminal")
def test_yes_uses_the_default_database_and_refuses(tmp_path: Path) -> None:
    # when
    result = run_init(
        tmp_path,
        [
            "--level",
            "domain",
            *FASTAPI_USERS,
            "--project-name",
            "demo",
            "--no-venv",
            "-y",
        ],
    )

    # then
    assert result.exit_code == 1
    output = flat(result.output)
    assert NEEDS_SQL in output
    assert "Select" not in output
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("terminal")
def test_yes_with_production_keeps_its_bundled_database(tmp_path: Path) -> None:
    # when
    result = run_init(
        tmp_path,
        [
            "--level",
            "production",
            *FASTAPI_USERS,
            "--project-name",
            "demo",
            "--no-venv",
            "-y",
        ],
    )

    # then
    assert result.exit_code == 0, result.output
    assert "database:PostgreSQL" in _features(tmp_path / "demo")


# ----------------------------------------------------------------
# 5. The flag check itself
# ----------------------------------------------------------------


def _flags(**features: str) -> Any:
    def build(level_id: str) -> ProjectChoice:
        return ProjectChoice(
            project=ProjectInfo(name="project"), level=level_id, features=features
        )

    return build


@pytest.mark.parametrize(
    "features,database_open,expected",
    [
        ({"authentication": "FastAPI-Users"}, True, None),
        ({"authentication": "FastAPI-Users"}, False, NEEDS_SQL),
        ({"authentication": "Nope"}, True, "Nope"),
    ],
    ids=["repairable-open", "repairable-closed", "no-database-repairs"],
)
def test_flag_error_only_waits_for_a_database_that_helps(
    features: Dict[str, str], database_open: bool, expected: Any
) -> None:
    # when
    error = _flag_error(
        _flags(**features),
        "domain",
        FastkitConfig().FASTKIT_TEMPLATE_ROOT,
        database_open,
    )

    # then
    if expected is None:
        assert error is None
    else:
        assert error is not None and expected in error
