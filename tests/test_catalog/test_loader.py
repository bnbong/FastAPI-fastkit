# --------------------------------------------------------------------------
# Test cases for catalog/loader.py and catalog/model.py
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from importlib.resources import files
from pathlib import Path

import pytest

from fastapi_fastkit.catalog import (
    LANGUAGES,
    CatalogError,
    canonical_name,
    load_catalog,
)
from fastapi_fastkit.catalog import loader as loader_module
from fastapi_fastkit.catalog import parse_catalog, requirement_name


def _replace(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


class TestBundledCatalog:
    def test_bundled_catalog_loads(self) -> None:
        catalog = load_catalog()

        assert catalog.schema_version == 1
        assert catalog.lang == "en"
        assert catalog.defaults.level == "hello"
        assert catalog.defaults.package_manager == "uv"
        assert [axis.id for axis in catalog.feature_axes()][0] == "database"
        assert catalog.axes[-1].id == "deployment"

    def test_catalog_is_a_packaged_resource(self) -> None:
        root = files("fastapi_fastkit.catalog")

        assert root.joinpath("catalog.toml").is_file()
        assert root.joinpath("i18n").is_dir()

    def test_load_is_cached(self) -> None:
        assert load_catalog() is load_catalog("en")

    def test_unknown_language_is_rejected(self) -> None:
        with pytest.raises(CatalogError, match="Unknown catalog language 'xx'"):
            load_catalog("xx")

    def test_language_without_overlay_falls_back_to_english(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setattr(
            loader_module, "_overlay_file", lambda lang: tmp_path / f"{lang}.toml"
        )
        loader_module._load.cache_clear()
        try:
            catalog = load_catalog("ko")
        finally:
            loader_module._load.cache_clear()

        assert catalog.lang == "ko"
        assert catalog.axis("database").label == "Database"

    def test_every_docs_language_is_accepted(self) -> None:
        for lang in LANGUAGES:
            assert load_catalog(lang).lang == lang

    def test_lookups(self) -> None:
        catalog = load_catalog()

        assert catalog.level("hello").template == "fastapi-hello"
        assert catalog.preset("domain-starter").template == "fastapi-domain-starter"
        assert catalog.template("fastapi-sqlmodel").kind == "example"
        assert catalog.concept("testing").url.endswith("/tutorial/testing/")
        assert catalog.package_manager("pip").dependency_file == "requirements.txt"
        assert catalog.rule("shared-redis").kind == "note"
        with pytest.raises(KeyError, match="Unknown level 'nope'"):
            catalog.level("nope")

    def test_axis_helpers(self) -> None:
        utilities = load_catalog().axis("utilities")

        assert utilities.choice_ids[-1] == "None"
        assert [option.id for option in utilities.offered] == [
            "Rate-Limiting",
            "WebSocket",
        ]
        assert utilities.option("CORS").built_in
        with pytest.raises(KeyError, match="no option 'Nope'"):
            utilities.option("Nope")

    def test_option_packages_are_runtime_then_dev(self) -> None:
        sqlite = load_catalog().axis("database").option("SQLite")
        basic = load_catalog().axis("testing").option("Basic")

        assert sqlite.packages == ("sqlalchemy[asyncio]", "aiosqlite")
        assert sqlite.label == "SQLite"
        assert basic.runtime == ()
        assert basic.packages == basic.dev

    def test_dev_only_and_known_names(self) -> None:
        catalog = load_catalog()

        assert "pytest" in catalog.dev_only_names()
        assert "ruff" in catalog.dev_only_names()
        # Listed as runtime somewhere, so never dev-only.
        assert "httpx2" not in catalog.dev_only_names()
        assert "aiosqlite" not in catalog.dev_only_names()
        assert {"fastapi", "sqlalchemy", "pytest", "aiosqlite"} <= catalog.known_names()

    def test_production_level_bundle(self) -> None:
        bundle = load_catalog().level("production").bundle

        assert bundle["database"] == "PostgreSQL"
        assert bundle["deployment"] == ("Docker", "docker-compose")


class TestNames:
    @pytest.mark.parametrize(
        ("requirement", "name"),
        [
            ("sqlalchemy[asyncio]>=2", "sqlalchemy"),
            ("httpx~=0.27", "httpx"),
            ("Foo_Bar.baz", "foo-bar-baz"),
            ("  pytest ; python_version>'3'", "pytest"),
            ("-r requirements.txt", "-r requirements-txt"),
        ],
    )
    def test_requirement_name(self, requirement: str, name: str) -> None:
        assert requirement_name(requirement) == name

    def test_canonical_name(self) -> None:
        assert canonical_name("Pytest__Cov") == "pytest-cov"


class TestParseCatalog:
    def test_minimal_catalog_parses(self, minimal_catalog_text: str) -> None:
        catalog = parse_catalog(minimal_catalog_text, lang="de")

        assert catalog.lang == "de"
        assert catalog.level("prod").bundle["deployment"] == ("compose",)
        assert catalog.rule("tests-on-sqlite").when["testing"] == ("*",)

    @pytest.mark.parametrize(
        ("old", "new", "message"),
        [
            # duplicate ids
            (
                'id = "Mongo"\n',
                'id = "SQLite"\n',
                "duplicate id 'SQLite'",
            ),
            (
                'id = "fastapi-default"\nkind',
                'id = "fastapi-hello"\nkind',
                "duplicate id 'fastapi-hello'",
            ),
            # unknown keys
            ("schema_version = 1\n", 'schema_version = 1\ncolour = "red"\n', "colour"),
            ('  id = "Limits"\n', '  id = "Limits"\n  colour = "red"\n', "colour"),
            # missing / misplaced none option
            (
                '  [[axes.options]]\n  id = "None"\n  none = true\n  summary = "No auth"\n',
                "",
                "exactly one option with none = true",
            ),
            (
                'id = "Mongo"\n  runtime = ["pymongo"]\n',
                'id = "Mongo"\n  none = true\n',
                "exactly one option with none = true",
            ),
            # bad default
            (
                'default = "Basic"',
                'default = "Advanced"',
                "default 'Advanced' is not an option",
            ),
            # both template and preset
            (
                'template = "fastapi-hello"\nasks_database = false',
                'template = "fastapi-hello"\npreset = "layered"\nasks_database = false',
                "exactly one of 'template' and 'preset'",
            ),
            # unknown references
            (
                'template = "fastapi-hello"\nasks_database',
                'template = "fastapi-nope"\nasks_database',
                "unknown template 'fastapi-nope'",
            ),
            (
                'preset = "layered"\nasks_database = true',
                'preset = "classic"\nasks_database = true',
                "unknown preset 'classic'",
            ),
            (
                'template = "fastapi-default"\nsummary',
                'template = "fastapi-gone"\nsummary',
                "unknown template 'fastapi-gone'",
            ),
            (
                'concepts = ["testing"]\n\n[[levels]]',
                'concepts = ["routing"]\n\n[[levels]]',
                "unknown concept 'routing'",
            ),
            (
                'when = { auth = "Users" }',
                'when = { authn = "Users" }',
                "unknown axis 'authn'",
            ),
            (
                'when = { auth = "Users" }',
                'when = { auth = "Admins" }',
                "unknown option 'Admins'",
            ),
            (
                'level = "hello"\npreset',
                'level = "nope"\npreset',
                "unknown level 'nope'",
            ),
            (
                'preset = "layered"\npackage_manager',
                'preset = "nope"\npackage_manager',
                "unknown preset 'nope'",
            ),
            (
                'package_manager = "pip"',
                'package_manager = "npm"',
                "unknown package manager 'npm'",
            ),
            # bundle violating a rule
            (
                'database = "SQLite"\nauth',
                'database = "Mongo"\nauth',
                "bundle violates a rule: Users needs SQLite, but database 'Mongo'",
            ),
            (
                "Users needs {allowed}, but {selected} is selected.",
                "Users needs {allowed}, but {chosen} is selected.",
                "rule 'users-need-sql'.message: cannot be formatted",
            ),
            (
                "Users needs {allowed}, but {selected} is selected.",
                "Users needs {allowed:bad}, but {selected} is selected.",
                "rule 'users-need-sql'.message: cannot be formatted",
            ),
            (
                "Users needs {allowed}, but {selected} is selected.",
                "Users needs {0}, but {selected} is selected.",
                "rule 'users-need-sql'.message: cannot be formatted",
            ),
            # non-FastAPI concept URL
            (
                "https://fastapi.tiangolo.com/tutorial/testing/",
                "https://example.com/testing/",
                "url must start with https://fastapi.tiangolo.com/",
            ),
        ],
    )
    def test_invalid_catalog_is_rejected(
        self, minimal_catalog_text: str, old: str, new: str, message: str
    ) -> None:
        text = _replace(minimal_catalog_text, old, new)

        with pytest.raises(CatalogError, match=message.replace("(", r"\(")):
            parse_catalog(text)

    @pytest.mark.parametrize(
        ("old", "new", "message"),
        [
            ("schema_version = 1", "schema_version = 2", "unsupported schema_version"),
            ("schema_version = 1", 'schema_version = "1"', "must be an integer"),
            ('section = "deployment"', 'section = "infra"', "'section' must be one of"),
            (
                'kind = "level"\ndescription = "Hello"',
                'kind = "demo"\ndescription = "Hello"',
                "'kind' must be one of",
            ),
            ('kind = "note"', 'kind = "warning"', "'kind' must be one of"),
            (
                'multi = false\ndefault = "Basic"',
                'multi = "no"\ndefault = "Basic"',
                "must be true or false",
            ),
            ('title = "Testing"', 'title = ""', "must be a non-empty string"),
            ('title = "Testing"', "title = 3", "must be a non-empty string"),
            ('  summary = "Users"', '  summary = ""', "must be a non-empty string"),
            ('runtime = ["limits"]', 'runtime = "limits"', "must be a list of strings"),
            (
                '[defaults]\nlevel = "hello"',
                'defaults = 3\n[unused]\nlevel = "hello"',
                "expected a table",
            ),
            (
                '  id = "CORS"\n  built_in = true',
                '  id = "CORS"\n  built_in = true',
                "",
            ),
            (
                '  id = "Users"\n',
                '  id = "Users"\n  built_in = true\n',
                "built_in on a single-select axis",
            ),
            (
                '  id = "None"\n  none = true\n  summary = "No auth"',
                '  id = "None"\n  none = true\n  runtime = ["x"]',
                "cannot add packages",
            ),
            (
                "[levels.bundle]\n",
                '[levels.bundle]\ntesting = ["Basic"]\n',
                "must be a single value",
            ),
            ('deployment = ["compose"]', 'deployment = "compose"', "must be a list"),
            (
                'deployment = ["compose"]',
                'deployment = ["swarm"]',
                "unknown option 'swarm'",
            ),
            (
                'deployment = ["compose"]',
                "deployment = 3",
                "must be a string or a list of strings",
            ),
            (
                "[levels.bundle]\n",
                '[levels.bundle]\ncloud = "aws"\n',
                "unknown axis 'cloud'",
            ),
            (
                'template = "fastapi-hello"\nasks_database = false\nconcepts = ["testing"]',
                'template = "fastapi-hello"\nasks_database = false\nconcepts = ["testing"]\nbundle = { database = "SQLite" }',
                "a bundle needs a preset",
            ),
            ('when = { auth = "Users" }', "when = {}", "needs at least one condition"),
            (
                'when = { auth = "Users" }',
                "when = { auth = [] }",
                "non-empty list of strings",
            ),
            (
                'when = { testing = "*", database',
                'when = { testing = ["*", "Basic"], database',
                "cannot be combined",
            ),
            (
                'message = "Users needs {allowed}, but {selected} is selected."',
                "",
                "kind 'requires' needs 'require' and 'message'",
            ),
            (
                'add = { deployment = ["Docker"] }',
                'message = "x"',
                "does not take message",
            ),
            (
                'add = { deployment = ["Docker"] }',
                "runtime = []",
                "kind 'implies' needs 'add'",
            ),
            (
                'dev = ["aiosqlite"]\nruntime = ["mongomock"]',
                "",
                "kind 'adds' needs 'runtime' or 'dev'",
            ),
            ('message = "Limits are per process."', "", "kind 'note' needs 'message'"),
            (
                'add = { deployment = ["Docker"] }',
                'add = { database = ["SQLite", "Mongo"] }',
                "a single-select axis takes one value",
            ),
            (
                'require = { database = ["SQLite"] }',
                'require = { database = ["*"] }',
                "unknown option '*'",
            ),
            ("[[presets]]", "[[presets]\n", "invalid TOML"),
        ],
    )
    def test_schema_errors(
        self, minimal_catalog_text: str, old: str, new: str, message: str
    ) -> None:
        text = _replace(minimal_catalog_text, old, new)
        if not message:
            parse_catalog(text)
            return

        with pytest.raises(CatalogError, match=message.replace("(", r"\(")):
            parse_catalog(text)

    def test_none_option_must_be_last(self, minimal_catalog_text: str) -> None:
        text = _replace(
            minimal_catalog_text,
            '  id = "None"\n  none = true\n  summary = "No auth"',
            '  id = "None"\n  summary = "No auth"',
        )
        text = _replace(text, '  id = "Users"\n', '  id = "Users"\n  none = true\n')

        with pytest.raises(
            CatalogError, match="the none = true option must be the last"
        ):
            parse_catalog(text)

    def test_missing_required_key(self, minimal_catalog_text: str) -> None:
        text = _replace(minimal_catalog_text, 'executable = "pip"\n', "")

        with pytest.raises(
            CatalogError,
            match=r"package_managers\[0\] \('pip'\): missing required key 'executable'",
        ):
            parse_catalog(text)

    def test_array_of_tables_is_required(self, minimal_catalog_text: str) -> None:
        text = _replace(
            minimal_catalog_text,
            '[[presets]]\nid = "layered"\ntemplate = "fastapi-default"\nsummary = "Layered"\n',
            "",
        )
        text = _replace(
            text, "schema_version = 1\n", "schema_version = 1\npresets = 3\n"
        )

        with pytest.raises(CatalogError, match="'presets' must be an array of tables"):
            parse_catalog(text)

    def test_error_names_the_entry(self, minimal_catalog_text: str) -> None:
        text = _replace(
            minimal_catalog_text, 'id = "Mongo"\n', 'id = "Mongo"\n  oops = 1\n'
        )

        with pytest.raises(CatalogError, match=r"\('database'\).*\('Mongo'\)"):
            parse_catalog(text)


class TestLanguages:
    def test_every_docs_language_ships_an_overlay(self) -> None:
        assert loader_module.available_languages() == LANGUAGES

    def test_invalid_overlay_toml_is_reported(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        overlay = tmp_path / "fr.toml"
        overlay.write_text("[levels\n", encoding="utf-8")
        monkeypatch.setattr(loader_module, "_overlay_file", lambda lang: overlay)
        loader_module._load.cache_clear()
        try:
            with pytest.raises(CatalogError, match="i18n/fr.toml: invalid TOML"):
                loader_module.load_catalog("fr")
        finally:
            loader_module._load.cache_clear()

    def test_overlay_file_is_applied(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        overlay = tmp_path / "fr.toml"
        overlay.write_text(
            '[axes."database"]\nlabel = "Base de données"\n', encoding="utf-8"
        )
        monkeypatch.setattr(loader_module, "_overlay_file", lambda lang: overlay)
        loader_module._load.cache_clear()
        try:
            catalog = loader_module.load_catalog("fr")
            assert catalog.lang == "fr"
            assert catalog.axis("database").label == "Base de données"
            assert catalog.axis("testing").label == "Testing"
            assert loader_module.available_languages() == LANGUAGES
        finally:
            loader_module._load.cache_clear()


class TestPresetAliases:
    """``[preset_aliases]``: retired preset ids that name a current preset."""

    def test_bundled_alias(self) -> None:
        catalog = load_catalog()

        assert dict(catalog.preset_aliases) == {"minimal": "single-module"}
        assert catalog.resolve_preset("minimal") is catalog.preset("single-module")
        assert catalog.resolve_preset("domain-starter") is catalog.preset(
            "domain-starter"
        )
        assert "minimal" not in {preset.id for preset in catalog.presets}
        with pytest.raises(KeyError, match="Unknown preset 'huge'"):
            catalog.resolve_preset("huge")

    def test_the_table_is_optional(self, minimal_catalog_text: str) -> None:
        assert dict(parse_catalog(minimal_catalog_text).preset_aliases) == {}

    def test_alias_is_parsed(self, minimal_catalog_text: str) -> None:
        catalog = parse_catalog(
            minimal_catalog_text + '\n[preset_aliases]\nold = "layered"\n'
        )

        assert catalog.resolve_preset("old").id == "layered"

    @pytest.mark.parametrize(
        ("table", "message"),
        [
            ('layered = "layered"', "'layered' is a preset id, not an alias"),
            ('old = "huge"', "catalog.preset_aliases.old: unknown preset 'huge'"),
            ("old = 1", "catalog.preset_aliases.old: must be a non-empty string"),
            ('old = ""', "catalog.preset_aliases.old: must be a non-empty string"),
            ('old = ["layered"]', "must be a non-empty string"),
        ],
    )
    def test_invalid_alias_is_rejected(
        self, minimal_catalog_text: str, table: str, message: str
    ) -> None:
        with pytest.raises(CatalogError, match=message):
            parse_catalog(f"{minimal_catalog_text}\n[preset_aliases]\n{table}\n")

    def test_alias_table_must_be_a_table(self, minimal_catalog_text: str) -> None:
        text = _replace(
            minimal_catalog_text,
            "schema_version = 1\n",
            'schema_version = 1\npreset_aliases = "minimal"\n',
        )

        with pytest.raises(CatalogError, match="preset_aliases: expected a table"):
            parse_catalog(text)


class TestStageThreeEntries:
    def test_database_options_have_summaries(self) -> None:
        database = load_catalog().axis("database")

        assert {option.id: option.summary for option in database.options} == {
            "PostgreSQL": "PostgreSQL through async SQLAlchemy (asyncpg)",
            "MySQL": "MySQL through async SQLAlchemy (aiomysql)",
            "MongoDB": "MongoDB through PyMongo's async client",
            "Redis": "Redis as a key-value store (redis-py asyncio client)",
            "SQLite": (
                "SQLite file through async SQLAlchemy (aiosqlite), no server needed"
            ),
            "None": "No database",
        }

    def test_first_steps_concept_belongs_to_hello(self) -> None:
        catalog = load_catalog()

        concept = catalog.concept("first-steps")
        assert concept.title == "First steps"
        assert concept.url == "https://fastapi.tiangolo.com/tutorial/first-steps/"
        assert "first-steps" in catalog.level("hello").concepts
        assert "first-steps" in catalog.template("fastapi-hello").concepts

    def test_fastapi_empty_is_gone(self) -> None:
        catalog = load_catalog()

        assert "fastapi-empty" not in {template.id for template in catalog.templates}
        assert [preset.id for preset in catalog.presets] == [
            "single-module",
            "classic-layered",
            "domain-starter",
        ]
