# --------------------------------------------------------------------------
# The web generator page's Python side (generation/browser.py): form
# parsing and problems, the form model, checks, the command line, the zip
# and the build entry points.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import io
import json
import os
import stat
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from fastapi_fastkit import __version__
from fastapi_fastkit.catalog import evaluate, load_catalog
from fastapi_fastkit.generation import (
    ChoiceError,
    GenerationError,
    ProjectChoice,
    ProjectInfo,
    browser,
    choice_spec,
    plan,
    seeded_secret_factory,
)
from fastapi_fastkit.generation.levels import raw_selection
from fastapi_fastkit.utils import platform

CATALOG = load_catalog()
STAMP = (2026, 12, 3, 10, 20, 30)


def form(**fields: Any) -> Dict[str, Any]:
    """A form with a valid name; ``fields`` override or add keys."""
    return {"schema": 1, "project_name": "app", **fields}


def problems_of(data: Any) -> List[Dict[str, Any]]:
    with pytest.raises(browser.FormError) as caught:
        browser.choice_from_form(data)
    return [problem.as_dict() for problem in caught.value.problems]


def codes(data: Any) -> List[tuple[str, str]]:
    return [(problem["field"], problem["code"]) for problem in problems_of(data)]


# ------------------------------------------------------------------ form


def test_minimal_form_is_hello_with_defaults() -> None:
    choice = browser.choice_from_form({"project_name": "app"})
    assert choice == ProjectChoice(
        project=ProjectInfo(name="app"), level="hello", package_manager="uv"
    )


def test_customised_form_becomes_a_full_choice() -> None:
    choice = browser.choice_from_form(
        form(
            level="domain",
            database="SQLite",
            customise=True,
            features={
                "authentication": "JWT",
                "tooling": ["makefile", "None", "ruff"],
                "deployment": "Docker",
            },
            package_manager="pdm",
            author="  Jane Doe ",
            author_email=" jane@example.com ",
            description=" A demo ",
            extra_packages=[" orjson ", "", "ORJSON", "httpx>=0.28"],
        )
    )
    assert choice == ProjectChoice(
        project=ProjectInfo("app", "Jane Doe", "jane@example.com", "A demo"),
        level="domain",
        database="SQLite",
        features={
            "authentication": "JWT",
            "tooling": ("ruff", "makefile"),
            "deployment": ("Docker",),
        },
        package_manager="pdm",
        custom_packages=("orjson", "httpx>=0.28"),
    )


def test_closed_customise_ignores_the_customise_fields() -> None:
    choice = browser.choice_from_form(
        form(
            level="production",
            customise=False,
            features={"colour": "red"},
            package_manager="conda",
            author_email="not an email",
            extra_packages=["bad pkg"],
        )
    )
    assert choice.features is None
    assert choice.package_manager == "uv"
    assert choice.project == ProjectInfo("app")
    assert choice.custom_packages == ()


@pytest.mark.parametrize(
    "data",
    [None, [], "app", 3],
    ids=["null", "list", "string", "number"],
)
def test_a_form_must_be_an_object(data: Any) -> None:
    assert problems_of(data) == [
        {"field": "form", "code": "type", "params": {"expected": "object"}}
    ]


def test_unknown_fields_and_schema() -> None:
    assert codes(form(colour="red")) == [("colour", "unknown_field")]
    assert problems_of(form(schema=2)) == [
        {"field": "schema", "code": "schema", "params": {"expected": "1"}}
    ]
    assert codes(form(schema=True)) == [("schema", "schema")]
    assert browser.choice_from_form({"project_name": "app"}).level == "hello"


@pytest.mark.parametrize(
    "name, code",
    [
        (None, "empty"),
        ("", "empty"),
        ("my app", "characters"),
        (" app", "characters"),
        ("app/x", "characters"),
        ("1app", "digit"),
        ("class", "keyword"),
        ("a" * 65, "too_long"),
        (7, "type"),
    ],
)
def test_project_name_problems(name: Any, code: str) -> None:
    assert codes({"project_name": name}) == [("project_name", code)]


def test_project_name_problem_params() -> None:
    assert problems_of({"project_name": "class"})[0]["params"] == {"name": "class"}
    assert problems_of({"project_name": "a" * 65})[0]["params"] == {"max": "64"}
    assert browser.choice_from_form({"project_name": "a" * 64}).project.name == "a" * 64
    assert browser.choice_from_form({"project_name": "café_api"}).project.name == (
        "café_api"
    )


def test_a_name_that_is_also_a_dependency_is_a_problem() -> None:
    assert problems_of({"project_name": "fastapi"}) == [
        {
            "field": "project_name",
            "code": "dependency",
            "params": {"name": "fastapi", "package": "fastapi>=0.141.1"},
        }
    ]
    sqlmodel = {"project_name": "sqlmodel", "level": "layered", "customise": True}
    assert browser.choice_from_form(sqlmodel).project.name == "sqlmodel"
    # A package the selection adds counts as well.
    redis = {**sqlmodel, "project_name": "redis", "features": {"caching": "Redis"}}
    assert codes(redis) == [("project_name", "dependency")]
    checked = browser.check_form({"project_name": "fastapi"})
    assert checked["ok"] is False
    assert checked["problems"][0]["code"] == "dependency"


