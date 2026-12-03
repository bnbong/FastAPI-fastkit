# --------------------------------------------------------------------------
# Architecture-preset layout strategy for interactive project generation.
#
# Maps each architecture preset (issue #44) to the actual generation
# decisions interactive ``init`` makes:
#
#   - which template ships as the base scaffold,
#   - where database / auth config files and the settings module live, so
#     they sit next to the template's existing structure,
#   - which generated features are spliced into the template's ``main.py``
#     through its ``# fastkit:`` anchors (a "wire this up manually" note is
#     left only for a ``main.py`` that cannot be found),
#   - whether the template keeps its settings in ``main.py`` (single module)
#     and whether its example items API moves to the selected SQL database.
#
# Keeping every preset's layout knowledge in one place lets the CLI flow stay
# linear ("ask the strategist where to write the file") instead of growing a
# branching maze of preset-specific if/else blocks.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from __future__ import annotations

import ast
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import (
    NONE_CHOICE,
    AsyncTaskChoice,
    AuthChoice,
    CachingChoice,
    DatabaseChoice,
    FeatureAxis,
    LoggingChoice,
    MigrationsChoice,
    MonitoringChoice,
    UtilityChoice,
)
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_text_preserving_newlines,
)

#: Presets, their base templates and preset aliases come from the catalog.
_CATALOG = load_catalog()

# Canonical preset id used when a caller doesn't supply one (or an unknown
# one). fastkit 1.x fell back to ``minimal`` (``fastapi-empty`` with a
# regenerated ``src/main.py``); ``minimal`` is now an alias of this preset.
_FALLBACK_PRESET_ID: str = "single-module"


def _utility_selected(config: Dict[str, Any], utility: str) -> bool:
    """Whether a multi-select ``utilities`` entry was picked."""
    return utility in set(config.get(FeatureAxis.UTILITIES) or [])


def _axis_is(config: Dict[str, Any], axis: str, choice: str) -> bool:
    """Whether a single-select axis holds exactly ``choice``."""
    return config.get(axis) == choice


@dataclass(frozen=True)
class OverlayTarget:
    """One feature whose wiring normally lives in the dynamic main.py overlay.

    ``label`` is what the user sees in the generation summary, ``applies``
    decides whether their configuration actually triggered it, and
    ``wiring`` (when present) is the import / statement pair spliced into a
    template-shipped ``main.py`` through its ``# fastkit:`` anchors. Every
    statement is a single module-level line (a router include or a
    ``setup_*(app)`` call into a generated module), which the routes anchor
    can take without rewriting template code (lifespans included: they are
    carried by routers, which FastAPI merges into the app's lifespan).

    ``middleware`` targets add middleware: their statements go right above
    the template's CORS block, so CORS (added last) stays the outermost
    middleware and its headers reach every response, errors included.
    """

    label: str
    applies: Callable[[Dict[str, Any]], bool]
    #: ``(import lines, statement lines)`` rendered with ``{pkg}``,
    #: ``{settings_module}``, ``{auth_module}`` and ``{db_module}``.
    wiring: Tuple[Tuple[str, ...], Tuple[str, ...]] = ((), ())
    #: Path the feature serves. When the preserved template already serves
    #: it (``PresetProfile.shipped_paths``), nothing is generated or wired.
    provides_path: str = ""
    #: Whether the statements add middleware (placed before CORS).
    middleware: bool = False

    @property
    def is_wirable(self) -> bool:
        return bool(self.wiring[0] or self.wiring[1])


_SETTINGS_IMPORT = "from {settings_module} import settings"


def _uses_database_or_cache(config: Dict[str, Any]) -> bool:
    database = config.get(FeatureAxis.DATABASE) or {}
    db_type = database.get("type") if isinstance(database, dict) else database
    return (db_type or NONE_CHOICE) != NONE_CHOICE or _axis_is(
        config, FeatureAxis.CACHING, CachingChoice.REDIS
    )


def _database_type(config: Dict[str, Any]) -> str:
    database = config.get(FeatureAxis.DATABASE) or {}
    db_type = database.get("type") if isinstance(database, dict) else database
    return str(db_type or NONE_CHOICE)


def _uses_database(config: Dict[str, Any]) -> bool:
    return _database_type(config) != NONE_CHOICE


