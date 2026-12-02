# --------------------------------------------------------------------------
# Testcases of the stage-3 review findings: --dry-run with --save-config,
# level flags before the level is chosen, --in-place in the customise step,
# and 2.0 config edge cases (dropped all_dependencies, null level/template,
# wrongly typed values).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.utils.main import read_fastkit_metadata

from .init_helpers import flat, run_init

SKIPPED_SAVE = "--save-config is skipped with --dry-run."


def _write(tmp_path: Path, config: Dict[str, Any]) -> Path:
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


# ----------------------------------------------------------------
# 1. --dry-run writes nothing, --save-config included
# ----------------------------------------------------------------


def test_dry_run_does_not_write_the_saved_config(tmp_path: Path) -> None:
    saved = tmp_path / "saved.json"

    result = run_init(
        tmp_path, ["--project-name", "api", "--dry-run", "--save-config", str(saved)]
    )

    assert result.exit_code == 0, result.output
    assert list(tmp_path.iterdir()) == []
    assert SKIPPED_SAVE in flat(result.output)


def test_dry_run_with_a_config_does_not_write_the_saved_config(
    tmp_path: Path,
) -> None:
    path = _write(tmp_path, {"project_name": "api", "level": "layered"})
    saved = tmp_path / "saved.json"

    result = run_init(
        tmp_path, ["--config", str(path), "--dry-run", "--save-config", str(saved)]
    )

    assert result.exit_code == 0, result.output
    assert sorted(p.name for p in tmp_path.iterdir()) == ["c.json"]
    assert SKIPPED_SAVE in flat(result.output)


# ----------------------------------------------------------------
# 2. Level flags without --level
# ----------------------------------------------------------------


@pytest.mark.usefixtures("terminal")
def test_database_without_level_still_asks_the_level(tmp_path: Path) -> None:
    # given: hello first (refused, asked again), then layered
    answers = ["api", "1", "3", "n", ""]

    # when
    result = run_init(tmp_path, ["--database", "SQLite", "--no-venv"], answers)

    # then
    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert output.count("Select a level") == 2
    assert (
        "Level 'hello' has no database option; choose 'single-file' or a later "
        "level." in output
    )
    assert "Select database" not in output  # given by the flag
    features = read_fastkit_metadata(str(tmp_path / "api"))["features"]
    assert "database:SQLite" in features


@pytest.mark.usefixtures("terminal")
def test_feature_without_level_refuses_hello_until_a_later_level(
    tmp_path: Path,
) -> None:
    # hello (refused), domain, database (Enter), create
    answers = ["api", "", "4", "", ""]

    result = run_init(
        tmp_path, ["--feature", "authentication=JWT", "--no-venv"], answers
    )

    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert "Level 'hello' takes no feature selections or extra packages" in output
    assert (
        "authentication:JWT" in read_fastkit_metadata(str(tmp_path / "api"))["features"]
    )


@pytest.mark.usefixtures("terminal")
def test_choosing_hello_forever_stops(tmp_path: Path) -> None:
    result = run_init(
        tmp_path, ["--extra-package", "httpx", "--no-venv"], ["api"] + ["1"] * 30
    )

    assert result.exit_code == 1
    assert "No valid answer after 10 attempts" in flat(result.output)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "args,named",
    [
        (["--database", "SQLite"], "--database needs"),
        (["--feature", "caching=Redis"], "--feature needs"),
        (["--extra-package", "httpx"], "--extra-package needs"),
        (
            ["--database", "SQLite", "--extra-package", "httpx"],
            "--database and --extra-package need",
        ),
    ],
)
def test_level_flags_without_level_and_without_terminal(
    args: List[str], named: str, tmp_path: Path
) -> None:
    result = run_init(tmp_path, ["--project-name", "api", "--no-venv", *args])

    assert result.exit_code == 1
    assert (
        f"{named} a level after hello; pass --level single-file, layered, domain "
        "or production." in flat(result.output)
    )
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("terminal")
def test_level_flags_without_level_with_yes_in_a_terminal(tmp_path: Path) -> None:
    result = run_init(tmp_path, ["-y", "--database", "SQLite", "--no-venv"], ["api"])

    assert result.exit_code == 1
    assert "--database needs a level after hello; pass --level" in flat(result.output)


def test_none_database_without_level_is_fine(tmp_path: Path) -> None:
    result = run_init(
        tmp_path, ["--project-name", "api", "--database", "None", "--no-venv"]
    )

    assert result.exit_code == 0, result.output


# ----------------------------------------------------------------
# 3. --in-place is not asked again
# ----------------------------------------------------------------


