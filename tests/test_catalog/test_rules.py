# --------------------------------------------------------------------------
# Test cases for catalog/rules.py and the rule consumers.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import pytest

from fastapi_fastkit.backend.interactive.validators import (
    validate_feature_compatibility,
)
from fastapi_fastkit.backend.project_builder.config_schema import (
    DEPLOYMENT_CHOICES,
    FASTAPI_USERS_DATABASES,
    combination_errors,
    normalize_project_config,
)
from fastapi_fastkit.catalog import (
    CatalogError,
    evaluate,
    parse_catalog,
    selection_from_config,
)
from fastapi_fastkit.catalog.loader import GUIDE_KEYS

#: The FastAPI-Users message fastkit 1.x printed, word for word.
FASTAPI_USERS_MESSAGE = (
    "Authentication 'FastAPI-Users' needs a SQL database "
    "(PostgreSQL, MySQL, SQLite), but {selected} is selected. "
    "Choose one of those databases, or the 'JWT' option, which works "
    "with every database."
)


class TestRequires:
    @pytest.mark.parametrize(
        ("database", "selected"),
        [("None", "no database"), ("MongoDB", "database 'MongoDB'")],
    )
    def test_fastapi_users_message_is_unchanged(
        self, database: str, selected: str
    ) -> None:
        outcome = evaluate({"authentication": "FastAPI-Users", "database": database})

        assert outcome.errors == (FASTAPI_USERS_MESSAGE.format(selected=selected),)
        assert combination_errors(
            {"authentication": "FastAPI-Users", "database": {"type": database}}
        ) == [FASTAPI_USERS_MESSAGE.format(selected=selected)]

    def test_missing_database_reads_as_none(self) -> None:
        outcome = evaluate({"authentication": "FastAPI-Users"})

        assert outcome.errors == (FASTAPI_USERS_MESSAGE.format(selected="no database"),)

    @pytest.mark.parametrize("database", ["PostgreSQL", "MySQL", "SQLite"])
    def test_sql_databases_satisfy_the_rule(self, database: str) -> None:
        assert (
            evaluate({"authentication": "FastAPI-Users", "database": database}).errors
            == ()
        )

    def test_derived_constants(self) -> None:
        assert FASTAPI_USERS_DATABASES == ("PostgreSQL", "MySQL", "SQLite")
        assert DEPLOYMENT_CHOICES == ("Docker", "docker-compose", "None")


class TestImplies:
    def test_compose_implies_docker(self) -> None:
        outcome = evaluate({"deployment": ("docker-compose",)})

        assert dict(outcome.implied) == {"deployment": ("Docker",)}

    def test_nothing_implied_when_docker_is_selected(self) -> None:
        outcome = evaluate({"deployment": ("docker-compose", "Docker")})

        assert dict(outcome.implied) == {}

    def test_normalisation_puts_docker_first(self) -> None:
        config = normalize_project_config({"deployment": ["docker-compose"]})

        assert config["deployment"] == ["Docker", "docker-compose"]

    def test_implications_chain_to_a_fixed_point(self) -> None:
        catalog = parse_catalog(_CHAINED)

        outcome = evaluate({"a": "x"}, catalog)

        assert dict(outcome.implied) == {"b": ("y",), "c": ("z",)}


class TestAdds:
    @pytest.mark.parametrize(
        ("database", "auth", "testing", "expected"),
        [
            ("PostgreSQL", "JWT", "Basic", True),
            ("MySQL", "Session-based", "Coverage", True),
            ("PostgreSQL", "FastAPI-Users", "Advanced", True),
            ("SQLite", "JWT", "Basic", False),
            # The template's own tests of a SQL-backed /items API run on
            # aiosqlite without a testing selection too.
            ("PostgreSQL", "JWT", "None", True),
            ("MySQL", "None", "None", True),
            ("PostgreSQL", "OAuth2", "Basic", True),
            ("MySQL", "None", "Basic", True),
            ("MongoDB", "JWT", "Basic", False),
            ("None", "JWT", "Basic", False),
        ],
    )
    def test_aiosqlite_is_a_dev_package_for_server_databases(
        self, database: str, auth: str, testing: str, expected: bool
    ) -> None:
        outcome = evaluate(
            {"database": database, "authentication": auth, "testing": testing}
        )

        assert (outcome.dev == ("aiosqlite",)) is expected
        assert outcome.runtime == ()


