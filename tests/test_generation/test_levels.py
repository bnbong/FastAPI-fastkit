# --------------------------------------------------------------------------
# Levels and templates -> generation specs (generation/levels.py).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import tomllib
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict

import pytest

import fastapi_fastkit.generation.levels as levels_module
from fastapi_fastkit.catalog import Rule, evaluate, load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    ChoiceError,
    GenerationSpec,
    ProjectChoice,
    ProjectInfo,
    SpecError,
    choice_from_config,
    choice_spec,
    choice_to_config,
    database_choices,
    default_database,
    default_selection,
    effective_selection,
    generate,
    level_ids,
    plan,
    selection_notes,
    spec_from_config,
    uses_template_mode,
)
from fastapi_fastkit.generation.dependencies import requirement_name
from fastapi_fastkit.generation.levels import raw_selection
from fastapi_fastkit.generation.spec import validate_spec

CATALOG = load_catalog()
TEMPLATE_ROOT = FastkitConfig().FASTKIT_TEMPLATE_ROOT
PROJECT = ProjectInfo("demo", "Jane Doe", "jane@example.com", "A demo")
PRESET_LEVELS = ["single-file", "layered", "domain", "production"]
DATABASES = ["PostgreSQL", "MySQL", "MongoDB", "Redis", "SQLite", "None"]

#: The selection of a preset level without a bundle.
BASE_SELECTION: Dict[str, Any] = {
    "database": "None",
    "authentication": "None",
    "async_tasks": "None",
    "testing": "Coverage",
    "caching": "None",
    "monitoring": "None",
    "utilities": (),
    "migrations": "None",
    "tooling": (),
    "logging": "None",
    "deployment": (),
}

PRODUCTION_SELECTION: Dict[str, Any] = dict(
    BASE_SELECTION,
    database="PostgreSQL",
    authentication="JWT",
    migrations="Alembic",
    logging="structured",
    tooling=("ruff", "github-actions"),
    deployment=("Docker", "docker-compose"),
)


def _choice(**values: Any) -> ProjectChoice:
    return ProjectChoice(project=PROJECT, **values)


# ------------------------------------------------------------ catalog lookups


def test_level_ids_follow_the_catalog() -> None:
    assert level_ids() == ("hello", "single-file", "layered", "domain", "production")
    assert level_ids() == tuple(level.id for level in CATALOG.levels)


def test_database_choices() -> None:
    assert database_choices("hello") == ()
    for level in PRESET_LEVELS:
        assert database_choices(level) == tuple(DATABASES)


def test_default_database() -> None:
    assert default_database("production") == "PostgreSQL"
    for level in ("hello", "single-file", "layered", "domain"):
        assert default_database(level) == "None"


def test_unknown_level_in_lookups() -> None:
    with pytest.raises(ChoiceError, match="Unknown level 'expert'"):
        database_choices("expert")
    with pytest.raises(ChoiceError, match="Unknown level 'expert'"):
        default_database("expert")


def test_project_choice_defaults_to_the_catalog_package_manager() -> None:
    assert _choice(level="hello").package_manager == CATALOG.defaults.package_manager


# ---------------------------------------------------------- default selection


@pytest.mark.parametrize("level", ["single-file", "layered", "domain"])
def test_default_selection_of_a_level_without_bundle(level: str) -> None:
    assert default_selection(level) == BASE_SELECTION


def test_default_selection_of_production_is_the_bundle() -> None:
    assert default_selection("production") == PRODUCTION_SELECTION


@pytest.mark.parametrize("database", ["MongoDB", "Redis", "None"])
def test_production_drops_alembic_without_a_sql_database(database: str) -> None:
    selection = default_selection("production", database)

    assert selection["database"] == database
    assert selection["migrations"] == "None"
    # The rest of the bundle stays.
    assert selection["authentication"] == "JWT"
    assert selection["deployment"] == ("Docker", "docker-compose")


@pytest.mark.parametrize("database", ["PostgreSQL", "MySQL", "SQLite"])
def test_production_keeps_alembic_with_a_sql_database(database: str) -> None:
    assert default_selection("production", database)["migrations"] == "Alembic"