def test_a_rule_error_is_not_hidden_by_the_name_check() -> None:
    data = {
        "project_name": "app",
        "level": "layered",
        "customise": True,
        "features": {"authentication": "FastAPI-Users"},
    }

    checked = browser.check_form(data)

    assert checked["problems"] == []
    assert checked["rule_errors"]


def test_level_problems() -> None:
    assert codes(form(level=5)) == [("level", "type")]
    assert problems_of(form(level="expert")) == [
        {"field": "level", "code": "unknown_level", "params": {"level": "expert"}}
    ]
    # Fields that depend on the level are not judged against an unknown one.
    assert codes(
        form(
            level="expert",
            database="Oracle",
            customise=True,
            features={"authentication": "JWT"},
            extra_packages=["orjson"],
        )
    ) == [("level", "unknown_level")]


def test_database_problems() -> None:
    assert codes(form(level="domain", database=3)) == [("database", "type")]
    assert problems_of(form(level="domain", database="Oracle")) == [
        {
            "field": "database",
            "code": "unknown_database",
            "params": {"database": "Oracle"},
        }
    ]
    assert problems_of(form(level="hello", database="SQLite")) == [
        {"field": "database", "code": "not_offered", "params": {"level": "hello"}}
    ]
    assert (
        browser.choice_from_form(form(level="hello", database="None")).database is None
    )
    assert (
        browser.choice_from_form(form(level="domain", database=None)).database is None
    )
    assert browser.choice_from_form(form(level="domain", database="None")).database == (
        "None"
    )


def test_customise_must_be_a_boolean() -> None:
    assert codes(form(customise="yes")) == [("customise", "type")]
    assert codes(form(customise=1)) == [("customise", "type")]
    assert browser.choice_from_form(form(customise=None)).package_manager == "uv"


@pytest.mark.parametrize(
    "features, expected",
    [
        ([], [("features", "type", {"expected": "object"})]),
        ({"database": "SQLite"}, [("features", "unknown_axis", {"axis": "database"})]),
        ({"colour": "red"}, [("features", "unknown_axis", {"axis": "colour"})]),
        (
            {"authentication": ["JWT"]},
            [("features", "type", {"axis": "authentication", "expected": "string"})],
        ),
        (
            {"authentication": "Kerberos"},
            [
                (
                    "features",
                    "unknown_option",
                    {"axis": "authentication", "option": "Kerberos"},
                )
            ],
        ),
        (
            {"tooling": {"ruff": True}},
            [("features", "type", {"axis": "tooling", "expected": "list"})],
        ),
        (
            {"tooling": ["ruff", 1]},
            [("features", "type", {"axis": "tooling", "expected": "list"})],
        ),
        (
            {"tooling": ["ruff", "black", "black"]},
            [("features", "unknown_option", {"axis": "tooling", "option": "black"})],
        ),
    ],
    ids=[
        "not-object",
        "database",
        "unknown-axis",
        "list-on-single",
        "unknown-single",
        "object-on-multi",
        "non-string-item",
        "unknown-multi",
    ],
)
def test_feature_problems(features: Any, expected: List[Any]) -> None:
    found = problems_of(form(level="domain", customise=True, features=features))
    assert [(p["field"], p["code"], p["params"]) for p in found] == expected


def test_features_on_hello() -> None:
    assert problems_of(
        form(level="hello", customise=True, features={"authentication": "JWT"})
    ) == [{"field": "features", "code": "not_offered", "params": {"level": "hello"}}]
    choice = browser.choice_from_form(
        form(
            level="hello",
            customise=True,
            features={"authentication": "None", "tooling": ["None"], "utilities": []},
        )
    )
    assert choice.features is None


def test_multi_features_accept_built_in_options_and_a_single_string() -> None:
    choice = browser.choice_from_form(
        form(
            level="layered",
            customise=True,
            features={"utilities": ["WebSocket", "CORS"], "deployment": "None"},
        )
    )
    assert choice.features == {"utilities": ("CORS", "WebSocket"), "deployment": ()}


def test_package_manager_problems() -> None:
    assert codes(form(customise=True, package_manager=1)) == [
        ("package_manager", "type")
    ]
    assert problems_of(form(customise=True, package_manager="conda")) == [
        {
            "field": "package_manager",
            "code": "unknown_package_manager",
            "params": {"package_manager": "conda"},
        }
    ]
    for manager in ("pip", "uv", "pdm", "poetry"):
        choice = browser.choice_from_form(form(customise=True, package_manager=manager))
        assert choice.package_manager == manager
    assert browser.choice_from_form(form(customise=True)).package_manager == "uv"


