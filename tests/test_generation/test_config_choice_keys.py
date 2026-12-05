# --------------------------------------------------------------------------
# Testcases of the 2.0 ``level`` / ``template`` config keys outside the CLI:
# null and empty values count as absent, wrong values are schema errors,
# and an ignored ``all_dependencies`` list is reported.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import Any, Dict

import pytest

from fastapi_fastkit.generation.errors import SpecError
from fastapi_fastkit.generation.levels import (
    choice_from_config,
    dropped_dependencies_warning,
)
from fastapi_fastkit.generation.spec import (
    config_value_is_set,
    is_choice_config,
    spec_from_config,
    without_unset_choice_keys,
)
from fastapi_fastkit.utils.config_file import validate_project_config

LEGACY: Dict[str, Any] = {
    "project_name": "api",
    "architecture_preset": "classic-layered",
    "database": {"type": "SQLite"},
}


@pytest.mark.parametrize("value", [None, "", "   "])
def test_unset_values_are_absent(value: Any) -> None:
    config = {"level": value, "template": value}

    assert not config_value_is_set(config, "level")
    assert not is_choice_config(config)
    assert without_unset_choice_keys(dict(config, project_name="x")) == {
        "project_name": "x"
    }


@pytest.mark.parametrize(
    "extra", [{"level": None}, {"template": ""}, {"level": "", "template": None}]
)
def test_spec_from_config_takes_the_1x_path(extra: Dict[str, Any]) -> None:
    spec = spec_from_config({**LEGACY, **extra})

    assert spec.preset == "classic-layered"
    assert spec.features is not None
    assert spec.features["database"] == "SQLite"


def test_unset_keys_never_conflict_with_an_override() -> None:
    spec = spec_from_config({**LEGACY, "level": None}, preset="domain-starter")

    assert spec.preset == "domain-starter"


def test_a_set_level_still_refuses_an_override() -> None:
    with pytest.raises(SpecError, match="takes no template or preset override"):
        spec_from_config({"project_name": "api", "level": "layered"}, preset="x")


def test_choice_from_config_ignores_an_empty_template_next_to_a_level() -> None:
    choice = choice_from_config(
        {"project_name": "api", "level": "layered", "template": ""}
    )

    assert choice.level == "layered"
    assert choice.template is None


@pytest.mark.parametrize(
    "config,expected",
    [
        ({"project_name": "a", "level": "hello", "all_dependencies": ["x"]}, True),
        (
            {"project_name": "a", "template": "fastapi-mcp", "all_dependencies": ["x"]},
            True,
        ),
        ({"project_name": "a", "level": "hello", "all_dependencies": []}, False),
        ({"project_name": "a", "all_dependencies": ["x"]}, False),
        ({"project_name": "a", "level": None, "all_dependencies": ["x"]}, False),
    ],
)
def test_dropped_dependencies_warning(config: Dict[str, Any], expected: bool) -> None:
    warning = dropped_dependencies_warning(config)

    assert (warning is not None) is expected
    if warning:
        assert warning.startswith("Ignoring 'all_dependencies'")


@pytest.mark.parametrize(
    "config,message",
    [
        ({"project_name": 123}, "Config key 'project_name' must be a string, got int"),
        (
            {"project_name": "a", "level": "expert"},
            "Unknown level 'expert'. Allowed values: hello, single-file, layered, "
            "domain, production",
        ),
        (
            {"project_name": "a", "level": 3},
            "Config key 'level' must be a string, got int",
        ),
        (
            {"project_name": "a", "template": "fastapi-nope"},
            "Unknown template 'fastapi-nope'. Allowed values: fastapi-hello",
        ),
        (
            {"project_name": "a", "template": {"id": "x"}},
            "Config key 'template' must be a string, got dict",
        ),
    ],
)
def test_validation_reports_wrong_values(config: Dict[str, Any], message: str) -> None:
    errors = validate_project_config(config)

    assert len(errors) == 1
    assert errors[0].startswith(message)


@pytest.mark.parametrize(
    "config",
    [
        {"project_name": "a", "level": None},
        {"project_name": "a", "template": ""},
        {"project_name": "a", "level": "production"},
        {"project_name": "a", "template": "fastapi-sqlmodel"},
    ],
)
def test_validation_accepts_good_or_unset_values(config: Dict[str, Any]) -> None:
    assert validate_project_config(config) == []


def test_validation_can_leave_combinations_to_the_level() -> None:
    # given: production bundles the database FastAPI-Users needs
    config = {
        "project_name": "a",
        "level": "production",
        "authentication": "FastAPI-Users",
    }

    # then: the raw file alone breaks the rule; the level's selection does not
    assert any("needs a SQL database" in e for e in validate_project_config(config))
    assert validate_project_config(config, check_combinations=False) == []
    assert choice_from_config(config).features == {"authentication": "FastAPI-Users"}


def test_validation_without_combinations_still_checks_values() -> None:
    config = {"project_name": "a", "level": "domain", "caching": "Memcached"}

    errors = validate_project_config(config, check_combinations=False)

    assert len(errors) == 1
    assert "Memcached" in errors[0]
