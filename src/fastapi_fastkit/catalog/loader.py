# --------------------------------------------------------------------------
# Read, validate and cache ``catalog.toml``.
#
# Resources are read through ``importlib.resources`` only (no ``__file__``,
# no ``os.path``), so the catalog loads from a wheel, a zip and Pyodide's
# in-memory file system alike. Every validation failure raises
# ``CatalogError`` naming the offending entry.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import string
import tomllib
from dataclasses import replace
from functools import lru_cache
from importlib.resources import files
from importlib.resources.abc import Traversable
from types import MappingProxyType
from typing import Any, Mapping

from .model import (
    Axis,
    Catalog,
    CatalogError,
    Concept,
    Defaults,
    Level,
    Option,
    PackageManager,
    Preset,
    Rule,
    SelectionValue,
    Template,
)
from .rules import WILDCARD, check_implications, check_message, evaluate

#: Languages the docs site is published in; ``load_catalog`` accepts these.
LANGUAGES: tuple[str, ...] = ("en", "ko", "ja", "zh", "es", "fr", "de")

#: The only schema version this loader understands.
SCHEMA_VERSION = 1

#: Prefix every concept URL must start with (official FastAPI docs).
CONCEPT_URL_PREFIX = "https://fastapi.tiangolo.com/"

#: Prefix of an option's ``docs`` URL.
DOCS_URL_PREFIX = "https://"

#: Keys of the ``[guide]`` table and the placeholders each one may use.
GUIDE_KEYS: Mapping[str, frozenset[str]] = MappingProxyType(
    {
        key: frozenset(placeholders)
        for key, placeholders in {
            "next_steps": (),
            "open": (),
            "install": (),
            "install_pip": (),
            "install_into_venv": (),
            "activate": (),
            "env": (),
            "env_written": (),
            "env_kept": (),
            "services": ("services",),
            # How ``{services}`` lists several names: "A, B and C".
            "list_separator": (),
            "list_and": ("items", "last"),
            "migrate": (),
            "worker": (),
            "run": (),
            "run_readme_alternative": (),
            "run_compose": (),
            "test": (),
            "extend_classic": (),
            "extend_domain": (),
            "needs_fastkit": (),
            "next_level": (),
            "items_sql": (),
            "items_memory": (),
            "items_file": (),
            "tables_alembic": (),
            "tables_startup": (),
            "compose_urls": (),
            "compose_migrate": (),
            "compose_sqlite": (),
            "compose_environment": (),
            "read_single_file_split": (),
            "read_layered_sql_items": (),
            "single_file_split": (),
            "files": (),
            "settings": (),
            "learn_more": (),
            "selected_features": (),
            "same_in_readme": (),
        }.items()
    }
)

_PACKAGE = "fastapi_fastkit.catalog"
_CATALOG_FILE = "catalog.toml"
_I18N_DIR = "i18n"

_TOP_LEVEL_KEYS = frozenset(
    {
        "schema_version",
        "defaults",
        "concepts",
        "levels",
        "presets",
        "preset_aliases",
        "templates",
        "package_managers",
        "axes",
        "rules",
        "guide",
    }
)
_RULE_KINDS = ("requires", "implies", "adds", "note")
_TEMPLATE_KINDS = ("level", "example", "internal")
_AXIS_SECTIONS = ("features", "deployment")


def resource_root() -> Traversable:
    """The catalog package directory as an ``importlib.resources`` traversable."""
    return files(_PACKAGE)