@pytest.mark.parametrize("key", ["author", "author_email", "description"])
def test_identity_text_problems(key: str) -> None:
    limit = browser.LIMITS[key]
    assert problems_of(form(customise=True, **{key: "a" * (limit + 1)})) == [
        {"field": key, "code": "too_long", "params": {"max": str(limit)}}
    ]
    assert codes(form(customise=True, **{key: 5})) == [(key, "type")]
    # Surrounding spaces do not count.
    padded = " " * 10 + "x" * min(limit, 5) + " " * 10
    browser.choice_from_form(
        form(customise=True, **{key: padded if key != "author_email" else ""})
    )


def test_author_email_must_look_like_an_email() -> None:
    assert problems_of(form(customise=True, author_email="jane")) == [
        {"field": "author_email", "code": "email", "params": {"email": "jane"}}
    ]
    assert browser.choice_from_form(form(customise=True, author_email="")).project == (
        ProjectInfo("app")
    )


def test_extra_package_problems() -> None:
    domain = {"level": "domain", "customise": True}
    assert codes(form(**domain, extra_packages="orjson")) == [
        ("extra_packages", "type")
    ]
    assert codes(form(**domain, extra_packages=["orjson", 1])) == [
        ("extra_packages", "type")
    ]
    assert problems_of(form(**domain, extra_packages=["bad pkg"])) == [
        {"field": "extra_packages", "code": "package", "params": {"package": "bad pkg"}}
    ]
    long_name = "a" * 101
    assert problems_of(form(**domain, extra_packages=[long_name])) == [
        {
            "field": "extra_packages",
            "code": "too_long",
            "params": {"max": "100", "package": long_name},
        }
    ]
    many = [f"pkg{index}" for index in range(21)]
    assert problems_of(form(**domain, extra_packages=many)) == [
        {"field": "extra_packages", "code": "too_many", "params": {"max": "20"}}
    ]
    assert browser.choice_from_form(
        form(**domain, extra_packages=many[:20])
    ).custom_packages == tuple(many[:20])
    assert (
        browser.choice_from_form(
            form(**domain, extra_packages=["", "  "])
        ).custom_packages
        == ()
    )


@pytest.mark.parametrize(
    "package",
    [
        "requests>=1\nevil",
        "requests>=1\revil",
        "requests>=1\tevil",
        "requests >=1",
        "requests>=1 ; os_name=='nt'",
        "requests\x00",
        "requests>=1\x1b[0m",
        "requests>=1\u2028evil",
    ],
    ids=[
        "newline",
        "cr",
        "tab",
        "inner-space",
        "marker-space",
        "nul",
        "escape",
        "line-sep",
    ],
)
def test_extra_packages_with_spaces_or_control_characters(package: str) -> None:
    assert problems_of(
        form(level="domain", customise=True, extra_packages=[f"  {package}  "])
    ) == [
        {"field": "extra_packages", "code": "package", "params": {"package": package}}
    ]


def test_compatible_release_extra_package_is_accepted() -> None:
    check = browser.check_form(
        form(level="single-file", customise=True, extra_packages=["httpx~=0.27"])
    )
    assert check["ok"], check["problems"]
    command = check["command"]
    assert command[command.index("httpx~=0.27") - 1] == "--extra-package"


def test_extra_packages_on_hello() -> None:
    assert problems_of(form(customise=True, extra_packages=["orjson"])) == [
        {"field": "extra_packages", "code": "not_offered", "params": {"level": "hello"}}
    ]
    assert browser.choice_from_form(form(customise=True, extra_packages=[" "])) == (
        ProjectChoice(project=ProjectInfo("app"), level="hello")
    )


def test_every_problem_is_reported_at_once() -> None:
    found = codes(
        {
            "project_name": "1app",
            "level": "domain",
            "database": "Oracle",
            "customise": True,
            "author_email": "jane",
            "extra_packages": ["bad pkg"],
            "colour": "red",
        }
    )
    assert sorted(found) == sorted(
        [
            ("colour", "unknown_field"),
            ("project_name", "digit"),
            ("database", "unknown_database"),
            ("author_email", "email"),
            ("extra_packages", "package"),
        ]
    )


def test_form_error_text_and_problem_dict() -> None:
    error = browser.FormError(
        [
            browser.FormProblem("project_name", "empty"),
            browser.FormProblem("author_email", "email", {"email": "x"}),
        ]
    )
    assert isinstance(error, ValueError)
    assert str(error) == "project_name: empty; author_email: email"
    assert error.problems[1].as_dict() == {
        "field": "author_email",
        "code": "email",
        "params": {"email": "x"},
    }
    assert browser.FormProblem("level", "type").params == {}


# ------------------------------------------------------------ form model


