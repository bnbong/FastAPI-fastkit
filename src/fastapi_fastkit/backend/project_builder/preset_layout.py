# --------------------------------------------------------------------------
# Architecture-preset layout strategy for interactive project generation.
#
# Maps each architecture preset (issue #44) to the actual generation
# decisions interactive ``init`` makes:
#
#   - which template ships as the base scaffold,
#   - whether the dynamic ``main.py`` overlay should overwrite the shipped one,
#   - where database / auth config files should land so they sit next to the
#     template's existing structure rather than in a parallel ``src/config``,
#   - and which feature combinations need a "you must wire this up manually"
#     warning because the dynamic ``main.py`` overlay isn't applied.
#
# Keeping every preset's layout knowledge in one place lets the CLI flow stay
# linear ("ask the strategist where to write the file") instead of growing a
# branching maze of preset-specific if/else blocks.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

from fastapi_fastkit.core.settings import (
    NONE_CHOICE,
    AsyncTaskChoice,
    AuthChoice,
    CachingChoice,
    FeatureAxis,
    LoggingChoice,
    MonitoringChoice,
    UtilityChoice,
)
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_text_preserving_newlines,
)

# Canonical preset id used when a caller doesn't supply one. Picked to
# preserve pre-#45 behaviour: interactive ``init`` historically deployed
# ``fastapi-empty`` and regenerated ``src/main.py`` from feature flags.
_FALLBACK_PRESET_ID: str = "minimal"


def _utility_selected(config: Dict[str, Any], utility: str) -> bool:
    """Whether a multi-select ``utilities`` entry was picked."""
    return utility in set(config.get(FeatureAxis.UTILITIES) or [])


def _axis_is(config: Dict[str, Any], axis: str, choice: str) -> bool:
    """Whether a single-select axis holds exactly ``choice``."""
    return config.get(axis) == choice


@dataclass(frozen=True)
class ShippedCollection:
    """A list endpoint the base template already serves for one resource.

    Feature overlays that would generate a demo router for the same
    resource (see ``OverlayTarget.example_collection``) skip that router
    instead of shadowing the template's own endpoint.
    """

    #: Resource name, matched against ``OverlayTarget.example_collection``.
    name: str
    #: ``"<METHOD> <path>"`` of the list endpoint as the app serves it.
    endpoint: str
    #: Project-relative module that defines the list endpoint.
    module_relpath: str
    #: Response schema of one element of the list.
    schema: str


@dataclass(frozen=True)
class OverlayTarget:
    """One feature whose wiring normally lives in the dynamic main.py overlay.

    ``label`` is what the user sees in the warning, ``applies`` decides
    whether their configuration actually triggered it, and ``wiring`` (when
    present) is the import / statement pair that can be spliced into a
    template-shipped ``main.py`` through its ``# fastkit:`` anchors instead
    of only being warned about.

    A target whose generated router is a demo collection names that
    resource in ``example_collection``. When the preset's base template
    already ships that collection (``PresetProfile.shipped_collections``),
    the demo router is not generated and ``collection_wiring`` replaces
    ``wiring``; its statements are appended to the end of ``main.py``, after
    the template's own routers are included, preceded by ``collection_hint``
    as a comment.
    """

    label: str
    applies: Callable[[Dict[str, Any]], bool]
    #: ``(import lines, statement lines)`` rendered with ``{pkg}``.
    wiring: Tuple[Tuple[str, ...], Tuple[str, ...]] = ((), ())
    #: Resource the generated demo router serves as a collection, if any.
    example_collection: str = ""
    #: Module (relative to the application package) holding the demo router.
    example_module: str = ""
    #: Wiring used instead of ``wiring`` when the demo router is skipped.
    collection_wiring: Tuple[Tuple[str, ...], Tuple[str, ...]] = ((), ())
    #: Comment lines for ``collection_wiring`` (without ``# ``), each rendered
    #: with the fields of the matching :class:`ShippedCollection`.
    collection_hint: Tuple[str, ...] = ()
    #: One-line how-to shown with the manual-wiring warning, rendered with
    #: ``{auth_module}`` (dotted path of the generated auth module).
    manual_hint: str = ""

    @property
    def is_wirable(self) -> bool:
        return bool(self.wiring[0] or self.wiring[1])