#: Databases the SQLAlchemy fragment (and FastAPI-Users) work with.
_SQL_DATABASES = (
    DatabaseChoice.POSTGRESQL,
    DatabaseChoice.MYSQL,
    DatabaseChoice.SQLITE,
)


def generated_auth(config: Dict[str, Any]) -> str:
    """The authentication option that is actually generated.

    FastAPI-Users needs a SQL database; config validation rejects other
    combinations, and nothing is generated for them.
    """
    auth = str(config.get(FeatureAxis.AUTHENTICATION) or NONE_CHOICE)
    if (
        auth == AuthChoice.FASTAPI_USERS
        and _database_type(config) not in _SQL_DATABASES
    ):
        return NONE_CHOICE
    return auth


def _uses_session_auth(config: Dict[str, Any]) -> bool:
    return generated_auth(config) in (AuthChoice.SESSION, AuthChoice.OAUTH2)


#: Every feature the dynamic ``main.py`` overlay is responsible for. Presets
#: that preserve their template's ``main.py`` name the subset they care about
#: in ``PresetProfile.extra_warning_targets``.
OVERLAY_TARGETS: Tuple[OverlayTarget, ...] = (
    # Template entrypoints add CORSMiddleware from settings.all_cors_origins.
    OverlayTarget(
        label="CORS",
        applies=lambda c: _utility_selected(c, UtilityChoice.CORS),
    ),
    OverlayTarget(
        label="Structured logging",
        applies=lambda c: _axis_is(c, FeatureAxis.LOGGING, LoggingChoice.STRUCTURED),
        wiring=(
            ("from {pkg}.logging_config import setup_logging",),
            ("setup_logging(app)",),
        ),
        middleware=True,
    ),
    OverlayTarget(
        label="Loguru",
        applies=lambda c: _axis_is(c, FeatureAxis.MONITORING, MonitoringChoice.LOGURU),
        wiring=(("from {pkg}.loguru_config import setup_loguru",), ("setup_loguru()",)),
    ),
    OverlayTarget(
        label="Rate-Limiting",
        applies=lambda c: _utility_selected(c, UtilityChoice.RATE_LIMITING),
        wiring=(
            ("from {pkg}.rate_limiting import setup_rate_limiting",),
            ("setup_rate_limiting(app)",),
        ),
        middleware=True,
    ),
    # Module level, right after ``app = FastAPI``: instrumenting adds
    # middleware, which Starlette refuses once the app has started.
    OverlayTarget(
        label="Prometheus",
        applies=lambda c: _axis_is(
            c, FeatureAxis.MONITORING, MonitoringChoice.PROMETHEUS
        ),
        wiring=(
            ("from prometheus_fastapi_instrumentator import Instrumentator",),
            ('Instrumentator().instrument(app).expose(app, tags=["monitoring"])',),
        ),
        middleware=True,
    ),
    OverlayTarget(
        label="OpenTelemetry",
        applies=lambda c: _axis_is(
            c, FeatureAxis.MONITORING, MonitoringChoice.OPENTELEMETRY
        ),
        wiring=(
            ("from {pkg}.telemetry import setup_telemetry",),
            ("setup_telemetry(app)",),
        ),
        middleware=True,
    ),
    # The database module's route-less ``lifespan_router`` opens (MongoDB)
    # and closes the client or pool with the app. Included first, so its
    # startup runs before routers that use the database on startup (the
    # auth router creating its table) and its shutdown runs after theirs.
    OverlayTarget(
        label="Database lifespan",
        applies=_uses_database,
        wiring=(
            ("from {db_module} import lifespan_router as database_lifespan",),
            ("app.include_router(database_lifespan)",),
        ),
    ),
    OverlayTarget(
        label="Background tasks",
        applies=lambda c: c.get(FeatureAxis.ASYNC_TASKS, NONE_CHOICE)
        in (AsyncTaskChoice.CELERY, AsyncTaskChoice.DRAMATIQ),
        wiring=(
            (
                "from {pkg}.features.tasks import router as tasks_router",
                _SETTINGS_IMPORT,
            ),
            ("app.include_router(tasks_router, prefix=settings.API_V1_PREFIX)",),
        ),
    ),
    # The cache router carries its own lifespan (FastAPICache.init), so
    # including it is enough: no lifespan edit in the template is needed.
    OverlayTarget(
        label="Caching (Redis)",
        applies=lambda c: _axis_is(c, FeatureAxis.CACHING, CachingChoice.REDIS),
        wiring=(
            (
                "from {pkg}.features.cache import router as cache_router",
                _SETTINGS_IMPORT,
            ),
            ("app.include_router(cache_router, prefix=settings.API_V1_PREFIX)",),
        ),
    ),
    OverlayTarget(
        label="WebSocket",
        applies=lambda c: _utility_selected(c, UtilityChoice.WEBSOCKET),
        wiring=(
            ("from {pkg}.features import websocket", _SETTINGS_IMPORT),
            (
                "app.include_router(websocket.router)",
                "app.include_router(websocket.api_router, "
                "prefix=settings.API_V1_PREFIX)",
            ),
        ),
    ),
    OverlayTarget(
        label="Readiness probe",
        applies=_uses_database_or_cache,
        wiring=(
            ("from {pkg}.features.readiness import router as readiness_router",),
            ("app.include_router(readiness_router)",),
        ),
        provides_path="/ready",
    ),
    OverlayTarget(
        label="Session middleware",
        applies=_uses_session_auth,
        wiring=(
            ("from {auth_module}.middleware import add_session_middleware",),
            ("add_session_middleware(app)",),
        ),
        middleware=True,
    ),
    OverlayTarget(
        label="Authentication routes",
        applies=lambda c: generated_auth(c) != NONE_CHOICE,
        wiring=(
            (
                "from {auth_module}.router import router as auth_router",
                _SETTINGS_IMPORT,
            ),
            ("app.include_router(auth_router, prefix=settings.API_V1_PREFIX)",),
        ),
    ),
)