@pytest.mark.parametrize("lang", ["en", "ko"])
def test_form_model_shape(lang: str) -> None:
    model = browser.form_model(lang)
    catalog = load_catalog(lang)
    assert json.loads(json.dumps(model, ensure_ascii=False)) == model
    assert list(model) == [
        "schema",
        "lang",
        "fastkit_version",
        "defaults",
        "limits",
        "levels",
        "databases",
        "axes",
        "defaults_by",
        "package_managers",
        "guide",
    ]
    assert model["schema"] == browser.FORM_SCHEMA == 1
    assert model["lang"] == lang
    assert model["fastkit_version"] == __version__
    assert model["defaults"] == {"level": "hello", "package_manager": "uv"}
    assert model["limits"] == browser.LIMITS

    levels = {level["id"]: level for level in model["levels"]}
    assert list(levels) == [level.id for level in catalog.levels]
    assert levels["hello"] == {
        "id": "hello",
        "label": catalog.level("hello").label,
        "description": catalog.level("hello").description,
        "asks_database": False,
        "has_features": False,
        "default_database": None,
    }
    assert levels["production"]["default_database"] == "PostgreSQL"
    assert levels["domain"]["default_database"] == "None"
    assert levels["domain"]["has_features"] is True

    databases = model["databases"]
    assert [db["id"] for db in databases] == list(catalog.axis("database").choice_ids)
    assert {db["id"] for db in databases if db["sql"]} == {
        "PostgreSQL",
        "MySQL",
        "SQLite",
    }

    axes = {axis["id"]: axis for axis in model["axes"]}
    assert "database" not in axes
    assert model["axes"][-1]["id"] == "deployment"
    utilities = axes["utilities"]
    assert utilities["multi"] is True
    assert [option["id"] for option in utilities["options"]] == [
        "Rate-Limiting",
        "WebSocket",
    ]
    assert utilities["none"] == "None"
    assert utilities["label"] == catalog.axis("utilities").label
    assert utilities["none_label"] == catalog.axis("utilities").options[-1].label
    assert axes["authentication"]["options"][0] == {
        "id": "JWT",
        "label": catalog.axis("authentication").option("JWT").label,
        "summary": catalog.axis("authentication").option("JWT").summary,
    }

    defaults_by = model["defaults_by"]
    assert list(defaults_by) == ["single-file", "layered", "domain", "production"]
    assert list(defaults_by["domain"]) == list(catalog.axis("database").choice_ids)
    production = defaults_by["production"]
    assert production["PostgreSQL"]["migrations"] == "Alembic"
    assert production["MongoDB"]["migrations"] == "None"
    assert production["PostgreSQL"]["deployment"] == ["Docker", "docker-compose"]
    assert "database" not in production["SQLite"]
    assert defaults_by["layered"]["None"]["tooling"] == []

    assert [pm["id"] for pm in model["package_managers"]] == [
        manager.id for manager in catalog.package_managers
    ]
    assert model["guide"] == {
        "next_steps": catalog.guide["next_steps"],
        "same_in_readme": catalog.guide["same_in_readme"],
    }


def test_unknown_language_reads_as_english() -> None:
    assert browser.form_model("xx") == browser.form_model("en")
    assert browser.check_form(form(), "xx") == browser.check_form(form(), "en")


# ----------------------------------------------------------------- check


def test_check_template_mode() -> None:
    result = browser.check_form(form())
    choice = browser.choice_from_form(form())
    assert result["ok"] is True
    assert result["problems"] == [] and result["rule_errors"] == []
    assert result["notes"] == []
    assert result["selection"] is None and result["implied"] == {}
    assert result["template_mode"] is True
    assert result["command"] == browser.command_line(choice)
    assert result["command_text"] == browser.shell_text(result["command"])
    assert result["command_text_windows"] == browser.shell_text(
        result["command"], windows=True
    )
    assert result["identity_note"] is True
    assert "main.py" in result["files"]


def test_check_files_equal_plan(tmp_path: Path) -> None:
    data = form(level="domain", database="PostgreSQL")
    result = browser.check_form(data)
    spec = choice_spec(browser.choice_from_form(data))
    assert result["files"] == list(plan(spec, str(tmp_path / "app")).files)
    assert result["template_mode"] is False
    assert result["selection"]["database"] == "PostgreSQL"


def test_untouched_preset_level_is_template_mode() -> None:
    result = browser.check_form(form(level="layered", customise=True, features={}))
    assert result["ok"] and result["template_mode"] is True
    assert result["selection"]["tooling"] == []


def test_check_notes_implied_values_and_identity() -> None:
    result = browser.check_form(
        form(
            level="domain",
            database="SQLite",
            customise=True,
            features={
                "caching": "Redis",
                "async_tasks": "Celery",
                "deployment": ["docker-compose"],
            },
            author="Jane",
            author_email="jane@example.com",
        )
    )
    assert result["ok"]
    assert result["notes"] == [CATALOG.rule("shared-redis").message]
    assert result["implied"] == {"deployment": ["Docker"]}
    assert result["selection"]["deployment"] == ["Docker", "docker-compose"]
    assert result["identity_note"] is False
    assert "docker-compose.yml" in result["files"]
    assert "--feature" in result["command"]
    assert "deployment=docker-compose" in result["command"]


@pytest.mark.parametrize("lang", ["en", "ko"])
def test_rule_errors_come_in_the_page_language(lang: str) -> None:
    data = form(
        level="domain",
        database="MongoDB",
        customise=True,
        features={"authentication": "FastAPI-Users"},
    )
    result = browser.check_form(data, lang)
    choice = browser.choice_from_form(data)
    expected = evaluate(raw_selection(choice), load_catalog(lang)).errors
    assert result["ok"] is False
    assert result["rule_errors"] == list(expected) and expected
    assert result["selection"]["authentication"] == "FastAPI-Users"
    assert result["template_mode"] is None
    assert result["files"] == []
    assert result["command"][-2:] == ["--no-venv", "-y"]