#: Every feature the dynamic ``main.py`` overlay is responsible for. Presets
#: that preserve their template's ``main.py`` name the subset they care about
#: in ``PresetProfile.extra_warning_targets``.
OVERLAY_TARGETS: Tuple[OverlayTarget, ...] = (
    OverlayTarget(
        label="CORS",
        applies=lambda c: _utility_selected(c, UtilityChoice.CORS),
    ),
    OverlayTarget(
        label="Rate-Limiting",
        applies=lambda c: _utility_selected(c, UtilityChoice.RATE_LIMITING),
    ),
    OverlayTarget(
        label="WebSocket",
        applies=lambda c: _utility_selected(c, UtilityChoice.WEBSOCKET),
        wiring=(
            ("from {pkg}.features.websocket import router as websocket_router",),
            ("app.include_router(websocket_router)",),
        ),
    ),
    OverlayTarget(
        label="Pagination",
        applies=lambda c: _utility_selected(c, UtilityChoice.PAGINATION),
        wiring=(
            (
                "from fastapi_pagination import add_pagination",
                "from {pkg}.features.pagination import router as pagination_router",
            ),
            ("app.include_router(pagination_router)", "add_pagination(app)"),
        ),
        # The demo router serves ``GET /api/v1/items``; a template that already
        # has an items API keeps its own endpoint and only gets
        # ``add_pagination(app)`` plus a how-to comment.
        example_collection="items",
        example_module="features/pagination.py",
        collection_wiring=(
            ("from fastapi_pagination import add_pagination",),
            ("add_pagination(app)",),
        ),
        collection_hint=(
            "fastapi-pagination: this template already serves {endpoint},",
            "so no example pagination router was generated. To paginate that",
            "endpoint, edit {module_relpath}:",
            "    from fastapi_pagination import Page, paginate",
            "    @router.get(..., response_model=Page[{schema}])",
            "    ...",
            "        return paginate(items)",
            "?page= and ?size= then become query parameters, and the response",
            'body changes from a list to {{"items": [...], "total": ..., "page": ...,',
            '"size": ..., "pages": ...}}, so update the template\'s list test too.',
        ),
    ),
    OverlayTarget(
        label="Background tasks",
        applies=lambda c: c.get(FeatureAxis.ASYNC_TASKS, NONE_CHOICE)
        in (AsyncTaskChoice.CELERY, AsyncTaskChoice.DRAMATIQ),
        wiring=(
            ("from {pkg}.features.tasks import router as tasks_router",),
            ("app.include_router(tasks_router)",),
        ),
    ),
    # Caching is deliberately warn-only: mounting ``cache_router`` without the
    # ``FastAPICache.init`` lifespan hook would ship endpoints that raise at
    # request time, which is worse than an unmounted module plus a warning.
    OverlayTarget(
        label="Caching (Redis)",
        applies=lambda c: _axis_is(c, FeatureAxis.CACHING, CachingChoice.REDIS),
    ),
    # Warn-only: the package is installed but nothing is generated, and the
    # instrumentation must run at import time, right after ``app = FastAPI``.
    OverlayTarget(
        label="Prometheus",
        applies=lambda c: _axis_is(
            c, FeatureAxis.MONITORING, MonitoringChoice.PROMETHEUS
        ),
        manual_hint=(
            "Prometheus: add `Instrumentator().instrument(app).expose(app)` "
            "(from prometheus_fastapi_instrumentator) right after "
            "`app = FastAPI(...)`, not inside a lifespan handler."
        ),
    ),
    OverlayTarget(
        label="OpenTelemetry",
        applies=lambda c: _axis_is(
            c, FeatureAxis.MONITORING, MonitoringChoice.OPENTELEMETRY
        ),
    ),
    OverlayTarget(
        label="OAuth2 session middleware",
        applies=lambda c: _axis_is(c, FeatureAxis.AUTHENTICATION, AuthChoice.OAUTH2),
        manual_hint=(
            "OAuth2: import `auth_settings` and `router` from {auth_module}, then "
            "add `app.add_middleware(SessionMiddleware, "
            "secret_key=auth_settings.SECRET_KEY)` and "
            "`app.include_router(router)`."
        ),
    ),
    OverlayTarget(
        label="Session-based auth middleware",
        applies=lambda c: _axis_is(c, FeatureAxis.AUTHENTICATION, AuthChoice.SESSION),
        manual_hint=(
            "Session auth: import `auth_settings` and `router` from {auth_module}, "
            "then add `app.add_middleware(SessionMiddleware, "
            "secret_key=auth_settings.SECRET_KEY, "
            "max_age=auth_settings.SESSION_MAX_AGE)` and "
            "`app.include_router(router)`."
        ),
    ),
    OverlayTarget(
        label="Structured logging",
        applies=lambda c: _axis_is(c, FeatureAxis.LOGGING, LoggingChoice.STRUCTURED),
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


@dataclass(frozen=True)
class PresetProfile:
    """Per-preset generation decisions. Treat as a value object."""

    preset_id: str
    base_template: str
    regenerate_main: bool
    main_py_relpath: str
    db_config_relpath: str
    auth_config_relpath: str
    # Hint shown when ``regenerate_main`` is False and the user picked a
    # feature whose dynamic main.py overlay won't run. Empty string means
    # "no special note for this preset".
    manual_wiring_note: str = ""
    extra_warning_targets: Tuple[str, ...] = field(default_factory=tuple)
    # List endpoints the base template ships and keeps (only meaningful when
    # ``regenerate_main`` is False: a regenerated main.py does not mount the
    # template's routers, so nothing generated can shadow them).
    shipped_collections: Tuple[ShippedCollection, ...] = field(default_factory=tuple)


_PRESET_PROFILES: Dict[str, PresetProfile] = {
    "minimal": PresetProfile(
        preset_id="minimal",
        base_template="fastapi-empty",
        regenerate_main=True,
        main_py_relpath="src/main.py",
        db_config_relpath="src/config/database.py",
        auth_config_relpath="src/config/auth.py",
    ),
    "single-module": PresetProfile(
        preset_id="single-module",
        base_template="fastapi-single-module",
        regenerate_main=True,
        main_py_relpath="src/main.py",
        db_config_relpath="src/config/database.py",
        auth_config_relpath="src/config/auth.py",
    ),
    "classic-layered": PresetProfile(
        preset_id="classic-layered",
        base_template="fastapi-default",
        regenerate_main=False,
        main_py_relpath="src/main.py",
        db_config_relpath="src/core/database.py",
        auth_config_relpath="src/core/auth.py",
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
        shipped_collections=(
            ShippedCollection(
                name="items",
                endpoint="GET /items",
                module_relpath="src/api/routes/items.py",
                schema="ItemResponse",
            ),
        ),
    ),
    "domain-starter": PresetProfile(
        preset_id="domain-starter",
        base_template="fastapi-domain-starter",
        regenerate_main=False,
        main_py_relpath="src/app/main.py",
        db_config_relpath="src/app/core/database.py",
        auth_config_relpath="src/app/core/auth.py",
        manual_wiring_note=(
            "fastapi-domain-starter's shipped src/app/main.py is preserved. "
            "The selections below need manual wiring there (CORS is already "
            "wired — set BACKEND_CORS_ORIGINS in .env to activate it)."
        ),
        extra_warning_targets=_NON_CORS_TARGETS,
        shipped_collections=(
            ShippedCollection(
                name="items",
                endpoint="GET /api/v1/items",
                module_relpath="src/app/domains/items/router.py",
                schema="ItemRead",
            ),
        ),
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


def _wire_without_example(
    content: str, target: OverlayTarget, collection: ShippedCollection, pkg: str
) -> str:
    """Apply ``target.collection_wiring`` to a preserved ``main.py``.

    Imports go through the usual sorted insertion. The statements are
    appended to the end of the module, after the template's own
    ``include_router`` calls, so that anything that inspects the mounted
    routes at call time (``add_pagination``) sees the template's endpoints.
    The how-to comment from ``target.collection_hint`` precedes them.
    """
    # Imported lazily: ``backend.main`` imports this module at load time.
    from fastapi_fastkit.backend.main import insert_import_line

    imports, statements = target.collection_wiring
    for line in imports:
        content = insert_import_line(content, line.format(pkg=pkg))

    pending = [line.format(pkg=pkg) for line in statements]
    pending = [line for line in pending if line not in content]
    if not pending:
        return content

    fields = {
        "endpoint": collection.endpoint,
        "module_relpath": collection.module_relpath,
        "schema": collection.schema,
    }
    block = [f"# {line.format(**fields)}".rstrip() for line in target.collection_hint]
    block.extend(pending)
    # Two blank lines keep the block valid after a top-level function too.
    return content.rstrip("\n") + "\n\n\n" + "\n".join(block) + "\n"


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
        # Empty / None / unknown ids fall back to ``minimal`` so older callers
        # that pre-date the architecture-preset prompt keep working.
        canonical = (preset_id or _FALLBACK_PRESET_ID).strip()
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

    @property
    def should_regenerate_main(self) -> bool:
        return self.profile.regenerate_main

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

    def auth_config_target(self, project_dir: str) -> Path:
        """Absolute path for the generated authentication config module."""
        return Path(project_dir) / self.profile.auth_config_relpath

    def compatibility_warnings(
        self, config: Dict[str, Any], wired: Sequence[str] = ()
    ) -> List[str]:
        """Return user-facing warnings for unsupported preset/feature mixes.

        The dynamic ``main.py`` overlay (middleware wiring, Prometheus
        instrumentation, feature router mounting) only runs for presets that
        regenerate ``main.py``. For the other presets we keep the
        template-shipped ``main.py`` intact and surface a single warning
        listing the affected features so users know to wire them up
        themselves rather than assuming the package install was enough.

        Args:
            config: Interactive project configuration
            wired: Labels already spliced into ``main.py`` by
                :meth:`wire_generated_routers`, which therefore need no warning

        Returns:
            Warning strings, empty when nothing needs manual attention
        """
        if self.profile.regenerate_main:
            return []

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
        auth_module = self.profile.auth_config_relpath.removesuffix(".py").replace(
            "/", "."
        )
        for label in affected:
            hint = _TARGETS_BY_LABEL[label].manual_hint
            if hint:
                warnings.append(hint.format(auth_module=auth_module))
        return warnings

    def _affected_overlay_targets(self, config: Dict[str, Any]) -> List[str]:
        """Detect which of the user's selections rely on main.py overlay."""
        return [
            label
            for label in self.profile.extra_warning_targets
            if label in _TARGETS_BY_LABEL and _TARGETS_BY_LABEL[label].applies(config)
        ]

    def skipped_example_routers(
        self, config: Dict[str, Any]
    ) -> List[Tuple[OverlayTarget, ShippedCollection]]:
        """Selected features whose demo router the base template would clash with.

        A feature that generates a demo collection router (for example the
        pagination demo on ``GET /api/v1/items``) is not given that router
        when the base template already serves the same collection: the demo
        would shadow or duplicate the template's own endpoint.

        Args:
            config: Interactive project configuration

        Returns:
            ``(target, shipped collection)`` pairs, empty for presets that
            regenerate ``main.py`` (they do not mount the template's routers)
        """
        if self.profile.regenerate_main:
            return []
        shipped = {
            collection.name: collection
            for collection in self.profile.shipped_collections
        }
        return [
            (target, shipped[target.example_collection])
            for target in OVERLAY_TARGETS
            if target.example_collection in shipped and target.applies(config)
        ]

    def skipped_example_labels(self, config: Dict[str, Any]) -> List[str]:
        """Labels of :meth:`skipped_example_routers`, for the config generator."""
        return [target.label for target, _ in self.skipped_example_routers(config)]

    def skipped_example_notes(self, config: Dict[str, Any]) -> List[str]:
        """One user-facing line per demo router that was not generated."""
        package_dir = _package_dir(self.profile.main_py_relpath)
        return [
            f"{target.label}: the base template already serves "
            f"{collection.endpoint} ({collection.module_relpath}), so the example "
            f"router {package_dir}/{target.example_module} was not generated. "
            f"See the comment at the end of {self.profile.main_py_relpath} "
            "for how to apply it to the existing endpoint."
            for target, collection in self.skipped_example_routers(config)
        ]

    def wire_generated_routers(
        self, project_dir: str, config: Dict[str, Any]
    ) -> List[str]:
        """Splice generated feature routers into a preserved ``main.py``.

        Presets that keep their template's ``main.py`` used to leave every
        generated router (background tasks, WebSocket, pagination) sitting on
        disk unmounted. Templates ship ``# fastkit:imports`` /
        ``# fastkit:routes`` anchors precisely so generated code can be added
        without rewriting the file, so we use them here and fall back to a
        warning for anything not safely wirable.

        Args:
            project_dir: Absolute path of the generated project
            config: Interactive project configuration

        Returns:
            Labels of the features actually wired (empty when the preset
            regenerates ``main.py``, or when ``main.py`` is missing)
        """
        if self.profile.regenerate_main:
            return []

        # Imported lazily: ``backend.main`` imports this module at load time.
        from fastapi_fastkit.backend.main import (
            insert_import_line,
            insert_statement_line,
        )

        main_path = self.main_py_target(project_dir)
        if not main_path.is_file():
            return []

        pkg = _package_root(self.profile.main_py_relpath)
        content, newline = read_text_preserving_newlines(main_path)
        original = content
        wired: List[str] = []
        skipped = {
            target.label: collection
            for target, collection in self.skipped_example_routers(config)
        }

        for label in self.profile.extra_warning_targets:
            target = _TARGETS_BY_LABEL.get(label)
            if target is None or not target.is_wirable:
                continue
            if not target.applies(config):
                continue

            collection = skipped.get(label)
            if collection is not None:
                content = _wire_without_example(content, target, collection, pkg)
                wired.append(label)
                continue

            imports, statements = target.wiring
            for line in imports:
                content = insert_import_line(content, line.format(pkg=pkg))
            for line in statements:
                content = insert_statement_line(content, line.format(pkg=pkg))
            wired.append(label)

        if content != original:
            write_text_preserving_newlines(main_path, content, newline)

        return wired


__all__ = [
    "OVERLAY_TARGETS",
    "OverlayTarget",
    "PresetLayoutStrategist",
    "PresetProfile",
    "ShippedCollection",
    "app_module_from_main_path",
    "app_module_from_relpath",
]