@pytest.mark.usefixtures("terminal")
def test_in_place_flag_skips_the_folder_question(tmp_path: Path) -> None:
    # given: hello, customise: package manager, author, email, description,
    # then the confirmation (no folder question in between)
    answers = ["api", "", "y", "", "", "", "", ""]

    result = run_init(tmp_path, ["--in-place", "--no-venv"], answers)

    assert result.exit_code == 0, result.output
    assert "new folder" not in flat(result.output)
    assert (tmp_path / "main.py").is_file()
    assert not (tmp_path / "api").exists()


# ----------------------------------------------------------------
# 4. all_dependencies next to level / template
# ----------------------------------------------------------------


@pytest.mark.parametrize(
    "config",
    [
        {"project_name": "api", "level": "layered", "all_dependencies": ["redis"]},
        {
            "project_name": "api",
            "template": "fastapi-mcp",
            "all_dependencies": ["fastapi", "redis"],
        },
    ],
    ids=["level", "template"],
)
def test_all_dependencies_is_ignored_with_a_warning(
    config: Dict[str, Any], tmp_path: Path
) -> None:
    path = _write(tmp_path, config)

    result = run_init(tmp_path, ["--config", str(path), "--dry-run"])

    assert result.exit_code == 0, result.output
    output = flat(result.output)
    assert (
        "Ignoring 'all_dependencies': a config with 'level' or 'template' gets its "
        "packages from the level, its features and 'custom_packages'." in output
    )


def test_empty_all_dependencies_gives_no_warning(tmp_path: Path) -> None:
    path = _write(
        tmp_path, {"project_name": "api", "level": "layered", "all_dependencies": []}
    )

    result = run_init(tmp_path, ["--config", str(path), "--dry-run"])

    assert result.exit_code == 0, result.output
    assert "Ignoring 'all_dependencies'" not in flat(result.output)


# ----------------------------------------------------------------
# 5. null / empty level and template are absent
# ----------------------------------------------------------------


@pytest.mark.parametrize(
    "extra",
    [{"level": None}, {"template": None}, {"level": ""}, {"template": " "}],
    ids=["level-null", "template-null", "level-empty", "template-blank"],
)
def test_null_or_empty_level_and_template_are_absent(
    extra: Dict[str, Any], tmp_path: Path
) -> None:
    # given: a 1.x config with an unset 2.0 key
    config = {
        "project_name": "api",
        "architecture_preset": "classic-layered",
        "database": {"type": "SQLite"},
        **extra,
    }
    path = _write(tmp_path, config)

    # when
    result = run_init(tmp_path, ["--config", str(path), "--no-venv"])

    # then: the 1.x path
    assert result.exit_code == 0, result.output
    metadata = read_fastkit_metadata(str(tmp_path / "api"))
    assert metadata["preset"] == "classic-layered"
    assert "database:SQLite" in metadata["features"]


def test_null_template_next_to_a_level_is_no_conflict(tmp_path: Path) -> None:
    path = _write(
        tmp_path, {"project_name": "api", "level": "layered", "template": None}
    )

    result = run_init(tmp_path, ["--config", str(path), "--no-venv"])

    assert result.exit_code == 0, result.output
    assert read_fastkit_metadata(str(tmp_path / "api"))["preset"] == ("classic-layered")


# ----------------------------------------------------------------
# 6. Wrongly typed or unknown values at validation
# ----------------------------------------------------------------


@pytest.mark.parametrize(
    "config,message",
    [
        ({"project_name": 123}, "Config key 'project_name' must be a string, got int"),
        (
            {"project_name": "api", "level": "expert"},
            "Unknown level 'expert'. Allowed values: hello, single-file, layered, "
            "domain, production",
        ),
        (
            {"project_name": "api", "level": 3},
            "Config key 'level' must be a string, got int",
        ),
        (
            {"project_name": "api", "template": "fastapi-empty"},
            "Unknown template 'fastapi-empty'. Allowed values:",
        ),
        (
            {"project_name": "api", "template": ["fastapi-mcp"]},
            "Config key 'template' must be a string, got list",
        ),
    ],
    ids=["name-int", "level-unknown", "level-int", "template-unknown", "template-list"],
)
def test_invalid_values_are_reported_at_validation(
    config: Dict[str, Any], message: str, tmp_path: Path
) -> None:
    path = _write(tmp_path, config)

    result = run_init(tmp_path, ["--config", str(path), "--no-venv"])

    assert result.exit_code == 1
    output = flat(result.output)
    assert (
        f"Invalid project config '{path.name}'" in output
        or "Invalid project config" in output
    )
    assert message in output
    # reported before loading succeeds, as one error
    assert "Loaded project configuration" not in output
    assert output.count("❌") == 1