def test_check_reports_form_problems() -> None:
    result = browser.check_form({"project_name": ""})
    assert result["ok"] is False
    assert result["problems"] == [
        {"field": "project_name", "code": "empty", "params": {"name": ""}}
    ]
    assert result["command"] == [] and result["command_text"] == ""
    assert result["command_text_windows"] == ""


def test_check_turns_generation_errors_into_rule_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_plan(*args: Any, **kwargs: Any) -> None:
        raise GenerationError("template is broken")

    monkeypatch.setattr(browser, "plan", broken_plan)
    result = browser.check_form(form())
    assert result["ok"] is False
    assert result["rule_errors"] == ["template is broken"]
    assert result["files"] == []


# ---------------------------------------------------------- command line


def argv_for(**fields: Any) -> List[str]:
    return browser.command_line(browser.choice_from_form(form(**fields)))


def test_command_for_hello() -> None:
    assert argv_for() == [
        "init",
        "--project-name",
        "app",
        "--level",
        "hello",
        "--package-manager",
        "uv",
        "--no-venv",
        "-y",
    ]


def test_command_database_flag() -> None:
    assert "--database" not in argv_for(level="production")
    assert "--database" not in argv_for(level="production", database="PostgreSQL")
    assert "--database" not in argv_for(level="domain", database="None")
    argv = argv_for(level="production", database="SQLite")
    assert argv[argv.index("--database") + 1] == "SQLite"
    argv = argv_for(level="production", database="None")
    assert argv[argv.index("--database") + 1] == "None"


def feature_flags(argv: List[str]) -> List[str]:
    return [argv[i + 1] for i, arg in enumerate(argv) if arg == "--feature"]


def test_command_feature_flags() -> None:
    # Untouched or touched with the default value: no flag.
    assert feature_flags(argv_for(level="production", customise=True)) == []
    assert (
        feature_flags(
            argv_for(
                level="layered",
                customise=True,
                features={"testing": "Coverage", "tooling": []},
            )
        )
        == []
    )
    # Different values, in catalog axis order, multi values in catalog order.
    assert feature_flags(
        argv_for(
            level="domain",
            customise=True,
            features={
                "deployment": ["docker-compose"],
                "tooling": ["makefile", "ruff"],
                "authentication": "JWT",
            },
        )
    ) == ["authentication=JWT", "tooling=ruff,makefile", "deployment=docker-compose"]
    # An emptied multi axis and a removed single axis say None.
    assert feature_flags(
        argv_for(
            level="production",
            customise=True,
            features={"tooling": [], "authentication": "None"},
        )
    ) == ["authentication=None", "tooling=None"]


def test_command_compares_with_the_database_defaults() -> None:
    # production + MongoDB drops Alembic by default; asking for it is a flag.
    assert feature_flags(argv_for(level="production", database="MongoDB")) == []
    assert feature_flags(
        argv_for(
            level="production",
            database="MongoDB",
            customise=True,
            features={"migrations": "Alembic"},
        )
    ) == ["migrations=Alembic"]


def test_command_extra_packages_and_identity() -> None:
    argv = argv_for(
        level="single-file",
        customise=True,
        package_manager="pip",
        extra_packages=["orjson", "httpx2>=0.1"],
        author="Jane Doe",
        author_email="jane@example.com",
        description="A demo",
    )
    assert argv == [
        "init",
        "--project-name",
        "app",
        "--level",
        "single-file",
        "--package-manager",
        "pip",
        "--extra-package",
        "orjson",
        "--extra-package",
        "httpx2>=0.1",
        "--author",
        "Jane Doe",
        "--author-email",
        "jane@example.com",
        "--description",
        "A demo",
        "--no-venv",
        "-y",
    ]
    only_author = argv_for(customise=True, author="Jane")
    assert "--author" in only_author
    assert "--author-email" not in only_author and "--description" not in only_author


def test_command_for_a_template_choice() -> None:
    choice = ProjectChoice(
        project=ProjectInfo("app", author="Jane"),
        template="fastapi-sqlmodel",
        package_manager="pdm",
    )
    assert browser.command_line(choice) == [
        "init",
        "--project-name",
        "app",
        "--template",
        "fastapi-sqlmodel",
        "--package-manager",
        "pdm",
        "--author",
        "Jane",
        "--no-venv",
        "-y",
    ]