def test_a_level_without_bundle_keeps_migrations_off_for_sql() -> None:
    assert default_selection("domain", "PostgreSQL")["migrations"] == "None"


def test_default_selection_rejects_template_levels_and_unknown_values() -> None:
    with pytest.raises(ChoiceError, match="Level 'hello' copies the template"):
        default_selection("hello")
    with pytest.raises(ChoiceError, match="Unknown level 'expert'"):
        default_selection("expert")
    with pytest.raises(
        ChoiceError,
        match=r"^Unknown database 'Oracle'\. Allowed values: PostgreSQL, MySQL, "
        r"MongoDB, Redis, SQLite, None$",
    ):
        default_selection("domain", "Oracle")


# -------------------------------------------------------- effective selection


def test_explicit_migrations_wins_over_the_sql_adjustment() -> None:
    choice = _choice(
        level="production", database="MongoDB", features={"migrations": "Alembic"}
    )

    assert effective_selection(choice)["migrations"] == "Alembic"


def test_compose_implies_docker_in_catalog_order() -> None:
    choice = _choice(level="layered", features={"deployment": ["docker-compose"]})

    assert effective_selection(choice)["deployment"] == ("Docker", "docker-compose")


def test_multi_answers_become_tuples_in_catalog_order() -> None:
    choice = _choice(
        level="domain",
        features={
            "tooling": ["makefile", "ruff", "ruff", "None"],
            "utilities": "WebSocket",
        },
    )

    selection = effective_selection(choice)

    assert selection["tooling"] == ("ruff", "makefile")
    assert selection["utilities"] == ("WebSocket",)


def test_removing_a_bundled_axis() -> None:
    choice = _choice(
        level="production", features={"authentication": "None", "tooling": "None"}
    )

    selection = effective_selection(choice)

    assert selection["authentication"] == "None"
    assert selection["tooling"] == ()


def test_a_single_axis_implication_sets_the_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rule = Rule(
        id="jwt-implies-basic-tests",
        kind="implies",
        when={"authentication": ("JWT",)},
        require={},
        add={"testing": ("Basic",)},
        runtime=(),
        dev=(),
        message=None,
    )
    catalog = replace(CATALOG, rules=CATALOG.rules + (rule,))
    monkeypatch.setattr(levels_module, "_catalog", lambda: catalog)

    selection = effective_selection(
        _choice(level="domain", features={"authentication": "JWT"})
    )

    assert selection["testing"] == "Basic"


def test_effective_selection_of_templates_is_empty() -> None:
    assert effective_selection(_choice(template="fastapi-sqlmodel")) == {}
    assert effective_selection(_choice(level="hello")) == {}


def test_rule_error_carries_the_catalog_text() -> None:
    rule = CATALOG.rule("fastapi-users-needs-sql")
    assert rule.message is not None
    expected = rule.message.format(
        allowed="PostgreSQL, MySQL, SQLite", selected="database 'MongoDB'"
    )
    choice = _choice(
        level="domain",
        database="MongoDB",
        features={"authentication": "FastAPI-Users"},
    )

    with pytest.raises(ChoiceError) as error:
        effective_selection(choice)
    assert str(error.value) == expected
    with pytest.raises(ChoiceError) as error:
        choice_spec(choice)
    assert str(error.value) == expected


def test_selection_notes() -> None:
    noisy = _choice(
        level="domain", features={"caching": "Redis", "async_tasks": "Celery"}
    )

    assert selection_notes(noisy) == (
        "Info: Redis will be used for both caching and task queue (shared "
        "dependency).",
    )
    assert selection_notes(_choice(level="production")) == ()
    assert selection_notes(_choice(level="domain")) == ()
    assert selection_notes(_choice(template="fastapi-mcp")) == ()


# ----------------------------------------------------------- template mode