class _Table:
    """Typed access to one TOML table, tracking the keys that were read."""

    def __init__(self, data: Any, where: str) -> None:
        if not isinstance(data, dict):
            raise CatalogError(f"{where}: expected a table")
        self.data: dict[str, Any] = data
        self.where = where
        self._seen: set[str] = set()

    def _get(self, key: str, required: bool) -> Any:
        self._seen.add(key)
        if key not in self.data:
            if required:
                raise CatalogError(f"{self.where}: missing required key '{key}'")
            return None
        return self.data[key]

    def string(self, key: str) -> str:
        value = self._get(key, True)
        if not isinstance(value, str) or not value:
            raise CatalogError(f"{self.where}: '{key}' must be a non-empty string")
        return value

    def optional_string(self, key: str) -> str | None:
        value = self._get(key, False)
        if value is None:
            return None
        if not isinstance(value, str) or not value:
            raise CatalogError(f"{self.where}: '{key}' must be a non-empty string")
        return value

    def boolean(self, key: str, default: bool | None = None) -> bool:
        value = self._get(key, default is None)
        if value is None:
            assert default is not None
            return default
        if not isinstance(value, bool):
            raise CatalogError(f"{self.where}: '{key}' must be true or false")
        return value

    def integer(self, key: str) -> int:
        value = self._get(key, True)
        if not isinstance(value, int) or isinstance(value, bool):
            raise CatalogError(f"{self.where}: '{key}' must be an integer")
        return value

    def strings(self, key: str) -> tuple[str, ...]:
        value = self._get(key, False)
        if value is None:
            return ()
        if not isinstance(value, list) or not all(
            isinstance(item, str) and item for item in value
        ):
            raise CatalogError(f"{self.where}: '{key}' must be a list of strings")
        return tuple(value)

    def table(self, key: str, required: bool = False) -> "_Table | None":
        value = self._get(key, required)
        if value is None:
            return None
        return _Table(value, f"{self.where}.{key}")

    def tables(self, key: str) -> list["_Table"]:
        value = self._get(key, True)
        if not isinstance(value, list):
            raise CatalogError(f"{self.where}: '{key}' must be an array of tables")
        return [
            _Table(item, f"{self.where}.{key}[{index}]")
            for index, item in enumerate(value)
        ]

    def finish(self) -> None:
        unknown = sorted(set(self.data) - self._seen)
        if unknown:
            raise CatalogError(f"{self.where}: unknown key(s) {', '.join(unknown)}")


def _value_list(value: Any, where: str) -> tuple[str, ...]:
    """A ``when`` / ``require`` / ``add`` value: a string or a list of strings."""
    if isinstance(value, str) and value:
        return (value,)
    if (
        isinstance(value, list)
        and value
        and all(isinstance(item, str) and item for item in value)
    ):
        return tuple(value)
    raise CatalogError(f"{where}: must be a string or a non-empty list of strings")


def _value_map(table: "_Table | None") -> Mapping[str, tuple[str, ...]]:
    if table is None:
        return MappingProxyType({})
    result = {
        key: _value_list(value, f"{table.where}.{key}")
        for key, value in table.data.items()
    }
    return MappingProxyType(result)


def _unique(ids: list[str], where: str) -> None:
    seen: set[str] = set()
    for item_id in ids:
        if item_id in seen:
            raise CatalogError(f"{where}: duplicate id '{item_id}'")
        seen.add(item_id)


def _with_id(table: _Table) -> str:
    """Read ``id`` and name the entry after it in later messages."""
    item_id = table.string("id")
    table.where = f"{table.where} ('{item_id}')"
    return item_id


def _build_option(table: _Table) -> Option:
    option_id = _with_id(table)
    option = Option(
        id=option_id,
        label=table.optional_string("label") or option_id,
        summary=table.optional_string("summary"),
        runtime=table.strings("runtime"),
        dev=table.strings("dev"),
        tags=table.strings("tags"),
        concepts=table.strings("concepts"),
        none=table.boolean("none", False),
        built_in=table.boolean("built_in", False),
        guide=table.optional_string("guide"),
        docs=table.optional_string("docs"),
    )
    table.finish()
    return option


def _check_option_guide(option: Option, where: str) -> None:
    """``guide`` on every offered option (none on ``none`` / ``built_in``
    ones), and a ``docs`` URL where no concept gives the link."""
    if option.none or option.built_in:
        if option.guide is not None:
            raise CatalogError(f"{where}: a none or built_in option takes no 'guide'")
    elif option.guide is None:
        raise CatalogError(f"{where}: missing required key 'guide'")
    if option.docs is not None and not option.docs.startswith(DOCS_URL_PREFIX):
        raise CatalogError(f"{where}: 'docs' must start with {DOCS_URL_PREFIX}")
    if option.guide is not None and not option.concepts and option.docs is None:
        raise CatalogError(f"{where}: an option without concepts needs a 'docs' URL")


