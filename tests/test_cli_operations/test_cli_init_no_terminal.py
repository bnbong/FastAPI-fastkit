# --------------------------------------------------------------------------
# Testcases of ``fastkit init`` without a terminal: every prompt-free
# combination must create the project without asking anything, and every
# refusal must exit with status 1 (2 for click usage errors).
#
# Any prompt fails the test (the ``no_prompts`` fixture), so a command that
# would wait for an answer cannot pass, and cannot hang.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import shutil
from pathlib import Path
from typing import List

import pytest

from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.commands.common import available_templates
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation.levels import level_ids
from fastapi_fastkit.utils.main import read_fastkit_metadata

from .init_helpers import flat, run_init, tree

pytestmark = pytest.mark.usefixtures("no_prompts")

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "configs_1x"
TEMPLATES = available_templates(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
DATABASES = list(load_catalog().axis("database").choice_ids)
PRESET_LEVELS = [level for level in level_ids() if level != "hello"]


def _create(tmp_path: Path, *args: str) -> None:
    result = run_init(tmp_path, ["--project-name", "api", "--no-venv", *args])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "api" / "pyproject.toml").is_file(), result.output


def test_hello(tmp_path: Path) -> None:
    _create(tmp_path)
    assert read_fastkit_metadata(str(tmp_path / "api"))["template"] == "fastapi-hello"


@pytest.mark.parametrize("database", [None, *DATABASES])
@pytest.mark.parametrize("level", PRESET_LEVELS)
def test_every_preset_level_and_database(
    level: str, database: str, tmp_path: Path
) -> None:
    args: List[str] = ["--level", level]
    if database is not None:
        args += ["--database", database]
    _create(tmp_path, *args)
    features = read_fastkit_metadata(str(tmp_path / "api")).get("features", [])
    if database not in (None, "None"):
        assert f"database:{database}" in features


@pytest.mark.parametrize(
    "extra",
    [
        ["--feature", "authentication=None"],
        ["--feature", "tooling=None"],
        ["--extra-package", "httpx"],
    ],
    ids=["no-auth", "no-tooling", "extra-package"],
)
def test_production_variations(extra: List[str], tmp_path: Path) -> None:
    _create(tmp_path, "--level", "production", *extra)
    metadata = read_fastkit_metadata(str(tmp_path / "api"))
    if "authentication=None" in extra:
        assert not any(f.startswith("authentication:") for f in metadata["features"])
    if "tooling=None" in extra:
        assert not any(f.startswith("tooling:") for f in metadata["features"])
    if "httpx" in extra:
        pyproject = (tmp_path / "api" / "pyproject.toml").read_text(encoding="utf-8")
        assert "httpx" in pyproject


@pytest.mark.parametrize("template", TEMPLATES)
def test_every_template(template: str, tmp_path: Path) -> None:
    _create(tmp_path, "--template", template)
    assert read_fastkit_metadata(str(tmp_path / "api"))["template"] == template


@pytest.mark.parametrize(
    "fixture",
    sorted(
        path.name
        for path in FIXTURES.iterdir()
        if path.is_file() and path.suffix in (".json", ".toml", ".yaml")
    ),
)
def test_every_1x_config(fixture: str, tmp_path: Path) -> None:
    # given
    if fixture.endswith(".yaml"):
        pytest.importorskip("yaml")
    config = tmp_path / fixture
    shutil.copy(FIXTURES / fixture, config)

    # when
    result = run_init(tmp_path, ["--config", str(config), "--no-venv"])

    # then
    assert result.exit_code == 0, result.output
    created = [p for p in tmp_path.iterdir() if p.is_dir()]
    assert len(created) == 1
    assert (created[0] / "pyproject.toml").is_file()


@pytest.mark.parametrize(
    "config",
    [
        {"project_name": "api", "level": "production", "database": "SQLite"},
        {"project_name": "api", "level": "hello"},
        {"project_name": "api", "template": "fastapi-mcp"},
    ],
    ids=["level", "template-level", "template"],
)
def test_2_0_configs(config: dict, tmp_path: Path) -> None:
    path = tmp_path / "fastkit.config.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    result = run_init(tmp_path, ["--config", str(path), "--no-venv"])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "api" / "pyproject.toml").is_file()


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    result = run_init(
        tmp_path, ["--project-name", "api", "--level", "domain", "--dry-run"]
    )

    assert result.exit_code == 0, result.output
    assert "Project summary" in result.output
    assert list(tmp_path.iterdir()) == []


def test_in_place_in_an_empty_workspace(tmp_path: Path) -> None:
    result = run_init(tmp_path, ["--project-name", "api", "--in-place", "--no-venv"])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "main.py").is_file()
    assert not (tmp_path / "api").exists()


def test_package_manager_pip(tmp_path: Path) -> None:
    _create(tmp_path, "--package-manager", "pip")
    assert read_fastkit_metadata(str(tmp_path / "api"))["package_manager"] == "pip"
    assert (tmp_path / "api" / "requirements.txt").is_file()


@pytest.mark.parametrize(
    "args",
    [
        ["--level", "production", "--database", "MongoDB"],
        ["--level", "layered", "--feature", "authentication=JWT"],
        ["--template", "fastapi-default"],
        ["--level", "production", "--feature", "deployment=None"],
    ],
    ids=["production-mongodb", "layered-jwt", "template", "no-deployment"],
)
def test_save_config_round_trip(args: List[str], tmp_path: Path) -> None:
    # given
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    saved = tmp_path / "saved.json"

    # when
    created = run_init(
        first,
        ["--project-name", "api", "--no-venv", "--save-config", str(saved), *args],
    )
    replayed = run_init(second, ["--config", str(saved), "--no-venv"])

    # then
    assert created.exit_code == 0, created.output
    assert replayed.exit_code == 0, replayed.output
    assert tree(first / "api") == tree(second / "api")


