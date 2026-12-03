# --------------------------------------------------------------------------
# Typed, immutable view of ``catalog.toml``.
#
# Every class is a frozen dataclass whose sequences are tuples and whose
# mappings are read-only, so a loaded catalog can be cached and shared.
# This module is pure stdlib and imports nothing else from fastkit.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from dataclasses import dataclass
from typing import Literal, Mapping, Protocol

#: A selection on one axis: a choice id, or a tuple of ids on multi axes.
SelectionValue = str | tuple[str, ...]

#: Leading distribution name of a PEP 508 requirement string.
_REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


class CatalogError(Exception):
    """Raised when the catalog or one of its overlays is invalid."""


def canonical_name(name: str) -> str:
    """Normalise a distribution name the way PEP 503 does (``Foo_Bar`` -> ``foo-bar``)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def requirement_name(requirement: str) -> str:
    """
    Canonical distribution name of a requirement string.

    ``"sqlalchemy[asyncio]>=2"`` -> ``"sqlalchemy"``. A string that does not
    start with a distribution name (a URL, an option line) is returned
    canonicalised as a whole so it never collides with a real name.

    :param requirement: PEP 508 requirement string
    :return: Canonical name
    """
    match = _REQUIREMENT_NAME.match(requirement)
    return canonical_name(match.group(1) if match else requirement.strip())


@dataclass(frozen=True, slots=True)
class Concept:
    """A FastAPI concept and the official documentation page explaining it."""

    id: str
    title: str
    url: str


@dataclass(frozen=True, slots=True)
class Option:
    """One choice of an axis."""

    id: str
    label: str
    summary: str | None
    runtime: tuple[str, ...]
    dev: tuple[str, ...]
    tags: tuple[str, ...]
    concepts: tuple[str, ...]
    none: bool
    built_in: bool
    #: README section text of a selected option (``None`` for ``none`` and
    #: ``built_in`` options).
    guide: str | None = None
    #: Documentation URL for an option without a FastAPI concept.
    docs: str | None = None

    @property
    def packages(self) -> tuple[str, ...]:
        """Every package of the option, runtime first."""
        return self.runtime + self.dev


@dataclass(frozen=True, slots=True)
class Axis:
    """A feature axis (or the deployment axis) and its options."""

    id: str
    label: str
    description: str
    section: Literal["features", "deployment"]
    multi: bool
    default: str
    options: tuple[Option, ...]

    def option(self, option_id: str) -> Option:
        """
        Return the option with ``option_id``.

        :raises KeyError: If the axis has no such option
        """
        for option in self.options:
            if option.id == option_id:
                return option
        raise KeyError(f"Axis '{self.id}' has no option '{option_id}'")

    @property
    def choice_ids(self) -> tuple[str, ...]:
        """Ids of every option in display order, ``None`` included."""
        return tuple(option.id for option in self.options)

    @property
    def offered(self) -> tuple[Option, ...]:
        """Options a prompt offers: neither the ``None`` option nor built-in ones."""
        return tuple(
            option for option in self.options if not option.none and not option.built_in
        )


@dataclass(frozen=True, slots=True)
class Level:
    """A step of the learning ladder (``hello`` ... ``production``)."""

    id: str
    label: str
    description: str
    template: str | None
    preset: str | None
    asks_database: bool
    bundle: Mapping[str, SelectionValue]
    concepts: tuple[str, ...]
    #: Next-steps text naming the files to read first.
    read_first: str = ""
    #: Next-steps text on how to extend the project when ``fastkit
    #: addroute`` does not apply (``None`` when there is none).
    extend: str | None = None


@dataclass(frozen=True, slots=True)
class Preset:
    """An architecture preset and the template it builds on."""

    id: str
    template: str
    summary: str


@dataclass(frozen=True, slots=True)
class Template:
    """A bundled template directory."""

    id: str
    kind: Literal["level", "example", "internal"]
    description: str
    concepts: tuple[str, ...]
    #: Next-steps text naming the files to read first ("" for ``internal``
    #: templates that do not set it).
    read_first: str = ""
    extend: str | None = None
    #: Whether next steps may suggest ``fastkit addroute`` for the template.
    addroute: bool = True


@dataclass(frozen=True, slots=True)
class PackageManager:
    """A supported package manager."""

    id: str
    dependency_file: str
    executable: str
    description: str


@dataclass(frozen=True, slots=True)
class Rule:
    """A compatibility, implication, package or note rule between selections."""

    id: str
    kind: Literal["requires", "implies", "adds", "note"]
    when: Mapping[str, tuple[str, ...]]
    require: Mapping[str, tuple[str, ...]]
    add: Mapping[str, tuple[str, ...]]
    runtime: tuple[str, ...]
    dev: tuple[str, ...]
    message: str | None


@dataclass(frozen=True, slots=True)
class Defaults:
    """Catalog-wide defaults."""

    level: str
    preset: str
    package_manager: str
    base_dependencies: tuple[str, ...]


class _HasId(Protocol):
    @property
    def id(self) -> str: ...


def _find[T: _HasId](items: tuple[T, ...], item_id: str, kind: str) -> T:
    for item in items:
        if item.id == item_id:
            return item
    raise KeyError(f"Unknown {kind} '{item_id}'")


@dataclass(frozen=True, slots=True)
class Catalog:
    """The whole catalog in one language."""

    schema_version: int
    lang: str
    defaults: Defaults
    concepts: tuple[Concept, ...]
    levels: tuple[Level, ...]
    presets: tuple[Preset, ...]
    templates: tuple[Template, ...]
    package_managers: tuple[PackageManager, ...]
    axes: tuple[Axis, ...]
    rules: tuple[Rule, ...]
    #: Retired preset id -> the preset it now means (``minimal`` ->
    #: ``single-module``). Configs and project metadata written by older
    #: releases keep working through it.
    preset_aliases: Mapping[str, str]
    #: Next-steps and README feature-section text by key (``[guide]``).
    guide: Mapping[str, str]

    def axis(self, axis_id: str) -> Axis:
        """Return the axis with ``axis_id`` (``KeyError`` when unknown)."""
        return _find(self.axes, axis_id, "axis")

    def feature_axes(self) -> tuple[Axis, ...]:
        """Axes of the ``features`` section, in display order."""
        return tuple(axis for axis in self.axes if axis.section == "features")

    def level(self, level_id: str) -> Level:
        """Return the level with ``level_id`` (``KeyError`` when unknown)."""
        return _find(self.levels, level_id, "level")

    def preset(self, preset_id: str) -> Preset:
        """Return the preset with ``preset_id`` (``KeyError`` when unknown)."""
        return _find(self.presets, preset_id, "preset")

    def resolve_preset(self, preset_id: str) -> Preset:
        """
        Return the preset ``preset_id`` names, following :attr:`preset_aliases`.

        :raises KeyError: If ``preset_id`` is neither a preset nor an alias
        """
        return self.preset(self.preset_aliases.get(preset_id, preset_id))

    def template(self, template_id: str) -> Template:
        """Return the template with ``template_id`` (``KeyError`` when unknown)."""
        return _find(self.templates, template_id, "template")

    def concept(self, concept_id: str) -> Concept:
        """Return the concept with ``concept_id`` (``KeyError`` when unknown)."""
        return _find(self.concepts, concept_id, "concept")

    def package_manager(self, manager_id: str) -> PackageManager:
        """Return the package manager with ``manager_id`` (``KeyError`` when unknown)."""
        return _find(self.package_managers, manager_id, "package manager")

    def rule(self, rule_id: str) -> Rule:
        """Return the rule with ``rule_id`` (``KeyError`` when unknown)."""
        return _find(self.rules, rule_id, "rule")

    def _runtime_and_dev_names(self) -> tuple[frozenset[str], frozenset[str]]:
        runtime = {requirement_name(r) for r in self.defaults.base_dependencies}
        dev: set[str] = set()
        for axis in self.axes:
            for option in axis.options:
                runtime.update(requirement_name(r) for r in option.runtime)
                dev.update(requirement_name(r) for r in option.dev)
        for rule in self.rules:
            runtime.update(requirement_name(r) for r in rule.runtime)
            dev.update(requirement_name(r) for r in rule.dev)
        return frozenset(runtime), frozenset(dev)

    def dev_only_names(self) -> frozenset[str]:
        """Canonical names listed only as ``dev`` packages, never as runtime ones."""
        runtime, dev = self._runtime_and_dev_names()
        return dev - runtime

    def known_names(self) -> frozenset[str]:
        """Every canonical package name in the catalog, base dependencies included."""
        runtime, dev = self._runtime_and_dev_names()
        return runtime | dev