def _build_axis(table: _Table) -> Axis:
    axis_id = _with_id(table)
    label = table.string("label")
    description = table.string("description")
    section = table.string("section")
    if section not in _AXIS_SECTIONS:
        raise CatalogError(
            f"{table.where}: 'section' must be one of {', '.join(_AXIS_SECTIONS)}"
        )
    multi = table.boolean("multi")
    default = table.string("default")
    options = tuple(_build_option(item) for item in table.tables("options"))
    table.finish()

    _unique([option.id for option in options], f"{table.where}.options")
    none_options = [option for option in options if option.none]
    if len(none_options) != 1:
        raise CatalogError(f"{table.where}: needs exactly one option with none = true")
    if options[-1] is not none_options[0]:
        raise CatalogError(f"{table.where}: the none = true option must be the last")
    if default not in {option.id for option in options}:
        raise CatalogError(f"{table.where}: default '{default}' is not an option")
    for option in options:
        if option.built_in and not multi:
            raise CatalogError(
                f"{table.where}: option '{option.id}' is built_in on a "
                "single-select axis"
            )
        if option.none and (option.runtime or option.dev):
            raise CatalogError(
                f"{table.where}: the none option '{option.id}' cannot add packages"
            )
        _check_option_guide(option, f"{table.where} option '{option.id}'")
    return Axis(
        id=axis_id,
        label=label,
        description=description,
        section=section,  # type: ignore[arg-type]
        multi=multi,
        default=default,
        options=options,
    )


def _build_level(table: _Table) -> Level:
    level_id = _with_id(table)
    label = table.string("label")
    description = table.string("description")
    template = table.optional_string("template")
    preset = table.optional_string("preset")
    if (template is None) == (preset is None):
        raise CatalogError(
            f"{table.where}: needs exactly one of 'template' and 'preset'"
        )
    asks_database = table.boolean("asks_database")
    bundle_table = table.table("bundle")
    bundle: dict[str, SelectionValue] = {}
    if bundle_table is not None:
        for key, value in bundle_table.data.items():
            if isinstance(value, str) and value:
                bundle[key] = value
            elif isinstance(value, list) and all(
                isinstance(item, str) and item for item in value
            ):
                bundle[key] = tuple(value)
            else:
                raise CatalogError(
                    f"{bundle_table.where}.{key}: must be a string or a list of strings"
                )
    concepts = table.strings("concepts")
    read_first = table.string("read_first")
    extend = table.optional_string("extend")
    table.finish()
    return Level(
        id=level_id,
        label=label,
        description=description,
        template=template,
        preset=preset,
        asks_database=asks_database,
        bundle=MappingProxyType(bundle),
        concepts=concepts,
        read_first=read_first,
        extend=extend,
    )


def _build_rule(table: _Table) -> Rule:
    rule_id = _with_id(table)
    kind = table.string("kind")
    if kind not in _RULE_KINDS:
        raise CatalogError(
            f"{table.where}: 'kind' must be one of {', '.join(_RULE_KINDS)}"
        )
    when_table = table.table("when", required=True)
    assert when_table is not None
    when = _value_map(when_table)
    if not when:
        raise CatalogError(f"{table.where}: 'when' needs at least one condition")
    require = _value_map(table.table("require"))
    add = _value_map(table.table("add"))
    runtime = table.strings("runtime")
    dev = table.strings("dev")
    message = table.optional_string("message")
    table.finish()

    present = {
        "require": bool(require),
        "add": bool(add),
        "runtime": bool(runtime),
        "dev": bool(dev),
        "message": message is not None,
    }
    allowed = {
        "requires": {"require", "message"},
        "implies": {"add"},
        "adds": {"runtime", "dev"},
        "note": {"message"},
    }[kind]
    extra = sorted(
        field for field, given in present.items() if given and field not in allowed
    )
    if extra:
        raise CatalogError(
            f"{table.where}: kind '{kind}' does not take {', '.join(extra)}"
        )
    if kind == "requires" and not (require and message):
        raise CatalogError(
            f"{table.where}: kind 'requires' needs 'require' and 'message'"
        )
    if kind == "implies" and not add:
        raise CatalogError(f"{table.where}: kind 'implies' needs 'add'")
    if kind == "adds" and not (runtime or dev):
        raise CatalogError(f"{table.where}: kind 'adds' needs 'runtime' or 'dev'")
    if kind == "note" and message is None:
        raise CatalogError(f"{table.where}: kind 'note' needs 'message'")
    return Rule(
        id=rule_id,
        kind=kind,  # type: ignore[arg-type]
        when=when,
        require=require,
        add=add,
        runtime=runtime,
        dev=dev,
        message=message,
    )