@pytest.mark.parametrize("level", ["single-file", "layered", "domain"])
def test_untouched_levels_use_template_mode(level: str) -> None:
    assert uses_template_mode(_choice(level=level))
    # Answers equal to the defaults are the "No" answer.
    assert uses_template_mode(
        _choice(
            level=level,
            database="None",
            features={"testing": "Coverage", "tooling": [], "authentication": "None"},
        )
    )


@pytest.mark.parametrize(
    "values",
    [
        {"database": "SQLite"},
        {"features": {"authentication": "JWT"}},
        {"features": {"testing": "Basic"}},
        {"features": {"tooling": ("ruff",)}},
        {"custom_packages": ("httpx",)},
    ],
)
@pytest.mark.parametrize("level", ["single-file", "layered", "domain"])
def test_any_change_switches_to_features_mode(
    level: str, values: Dict[str, Any]
) -> None:
    choice = _choice(level=level, **values)

    assert not uses_template_mode(choice)
    assert choice_spec(choice).mode == "features"


@pytest.mark.parametrize("level", ["single-file", "layered", "domain"])
def test_template_mode_ships_the_default_testing_selection(level: str) -> None:
    """Template mode is the level's default selection, so the template itself
    must ship what the default testing option adds: an explicit (or a
    customise-and-accept) ``testing=Coverage`` then takes effect too."""
    template = CATALOG.preset(CATALOG.level(level).preset or "").template
    pyproject = tomllib.loads(
        (Path(TEMPLATE_ROOT) / template / "pyproject.toml-tpl").read_text("utf-8")
    )
    default = default_selection(level)["testing"]
    dev_names = {
        requirement_name(item) for item in pyproject["dependency-groups"]["dev"]
    }

    assert default == "Coverage"
    assert {"pytest", "pytest-cov"} <= dev_names
    assert pyproject["tool"]["coverage"]["run"]["source"] == ["src"]
    assert "ini_options" in pyproject["tool"]["pytest"]
    assert not (Path(TEMPLATE_ROOT) / template / "pytest.ini-tpl").exists()
    assert not (Path(TEMPLATE_ROOT) / template / "setup.cfg-tpl").exists()


@pytest.mark.parametrize("level", ["single-file", "layered", "domain"])
def test_explicit_coverage_generates_coverage(tmp_path: Path, level: str) -> None:
    choice = _choice(level=level, features={"testing": "Coverage"})

    generate(choice_spec(choice), tmp_path / "p")

    pyproject = tomllib.loads((tmp_path / "p" / "pyproject.toml").read_text("utf-8"))
    dev = {requirement_name(item) for item in pyproject["dependency-groups"]["dev"]}
    assert "pytest-cov" in dev
    assert pyproject["tool"]["coverage"]["report"]["show_missing"] is True
    assert not (tmp_path / "p" / "pytest.ini").exists()


def test_production_always_uses_features_mode() -> None:
    choice = _choice(
        level="production",
        database="None",
        features={key: "None" for key in BASE_SELECTION if key != "database"},
    )

    assert not uses_template_mode(choice)
    assert not uses_template_mode(_choice(level="production"))
    assert choice_spec(choice).mode == "features"


def test_templates_and_hello_use_template_mode() -> None:
    assert uses_template_mode(_choice(template="fastapi-auth-jwt"))
    assert uses_template_mode(_choice(level="hello"))


# --------------------------------------------------------------- choice_spec


def test_hello_spec() -> None:
    spec = choice_spec(_choice(level="hello", package_manager="pip"))

    assert spec == GenerationSpec(
        project=PROJECT, template="fastapi-hello", package_manager="pip", level="hello"
    )


@pytest.mark.parametrize(
    ("level", "template", "preset"),
    [
        ("single-file", "fastapi-single-module", "single-module"),
        ("layered", "fastapi-default", "classic-layered"),
        ("domain", "fastapi-domain-starter", "domain-starter"),
    ],
)
def test_untouched_level_spec_records_the_preset(
    level: str, template: str, preset: str
) -> None:
    spec = choice_spec(_choice(level=level))

    assert spec == GenerationSpec(
        project=PROJECT, template=template, preset=preset, level=level
    )
    assert spec.mode == "template"


