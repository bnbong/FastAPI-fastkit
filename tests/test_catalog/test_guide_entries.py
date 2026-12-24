# --------------------------------------------------------------------------
# The catalog's next-steps text: ``[guide]``, ``read_first`` / ``extend`` on
# levels and templates, ``guide`` / ``docs`` on options, ``addroute`` on
# templates, and the concept lists stage 4 settled.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from pathlib import Path
from typing import Any, Dict

import pytest

from fastapi_fastkit.catalog import (
    CatalogError,
    apply_overlay,
    catalog_to_dict,
    load_catalog,
    parse_catalog,
)
from fastapi_fastkit.catalog.loader import GUIDE_KEYS
from fastapi_fastkit.core.settings import FastkitConfig

CATALOG = load_catalog()
TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)

#: The twelve concepts the layered and domain templates explain.
LEVEL_CONCEPTS = (
    "first-steps",
    "path-parameters",
    "query-parameters",
    "request-body",
    "response-model",
    "status-codes",
    "handling-errors",
    "dependencies",
    "bigger-applications",
    "settings",
    "cors",
    "testing",
)


def _replace(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


# ------------------------------------------------------------------ bundled


class TestBundledGuide:
    def test_every_guide_key_has_text(self) -> None:
        assert set(CATALOG.guide) == set(GUIDE_KEYS)
        assert CATALOG.guide["services"] == (
            "Start {services}, then set the URL settings in .env to match."
        )

    def test_levels_and_templates_have_read_first(self) -> None:
        for level in CATALOG.levels:
            assert level.read_first
        for template in CATALOG.templates:
            assert template.read_first

    def test_hello_extends_by_imitation_and_never_suggests_addroute(self) -> None:
        assert CATALOG.level("hello").extend == CATALOG.template("fastapi-hello").extend
        assert CATALOG.level("hello").extend.startswith("Add a resource by imitation")
        assert CATALOG.level("layered").extend is None

    def test_addroute_flags(self) -> None:
        flags = {template.id: template.addroute for template in CATALOG.templates}

        assert [name for name, flag in flags.items() if not flag] == [
            "fastapi-hello",
            "fastapi-auth-jwt",
            "fastapi-sqlmodel",
            "fastapi-mcp",
            "fastapi-llm-agent",
            "fastapi-report-worker",
        ]

    def test_offered_options_have_a_guide_and_a_link(self) -> None:
        for axis in CATALOG.axes:
            for option in axis.options:
                if option.none or option.built_in:
                    assert option.guide is None
                    continue
                assert option.guide
                assert option.concepts or (option.docs or "").startswith("https://")

    def test_options_people_can_pick_have_a_summary(self) -> None:
        """The docs tables, the web page and the prompts show no empty cell:
        every offered option has a summary, and so does the ``None`` option
        of a single-choice axis (a multi-choice axis offers no ``None``)."""
        for axis in CATALOG.axes:
            for option in axis.options:
                if option.built_in or (option.none and axis.multi):
                    continue
                assert option.summary, f"{axis.id}: {option.id}"

    def test_dependencies_with_yield_concept(self) -> None:
        concept = CATALOG.concept("dependencies-with-yield")

        assert concept.url == (
            "https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/"
        )


class TestConceptLists:
    def test_hello(self) -> None:
        expected = (
            "first-steps",
            "path-parameters",
            "query-parameters",
            "request-body",
            "response-model",
            "status-codes",
            "handling-errors",
            "testing",
        )
        assert CATALOG.level("hello").concepts == expected
        assert CATALOG.template("fastapi-hello").concepts == expected

    def test_single_file(self) -> None:
        expected = ("first-steps", "settings", "cors", "testing")
        assert CATALOG.level("single-file").concepts == expected
        assert CATALOG.template("fastapi-single-module").concepts == expected

    @pytest.mark.parametrize(
        ("level", "template"),
        [("layered", "fastapi-default"), ("domain", "fastapi-domain-starter")],
    )
    def test_layered_and_domain(self, level: str, template: str) -> None:
        assert CATALOG.level(level).concepts == LEVEL_CONCEPTS
        assert CATALOG.template(template).concepts == LEVEL_CONCEPTS
        assert "lifespan" not in CATALOG.level(level).concepts

    def test_production_is_domain_plus_its_bundle(self) -> None:
        production = CATALOG.level("production")
        bundle_concepts = set()
        for axis_id, value in production.bundle.items():
            values = value if isinstance(value, tuple) else (value,)
            for option_id in values:
                bundle_concepts |= set(CATALOG.axis(axis_id).option(option_id).concepts)

        assert production.concepts[: len(LEVEL_CONCEPTS)] == LEVEL_CONCEPTS
        # The SQL-backed /items router adds the async concept.
        assert set(production.concepts) == set(LEVEL_CONCEPTS) | bundle_concepts | {
            "async"
        }

    def test_example_templates_have_no_concepts_yet(self) -> None:
        for template in CATALOG.templates:
            if template.kind == "example":
                assert template.concepts == ()

    def test_database_option_concepts(self) -> None:
        database = CATALOG.axis("database")
        for option_id in ("PostgreSQL", "MySQL", "SQLite"):
            assert database.option(option_id).concepts == (
                "sql-databases",
                "dependencies-with-yield",
                "lifespan",
            )
        for option_id in ("MongoDB", "Redis"):
            assert database.option(option_id).concepts == ("lifespan",)


def _template_of(entry_id: str) -> str:
    """The template directory of a level or template id."""
    try:
        level = CATALOG.level(entry_id)
    except KeyError:
        return entry_id
    if level.template is not None:
        return level.template
    assert level.preset is not None
    return CATALOG.preset(level.preset).template


def _read_first_entries() -> list[tuple[str, str]]:
    entries = [(level.id, level.read_first) for level in CATALOG.levels]
    entries += [(template.id, template.read_first) for template in CATALOG.templates]
    return entries


@pytest.mark.parametrize(("entry", "text"), _read_first_entries())
def test_every_named_path_exists_in_the_template(entry: str, text: str) -> None:
    """Paths in backticks (``src/...``, ``main.py``, ``.../``) exist."""
    template_dir = TEMPLATE_ROOT / _template_of(entry)
    paths = [
        name for name in re.findall(r"`([^`]+)`", text) if name.endswith((".py", "/"))
    ]
    folder = None
    assert paths
    for name in paths:
        if "/" not in name and folder is not None:
            # ``router.py`` after ``src/app/domains/items/``: inside it.
            name = f"{folder}{name}"
        if name.endswith("/"):
            folder = name
            assert (template_dir / name).is_dir(), (entry, name)
        else:
            assert (template_dir / f"{name}-tpl").is_file(), (entry, name)


# ------------------------------------------------------------------- loader


class TestLoaderValidation:
    def test_minimal_catalog_reads_the_new_fields(
        self, minimal_catalog_text: str
    ) -> None:
        catalog = parse_catalog(minimal_catalog_text)

        assert catalog.level("hello").read_first == "Read `main.py`."
        assert catalog.level("hello").extend == "Copy an endpoint."
        assert catalog.level("prod").extend is None
        assert catalog.template("fastapi-hello").addroute is False
        assert catalog.template("fastapi-default").addroute is True
        assert catalog.axis("database").option("SQLite").docs == "https://sqlite.org/"
        assert catalog.axis("testing").option("Basic").guide == "Basic guide."
        assert catalog.axis("utilities").option("CORS").guide is None
        assert catalog.guide["services"] == "services text {services}"

    @pytest.mark.parametrize(
        ("old", "new", "message"),
        [
            (
                'description = "Production level"\nread_first = "Read `src/main.py`."\n',
                'description = "Production level"\n',
                r"levels\[1\] \('prod'\): missing required key 'read_first'",
            ),
            (
                'description = "Default"\nread_first = "Read `src/main.py`."\n',
                'description = "Default"\n',
                r"\('fastapi-default'\): missing required key 'read_first'",
            ),
            (
                '  guide = "Limits guide."\n',
                "",
                r"option 'Limits': missing required key 'guide'",
            ),
            (
                '  docs = "https://limits.readthedocs.io/"\n',
                "",
                "option 'Limits': an option without concepts needs a 'docs' URL",
            ),
            (
                '  docs = "https://limits.readthedocs.io/"\n',
                '  docs = "http://limits.readthedocs.io/"\n',
                "option 'Limits': 'docs' must start with https://",
            ),
            (
                '  id = "CORS"\n  built_in = true\n',
                '  id = "CORS"\n  built_in = true\n  guide = "x"\n',
                "option 'CORS': a none or built_in option takes no 'guide'",
            ),
            (
                "addroute = false\n",
                'addroute = "no"\n',
                "'addroute' must be true or false",
            ),
            (
                'open = "open text"\n',
                "",
                r"catalog.guide: missing required key 'open'",
            ),
            (
                'open = "open text"\n',
                'open = "open text"\ncolour = "red"\n',
                r"catalog.guide: unknown key 'colour'",
            ),
            (
                'open = "open text"\n',
                'open = "open {folder}"\n',
                r"catalog.guide.open: unknown placeholder\(s\) folder \(allowed: none\)",
            ),
            (
                'services = "services text {services}"\n',
                'services = "services text {services} {where}"\n',
                r"unknown placeholder\(s\) where \(allowed: services\)",
            ),
            (
                'services = "services text {services}"\n',
                'services = "services text {services:>4}"\n',
                "placeholder '{services}' is not a plain name",
            ),
            (
                'services = "services text {services}"\n',
                'services = "services text {0}"\n',
                r"placeholder '\{0\}' is not a plain name",
            ),
            (
                'services = "services text {services}"\n',
                'services = "services text {"\n',
                "not a valid format string",
            ),
            ('open = "open text"\n', "open = 3\n", "'open' must be a non-empty string"),
        ],
    )
    def test_invalid_entries_are_rejected(
        self, minimal_catalog_text: str, old: str, new: str, message: str
    ) -> None:
        text = _replace(minimal_catalog_text, old, new)

        with pytest.raises(CatalogError, match=message):
            parse_catalog(text)

    def test_the_guide_table_is_required(self, minimal_catalog_text: str) -> None:
        text = minimal_catalog_text.split("[guide]")[0]

        with pytest.raises(CatalogError, match="missing required key 'guide'"):
            parse_catalog(text)

    def test_internal_templates_may_leave_out_read_first(
        self, minimal_catalog_text: str
    ) -> None:
        text = _replace(
            minimal_catalog_text,
            'kind = "level"\ndescription = "Default"\nread_first = "Read `src/main.py`."\n',
            'kind = "internal"\ndescription = "Default"\n',
        )

        assert parse_catalog(text).template("fastapi-default").read_first == ""

    def test_internal_templates_may_set_read_first(
        self, minimal_catalog_text: str
    ) -> None:
        text = _replace(
            minimal_catalog_text,
            'kind = "level"\ndescription = "Default"\n',
            'kind = "internal"\ndescription = "Default"\n',
        )

        template = parse_catalog(text).template("fastapi-default")
        assert template.read_first == "Read `src/main.py`."


# ------------------------------------------------------------- export, i18n


class TestExport:
    def test_new_fields_are_exported(self) -> None:
        data = catalog_to_dict(CATALOG)

        hello = next(level for level in data["levels"] if level["id"] == "hello")
        assert hello["read_first"] == CATALOG.level("hello").read_first
        assert hello["extend"] == CATALOG.level("hello").extend
        sqlmodel = next(t for t in data["templates"] if t["id"] == "fastapi-sqlmodel")
        assert sqlmodel["addroute"] is False
        assert sqlmodel["extend"] is None
        assert sqlmodel["read_first"].startswith("Read `src/app/main.py`")
        database = data["axes"][0]["options"]
        assert database[0]["guide"].startswith("Async SQLAlchemy engine")
        assert database[0]["docs"] is None
        assert database[2]["docs"] == "https://pymongo.readthedocs.io/en/stable/"
        assert data["guide"] == dict(CATALOG.guide)


class TestGuideOverlay:
    def test_guide_texts_are_translated(self) -> None:
        overlay: Dict[str, Any] = {
            "guide": {
                "open": "Aller dans le dossier du projet.",
                "services": "Démarrer {services}.",
            },
            "levels": {"hello": {"read_first": "Lire `main.py`.", "extend": "Copier."}},
            "templates": {"fastapi-mcp": {"read_first": "Lire `src/main.py`."}},
            "axes": {"database": {"options": {"SQLite": {"guide": "SQLite FR"}}}},
        }

        translated = apply_overlay(CATALOG, overlay, "fr")

        assert translated.guide["open"] == "Aller dans le dossier du projet."
        assert translated.guide["services"] == "Démarrer {services}."
        assert translated.guide["run"] == CATALOG.guide["run"]
        assert translated.level("hello").read_first == "Lire `main.py`."
        assert translated.level("hello").extend == "Copier."
        assert translated.template("fastapi-mcp").read_first == "Lire `src/main.py`."
        assert translated.axis("database").option("SQLite").guide == "SQLite FR"
        assert CATALOG.guide["open"] == "Go to the project folder."

    @pytest.mark.parametrize(
        ("overlay", "message"),
        [
            ({"guide": []}, "i18n/fr.guide: expected a table"),
            ({"guide": {"colour": "x"}}, r"i18n/fr.guide.colour: unknown key"),
            ({"guide": {"open": ""}}, "must be a non-empty string"),
            ({"guide": {"open": 3}}, "must be a non-empty string"),
            (
                {"guide": {"services": "Démarrer."}},
                r"placeholders must match the English text \(services\)",
            ),
            ({"guide": {"open": "Aller {services}"}}, "unknown placeholder"),
            # The base level has no extend text to translate.
            ({"levels": {"layered": {"extend": "x"}}}, "no English text"),
            (
                {"axes": {"utilities": {"options": {"CORS": {"guide": "x"}}}}},
                "no English text",
            ),
        ],
    )
    def test_invalid_guide_overlay_is_rejected(
        self, overlay: Dict[str, Any], message: str
    ) -> None:
        with pytest.raises(CatalogError, match=message):
            apply_overlay(CATALOG, overlay, "fr")


def test_strings_toml_renders_the_flat_guide_table() -> None:
    import tomllib

    from fastapi_fastkit.catalog.__main__ import strings_toml

    text = strings_toml({"guide": {"open": "Go."}, "concepts": {}})

    assert tomllib.loads(text) == {"guide": {"open": "Go."}}
    assert strings_toml({"guide": {}}) == ""


@pytest.mark.parametrize(
    ("axis", "option", "docs"),
    [
        (
            "monitoring",
            "Prometheus",
            "https://github.com/trallnag/prometheus-fastapi-instrumentator",
        ),
        ("migrations", "Alembic", "https://alembic.sqlalchemy.org/en/latest/"),
    ],
)
def test_options_without_a_concept_comment_link_their_docs(
    axis: str, option: str, docs: str
) -> None:
    """No generated file carries a concept comment for them (Alembic also
    works without a SQL database), so the README links their own docs."""
    entry = CATALOG.axis(axis).option(option)

    assert entry.concepts == ()
    assert entry.docs == docs