#: value -> (bash / zsh form, PowerShell form)
QUOTING = [
    ("plain", "plain", "plain"),
    ("tooling=ruff,pre-commit", "tooling=ruff,pre-commit", "'tooling=ruff,pre-commit'"),
    ("jane@example.com", "jane@example.com", "'jane@example.com'"),
    ("C:/x.y+z", "C:/x.y+z", "C:/x.y+z"),
    ("httpx2>=0.1", '"httpx2>=0.1"', "'httpx2>=0.1'"),
    ("Jane Doe", '"Jane Doe"', "'Jane Doe'"),
    ("O'Brien", '"O\'Brien"', "'O''Brien'"),
    ('Zoë "Q"', "'Zoë \"Q\"'", "'Zoë \"Q\"'"),
    ('Zoë "Q" O\'Brien', "'Zoë \"Q\" O'\"'\"'Brien'", "'Zoë \"Q\" O''Brien'"),
    ("it\u2019s", '"it\u2019s"', "'it\u2019\u2019s'"),
    ("Reads $HOME", "'Reads $HOME'", "'Reads $HOME'"),
    ("%USERNAME%", '"%USERNAME%"', "'%USERNAME%'"),
    ("a`b`", "'a`b`'", "'a`b`'"),
    ("a&b", '"a&b"', "'a&b'"),
    ("a|b;c(d)", '"a|b;c(d)"', "'a|b;c(d)'"),
    ("x^y", '"x^y"', "'x^y'"),
    ("@splat", "@splat", "'@splat'"),
    ("hi!", "'hi!'", "'hi!'"),
    ("C:\\x", "'C:\\x'", "'C:\\x'"),
    ("", '""', "''"),
    ("café_api", '"café_api"', "'café_api'"),
    ("프로젝트", '"프로젝트"', "'프로젝트'"),
]


@pytest.mark.parametrize(
    "value, posix, powershell", QUOTING, ids=[str(i) for i in range(len(QUOTING))]
)
def test_shell_text_quoting(value: str, posix: str, powershell: str) -> None:
    argv = ["init", "--author", value]
    assert browser.shell_text(argv) == f"fastkit init --author {posix}"
    assert browser.shell_text(argv, windows=True) == (
        f"fastkit init --author {powershell}"
    )


@pytest.mark.parametrize("value, posix, powershell", QUOTING)
def test_posix_form_reads_back_with_shlex(
    value: str, posix: str, powershell: str
) -> None:
    import shlex

    assert shlex.split(browser.shell_text(["--author", value])) == [
        "fastkit",
        "--author",
        value,
    ]


def test_bare_values_carry_no_shell_specials() -> None:
    specials = set("%^&|<>()!$`'\"\\;#{}[]*?~ ")
    for value in ("ab" + char for char in specials):
        assert browser.shell_text([value]) != f"fastkit {value}", value
        assert browser.shell_text([value], windows=True) != f"fastkit {value}", value


# ------------------------------------------------------------------- zip