def test_production_spec() -> None:
    spec = choice_spec(_choice(level="production", custom_packages=("httpx",)))

    assert spec.template == "fastapi-domain-starter"
    assert spec.preset == "domain-starter"
    assert spec.level == "production"
    assert spec.dependency_files == "generated"
    assert dict(spec.features or {}) == PRODUCTION_SELECTION
    assert spec.custom_packages == ("httpx",)


def test_template_spec() -> None:
    spec = choice_spec(
        _choice(template="fastapi-sqlmodel", database="None", package_manager="pdm")
    )

    assert spec == GenerationSpec(
        project=PROJECT, template="fastapi-sqlmodel", package_manager="pdm"
    )


@pytest.mark.parametrize("database", DATABASES)
@pytest.mark.parametrize("level", PRESET_LEVELS)
def test_every_level_and_database_gives_a_valid_spec(level: str, database: str) -> None:
    spec = choice_spec(_choice(level=level, database=database))

    validate_spec(spec, TEMPLATE_ROOT)
    assert spec.level == level
    assert dict(spec.features or {}).get("database", "None") == database


@pytest.mark.parametrize(
    ("choice", "message"),
    [
        (
            _choice(level="hello", template="fastapi-hello"),
            "Choose a level or a template, not both.",
        ),
        (_choice(), "Choose a level or a template."),
        (_choice(template="fastapi-empty"), "Template 'fastapi-empty' does not exist."),
        (_choice(template="../outside"), "Template '../outside' does not exist."),
        (
            _choice(template="fastapi-default", database="SQLite"),
            "A template is copied as it is: database, feature and extra package "
            "selections apply to levels.",
        ),
        (
            _choice(template="fastapi-default", features={"testing": "Basic"}),
            "A template is copied as it is: database, feature and extra package "
            "selections apply to levels.",
        ),
        (
            _choice(template="fastapi-default", custom_packages=("httpx",)),
            "A template is copied as it is: database, feature and extra package "
            "selections apply to levels.",
        ),
        (
            _choice(level="expert"),
            "Unknown level 'expert'. Allowed values: hello, single-file, layered, "
            "domain, production",
        ),
        (
            _choice(level="hello", database="SQLite"),
            "Level 'hello' has no database option; choose 'single-file' or a later "
            "level.",
        ),
        (
            _choice(level="hello", features={"testing": "Basic"}),
            "Level 'hello' takes no feature selections or extra packages; choose "
            "'single-file' or a later level.",
        ),
        (
            _choice(level="hello", custom_packages=("httpx",)),
            "Level 'hello' takes no feature selections or extra packages; choose "
            "'single-file' or a later level.",
        ),
        (
            _choice(level="domain", database="Oracle"),
            "Unknown database 'Oracle'. Allowed values: PostgreSQL, MySQL, MongoDB, "
            "Redis, SQLite, None",
        ),
        (
            _choice(level="domain", features={"database": "SQLite"}),
            "Set the database with the database choice, not as a feature.",
        ),
        (
            _choice(level="domain", features={"colour": "blue"}),
            "Unknown feature 'colour'. Allowed: authentication, async_tasks, "
            "testing, caching, monitoring, utilities, migrations, tooling, "
            "logging, deployment",
        ),
    ],
)
def test_choice_errors(choice: ProjectChoice, message: str) -> None:
    with pytest.raises(ChoiceError) as error:
        choice_spec(choice)

    assert str(error.value) == message


@pytest.mark.parametrize(
    ("choice", "message"),
    [
        (
            _choice(level="domain", features={"authentication": "Magic"}),
            "Unknown 'authentication' option 'Magic'",
        ),
        (
            _choice(level="domain", features={"tooling": ("ruff", "lint-o-matic")}),
            "Unknown 'tooling' option 'lint-o-matic'",
        ),
        (
            _choice(level="domain", features={"testing": ["Basic"]}),
            "takes a single choice, not a list",
        ),
        (_choice(level="hello", package_manager="npm"), "Unknown package manager"),
        (
            ProjectChoice(project=ProjectInfo(""), level="domain"),
            "The project name must not be empty.",
        ),
    ],
)
def test_spec_validation_errors_become_choice_errors(
    choice: ProjectChoice, message: str
) -> None:
    with pytest.raises(ChoiceError, match=message):
        choice_spec(choice)