_TARGETS_BY_LABEL: Dict[str, OverlayTarget] = {
    target.label: target for target in OVERLAY_TARGETS
}

#: Every overlay target except CORS, which template-shipped ``main.py`` files
#: already wire from ``settings.all_cors_origins``.
_NON_CORS_TARGETS: Tuple[str, ...] = tuple(
    target.label for target in OVERLAY_TARGETS if target.label != "CORS"
)

#: Where the example items API of the domain starter keeps its items when
#: the selected database is not a SQL one (MongoDB, Redis).
ITEMS_MEMORY_NOTE = (
    "The example `/items` API keeps its items in memory: fastkit stores them "
    "in the database only for PostgreSQL, MySQL and SQLite."
)

#: Shown when a single-module project's settings moved to their own module.
SETTINGS_SPLIT_NOTE = (
    "single-file: the settings moved from src/main.py to src/core/config.py "
    "because the generated modules import them; src/main.py keeps the app and "
    "its routes."
)

#: Shown once whenever the (former) Pagination utility is selected.
PAGINATION_NOTE = (
    "Pagination: list endpoints are paginated by default "
    "(limit/offset query parameters, Page envelope from core/pagination.py); "
    "the option needs no extra package and generates nothing else."
)


@dataclass(frozen=True)
class PresetProfile:
    """Per-preset generation decisions. Treat as a value object."""

    preset_id: str
    base_template: str
    main_py_relpath: str
    db_config_relpath: str
    #: Directory of the generated authentication package.
    auth_package_relpath: str
    # Hint shown when the template's ``main.py`` cannot be found, so the
    # selected features could not be wired into it. Empty string means "no
    # special note for this preset".
    manual_wiring_note: str = ""
    extra_warning_targets: Tuple[str, ...] = field(default_factory=tuple)
    #: The project's settings module (pydantic-settings, exports ``settings``).
    settings_relpath: str = "src/core/config.py"
    #: Probe paths the template ``main.py`` serves itself; a generated router
    #: for the same path is skipped.
    shipped_paths: Tuple[str, ...] = field(default_factory=tuple)
    #: Write ``core/pagination.py`` when the base template has none (base
    #: templates without a list endpoint of their own).
    provide_pagination: bool = False
    #: Where the base template's example items API keeps its items, when
    #: that is not the selected database ("" when the template has none).
    items_store: str = ""
    #: The template's ``main.py`` holds the settings between
    #: ``# fastkit:settings-start`` / ``-end``; they move to
    #: ``settings_relpath`` once a generated module imports them.
    settings_in_main: bool = False
    #: With a SQL database the example items API stores its items there
    #: instead of the template's own store.
    sql_items: bool = False
    #: Shape of the SQL-backed items: ``"domain"`` (``fragments/items_sql``,
    #: a ``domains/items`` package) or ``"classic"``
    #: (``fragments/items_sql_classic``: model, CRUD module, routes).
    items_layout: str = "domain"
    #: Template files of the replaced store that SQL-backed items leave
    #: unused (project-relative POSIX paths), and the template directories
    #: holding nothing else.
    store_files: Tuple[str, ...] = field(default_factory=tuple)
    store_dirs: Tuple[str, ...] = field(default_factory=tuple)