def make_tree(root: Path, files: Dict[str, bytes]) -> None:
    for relpath, content in files.items():
        path = root.joinpath(*relpath.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def read_zip(data: bytes) -> List[zipfile.ZipInfo]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.testzip() is None
        return archive.infolist()


def test_zip_project_names_order_modes_and_time(tmp_path: Path) -> None:
    files = {
        "src/main.py": b"print('hi')\n",
        "scripts/test.sh": b"#!/bin/sh\n",
        ".env": b"SECRET_KEY=x\n",
        "README.md": "café\n".encode("utf-8"),
        "a/b/c/deep.txt": b"deep",
    }
    make_tree(tmp_path / "proj", files)
    (tmp_path / "proj" / "empty_dir").mkdir()
    data = browser.zip_project(str(tmp_path / "proj"), "café_api", date_time=STAMP)
    infos = read_zip(data)
    names = [info.filename for info in infos]
    assert names == sorted(f"café_api/{relpath}" for relpath in files)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for relpath, content in files.items():
            assert archive.read(f"café_api/{relpath}") == content
    for info in infos:
        mode = info.external_attr >> 16
        assert stat.S_ISREG(mode)
        expected = 0o755 if info.filename.endswith(".sh") else 0o644
        assert stat.S_IMODE(mode) == expected
        assert info.date_time == STAMP
        assert info.create_system == 3
        assert info.compress_type == zipfile.ZIP_DEFLATED
        assert info.flag_bits & 0x800 or info.filename.isascii()


def test_zip_modes_come_from_names_not_the_file_system(tmp_path: Path) -> None:
    make_tree(tmp_path / "proj", {"run.sh": b"x", "tool": b"y"})
    if not platform.is_windows():
        os.chmod(tmp_path / "proj" / "run.sh", 0o600)
        os.chmod(tmp_path / "proj" / "tool", 0o755)
    infos = read_zip(browser.zip_project(str(tmp_path / "proj"), "p", date_time=STAMP))
    modes = {info.filename: stat.S_IMODE(info.external_attr >> 16) for info in infos}
    assert modes == {"p/run.sh": 0o755, "p/tool": 0o644}


@pytest.mark.skipif(platform.is_windows(), reason="symlinks need privileges on Windows")
def test_zip_skips_symlinks(tmp_path: Path) -> None:
    make_tree(tmp_path / "proj", {"real.txt": b"x"})
    os.symlink(tmp_path / "proj" / "real.txt", tmp_path / "proj" / "link.txt")
    infos = read_zip(browser.zip_project(str(tmp_path / "proj"), "p", date_time=STAMP))
    assert [info.filename for info in infos] == ["p/real.txt"]


def test_zip_time_defaults_to_now(monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.struct_time((2027, 1, 2, 3, 4, 6, 5, 2, 0))
    monkeypatch.setattr(browser.time, "localtime", lambda *args: now)
    infos = read_zip(browser._zip_bytes("p", [("a.txt", b"x")]))
    assert infos[0].date_time == (2027, 1, 2, 3, 4, 6)


@pytest.mark.parametrize(
    "root, relpath, reason",
    [
        ("p", "../x", "segment"),
        ("p", "a/../b", "segment"),
        ("p", "a//b", "segment"),
        ("p", "./a", "segment"),
        ("p", "a/", "segment"),
        ("", "abs", "absolute"),
        ("C:", "x", "drive letter"),
        ("p", "a\\b", "backslash"),
        ("p", "a\0b", "NUL"),
        ("..", "x", "segment"),
    ],
)
def test_zip_refuses_unsafe_names(root: str, relpath: str, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        browser._zip_bytes(root, [(relpath, b"x")], date_time=STAMP)


def test_zip_refuses_names_outside_the_root_and_duplicates() -> None:
    with pytest.raises(ValueError, match="not inside 'p/'"):
        browser._check_entry_name("q/x", "p")
    with pytest.raises(ValueError, match="not inside"):
        browser._check_entry_name("x", "")
    browser._check_entry_name("p/x/y.txt", "p")
    with pytest.raises(ValueError, match="Duplicate"):
        browser._zip_bytes("p", [("a", b"1"), ("a", b"2")], date_time=STAMP)


def test_zip_project_refuses_a_backslash_file_name(tmp_path: Path) -> None:
    if platform.is_windows():
        pytest.skip("a backslash is a separator on Windows")
    make_tree(tmp_path / "proj", {"a\\b.txt": b"x"})
    with pytest.raises(ValueError, match="backslash"):
        browser.zip_project(str(tmp_path / "proj"), "p", date_time=STAMP)


# ----------------------------------------------------------------- build


def env_secret(data: bytes, name: str) -> Optional[str]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        text = archive.read(f"{name}/.env").decode("utf-8")
    for line in text.splitlines():
        if line.startswith("SECRET_KEY="):
            return line.split("=", 1)[1]
    return None


def test_build_hello(tmp_path: Path) -> None:
    data, meta = browser.build(
        form(),
        secret_factory=seeded_secret_factory("s"),
        date_time=STAMP,
        work_dir=str(tmp_path),
    )
    assert os.listdir(tmp_path) == []
    assert list(meta) == [
        "filename",
        "root",
        "files",
        "command",
        "command_text",
        "command_text_windows",
        "next_steps",
        "next_steps_windows",
        "feature_sections",
        "messages",
    ]
    assert meta["filename"] == "app.zip" and meta["root"] == "app"
    assert meta["files"] == [info.filename[4:] for info in read_zip(data)]
    assert meta["files"] == browser.check_form(form())["files"]
    assert ".env" not in meta["files"]
    assert meta["feature_sections"] == []
    steps = meta["next_steps"]
    assert steps[0] == {
        "id": "open",
        "text": CATALOG.guide["open"],
        "commands": [{"text": "cd app", "windows": None}],
    }
    ids = [step["id"] for step in steps]
    assert "env" not in ids and "run" in ids
    assert [step["id"] for step in meta["next_steps_windows"]] == ids
    assert all(
        set(message) == {"level", "text", "title"} for message in meta["messages"]
    )


def test_build_features_mode_uses_the_secret_factory(tmp_path: Path) -> None:
    data, meta = browser.build(
        form(level="production"),
        secret_factory=seeded_secret_factory("seed"),
        date_time=STAMP,
        work_dir=str(tmp_path),
    )
    assert env_secret(data, "app") == seeded_secret_factory("seed")()
    assert ".env" in meta["files"]
    env_step = next(step for step in meta["next_steps"] if step["id"] == "env")
    assert env_step["text"] == CATALOG.guide["env_written"]
    keys = [section["key"] for section in meta["feature_sections"]]
    assert "database:PostgreSQL" in keys and "deployment:docker-compose" in keys
    section = meta["feature_sections"][0]
    assert set(section) == {"key", "heading", "text", "files", "settings", "link"}
    assert isinstance(section["files"], list)
    modes = {
        info.filename: stat.S_IMODE(info.external_attr >> 16) for info in read_zip(data)
    }
    assert all(
        mode == (0o755 if name.endswith(".sh") else 0o644)
        for name, mode in modes.items()
    )


def test_build_texts_follow_the_language(tmp_path: Path) -> None:
    _, meta = browser.build(
        form(level="domain", database="SQLite"),
        "ko",
        secret_factory=seeded_secret_factory("s"),
        work_dir=str(tmp_path),
    )
    ko = load_catalog("ko")
    assert meta["next_steps"][0]["text"] == ko.guide["open"]
    assert meta["feature_sections"][0]["heading"].startswith(ko.axis("database").label)


def test_build_without_work_dir_cleans_up(monkeypatch: pytest.MonkeyPatch) -> None:
    created: List[str] = []
    real = browser.tempfile.mkdtemp

    def recording(*args: Any, **kwargs: Any) -> str:
        path = real(*args, **kwargs)
        created.append(path)
        return path

    monkeypatch.setattr(browser.tempfile, "mkdtemp", recording)
    browser.build(form(), secret_factory=seeded_secret_factory("s"))
    assert len(created) == 1 and not os.path.exists(created[0])


def test_build_removes_the_work_dir_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(spec: Any, target: str, **kwargs: Any) -> None:
        os.makedirs(target)
        Path(target, "half.txt").write_text("x", encoding="utf-8")
        raise GenerationError("disk full")

    monkeypatch.setattr(browser, "generate", failing)
    with pytest.raises(GenerationError, match="disk full"):
        browser.build(
            form(), secret_factory=seeded_secret_factory("s"), work_dir=str(tmp_path)
        )
    assert os.listdir(tmp_path) == []


def test_build_refuses_bad_forms_and_rule_errors(tmp_path: Path) -> None:
    with pytest.raises(browser.FormError):
        browser.build({"project_name": ""}, secret_factory=seeded_secret_factory("s"))
    with pytest.raises(ChoiceError, match="FastAPI-Users"):
        browser.build(
            form(
                level="domain",
                database="MongoDB",
                customise=True,
                features={"authentication": "FastAPI-Users"},
            ),
            secret_factory=seeded_secret_factory("s"),
            work_dir=str(tmp_path),
        )
    assert os.listdir(tmp_path) == []


# --------------------------------------------------------------- JS side


def test_check_json_round_trip() -> None:
    data = form(level="domain", customise=True, features={"authentication": "JWT"})
    text = browser.check_json(json.dumps(data), "en")
    assert json.loads(text) == browser.check_form(data, "en")
    assert "\\u" not in browser.check_json(json.dumps(form(project_name="café")), "en")


def test_check_json_with_invalid_json() -> None:
    result = json.loads(browser.check_json("{not json", "en"))
    assert result["ok"] is False
    assert result["problems"] == [
        {"field": "form", "code": "type", "params": {"expected": "object"}}
    ]


def test_build_for_js_success() -> None:
    calls: List[int] = []

    def secret() -> str:
        calls.append(1)
        return "s" * 43

    data, meta_json = browser.build_for_js(
        json.dumps(form(level="domain", database="SQLite")), "en", secret
    )
    meta = json.loads(meta_json)
    assert meta["ok"] is True
    assert meta["root"] == "app"
    assert meta["files"] == [info.filename[4:] for info in read_zip(data)]
    assert env_secret(data, "app") == "s" * 43
    assert calls


def test_build_for_js_form_error() -> None:
    data, meta_json = browser.build_for_js(
        json.dumps({"project_name": "1x"}), "en", str
    )
    assert data == b""
    meta = json.loads(meta_json)
    assert meta == {
        "ok": False,
        "error": {
            "kind": "form",
            "message": "project_name: digit",
            "problems": [
                {"field": "project_name", "code": "digit", "params": {"name": "1x"}}
            ],
            "messages": [],
        },
    }


def test_build_for_js_generation_error(monkeypatch: pytest.MonkeyPatch) -> None:
    data, meta_json = browser.build_for_js(
        json.dumps(
            form(
                level="domain",
                database="MongoDB",
                customise=True,
                features={"authentication": "FastAPI-Users"},
            )
        ),
        "en",
        str,
    )
    assert data == b""
    error = json.loads(meta_json)["error"]
    assert error["kind"] == "generation" and "FastAPI-Users" in error["message"]
    assert error["problems"] == [] and error["messages"] == []

    from fastapi_fastkit.utils.messages import Message

    def failing(*args: Any, **kwargs: Any) -> None:
        raise GenerationError("broken", [Message("warning", "careful", "Warning")])

    monkeypatch.setattr(browser, "generate", failing)
    _, meta_json = browser.build_for_js(json.dumps(form()), "en", str)
    assert json.loads(meta_json)["error"]["messages"] == [
        {"level": "warning", "text": "careful", "title": "Warning"}
    ]


# ---------------------------------------------------------- import guard


def test_browser_imports_only_the_browser_safe_modules() -> None:
    """The module runs in Pyodide: stdlib, the catalog, the generation layer
    and the two stdlib-only utils."""
    import ast

    path = Path(browser.__file__)
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    allowed_stdlib = {
        "dataclasses",
        "io",
        "json",
        "os",
        "re",
        "shlex",
        "shutil",
        "stat",
        "tempfile",
        "time",
        "typing",
        "zipfile",
    }
    allowed = (
        "fastapi_fastkit.catalog",
        "fastapi_fastkit.generation",
        "fastapi_fastkit.utils.validation",
        "fastapi_fastkit.utils.filemodes",
    )
    imported: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            imported.append(node.module or "")
    offenders = [
        name
        for name in imported
        if name not in allowed_stdlib
        and name != "fastapi_fastkit"
        and not any(name == p or name.startswith(p + ".") for p in allowed)
    ]
    assert imported and offenders == []