def test_hello_accepts_a_none_database() -> None:
    assert choice_spec(_choice(level="hello", database="None")).template == (
        "fastapi-hello"
    )


def test_custom_template_root(tmp_path: Path) -> None:
    (tmp_path / "fastapi-hello").mkdir()

    spec = choice_spec(_choice(level="hello"), template_root=str(tmp_path))
    assert spec.template == "fastapi-hello"
    with pytest.raises(ChoiceError, match="does not exist"):
        choice_spec(_choice(template="fastapi-mcp"), template_root=str(tmp_path))


def test_untouched_level_plans_the_template_as_shipped(tmp_path: Path) -> None:
    level_plan = plan(choice_spec(_choice(level="single-file")), tmp_path / "a")
    template_plan = plan(
        GenerationSpec(project=PROJECT, template="fastapi-single-module"),
        tmp_path / "b",
    )

    assert level_plan.files == template_plan.files
    assert level_plan.dependencies == template_plan.dependencies
    assert level_plan.metadata["preset"] == "single-module"
    assert level_plan.metadata["features"] == []
    assert "level" not in level_plan.metadata


def test_generate_production_with_sqlite(tmp_path: Path) -> None:
    spec = choice_spec(_choice(level="production", database="SQLite"))

    result = generate(spec, tmp_path / "shop")

    assert "alembic.ini" in result.files
    assert "database:SQLite" in result.metadata["features"]
    assert "level" not in result.metadata
    assert "level" not in spec.to_config()


# -------------------------------------------------- config round trip


def test_template_choice_to_config() -> None:
    choice = ProjectChoice(
        project=ProjectInfo("notes", "Jane", "", "Notes", version="1.2.0"),
        template="fastapi-sqlmodel",
        package_manager="pip",
    )

    assert choice_to_config(choice) == {
        "template": "fastapi-sqlmodel",
        "project_name": "notes",
        "author": "Jane",
        "author_email": "",
        "description": "Notes",
        "package_manager": "pip",
        "version": "1.2.0",
    }


def test_hello_choice_to_config() -> None:
    assert choice_to_config(_choice(level="hello")) == {
        "level": "hello",
        "project_name": "demo",
        "author": "Jane Doe",
        "author_email": "jane@example.com",
        "description": "A demo",
        "package_manager": "uv",
    }


def test_preset_level_config_records_the_whole_selection() -> None:
    choice = _choice(
        level="layered",
        database="SQLite",
        features={"deployment": ("docker-compose",)},
        custom_packages=("httpx",),
    )

    config = choice_to_config(choice)

    assert config["level"] == "layered"
    assert config["database"] == "SQLite"
    assert config["testing"] == "Coverage"
    assert config["tooling"] == []
    assert config["deployment"] == ["Docker", "docker-compose"]
    assert config["custom_packages"] == ["httpx"]
    assert set(config) == {
        "level",
        "project_name",
        "author",
        "author_email",
        "description",
        "package_manager",
        "custom_packages",
        *BASE_SELECTION,
    }


@pytest.mark.parametrize(
    "choice",
    [
        _choice(level="hello"),
        _choice(level="domain"),
        _choice(level="production", database="SQLite", package_manager="poetry"),
        _choice(
            level="layered",
            database="PostgreSQL",
            features={
                "authentication": "JWT",
                "tooling": ("ruff",),
                "deployment": ("docker-compose",),
            },
            custom_packages=("httpx",),
        ),
        _choice(level="production", features={"authentication": "None"}),
        _choice(template="fastapi-custom-response", package_manager="pip"),
        ProjectChoice(
            project=ProjectInfo("versioned", version="3.0.0"), level="single-file"
        ),
    ],
)
def test_config_round_trip_gives_the_same_spec(choice: ProjectChoice) -> None:
    replayed = choice_from_config(choice_to_config(choice))

    assert choice_spec(replayed) == choice_spec(choice)
    assert spec_from_config(choice_to_config(choice)) == choice_spec(choice)