def _base_template(preset_id: str) -> str:
    """The template a preset builds on, as the catalog declares it."""
    return _CATALOG.preset(preset_id).template


_PRESET_PROFILES: Dict[str, PresetProfile] = {
    "single-module": PresetProfile(
        preset_id="single-module",
        base_template=_base_template("single-module"),
        main_py_relpath="src/main.py",
        db_config_relpath="src/core/database.py",
        auth_package_relpath="src/auth",
        manual_wiring_note=(
            "fastapi-single-module's shipped src/main.py is preserved. The "
            "selections below need manual wiring there (CORS is already "
            "wired — set BACKEND_CORS_ORIGINS in .env to activate it)."
        ),
        extra_warning_targets=_NON_CORS_TARGETS,
        # The template keeps its settings in src/main.py. Generated modules
        # cannot import them from there (main.py imports those modules), so
        # they move here as soon as one does (next to core/pagination.py).
        settings_relpath="src/core/config.py",
        shipped_paths=("/health",),
        provide_pagination=True,
        settings_in_main=True,
    ),
    "classic-layered": PresetProfile(
        preset_id="classic-layered",
        base_template=_base_template("classic-layered"),
        main_py_relpath="src/main.py",
        db_config_relpath="src/core/database.py",
        auth_package_relpath="src/auth",
        # CORS is intentionally NOT in this list: fastapi-default's shipped
        # main.py already imports CORSMiddleware and adds it conditionally
        # on settings.all_cors_origins, so the user only has to populate
        # BACKEND_CORS_ORIGINS in .env — no code edits needed.
        manual_wiring_note=(
            "fastapi-default's shipped src/main.py is preserved. The "
            "selections below need manual wiring there (CORS is already "
            "wired — set BACKEND_CORS_ORIGINS in .env to activate it)."
        ),
        extra_warning_targets=_NON_CORS_TARGETS,
        settings_relpath="src/core/config.py",
        shipped_paths=("/health",),
        items_store="in the JSON file src/mocks/mock_items.json",
        sql_items=True,
        items_layout="classic",
        store_files=(
            "src/mocks/__init__.py",
            "src/mocks/mock_items.json",
            "tests/test_item_store.py",
        ),
        store_dirs=("src/mocks",),
    ),
    "domain-starter": PresetProfile(
        preset_id="domain-starter",
        base_template=_base_template("domain-starter"),
        main_py_relpath="src/app/main.py",
        db_config_relpath="src/app/core/database.py",
        auth_package_relpath="src/app/domains/auth",
        manual_wiring_note=(
            "fastapi-domain-starter's shipped src/app/main.py is preserved. "
            "The selections below need manual wiring there (CORS is already "
            "wired — set BACKEND_CORS_ORIGINS in .env to activate it)."
        ),
        extra_warning_targets=_NON_CORS_TARGETS,
        settings_relpath="src/app/core/config.py",
        shipped_paths=("/health",),
        items_store="in process memory (src/app/db/memory.py)",
        sql_items=True,
        store_files=("src/app/db/__init__.py", "src/app/db/memory.py"),
        store_dirs=("src/app/db",),
    ),
}


def _package_root(main_py_relpath: str) -> str:
    """Dotted package the generated feature modules live in.

    ``src/main.py`` -> ``src``; ``src/app/main.py`` -> ``src.app``. Mirrors
    ``DynamicConfigGenerator.pkg`` so the import lines spliced into a
    preserved ``main.py`` match where the generator actually wrote them.
    """
    return _package_dir(main_py_relpath).replace("/", ".")


def _package_dir(main_py_relpath: str) -> str:
    """Project-relative directory of the application package (``src/app``)."""
    normalized = main_py_relpath.replace("\\", "/").strip("/")
    return normalized.rsplit("/", 1)[0] if "/" in normalized else "src"


