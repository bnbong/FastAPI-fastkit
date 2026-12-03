# --------------------------------------------------------------------------
# Test cases for catalog/i18n.py
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import tomllib
from typing import Any, Dict

import pytest

from fastapi_fastkit.catalog import (
    CatalogError,
    apply_overlay,
    available_languages,
    load_catalog,
    translatable_strings,
)
from fastapi_fastkit.catalog.__main__ import strings_toml

CATALOG = load_catalog()


class TestApplyOverlay:
    def test_overlay_replaces_text_and_falls_back(self) -> None:
        overlay: Dict[str, Any] = {
            "levels": {"hello": {"label": "Bonjour"}},
            "presets": {"single-module": {"summary": "Module FR"}},
            "templates": {"fastapi-sqlmodel": {"description": "SQLModel FR"}},
            "package_managers": {"uv": {"description": "uv FR"}},
            "axes": {
                "database": {
                    "label": "Base de données",
                    "options": {"None": {"label": "Aucune"}},
                },
                "testing": {"options": {"Basic": {"summary": "pytest FR"}}},
            },
            "rules": {
                "fastapi-users-needs-sql": {
                    "message": "SQL requis ({allowed}) ; {selected} choisi."
                }
            },
            "concepts": {"testing": {"title": "Tests"}},
        }

        translated = apply_overlay(CATALOG, overlay, "fr")

        assert translated.lang == "fr"
        assert translated.level("hello").label == "Bonjour"
        assert (
            translated.level("hello").description == CATALOG.level("hello").description
        )
        assert translated.preset("single-module").summary == "Module FR"
        assert translated.template("fastapi-sqlmodel").description == "SQLModel FR"
        assert translated.package_manager("uv").description == "uv FR"
        assert translated.axis("database").label == "Base de données"
        assert translated.axis("database").option("None").label == "Aucune"
        assert translated.axis("database").description == "Database and ORM selection"
        assert translated.axis("testing").option("Basic").summary == "pytest FR"
        assert translated.axis("testing").option("Basic").dev == (
            CATALOG.axis("testing").option("Basic").dev
        )
        assert translated.concept("testing").title == "Tests"
        assert translated.concept("testing").url == CATALOG.concept("testing").url
        assert translated.rule("fastapi-users-needs-sql").message == (
            "SQL requis ({allowed}) ; {selected} choisi."
        )
        # The base catalog is untouched.
        assert CATALOG.level("hello").label == "Hello"

    @pytest.mark.parametrize(
        ("overlay", "message"),
        [
            ({"widgets": {}}, "unknown table 'widgets'"),
            ({"levels": []}, "expected a table"),
            ({"levels": {"expert": {"label": "x"}}}, "unknown id"),
            (
                {"levels": {"hello": {"template": "x"}}},
                "'template' is not translatable",
            ),
            ({"levels": {"hello": {"label": 3}}}, "must be a non-empty string"),
            ({"levels": {"hello": "x"}}, "expected a table"),
            (
                {"axes": {"database": {"options": {"Oracle": {"label": "x"}}}}},
                "unknown option",
            ),
            ({"axes": {"database": {"options": []}}}, "expected a table"),
            (
                {"axes": {"database": {"options": {"None": {"runtime": "x"}}}}},
                "not translatable",
            ),
            # Orphan: the base option has no summary to translate.
            (
                {"axes": {"async_tasks": {"options": {"Celery": {"summary": "x"}}}}},
                "no English text",
            ),
            (
                {"rules": {"fastapi-users-needs-sql": {"message": "SQL {allowed}"}}},
                "placeholders must match",
            ),
            (
                {"rules": {"shared-redis": {"message": "Redis {selected}"}}},
                r"placeholders must match the English message \(none\)",
            ),
            (
                {
                    "rules": {
                        "fastapi-users-needs-sql": {
                            "message": "SQL {allowed:bad}; {selected}"
                        }
                    }
                },
                "cannot be formatted",
            ),
            (
                {
                    "rules": {
                        "fastapi-users-needs-sql": {
                            "message": "SQL {allowed!z}; {selected}"
                        }
                    }
                },
                "cannot be formatted",
            ),
            (
                {
                    "rules": {
                        "fastapi-users-needs-sql": {
                            "message": "SQL {allowed}; {selected:d}"
                        }
                    }
                },
                "cannot be formatted",
            ),
            (
                {"rules": {"shared-redis": {"message": "Redis {"}}},
                "not a valid format string",
            ),
        ],
    )
    def test_invalid_overlay_is_rejected(
        self, overlay: Dict[str, Any], message: str
    ) -> None:
        with pytest.raises(CatalogError, match=message):
            apply_overlay(CATALOG, overlay, "fr")


class TestTranslatableStrings:
    def test_covers_every_text_field(self) -> None:
        strings = translatable_strings(CATALOG)

        assert set(strings) == {
            "levels",
            "presets",
            "templates",
            "package_managers",
            "axes",
            "rules",
            "concepts",
            "guide",
        }
        assert len(strings["levels"]) == len(CATALOG.levels)
        hello = CATALOG.level("hello")
        assert strings["levels"]["hello"] == {
            "label": "Hello",
            "description": hello.description,
            "read_first": hello.read_first,
            "extend": hello.extend,
        }
        assert "extend" not in strings["levels"]["layered"]
        assert strings["guide"] == dict(CATALOG.guide)
        assert set(strings["presets"]) == {preset.id for preset in CATALOG.presets}
        assert set(strings["templates"]) == {t.id for t in CATALOG.templates}
        assert set(strings["package_managers"]) == {
            m.id for m in CATALOG.package_managers
        }
        assert set(strings["concepts"]) == {c.id for c in CATALOG.concepts}
        assert set(strings["axes"]) == {axis.id for axis in CATALOG.axes}
        # Rules without a message (implies, adds) have nothing to translate.
        assert set(strings["rules"]) == {"fastapi-users-needs-sql", "shared-redis"}
        for axis in CATALOG.axes:
            options = strings["axes"][axis.id].get("options", {})
            for option in axis.options:
                texts = options.get(option.id, {})
                assert ("summary" in texts) == (option.summary is not None)
                assert ("guide" in texts) == (option.guide is not None)
                assert ("label" in texts) == option.none

    def test_skeleton_has_the_database_summaries_and_first_steps(self) -> None:
        strings = translatable_strings(CATALOG)

        database = strings["axes"]["database"]["options"]
        assert database["SQLite"] == {
            "summary": "SQLite file through async SQLAlchemy (aiosqlite), no "
            "server needed",
            "guide": CATALOG.axis("database").option("SQLite").guide,
        }
        assert database["None"] == {"label": "None", "summary": "No database"}
        assert strings["concepts"]["first-steps"] == {"title": "First steps"}
        # Preset aliases are ids: nothing to translate.
        assert "minimal" not in strings["presets"]

    def test_skeleton_round_trips_as_an_identity_overlay(self) -> None:
        strings = translatable_strings(CATALOG)

        assert apply_overlay(CATALOG, strings, "en") == CATALOG

    def test_strings_toml_parses_back_to_the_skeleton(self) -> None:
        strings = translatable_strings(CATALOG)

        parsed = tomllib.loads(strings_toml(strings))

        assert parsed == {kind: entries for kind, entries in strings.items() if entries}


def test_every_docs_language_is_available() -> None:
    assert available_languages() == ("en", "ko", "ja", "zh", "es", "fr", "de")