# ---------------------------------------------------- choice_from_config


def test_choice_from_a_level_config() -> None:
    config = {
        "level": "domain",
        "project_name": "api",
        "author": "Jane",
        "database": {"type": "SQLite"},
        "authentication": "JWT",
        "tooling": "ruff",
        "custom_packages": ["httpx"],
        "base_template": "fastapi-empty",
        "architecture_preset_description": "ignored",
        "all_dependencies": ["fastapi==0.1.0"],
    }

    choice = choice_from_config(config)

    assert choice == ProjectChoice(
        project=ProjectInfo("api", "Jane"),
        level="domain",
        database="SQLite",
        features={"authentication": "JWT", "tooling": ("ruff",)},
        custom_packages=("httpx",),
    )
    assert choice_spec(choice).extra_dependencies == ()


def test_choice_from_a_template_config_with_none_values() -> None:
    config = {
        "template": "fastapi-mcp",
        "project_name": "tools",
        "database": {"type": "None", "packages": []},
        "authentication": "None",
        "tooling": [],
        "deployment": ["None"],
        "custom_packages": [],
        "base_template": None,
    }

    assert choice_from_config(config) == ProjectChoice(
        project=ProjectInfo("tools"), template="fastapi-mcp"
    )


def test_hello_config_accepts_none_values() -> None:
    config = {
        "level": "hello",
        "project_name": "h",
        "database": "None",
        "utilities": [],
    }

    assert choice_from_config(config) == ProjectChoice(
        project=ProjectInfo("h"), level="hello"
    )


def test_rules_are_checked_on_the_level_selection() -> None:
    # production's database (PostgreSQL) is bundled, so FastAPI-Users is fine.
    choice = choice_from_config(
        {"level": "production", "project_name": "p", "authentication": "FastAPI-Users"}
    )

    assert choice_spec(choice).features is not None
    assert dict(choice_spec(choice).features or {})["database"] == "PostgreSQL"


def test_production_config_with_mongodb_has_no_migrations() -> None:
    choice = choice_from_config(
        {"level": "production", "project_name": "p", "database": "MongoDB"}
    )

    assert dict(choice_spec(choice).features or {})["migrations"] == "None"


@pytest.mark.parametrize("preset_key", ["architecture_preset", "preset"])
@pytest.mark.parametrize(
    ("level", "preset"),
    [
        ("single-file", "single-module"),
        ("single-file", "minimal"),
        ("domain", "domain-starter"),
    ],
)
def test_a_matching_preset_key_is_accepted(
    preset_key: str, level: str, preset: str
) -> None:
    choice = choice_from_config(
        {"level": level, "project_name": "p", preset_key: preset}
    )

    assert choice.level == level