def app_module_from_relpath(relpath: str) -> str:
    """Convert a project-relative ``main.py`` path into ``module:attr``.

    Single source of truth shared by the preset profiles (which know the
    layout up-front) and by ``runserver`` (which discovers ``main.py`` on
    disk). Both used to derive the dotted path independently, and the two
    implementations drifted for the ``src/app/main.py`` layout.
    """
    normalized = relpath.replace("\\", "/").strip("/")
    if normalized.endswith(".py"):
        normalized = normalized[: -len(".py")]
    module_part = normalized.replace("/", ".")
    return f"{module_part}:app"


#: Entrypoint assumed when ``main.py`` cannot be expressed relative to the
#: project (the historical ``src/main.py`` layout).
_FALLBACK_APP_MODULE = "src.main:app"


def app_module_from_main_path(project_dir: str, main_path: str) -> str:
    """Convert an absolute ``main.py`` location into ``module:attr``.

    ``os.path.relpath`` raises ``ValueError`` on Windows when the two paths
    are on different drives. Such a ``main.py`` is not inside the project, so
    the historical ``src.main:app`` entrypoint is returned instead of
    crashing.
    """
    try:
        relative = os.path.relpath(main_path, project_dir)
    except ValueError:
        return _FALLBACK_APP_MODULE
    return app_module_from_relpath(relative)