def guide_placeholders(text: str, where: str) -> set[str]:
    """
    The ``{name}`` placeholders of a guide text.

    :raises CatalogError: If ``text`` is not a valid format string or uses a
        positional, formatted or converted field
    """
    try:
        parsed = list(string.Formatter().parse(text))
    except ValueError as error:
        raise CatalogError(f"{where}: not a valid format string ({error})") from error
    names: set[str] = set()
    for _, field, spec, conversion in parsed:
        if field is None:
            continue
        if not field.isidentifier() or spec or conversion:
            raise CatalogError(
                f"{where}: placeholder '{{{field}}}' is not a plain name"
            )
        names.add(field)
    return names


def check_guide_text(key: str, text: str, where: str) -> None:
    """
    Check that the ``[guide]`` text of ``key`` (one of :data:`GUIDE_KEYS`)
    uses only the placeholders allowed for it.

    :raises CatalogError: For an unknown placeholder
    """
    unknown = sorted(guide_placeholders(text, where) - GUIDE_KEYS[key])
    if unknown:
        allowed = ", ".join(sorted(GUIDE_KEYS[key])) or "none"
        raise CatalogError(
            f"{where}: unknown placeholder(s) {', '.join(unknown)} "
            f"(allowed: {allowed})"
        )


def _guide(table: "_Table") -> Mapping[str, str]:
    """The ``[guide]`` table: every key of :data:`GUIDE_KEYS`, nothing else."""
    for key in table.data:
        if key not in GUIDE_KEYS:
            raise CatalogError(f"{table.where}: unknown key '{key}'")
    guide = {key: table.string(key) for key in GUIDE_KEYS}
    table.finish()
    for key, text in guide.items():
        check_guide_text(key, text, f"{table.where}.{key}")
    return MappingProxyType(guide)


def _preset_aliases(table: "_Table | None") -> Mapping[str, str]:
    """The optional ``[preset_aliases]`` table: retired id -> preset id."""
    if table is None:
        return MappingProxyType({})
    aliases: dict[str, str] = {}
    for alias, target in table.data.items():
        if not isinstance(target, str) or not target:
            raise CatalogError(f"{table.where}.{alias}: must be a non-empty string")
        aliases[alias] = target
    return MappingProxyType(aliases)


def _build(data: dict[str, Any], lang: str) -> Catalog:
    root = _Table(data, "catalog")
    schema_version = root.integer("schema_version")
    if schema_version != SCHEMA_VERSION:
        raise CatalogError(
            f"catalog: unsupported schema_version {schema_version} "
            f"(expected {SCHEMA_VERSION})"
        )

    defaults_table = root.table("defaults", required=True)
    assert defaults_table is not None
    defaults = Defaults(
        level=defaults_table.string("level"),
        preset=defaults_table.string("preset"),
        package_manager=defaults_table.string("package_manager"),
        base_dependencies=defaults_table.strings("base_dependencies"),
    )
    defaults_table.finish()

    concepts = []
    for table in root.tables("concepts"):
        concept = Concept(
            id=_with_id(table), title=table.string("title"), url=table.string("url")
        )
        table.finish()
        if not concept.url.startswith(CONCEPT_URL_PREFIX):
            raise CatalogError(
                f"{table.where}: url must start with {CONCEPT_URL_PREFIX}"
            )
        concepts.append(concept)

    levels = [_build_level(table) for table in root.tables("levels")]

    presets = []
    for table in root.tables("presets"):
        presets.append(
            Preset(
                id=_with_id(table),
                template=table.string("template"),
                summary=table.string("summary"),
            )
        )
        table.finish()

    preset_aliases = _preset_aliases(root.table("preset_aliases"))

    templates = []
    for table in root.tables("templates"):
        template_id = _with_id(table)
        kind = table.string("kind")
        if kind not in _TEMPLATE_KINDS:
            raise CatalogError(
                f"{table.where}: 'kind' must be one of {', '.join(_TEMPLATE_KINDS)}"
            )
        description = table.string("description")
        template_concepts = table.strings("concepts")
        if kind == "internal":
            read_first = table.optional_string("read_first") or ""
        else:
            read_first = table.string("read_first")
        templates.append(
            Template(
                id=template_id,
                kind=kind,  # type: ignore[arg-type]
                description=description,
                concepts=template_concepts,
                read_first=read_first,
                extend=table.optional_string("extend"),
                addroute=table.boolean("addroute", True),
            )
        )
        table.finish()

    managers = []
    for table in root.tables("package_managers"):
        managers.append(
            PackageManager(
                id=_with_id(table),
                dependency_file=table.string("dependency_file"),
                executable=table.string("executable"),
                description=table.string("description"),
            )
        )
        table.finish()

    axes = [_build_axis(table) for table in root.tables("axes")]
    rules = [_build_rule(table) for table in root.tables("rules")]
    guide_table = root.table("guide", required=True)
    assert guide_table is not None
    guide = _guide(guide_table)
    root.finish()

    catalog = Catalog(
        schema_version=schema_version,
        lang=lang,
        defaults=defaults,
        concepts=tuple(concepts),
        levels=tuple(levels),
        presets=tuple(presets),
        templates=tuple(templates),
        package_managers=tuple(managers),
        axes=tuple(axes),
        rules=tuple(rules),
        preset_aliases=preset_aliases,
        guide=guide,
    )
    _check_references(catalog)
    return catalog