@pytest.mark.parametrize(
    ("config", "error", "message"),
    [
        (
            {"level": "hello", "template": "fastapi-hello", "project_name": "p"},
            ChoiceError,
            "A config can set 'level' or 'template', not both.",
        ),
        (
            {"level": None, "project_name": "p"},
            ChoiceError,
            "A config needs a 'level' or a 'template' value.",
        ),
        (
            {"template": "fastapi-default", "project_name": "p", "testing": "Basic"},
            ChoiceError,
            "A config with 'template' takes no feature selections or "
            "architecture_preset; use 'level' for those.",
        ),
        (
            {
                "template": "fastapi-default",
                "project_name": "p",
                "architecture_preset": "classic-layered",
            },
            ChoiceError,
            "A config with 'template' takes no feature selections or "
            "architecture_preset; use 'level' for those.",
        ),
        (
            {
                "template": "fastapi-default",
                "project_name": "p",
                "custom_packages": ["x"],
            },
            ChoiceError,
            "A config with 'template' takes no feature selections or "
            "architecture_preset; use 'level' for those.",
        ),
        (
            {"template": 3, "project_name": "p"},
            ChoiceError,
            "The config's 'template' must be a template name.",
        ),
        (
            {
                "level": "domain",
                "project_name": "p",
                "architecture_preset": "single-module",
            },
            ChoiceError,
            "The config sets level 'domain' (preset 'domain-starter') and "
            "architecture_preset 'single-module'. Remove architecture_preset.",
        ),
        (
            {"level": "domain", "project_name": "p", "preset": "huge"},
            ChoiceError,
            "The config sets level 'domain' (preset 'domain-starter') and "
            "architecture_preset 'huge'. Remove architecture_preset.",
        ),
        (
            {"level": "hello", "project_name": "p", "preset": "single-module"},
            ChoiceError,
            "The config sets level 'hello' (preset 'None') and architecture_preset "
            "'single-module'. Remove architecture_preset.",
        ),
        (
            {"level": "hello", "project_name": "p", "database": "SQLite"},
            ChoiceError,
            "Level 'hello' has no database option; choose 'single-file' or a later "
            "level.",
        ),
        (
            {"level": "hello", "project_name": "p", "tooling": ["ruff"]},
            ChoiceError,
            "Level 'hello' takes no feature selections or extra packages; choose "
            "'single-file' or a later level.",
        ),
        (
            {"level": "expert", "project_name": "p"},
            ChoiceError,
            "Unknown level 'expert'. Allowed values: hello, single-file, layered, "
            "domain, production",
        ),
        (
            {"level": "domain", "project_name": "p", "database": "Oracle"},
            ChoiceError,
            "Unknown database 'Oracle'. Allowed values: PostgreSQL, MySQL, MongoDB, "
            "Redis, SQLite, None",
        ),
        (
            {"level": "domain", "project_name": "p", "caching": "Memcached"},
            ChoiceError,
            "Unknown 'caching' option 'Memcached'. Allowed values: None, Redis",
        ),
        (
            {"level": "domain", "project_name": "p", "colour": "blue"},
            ChoiceError,
            "Unknown config key 'colour'.",
        ),
        (
            {"level": "domain", "author": "Jane"},
            SpecError,
            "Project configuration is missing 'project_name'.",
        ),
    ],
)
def test_config_errors(config: Dict[str, Any], error: type, message: str) -> None:
    with pytest.raises(error) as raised:
        choice_from_config(config)

    assert str(raised.value).startswith(message)


def test_package_manager_precedence() -> None:
    config = {"level": "hello", "project_name": "p", "package_manager": "pdm"}

    assert choice_from_config(config).package_manager == "pdm"
    assert choice_from_config(config, package_manager="pip").package_manager == "pip"
    del config["package_manager"]
    assert choice_from_config(config).package_manager == "uv"


def test_config_project_fields() -> None:
    choice = choice_from_config(
        {
            "template": "fastapi-default",
            "project_name": "p",
            "author": "Jane",
            "author_email": "jane@example.com",
            "description": "d",
            "version": 2,
        }
    )

    assert choice.project == ProjectInfo("p", "Jane", "jane@example.com", "d", "2")


# --------------------------------------------------------- spec_from_config


def test_spec_from_config_dispatches_level_and_template_configs() -> None:
    level = spec_from_config({"level": "layered", "project_name": "p"})
    template = spec_from_config({"template": "fastapi-auth-jwt", "project_name": "p"})

    assert level == GenerationSpec(
        project=ProjectInfo("p"),
        template="fastapi-default",
        preset="classic-layered",
        level="layered",
    )
    assert template == GenerationSpec(
        project=ProjectInfo("p"), template="fastapi-auth-jwt"
    )
    assert (
        spec_from_config(
            {"level": "hello", "project_name": "p", "package_manager": "pdm"},
            package_manager="pip",
        ).package_manager
        == "pip"
    )