class PresetLayoutStrategist:
    """Single source of truth for preset → generation-layout decisions."""

    def __init__(self, preset_id: str | None) -> None:
        # Empty / None / unknown ids fall back to ``single-module`` so older
        # callers that pre-date the architecture-preset prompt keep working;
        # catalog aliases (``minimal``) resolve to the preset they name.
        canonical = (preset_id or "").strip() or _FALLBACK_PRESET_ID
        canonical = _CATALOG.preset_aliases.get(canonical, canonical)
        self.profile: PresetProfile = _PRESET_PROFILES.get(
            canonical, _PRESET_PROFILES[_FALLBACK_PRESET_ID]
        )

    @classmethod
    def supported_presets(cls) -> List[str]:
        """Return the ordered list of preset ids the strategist understands."""
        return list(_PRESET_PROFILES.keys())

    @property
    def preset_id(self) -> str:
        return self.profile.preset_id

    @property
    def base_template(self) -> str:
        return self.profile.base_template

    def generator_options(self) -> Dict[str, Any]:
        """Layout keyword arguments of ``DynamicConfigGenerator`` for this preset."""
        profile = self.profile
        return {
            "main_py_relpath": profile.main_py_relpath,
            "db_config_relpath": profile.db_config_relpath,
            "auth_package_relpath": profile.auth_package_relpath,
            "settings_relpath": profile.settings_relpath,
            "shipped_paths": profile.shipped_paths,
            "provide_pagination": profile.provide_pagination,
            "settings_in_main": profile.settings_in_main,
            "sql_items": profile.sql_items,
            "items_layout": profile.items_layout,
        }

    def uses_sql_items(self, config: Dict[str, Any]) -> bool:
        """Whether the example items API stores its items in the SQL database."""
        return self.profile.sql_items and _database_type(config) in _SQL_DATABASES

    def skipped_template_files(self, config: Dict[str, Any]) -> Tuple[str, ...]:
        """Template files the copy must leave out for this selection.

        With SQL-backed items the template's own store has no user left: the
        domain starter's in-memory store (``db/__init__.py``, ``db/memory.py``),
        fastapi-default's JSON file (``mocks/``) and its tests.
        Project-relative POSIX paths.
        """
        if not self.uses_sql_items(config):
            return ()
        return self.profile.store_files

    def skipped_template_dirs(self, config: Dict[str, Any]) -> Tuple[str, ...]:
        """Template directories left out because every file in them is skipped."""
        if not self.uses_sql_items(config):
            return ()
        return self.profile.store_dirs

    def settings_moved(self, config: Dict[str, Any]) -> bool:
        """Whether generation moves the settings out of ``main.py`` (single module)."""
        if not self.profile.settings_in_main:
            return False
        # Imported lazily: the generator module imports this one.
        from fastapi_fastkit.backend.project_builder.config_generator import (
            DynamicConfigGenerator,
        )

        generator = DynamicConfigGenerator(config, ".", **self.generator_options())
        return generator.settings_moved

    def main_py_target(self, project_dir: str) -> Path:
        """Absolute path where the dynamic main.py overlay should land."""
        return Path(project_dir) / self.profile.main_py_relpath

    @property
    def app_module(self) -> str:
        """Return the ``module:attr`` string uvicorn / Docker should target.

        Derived from ``main_py_relpath`` through :func:`app_module_from_relpath`
        so docker generation, ``runserver`` and any future
        container-orchestration code all agree on the entrypoint a given
        preset produces.
        """
        return app_module_from_relpath(self.profile.main_py_relpath)

    def db_config_target(self, project_dir: str) -> Path:
        """Absolute path for the generated database config module."""
        return Path(project_dir) / self.profile.db_config_relpath

    def compatibility_warnings(
        self, config: Dict[str, Any], wired: Sequence[str] = ()
    ) -> List[str]:
        """Return user-facing warnings for selections left unwired.

        Every preset keeps its template's ``main.py`` and gets the features
        spliced in through its anchors (:meth:`wire_generated_routers`).
        Every target is wirable, so this lists something only when
        ``main.py`` could not be found.

        Args:
            config: Interactive project configuration
            wired: Labels already spliced into ``main.py`` by
                :meth:`wire_generated_routers`, which therefore need no warning

        Returns:
            Warning strings, empty when nothing needs manual attention
        """
        already_wired = set(wired)
        affected = [
            label
            for label in self._affected_overlay_targets(config)
            if label not in already_wired
        ]
        if not affected:
            return []

        warnings: List[str] = []
        if self.profile.manual_wiring_note:
            warnings.append(self.profile.manual_wiring_note)
        warnings.append(
            "Affected selections (packages installed and any modules generated, "
            "but you must register them yourself in "
            + self.profile.main_py_relpath
            + " for the '"
            + self.profile.preset_id
            + "' preset): "
            + ", ".join(affected)
        )
        return warnings

    def _affected_overlay_targets(self, config: Dict[str, Any]) -> List[str]:
        """Detect which of the user's selections rely on main.py overlay."""
        return [
            label
            for label in self.profile.extra_warning_targets
            if label in _TARGETS_BY_LABEL
            and _TARGETS_BY_LABEL[label].applies(config)
            and _TARGETS_BY_LABEL[label].provides_path not in self.profile.shipped_paths
        ]

    def items_store_note(self, config: Dict[str, Any]) -> str:
        """One line saying the example items are not in the selected database.

        Empty unless a database is selected and the base template's items
        API keeps its items somewhere else (with SQL-backed items, only
        MongoDB and Redis keep them in the template's store).
        """
        if not (self.profile.items_store and _uses_database(config)):
            return ""
        if self.uses_sql_items(config):
            return ""
        if self.profile.items_layout == "domain":
            return ITEMS_MEMORY_NOTE
        return (
            "The example /items API keeps its items "
            f"{self.profile.items_store}, not in the selected database "
            f"({_database_type(config)}); replace that store to persist items."
        )

    def generation_notes(self, config: Dict[str, Any]) -> List[str]:
        """Informational lines for the generation summary (any preset)."""
        notes: List[str] = []
        if _utility_selected(config, UtilityChoice.PAGINATION):
            notes.append(PAGINATION_NOTE)
        items_note = self.items_store_note(config)
        if items_note:
            notes.append(items_note)
        if self.settings_moved(config):
            notes.append(SETTINGS_SPLIT_NOTE)
        notes.extend(auth_generation_notes(config, self.profile.auth_package_relpath))
        return notes

    def auth_route_conflicts(
        self, project_dir: str, config: Dict[str, Any]
    ) -> List[str]:
        """Warn about template routers that claim the generated auth paths.

        Scans the project's Python modules (outside the generated auth
        package) for ``APIRouter(prefix="/auth")`` / ``"/users"`` and
        ``@...("/auth/...")`` / ``("/users/...")`` routes. Data-driven, so a
        template that ships its own users or auth router is reported instead
        of silently answering next to (or shadowing) the generated one.

        Args:
            project_dir: Absolute path of the generated project
            config: Interactive project configuration

        Returns:
            One warning per conflicting module (empty when there is none or
            no authentication is generated)
        """
        if generated_auth(config) == NONE_CHOICE:
            return []
        root = Path(project_dir)
        package = root / _package_dir(self.profile.main_py_relpath)
        auth_dir = root / self.profile.auth_package_relpath
        warnings: List[str] = []
        if not package.is_dir():
            return warnings
        for path in sorted(package.rglob("*.py")):
            if auth_dir in path.parents:
                continue
            try:
                content, _ = read_text_preserving_newlines(path)
                tree = ast.parse(content)
            except (OSError, UnicodeDecodeError, SyntaxError):
                continue
            claimed = sorted(_claimed_auth_paths(tree))
            if claimed:
                relative = path.relative_to(root).as_posix()
                warnings.append(
                    f"{relative} already defines {', '.join(claimed)} routes; "
                    "the generated authentication routes use the same paths. "
                    "Keep one of them (or change a prefix)."
                )
        return warnings

    def wire_generated_routers(
        self, project_dir: str, config: Dict[str, Any]
    ) -> List[str]:
        """Splice generated features into the template's ``main.py``.

        Templates ship ``# fastkit:imports`` / ``# fastkit:routes`` anchors
        precisely so generated code can be added without rewriting the file.
        Each wirable target contributes imports (sorted into the template's
        import block) and module-level statements (placed below the routes
        anchor, which sits after ``app = FastAPI(...)``): router includes,
        mounted under ``settings.API_V1_PREFIX`` except root-level probes and
        the WebSocket endpoint, and ``setup_*(app)`` calls into generated
        modules. Anything not safely wirable is left to
        :meth:`compatibility_warnings`. The settings import is left out when
        ``main.py`` binds ``settings`` itself (a single module that keeps
        its settings).

        Args:
            project_dir: Absolute path of the generated project
            config: Interactive project configuration

        Returns:
            Labels of the features actually wired (empty when ``main.py`` is
            missing)
        """
        # Imported lazily: ``backend.main`` imports this module at load time.
        from fastapi_fastkit.backend.main import (
            insert_import_line,
            insert_statement_line,
        )

        main_path = self.main_py_target(project_dir)
        if not main_path.is_file():
            return []

        fields = {
            "pkg": _package_root(self.profile.main_py_relpath),
            "settings_module": _dotted_module(self.profile.settings_relpath),
            "auth_module": _dotted_module(self.profile.auth_package_relpath),
            "db_module": _dotted_module(self.profile.db_config_relpath),
        }
        content, newline = read_text_preserving_newlines(main_path)
        original = content
        wired: List[str] = []
        settings_import = _SETTINGS_IMPORT.format(**fields)
        settings_bound = _binds_at_top_level(content, "settings")

        affected = [
            _TARGETS_BY_LABEL[label]
            for label in self._affected_overlay_targets(config)
            if _TARGETS_BY_LABEL[label].is_wirable
        ]
        # Middleware goes right above the CORS block, in declared order, so
        # CORS stays outermost. Without a CORS block it joins the routes.
        for target in affected:
            if not target.middleware:
                continue
            for line in target.wiring[1]:
                placed = insert_before_cors(content, line.format(**fields))
                if placed is None:
                    break
                content = placed
        # Each statement lands right below the anchor, so targets and their
        # statements are inserted in reverse to keep the declared order.
        for target in reversed(affected):
            imports, statements = target.wiring
            for line in imports:
                line = line.format(**fields)
                if line == settings_import and settings_bound:
                    continue
                content = insert_import_line(content, line)
            for line in reversed(statements):
                content = insert_statement_line(content, line.format(**fields))
            wired.insert(0, target.label)

        if content != original:
            write_text_preserving_newlines(main_path, content, newline)

        return wired