def _check_option_values(
    catalog: Catalog,
    values: Mapping[str, tuple[str, ...]],
    where: str,
    allow_wildcard: bool,
) -> None:
    axis_ids = {axis.id for axis in catalog.axes}
    for axis_id, choices in values.items():
        if axis_id not in axis_ids:
            raise CatalogError(f"{where}: unknown axis '{axis_id}'")
        known = set(catalog.axis(axis_id).choice_ids)
        for choice in choices:
            if allow_wildcard and choice == WILDCARD:
                if len(choices) > 1:
                    raise CatalogError(
                        f"{where}.{axis_id}: '{WILDCARD}' cannot be combined "
                        "with other values"
                    )
                continue
            if choice not in known:
                raise CatalogError(f"{where}.{axis_id}: unknown option '{choice}'")


def _check_references(catalog: Catalog) -> None:
    """Uniqueness, cross references, bundles and rules of a parsed catalog."""
    for kind, items in (
        ("concepts", catalog.concepts),
        ("levels", catalog.levels),
        ("presets", catalog.presets),
        ("templates", catalog.templates),
        ("package_managers", catalog.package_managers),
        ("axes", catalog.axes),
        ("rules", catalog.rules),
    ):
        _unique([item.id for item in items], f"catalog.{kind}")

    concept_ids = {concept.id for concept in catalog.concepts}
    template_ids = {template.id for template in catalog.templates}
    preset_ids = {preset.id for preset in catalog.presets}
    level_ids = {level.id for level in catalog.levels}
    manager_ids = {manager.id for manager in catalog.package_managers}

    def check_concepts(ids: tuple[str, ...], where: str) -> None:
        for concept_id in ids:
            if concept_id not in concept_ids:
                raise CatalogError(f"{where}: unknown concept '{concept_id}'")

    if catalog.defaults.level not in level_ids:
        raise CatalogError(
            f"catalog.defaults: unknown level '{catalog.defaults.level}'"
        )
    if catalog.defaults.preset not in preset_ids:
        raise CatalogError(
            f"catalog.defaults: unknown preset '{catalog.defaults.preset}'"
        )
    if catalog.defaults.package_manager not in manager_ids:
        raise CatalogError(
            "catalog.defaults: unknown package manager "
            f"'{catalog.defaults.package_manager}'"
        )

    for preset in catalog.presets:
        if preset.template not in template_ids:
            raise CatalogError(
                f"preset '{preset.id}': unknown template '{preset.template}'"
            )
    for alias, target in catalog.preset_aliases.items():
        where = f"catalog.preset_aliases.{alias}"
        if alias in preset_ids:
            raise CatalogError(f"{where}: '{alias}' is a preset id, not an alias")
        if target not in preset_ids:
            raise CatalogError(f"{where}: unknown preset '{target}'")
    for template in catalog.templates:
        check_concepts(template.concepts, f"template '{template.id}'")
    for axis in catalog.axes:
        for option in axis.options:
            check_concepts(option.concepts, f"axis '{axis.id}' option '{option.id}'")
    for rule in catalog.rules:
        where = f"rule '{rule.id}'"
        _check_option_values(catalog, rule.when, f"{where}.when", True)
        _check_option_values(catalog, rule.require, f"{where}.require", False)
        _check_option_values(catalog, rule.add, f"{where}.add", False)
        check_message(rule.kind, rule.message, f"{where}.message")
        for axis_id, values in rule.add.items():
            if not catalog.axis(axis_id).multi and len(values) != 1:
                raise CatalogError(
                    f"{where}.add.{axis_id}: a single-select axis takes one value"
                )
    check_implications(catalog)

    for level in catalog.levels:
        where = f"level '{level.id}'"
        if level.template is not None and level.template not in template_ids:
            raise CatalogError(f"{where}: unknown template '{level.template}'")
        if level.preset is not None and level.preset not in preset_ids:
            raise CatalogError(f"{where}: unknown preset '{level.preset}'")
        check_concepts(level.concepts, where)
        if level.bundle and level.template is not None:
            raise CatalogError(
                f"{where}: a bundle needs a preset (template levels have no features)"
            )
        for axis_id, value in level.bundle.items():
            try:
                axis = catalog.axis(axis_id)
            except KeyError:
                raise CatalogError(f"{where}.bundle: unknown axis '{axis_id}'")
            if axis.multi != isinstance(value, tuple):
                shape = "a list" if axis.multi else "a single value"
                raise CatalogError(f"{where}.bundle.{axis_id}: must be {shape}")
            values = value if isinstance(value, tuple) else (value,)
            for choice in values:
                if choice not in axis.choice_ids:
                    raise CatalogError(
                        f"{where}.bundle.{axis_id}: unknown option '{choice}'"
                    )
        outcome = evaluate(level.bundle, catalog)
        if outcome.errors:
            raise CatalogError(
                f"{where}.bundle violates a rule: {' | '.join(outcome.errors)}"
            )