class TestNotes:
    @pytest.mark.parametrize("tasks", ["Celery", "Dramatiq"])
    def test_shared_redis_note(self, tasks: str) -> None:
        config = {"caching": "Redis", "async_tasks": tasks}

        outcome = evaluate(selection_from_config(config))

        note = "Info: Redis will be used for both caching and task queue (shared dependency)."
        assert outcome.notes == (note,)
        assert validate_feature_compatibility(config) == (True, note)

    def test_no_note_without_both(self) -> None:
        assert validate_feature_compatibility({"caching": "Redis"}) == (True, None)

    def test_errors_win_over_notes(self) -> None:
        is_valid, message = validate_feature_compatibility(
            {
                "authentication": "FastAPI-Users",
                "caching": "Redis",
                "async_tasks": "Celery",
            }
        )

        assert is_valid is False
        assert message == FASTAPI_USERS_MESSAGE.format(selected="no database")


class TestWildcardAndMulti:
    def test_wildcard_on_a_multi_axis_needs_a_selection(
        self, minimal_catalog_text: str
    ) -> None:
        catalog = parse_catalog(minimal_catalog_text)

        assert evaluate({"utilities": ()}, catalog).notes == ()
        assert evaluate({"utilities": "None"}, catalog).notes == ()
        assert evaluate({"utilities": ("None",)}, catalog).notes == ()
        assert evaluate({"utilities": "Limits"}, catalog).notes == (
            "Limits are per process.",
        )
        assert evaluate({"utilities": ("CORS",)}, catalog).notes == (
            "Limits are per process.",
        )

    def test_wildcard_on_a_single_axis_excludes_none(
        self, minimal_catalog_text: str
    ) -> None:
        catalog = parse_catalog(minimal_catalog_text)

        added = evaluate({"database": "Mongo", "testing": "Basic"}, catalog)
        absent = evaluate({"database": "Mongo", "testing": "None"}, catalog)

        assert (added.runtime, added.dev) == (("mongomock",), ("aiosqlite",))
        assert (absent.runtime, absent.dev) == ((), ())

    def test_requires_on_a_multi_axis_describes_the_selection(self) -> None:
        catalog = parse_catalog(_MULTI_REQUIRE)

        assert evaluate({"a": "x"}, catalog).errors == ("needs one of y: no b",)
        assert evaluate({"a": "x", "b": ("z",)}, catalog).errors == (
            "needs one of y: b 'z'",
        )
        assert evaluate({"a": "x", "b": ("y", "z")}, catalog).errors == ()


class TestSelectionFromConfig:
    def test_reads_every_shape(self) -> None:
        selection = selection_from_config(
            {
                "database": {"type": "SQLite", "packages": []},
                "authentication": {"type": "JWT"},
                "utilities": "WebSocket",
                "tooling": ["ruff", "None", "ruff", 3],
                "deployment": ["docker-compose"],
                "caching": 7,
                "monitoring": "",
            }
        )

        assert selection["database"] == "SQLite"
        assert selection["authentication"] == "JWT"
        assert selection["utilities"] == ("WebSocket",)
        assert selection["tooling"] == ("ruff",)
        assert selection["deployment"] == ("docker-compose",)
        assert selection["caching"] == "None"
        assert selection["monitoring"] == "None"
        assert selection["testing"] == "None"
        assert selection["logging"] == "None"

    def test_bad_multi_value_reads_as_empty(self) -> None:
        assert selection_from_config({"tooling": 5})["tooling"] == ()
        assert selection_from_config({})["deployment"] == ()


_CHAINED = (
    """
schema_version = 1
concepts = []

[defaults]
level = "l"
preset = "p"
package_manager = "m"
base_dependencies = []

[guide]
"""
    + "\n".join(f'{key} = "{key}"' for key in GUIDE_KEYS if not GUIDE_KEYS[key])
    + "\n"
    + "\n".join(
        f'{key} = "' + "".join(f"{{{name}}}" for name in sorted(GUIDE_KEYS[key])) + '"'
        for key in GUIDE_KEYS
        if GUIDE_KEYS[key]
    )
    + """

[[levels]]
id = "l"
label = "L"
description = "L"
preset = "p"
asks_database = false
read_first = "R"

[[presets]]
id = "p"
template = "t"
summary = "P"

[[templates]]
id = "t"
kind = "level"
description = "T"
read_first = "R"

[[package_managers]]
id = "m"
dependency_file = "requirements.txt"
executable = "m"
description = "M"

[[axes]]
id = "a"
label = "A"
description = "A"
section = "features"
multi = false
default = "None"
options = [{ id = "x", guide = "G", docs = "https://example.com/" }, { id = "None", none = true }]

[[axes]]
id = "b"
label = "B"
description = "B"
section = "features"
multi = true
default = "None"
options = [{ id = "y", guide = "G", docs = "https://example.com/" }, { id = "z", guide = "G", docs = "https://example.com/" }, { id = "None", none = true }]

[[axes]]
id = "c"
label = "C"
description = "C"
section = "features"
multi = false
default = "None"
options = [{ id = "z", guide = "G", docs = "https://example.com/" }, { id = "None", none = true }]

# Listed before the rule that triggers it, so one pass is not enough.
[[rules]]
id = "b-implies-c"
kind = "implies"
when = { b = "y" }
add = { c = ["z"] }

[[rules]]
id = "a-implies-b"
kind = "implies"
when = { a = "x" }
add = { b = ["y"] }
"""
)