#: The auth package's route prefixes; template routers using them collide.
_AUTH_PREFIXES = ("/auth", "/users")


def _claimed_auth_paths(tree: ast.Module) -> set[str]:
    """Auth / users prefixes a module's routers or routes declare."""
    claimed: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = ast.unparse(node.func)
        candidates: List[ast.expr] = []
        if name.endswith("APIRouter"):
            candidates = [kw.value for kw in node.keywords if kw.arg == "prefix"]
        elif name.rsplit(".", 1)[-1] in ("get", "post", "put", "patch", "delete"):
            candidates = node.args[:1]
        for value in candidates:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                for prefix in _AUTH_PREFIXES:
                    path = value.value.rstrip("/")
                    if path == prefix or path.startswith(prefix + "/"):
                        claimed.add(prefix)
    return claimed


def insert_before_cors(content: str, statement: str) -> str | None:
    """Insert ``statement`` above the module-level block that adds CORS.

    The block is the first top-level statement whose code calls
    ``add_middleware`` with ``CORSMiddleware``; comment lines directly above
    it stay attached to it. Middleware added before CORS ends up inside it
    (Starlette makes the last added middleware the outermost one).

    Args:
        content: Source of a ``main.py`` (``\\n`` line endings)
        statement: One module-level statement

    Returns:
        The updated source (unchanged when the statement is already there
        as code: a commented-out copy does not count), or None when the
        module has no CORS block (or does not parse)
    """
    # Imported lazily: ``backend.main`` imports this module at load time.
    from fastapi_fastkit.backend.main import statement_present

    if statement_present(content, statement):
        return content
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return None
    for node in tree.body:
        if any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr == "add_middleware"
            and call.args
            and ast.unparse(call.args[0]).endswith("CORSMiddleware")
            for call in ast.walk(node)
        ):
            lines = content.split("\n")
            index = node.lineno - 1
            while index > 0 and lines[index - 1].lstrip().startswith("#"):
                index -= 1
            lines[index:index] = [statement]
            return "\n".join(lines)
    return None


