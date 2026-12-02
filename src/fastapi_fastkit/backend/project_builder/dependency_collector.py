# --------------------------------------------------------------------------
# Dependency collection and management
#
# Collects dependencies from:
# - Base template (if selected)
# - Database choice
# - Authentication method
# - Additional features
# - Custom packages
#
# Handles deduplication, including folding ``pkg`` and ``pkg[extra]`` into a
# single requirement so a package never appears twice, and splits the result
# into runtime and development dependencies (``DependencySet``) using the
# catalog's ``runtime`` / ``dev`` lists.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Set, Tuple

from fastapi_fastkit.backend.package_managers.poetry_manager import (
    _parse_pip_requirement,
)
from fastapi_fastkit.catalog import evaluate, load_catalog, selection_from_config
from fastapi_fastkit.core.settings import (
    NONE_CHOICE,
    FeatureAxis,
)

_SIMPLE_NAME_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$")


def canonical_package_name(name: str) -> str:
    """Normalise a distribution name the way PEP 503 does (``Foo_Bar`` -> ``foo-bar``)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def merge_requirements(requirements: Iterable[str]) -> List[str]:
    """
    Deduplicate requirement strings, folding extras of one package together.

    ``sqlalchemy`` and ``sqlalchemy[asyncio]`` name the same distribution;
    listing both is redundant for pip/uv and a duplicate key in Poetry's
    ``[tool.poetry.dependencies]`` table. Entries are grouped by canonical
    name and environment marker. A group whose entries agree on the version
    specifier (or leave it empty) collapses into one requirement carrying the
    union of their extras; a group with conflicting specifiers is left as is
    so the conflict stays visible to the resolver. Entries that are not plain
    ``name[extras]<spec>; marker`` requirements (direct URLs, ...) pass
    through untouched.

    Args:
        requirements: PEP 508 requirement strings

    Returns:
        Sorted, deduplicated requirement strings
    """
    passthrough: Set[str] = set()
    groups: Dict[Tuple[str, str], List[Tuple[str, List[str], str]]] = {}
    for requirement in requirements:
        requirement = requirement.strip()
        if not requirement:
            continue
        name, extras, spec, marker = _parse_pip_requirement(requirement)
        if not _SIMPLE_NAME_PATTERN.match(name):
            passthrough.add(requirement)
            continue
        key = (canonical_package_name(name), marker)
        groups.setdefault(key, []).append((name, extras, spec))

    merged: Set[str] = set(passthrough)
    for (_, marker), entries in groups.items():
        specs = {spec for _, _, spec in entries if spec}
        if len(specs) > 1:
            for name, extras, spec in entries:
                merged.add(_format_requirement(name, extras, spec, marker))
            continue
        spec = specs.pop() if specs else ""
        # Prefer the spelling of the entry that carries the version pin.
        name = next((n for n, _, s in entries if s), entries[0][0])
        extras = sorted(
            {extra for _, group_extras, _ in entries for extra in group_extras}
        )
        merged.add(_format_requirement(name, extras, spec, marker))

    return sorted(merged)


def _format_requirement(name: str, extras: List[str], spec: str, marker: str) -> str:
    """Render the pieces :func:`_parse_pip_requirement` returns back into PEP 508."""
    text = name
    if extras:
        text += f"[{','.join(extras)}]"
    text += spec
    if marker:
        text += f"; {marker}"
    return text


def _requirement_key(requirement: str) -> str:
    """Canonical distribution name of a requirement string."""
    return canonical_package_name(_parse_pip_requirement(requirement.strip())[0])


def unconditional_names(requirements: Iterable[str]) -> Set[str]:
    """
    Canonical names of the requirements that apply on every platform.

    An entry with an environment marker (``httpx; sys_platform == "win32"``)
    installs the package only where the marker holds, so it does not make
    another entry for that name redundant.
    """
    names: Set[str] = set()
    for requirement in requirements:
        name, _extras, _spec, marker = _parse_pip_requirement(requirement.strip())
        if not marker:
            names.add(canonical_package_name(name))
    return names


@dataclass(frozen=True)
class DependencySet:
    """
    A project's dependencies, split into runtime and development packages.

    Runtime packages go to ``[project].dependencies`` / ``requirements.txt``;
    development packages (test runners, linters) to the dev group /
    ``requirements-dev.txt``. Both tuples are sorted and merged (see
    :func:`merge_requirements`), and a package never sits in both: an entry
    of ``dev`` whose name ``runtime`` already installs unconditionally (no
    environment marker) is dropped.
    """

    runtime: Tuple[str, ...] = ()
    dev: Tuple[str, ...] = ()

    @classmethod
    def from_lists(
        cls, runtime: Iterable[str], dev: Iterable[str] = ()
    ) -> "DependencySet":
        """
        Merge two requirement lists into a :class:`DependencySet`.

        Args:
            runtime: Runtime requirement strings (any order, duplicates allowed)
            dev: Development requirement strings

        Returns:
            Sorted, merged sets with unconditional runtime names removed
            from ``dev``
        """
        merged_runtime = merge_requirements(runtime)
        runtime_names = unconditional_names(merged_runtime)
        merged_dev = [
            item
            for item in merge_requirements(dev)
            if _requirement_key(item) not in runtime_names
        ]
        return cls(runtime=tuple(merged_runtime), dev=tuple(merged_dev))

    def all(self) -> List[str]:
        """Runtime and development dependencies as one merged, sorted list."""
        return merge_requirements([*self.runtime, *self.dev])


class DependencyCollector:
    """
    Collects and manages project dependencies.

    This class is responsible for gathering all dependencies from
    various sources and ensuring they are properly deduplicated.
    """

    def __init__(self, settings: Any) -> None:
        """
        Initialize dependency collector.

        Args:
            settings: FastkitConfig instance
        """
        self.settings = settings
        self.dependencies: Set[str] = set()

    def collect(self, config: Dict[str, Any]) -> DependencySet:
        """
        Collect the runtime and development dependencies of a configuration.

        Runtime: the catalog's base dependencies, the ``runtime`` packages of
        every selected option and of every matching ``adds`` rule, and the
        (sanitised) ``custom_packages``. Development: the ``dev`` packages of
        the selected options and matching ``adds`` rules. Every axis of the
        catalog is walked generically, so a new axis only has to be added to
        ``catalog.toml``.

        ``all_dependencies`` is not read: packages a saved configuration
        lists beyond its selections are the caller's to classify (see
        :meth:`classify`).

        Args:
            config: Project configuration (canonical or interactive shape)

        Returns:
            The split, merged dependency set
        """
        # Imported here: the interactive package imports this module.
        from fastapi_fastkit.backend.interactive.validators import (
            sanitize_custom_packages,
        )

        catalog = load_catalog()
        selection = selection_from_config(config, catalog)
        runtime: List[str] = list(catalog.defaults.base_dependencies)
        dev: List[str] = []
        for axis in catalog.feature_axes():
            value = selection[axis.id]
            for choice in value if isinstance(value, tuple) else (value,):
                try:
                    option = axis.option(choice)
                except KeyError:
                    continue  # unknown choice: nothing to install (as before)
                runtime.extend(option.runtime)
                dev.extend(option.dev)

        outcome = evaluate(selection, catalog)
        runtime.extend(outcome.runtime)
        dev.extend(outcome.dev)

        custom = config.get("custom_packages") or []
        if isinstance(custom, (list, tuple)):
            runtime.extend(sanitize_custom_packages([str(item) for item in custom]))

        result = DependencySet.from_lists(runtime, dev)
        self.dependencies = set(result.all())
        return result

    def classify(self, requirements: Iterable[str]) -> DependencySet:
        """
        Split free-form requirements into runtime and development packages.

        An entry is a development dependency when its name appears in the
        catalog only as a ``dev`` package (``pytest``, ``ruff``, ...). Names
        the catalog lists both ways (``httpx2``, ``aiosqlite``) and names it
        does not know are runtime dependencies.

        Args:
            requirements: Requirement strings (a stack list, legacy entries)

        Returns:
            The split, merged dependency set
        """
        dev_only = load_catalog().dev_only_names()
        runtime: List[str] = []
        dev: List[str] = []
        for requirement in requirements:
            if not requirement.strip():
                continue
            if _requirement_key(requirement) in dev_only:
                dev.append(requirement)
            else:
                runtime.append(requirement)
        return DependencySet.from_lists(runtime, dev)

    def collect_from_config(self, config: Dict[str, Any]) -> List[str]:
        """
        Collect all dependencies from configuration as one flat list.

        Equals ``self.collect(config).all()``: runtime and development
        dependencies merged, for callers that do not need the split.

        Args:
            config: Project configuration dictionary

        Returns:
            Sorted list of all dependencies
        """
        return self.collect(config).all()

    def add_axis_dependencies(self, axis: str, choice: str) -> None:
        """
        Add the packages one catalog choice implies.

        Args:
            axis: Catalog axis key (see :class:`FeatureAxis`)
            choice: Selected option within that axis
        """
        catalog = self.settings.PACKAGE_CATALOG.get(axis, {})
        self.dependencies.update(catalog.get(choice, []))

    def add_combination_dependencies(self, config: Dict[str, Any]) -> None:
        """
        Add packages one selection needs only together with another.

        These come from the catalog's ``adds`` rules (runtime and dev
        packages alike). Generated tests run against an in-memory SQLite
        database (``sqlite+aiosqlite://``, set by the root ``conftest.py``),
        so a project on PostgreSQL or MySQL with testing selected also gets
        ``aiosqlite``.

        Args:
            config: Project configuration dictionary
        """
        catalog = load_catalog()
        outcome = evaluate(selection_from_config(config, catalog), catalog)
        self.dependencies.update(outcome.runtime)
        self.dependencies.update(outcome.dev)

    def add_base_dependencies(self) -> None:
        """Add core FastAPI dependencies (the catalog's ``base_dependencies``)."""
        self.dependencies.update(load_catalog().defaults.base_dependencies)

    def add_database_dependencies(self, db_type: str) -> None:
        """
        Add database-specific dependencies.

        Args:
            db_type: Database type name
        """
        self.add_axis_dependencies(FeatureAxis.DATABASE, db_type)

    def add_authentication_dependencies(self, auth_type: str) -> None:
        """
        Add authentication-specific dependencies.

        Args:
            auth_type: Authentication type name
        """
        self.add_axis_dependencies(FeatureAxis.AUTHENTICATION, auth_type)

    def add_async_tasks_dependencies(self, tasks_type: str) -> None:
        """
        Add async tasks-specific dependencies.

        Args:
            tasks_type: Task queue type name
        """
        self.add_axis_dependencies(FeatureAxis.ASYNC_TASKS, tasks_type)

    def add_caching_dependencies(self, cache_type: str) -> None:
        """
        Add caching-specific dependencies.

        Args:
            cache_type: Caching type name
        """
        self.add_axis_dependencies(FeatureAxis.CACHING, cache_type)

    def add_monitoring_dependencies(self, monitoring_type: str) -> None:
        """
        Add monitoring-specific dependencies.

        Args:
            monitoring_type: Monitoring type name
        """
        self.add_axis_dependencies(FeatureAxis.MONITORING, monitoring_type)

    def add_testing_dependencies(self, testing_type: str) -> None:
        """
        Add testing-specific dependencies.

        Args:
            testing_type: Testing framework type name
        """
        self.add_axis_dependencies(FeatureAxis.TESTING, testing_type)

    def add_utility_dependencies(self, utility: str) -> None:
        """
        Add utilities-specific dependencies.

        Args:
            utility: Utility name
        """
        self.add_axis_dependencies(FeatureAxis.UTILITIES, utility)

    def add_migrations_dependencies(self, migrations_type: str) -> None:
        """
        Add migrations-specific dependencies.

        Args:
            migrations_type: Migration tool name
        """
        self.add_axis_dependencies(FeatureAxis.MIGRATIONS, migrations_type)

    def add_tooling_dependencies(self, tooling: str) -> None:
        """
        Add tooling-specific dependencies.

        Args:
            tooling: Developer tooling option name
        """
        self.add_axis_dependencies(FeatureAxis.TOOLING, tooling)

    def add_logging_dependencies(self, logging_type: str) -> None:
        """
        Add logging-specific dependencies.

        Args:
            logging_type: Logging style name
        """
        self.add_axis_dependencies(FeatureAxis.LOGGING, logging_type)

    def add_feature_dependencies(self, features: List[str]) -> None:
        """
        Add dependencies for ``"<axis>:<choice>"`` feature strings.

        This is the shape project metadata records selections in, so a
        previously generated project's ``[tool.fastapi-fastkit] features``
        list can be replayed straight back into a dependency set.

        Args:
            features: List of ``"<axis>:<choice>"`` entries
        """
        for feature in features:
            axis, _, choice = feature.partition(":")
            if not choice or choice == NONE_CHOICE:
                continue
            self.add_axis_dependencies(axis, choice)

    def get_final_dependencies(self) -> List[str]:
        """
        Return deduplicated, sorted dependency list.

        ``pkg`` and ``pkg[extra]`` are folded into one entry (see
        :func:`merge_requirements`).

        Returns:
            Sorted list of all dependencies
        """
        return merge_requirements(self.dependencies)

    def get_dependency_count(self) -> int:
        """
        Get the total number of dependencies.

        Returns:
            Count of unique dependencies
        """
        return len(self.dependencies)