@pytest.mark.parametrize(
    "override",
    [
        {"template": "fastapi-default"},
        {"preset": "domain-starter"},
        {"legacy_dependencies": ["fastapi"]},
    ],
)
def test_spec_from_config_refuses_overrides_for_level_configs(
    override: Dict[str, Any],
) -> None:
    with pytest.raises(
        SpecError, match="A level or template config takes no template or preset"
    ):
        spec_from_config({"level": "hello", "project_name": "p"}, **override)


def test_a_1x_config_keeps_the_features_path() -> None:
    spec = spec_from_config(
        {"project_name": "p", "architecture_preset": "domain-starter"}
    )

    assert spec.mode == "features"
    assert spec.level is None


# ------------------------------------------------------- GenerationSpec.level


def test_validate_spec_checks_the_level() -> None:
    validate_spec(
        GenerationSpec(ProjectInfo("p"), "fastapi-hello", level="hello"), TEMPLATE_ROOT
    )
    with pytest.raises(SpecError, match="^Unknown level 'expert'. Allowed values: "):
        validate_spec(
            GenerationSpec(ProjectInfo("p"), "fastapi-hello", level="expert"),
            TEMPLATE_ROOT,
        )


# ------------------------------------------------------------ raw selection


def test_raw_selection_of_templates_and_hello_is_empty() -> None:
    assert (
        raw_selection(ProjectChoice(project=PROJECT, template="fastapi-default")) == {}
    )
    assert raw_selection(ProjectChoice(project=PROJECT, level="hello")) == {}


def test_raw_selection_applies_answers_without_the_rules() -> None:
    choice = ProjectChoice(
        project=PROJECT,
        level="domain",
        database="MongoDB",
        features={
            "authentication": "FastAPI-Users",
            "deployment": ("docker-compose",),
            "tooling": ("makefile", "None", "ruff"),
        },
    )
    raw = raw_selection(choice)
    assert raw == dict(
        BASE_SELECTION,
        database="MongoDB",
        authentication="FastAPI-Users",
        deployment=("docker-compose",),
        tooling=("ruff", "makefile"),
    )
    # The requires rule fails and Docker is not implied yet: that is the
    # caller's evaluate().
    outcome = evaluate(raw, CATALOG)
    assert outcome.errors and outcome.implied == {"deployment": ("Docker",)}
    with pytest.raises(ChoiceError):
        effective_selection(choice)


def test_effective_selection_is_the_raw_selection_with_implications() -> None:
    choice = ProjectChoice(
        project=PROJECT,
        level="production",
        database="MongoDB",
        features={"migrations": "Alembic", "deployment": ("docker-compose",)},
    )
    raw = raw_selection(choice)
    assert raw["migrations"] == "Alembic"
    assert raw["deployment"] == ("docker-compose",)
    assert effective_selection(choice) == dict(
        raw, deployment=("Docker", "docker-compose")
    )


def test_raw_selection_rejects_unknown_answers() -> None:
    with pytest.raises(ChoiceError, match="Unknown feature 'colour'"):
        raw_selection(
            ProjectChoice(project=PROJECT, level="domain", features={"colour": "red"})
        )
    with pytest.raises(ChoiceError, match="Unknown database 'Oracle'"):
        raw_selection(ProjectChoice(project=PROJECT, level="domain", database="Oracle"))
    with pytest.raises(ChoiceError, match="Unknown level"):
        raw_selection(ProjectChoice(project=PROJECT, level="expert"))


# ------------------------------------------------------------- import guard


def test_levels_imports_only_the_catalog_and_the_generation_layer() -> None:
    """The module runs in the browser build: no CLI, backend or tool imports."""
    path = Path(levels_module.__file__)
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    allowed_stdlib = {"dataclasses", "typing"}
    allowed_prefixes = ("fastapi_fastkit.catalog", "fastapi_fastkit.generation")
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports hide what is imported"
            imported.append(node.module or "")

    offenders = [
        name
        for name in imported
        if name not in allowed_stdlib
        and not any(
            name == prefix or name.startswith(prefix + ".")
            for prefix in allowed_prefixes
        )
    ]
    assert imported, "the scan found no import at all"
    assert offenders == []