def auth_generation_notes(
    config: Dict[str, Any], auth_package_relpath: str
) -> List[str]:
    """Summary lines describing what the selected auth option generated.

    Args:
        config: Interactive project configuration
        auth_package_relpath: Directory of the generated auth package

    Returns:
        Informational lines (empty without an auth selection)
    """
    auth = generated_auth(config)
    if auth == NONE_CHOICE:
        return []
    db_type = _database_type(config)
    notes = [f"Authentication ({auth}): generated in {auth_package_relpath}/."]
    if auth in (AuthChoice.JWT, AuthChoice.SESSION) and db_type not in _SQL_DATABASES:
        if db_type == DatabaseChoice.MONGODB:
            notes.append(
                "Accounts are stored in the MongoDB 'users' collection "
                "(unique index on email, created on first registration)."
            )
        else:
            notes.append(
                "Accounts are kept IN MEMORY: they are lost on restart and not "
                "shared between worker processes. Select a database to persist them."
            )
    if auth in (AuthChoice.JWT, AuthChoice.SESSION, AuthChoice.FASTAPI_USERS) and (
        db_type in _SQL_DATABASES
    ):
        if config.get(FeatureAxis.MIGRATIONS) == MigrationsChoice.ALEMBIC:
            notes.append(
                "The users table is created by the initial Alembic revision: "
                "run `alembic upgrade head`."
            )
        else:
            notes.append(
                "The users table is created on startup when missing "
                "(no migrations selected)."
            )
    if auth == AuthChoice.SESSION:
        notes.append(
            "Demo account demo@example.com / demo-password works only with "
            "ENABLE_DEMO_USERS=true (refused unless ENVIRONMENT=development)."
        )
    if auth == AuthChoice.OAUTH2:
        notes.append(
            "Set GOOGLE_* / GITHUB_* client credentials in .env to enable a provider."
        )
    return notes


def _binds_at_top_level(content: str, name: str) -> bool:
    """Whether a top-level statement of the module binds ``name``.

    Imports, assignments, functions and classes count; a module that does
    not parse binds nothing.
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return False
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if any(
                (alias.asname or alias.name.split(".", 1)[0]) == name
                for alias in node.names
            ):
                return True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == name:
                return True
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                return True
    return False


def _dotted_module(relpath: str) -> str:
    """``src/app/core/config.py`` -> ``src.app.core.config``."""
    return relpath.replace("\\", "/").removesuffix(".py").replace("/", ".")


__all__ = [
    "ITEMS_MEMORY_NOTE",
    "OVERLAY_TARGETS",
    "OverlayTarget",
    "PAGINATION_NOTE",
    "SETTINGS_SPLIT_NOTE",
    "PresetLayoutStrategist",
    "PresetProfile",
    "app_module_from_main_path",
    "auth_generation_notes",
    "generated_auth",
    "insert_before_cors",
    "app_module_from_relpath",
]