_MULTI_REQUIRE = _CHAINED.split("# Listed before")[0] + """
[[rules]]
id = "a-needs-b"
kind = "requires"
when = { a = "x" }
require = { b = ["y"] }
message = "needs one of {allowed}: {selected}"
"""


_CYCLE_HEADER = _CHAINED.split("[[axes]]")[0] + """
[[axes]]
id = "a"
label = "A"
description = "A"
section = "features"
multi = false
default = "None"
options = [{ id = "x", guide = "G", docs = "https://example.com/" }, { id = "w", guide = "G", docs = "https://example.com/" }, { id = "None", none = true }]

[[axes]]
id = "b"
label = "B"
description = "B"
section = "features"
multi = false
default = "None"
options = [{ id = "y", guide = "G", docs = "https://example.com/" }, { id = "v", guide = "G", docs = "https://example.com/" }, { id = "None", none = true }]

[[axes]]
id = "m"
label = "M"
description = "M"
section = "features"
multi = true
default = "None"
options = [{ id = "p", guide = "G", docs = "https://example.com/" }, { id = "q", guide = "G", docs = "https://example.com/" }, { id = "None", none = true }]
"""

# Every pair of rules that sets the same axis has disjoint conditions, so the
# loader cannot reject it; evaluation runs in a circle a=x -> b=y -> a=w ->
# b=v -> a=x.
_CYCLE = _CYCLE_HEADER + """
[[rules]]
id = "r1"
kind = "implies"
when = { a = "x" }
add = { b = ["y"] }

[[rules]]
id = "r2"
kind = "implies"
when = { b = "y" }
add = { a = ["w"] }

[[rules]]
id = "r3"
kind = "implies"
when = { a = "w" }
add = { b = ["v"] }

[[rules]]
id = "r4"
kind = "implies"
when = { b = "v" }
add = { a = ["x"] }
"""


def _conflict(first_when: str, second_when: str) -> str:
    return _CYCLE_HEADER + f"""
[[rules]]
id = "first"
kind = "implies"
when = {first_when}
add = {{ b = ["y"] }}

[[rules]]
id = "second"
kind = "implies"
when = {second_when}
add = {{ b = ["v"] }}
"""


class TestImpliesConvergence:
    @pytest.mark.parametrize(
        ("first_when", "second_when"),
        [
            ('{ a = "x" }', '{ a = "x" }'),
            ('{ a = "*" }', '{ a = ["x", "w"] }'),
            ('{ a = "x" }', '{ b = "y" }'),
            # Both values of a multi-select axis can be selected together.
            ('{ m = "p" }', '{ m = "q" }'),
        ],
    )
    def test_conflicting_overlapping_implications_are_rejected(
        self, first_when: str, second_when: str
    ) -> None:
        with pytest.raises(CatalogError, match="rules 'first' and 'second'"):
            parse_catalog(_conflict(first_when, second_when))

    @pytest.mark.parametrize(
        ("first_when", "second_when"),
        [('{ a = "x" }', '{ a = "w" }'), ('{ a = "*" }', '{ a = "None" }')],
    )
    def test_disjoint_conditions_are_accepted(
        self, first_when: str, second_when: str
    ) -> None:
        catalog = parse_catalog(_conflict(first_when, second_when))

        assert evaluate({"a": "x"}, catalog).implied == {"b": ("y",)}

    def test_agreeing_or_multi_select_implications_are_accepted(self) -> None:
        text = _CYCLE_HEADER + """
[[rules]]
id = "same-value-1"
kind = "implies"
when = { a = "x" }
add = { b = ["y"], m = ["p"] }

[[rules]]
id = "same-value-2"
kind = "implies"
when = { a = "x" }
add = { b = ["y"], m = ["q"] }
"""

        outcome = evaluate({"a": "x"}, parse_catalog(text))

        assert dict(outcome.implied) == {"b": ("y",), "m": ("p", "q")}

    def test_a_cycle_is_an_error(self) -> None:
        catalog = parse_catalog(_CYCLE)

        with pytest.raises(CatalogError, match="do not settle"):
            evaluate({"a": "x"}, catalog)

    def test_a_long_chain_still_settles(self) -> None:
        # Overriding a single-select value set earlier in the chain is not a
        # cycle.
        catalog = parse_catalog(_CYCLE.split('[[rules]]\nid = "r4"')[0])

        outcome = evaluate({"a": "x"}, catalog)

        assert dict(outcome.implied) == {"b": ("y", "v"), "a": ("w",)}
