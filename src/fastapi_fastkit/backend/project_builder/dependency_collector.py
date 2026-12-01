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
# single requirement so a package never appears twice.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from typing import Any, Dict, Iterable, List, Set, Tuple

from fastapi_fastkit.backend.package_managers.poetry_manager import (
    _parse_pip_requirement,
)
from fastapi_fastkit.core.settings import (
    MULTI_SELECT_AXES,
    NONE_CHOICE,
    DatabaseChoice,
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

    def collect_from_config(self, config: Dict[str, Any]) -> List[str]:
        """
        Collect all dependencies from configuration.

        Every axis in ``PACKAGE_CATALOG`` is walked generically through
        :class:`~fastapi_fastkit.core.settings.FeatureAxis`, so a new axis
        only has to be added to the catalog — there is no per-axis branch
        here to forget to update.

        Args:
            config: Project configuration dictionary

        Returns:
            Sorted list of all dependencies
        """
        # Reset dependencies
        self.dependencies = set()

        # Add base dependencies
        self.add_base_dependencies()

        for axis in FeatureAxis:
            for choice in self._selected_choices(config, axis):
                self.add_axis_dependencies(axis, choice)

        # Add custom packages
        self.add_combination_dependencies(config)

        custom = config.get("custom_packages", [])
        if custom:
            self.dependencies.update(custom)

        return self.get_final_dependencies()

    @staticmethod
    def _selected_choices(config: Dict[str, Any], axis: str) -> List[str]:
        """
        Normalise one axis' selection into a list of catalog keys.

        Handles the three shapes the interactive config uses: the database
        axis stores ``{"type": ..., "packages": [...]}``, multi-select axes
        store a list, and every other axis stores a bare string.

        Args:
            config: Project configuration dictionary
            axis: Axis key to read

        Returns:
            Selected choice names, with the ``None`` sentinel filtered out
        """
        raw = config.get(axis)

        if axis == FeatureAxis.DATABASE and isinstance(raw, dict):
            raw = raw.get("type", NONE_CHOICE)

        if raw is None:
            return []
        if axis in MULTI_SELECT_AXES or isinstance(raw, list):
            selected = [str(item) for item in raw]
        else:
            selected = [str(raw)]

        return [choice for choice in selected if choice != NONE_CHOICE]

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

        Generated tests run against an in-memory SQLite database
        (``sqlite+aiosqlite://``, set by the root ``conftest.py``), so a
        project on PostgreSQL or MySQL with testing selected also gets
        ``aiosqlite``.

        Args:
            config: Project configuration dictionary
        """
        databases = self._selected_choices(config, FeatureAxis.DATABASE)
        testing = self._selected_choices(config, FeatureAxis.TESTING)
        if testing and set(databases) & {
            DatabaseChoice.POSTGRESQL,
            DatabaseChoice.MYSQL,
        }:
            self.dependencies.add("aiosqlite")

    def add_base_dependencies(self) -> None:
        """Add core FastAPI dependencies."""
        self.dependencies.update(
            [
                "fastapi",
                "uvicorn",
                "pydantic",
                "pydantic-settings",
            ]
        )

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