def parse_catalog(text: str, *, lang: str = "en") -> Catalog:
    """
    Parse and validate catalog TOML text.

    :param text: TOML document in the ``catalog.toml`` schema
    :param lang: Language recorded on the result
    :return: The validated catalog
    :raises CatalogError: If the text is not valid TOML or breaks the schema
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise CatalogError(f"catalog: invalid TOML ({error})") from error
    return _build(data, lang)


def _overlay_file(lang: str) -> Traversable:
    return resource_root().joinpath(_I18N_DIR, f"{lang}.toml")


def available_languages() -> tuple[str, ...]:
    """``"en"`` plus every language that ships an overlay file, in docs order."""
    return ("en",) + tuple(
        lang for lang in LANGUAGES[1:] if _overlay_file(lang).is_file()
    )


def load_catalog(lang: str = "en") -> Catalog:
    """
    Load the bundled catalog in ``lang`` (cached; the result is immutable).

    English text is the base. Another docs language overlays
    ``i18n/<lang>.toml`` when it exists; keys it does not translate keep
    their English text.

    :param lang: One of :data:`LANGUAGES`
    :return: The catalog
    :raises CatalogError: For an unknown language or an invalid file
    """
    return _load(lang)


@lru_cache(maxsize=None)
def _load(lang: str) -> Catalog:
    if lang not in LANGUAGES:
        raise CatalogError(
            f"Unknown catalog language '{lang}'. Allowed values: {', '.join(LANGUAGES)}"
        )
    if lang != "en":
        base = _load("en")
        overlay = _overlay_file(lang)
        if not overlay.is_file():
            return replace(base, lang=lang)
        try:
            data = tomllib.loads(overlay.read_bytes().decode("utf-8"))
        except tomllib.TOMLDecodeError as error:
            raise CatalogError(f"i18n/{lang}.toml: invalid TOML ({error})") from error

        from .i18n import apply_overlay

        return apply_overlay(base, data, lang)

    text = resource_root().joinpath(_CATALOG_FILE).read_bytes().decode("utf-8")
    return parse_catalog(text, lang="en")