# ----------------------------------------------------------------
# Refusals
# ----------------------------------------------------------------


def _refused(tmp_path: Path, args: List[str], message: str, code: int = 1) -> None:
    result = run_init(tmp_path, args)
    assert result.exit_code == code, result.output
    assert message in flat(result.output), result.output
    assert [p.name for p in tmp_path.iterdir()] in ([], ["fastkit.config.json"])


def test_missing_name(tmp_path: Path) -> None:
    _refused(
        tmp_path,
        [],
        "Missing --project-name: there is no terminal to ask for it. Pass "
        "--project-name NAME or --config FILE.",
    )


@pytest.mark.parametrize(
    "args,message",
    [
        (
            ["--template", "fastapi-default", "--level", "domain"],
            "Use --template or --level, not both.",
        ),
        (
            ["--template", "fastapi-default", "--database", "SQLite"],
            "--template copies the template as it is; --database applies to levels.",
        ),
        (
            [
                "--template",
                "fastapi-default",
                "--database",
                "SQLite",
                "--feature",
                "authentication=JWT",
                "--extra-package",
                "httpx",
            ],
            "--template copies the template as it is; --database, --feature and "
            "--extra-package apply to levels.",
        ),
        (
            ["--level", "hello", "--database", "SQLite"],
            "Level 'hello' has no database option; choose 'single-file' or a "
            "later level.",
        ),
        (
            ["--database", "SQLite"],
            "--database needs a level after hello; pass --level single-file, "
            "layered, domain or production.",
        ),
        (
            ["--level", "hello", "--feature", "authentication=JWT"],
            "Level 'hello' takes no feature selections or extra packages; choose "
            "'single-file' or a later level.",
        ),
        (
            ["--level", "hello", "--extra-package", "httpx"],
            "Level 'hello' takes no feature selections or extra packages; choose "
            "'single-file' or a later level.",
        ),
        (
            ["--level", "domain", "--feature", "authentication"],
            "Invalid --feature 'authentication': expected AXIS=VALUE, for example "
            "authentication=JWT.",
        ),
        (
            ["--level", "domain", "--feature", "colour=red"],
            "Unknown feature 'colour' in --feature. Allowed:",
        ),
        (
            ["--level", "domain", "--feature", "database=SQLite"],
            "Use --database to choose the database.",
        ),
        (
            [
                "--level",
                "domain",
                "--feature",
                "caching=Redis",
                "--feature",
                "caching=None",
            ],
            "--feature caching is given more than once.",
        ),
        (
            ["--level", "domain", "--feature", "caching=Redis,None"],
            "--feature caching takes one value.",
        ),
        (
            ["--level", "domain", "--feature", "caching=Memcached"],
            "Unknown 'caching' option 'Memcached'. Allowed values:",
        ),
        (
            [
                "--level",
                "domain",
                "--database",
                "MongoDB",
                "--feature",
                "authentication=FastAPI-Users",
            ],
            "Authentication 'FastAPI-Users' needs a SQL database",
        ),
        (
            ["--author-email", "nope"],
            "Invalid author email format: 'nope'",
        ),
        (
            ["--template", "fastapi-nope"],
            "Template 'fastapi-nope' does not exist.",
        ),
    ],
)
def test_refusals(args: List[str], message: str, tmp_path: Path) -> None:
    _refused(tmp_path, ["--project-name", "api", "--no-venv", *args], message)


def test_invalid_project_name(tmp_path: Path) -> None:
    _refused(tmp_path, ["--project-name", "1bad"], "Invalid project name:")


def test_existing_project(tmp_path: Path) -> None:
    (tmp_path / "api").mkdir()
    result = run_init(tmp_path, ["--project-name", "api", "--no-venv"])
    assert result.exit_code == 1
    assert "Project 'api' already exists." in flat(result.output)


@pytest.mark.parametrize(
    "extra,given",
    [
        (["--level", "domain"], "--level"),
        (["--template", "fastapi-default"], "--template"),
        (
            ["--database", "SQLite", "--feature", "caching=Redis"],
            "--database and --feature",
        ),
        (["--extra-package", "httpx"], "--extra-package"),
    ],
)
def test_config_with_level_flags(extra: List[str], given: str, tmp_path: Path) -> None:
    path = tmp_path / "fastkit.config.json"
    path.write_text(json.dumps({"project_name": "api"}), encoding="utf-8")
    _refused(
        tmp_path,
        ["--config", str(path), *extra],
        f"--config already describes the project; remove {given}.",
    )


def test_invalid_2_0_config(tmp_path: Path) -> None:
    path = tmp_path / "fastkit.config.json"
    path.write_text(
        json.dumps({"project_name": "api", "level": "hello", "database": "SQLite"}),
        encoding="utf-8",
    )
    _refused(
        tmp_path,
        ["--config", str(path)],
        "Level 'hello' has no database option",
    )
    assert "Invalid project config" in flat(
        run_init(tmp_path, ["--config", str(path)]).output
    )


@pytest.mark.parametrize(
    "args",
    [
        ["--level", "galaxy"],
        ["--database", "Oracle"],
        ["--package-manager", "conda"],
        ["--unknown-option"],
        ["--level"],
    ],
)
def test_usage_errors_exit_2(args: List[str], tmp_path: Path) -> None:
    result = run_init(tmp_path, ["--project-name", "api", *args])
    assert result.exit_code == 2, result.output
    assert list(tmp_path.iterdir()) == []


def test_database_is_case_insensitive(tmp_path: Path) -> None:
    _create(tmp_path, "--level", "domain", "--database", "sqlite")
    features = read_fastkit_metadata(str(tmp_path / "api"))["features"]
    assert "database:SQLite" in features
