# --------------------------------------------------------------------------
# Tests for project_builder.preset_layout.
#
# Covers each preset's static layout decisions plus the compatibility
# warnings surfaced when a preset preserves the template-shipped main.py.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import dataclasses
from pathlib import Path

import pytest

from fastapi_fastkit.backend.project_builder.config_generator import (
    DynamicConfigGenerator,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PAGINATION_NOTE,
    PresetLayoutStrategist,
    auth_generation_notes,
    generated_auth,
    insert_before_cors,
)


class TestSupportedPresets:
    """Sanity checks for the canonical preset list."""

    def test_the_three_presets_listed_in_order(self) -> None:
        assert PresetLayoutStrategist.supported_presets() == [
            "single-module",
            "classic-layered",
            "domain-starter",
        ]


class TestBaseTemplateMapping:
    """Each preset must point at a real shipped template."""

    @pytest.mark.parametrize(
        "preset_id, expected_base",
        [
            ("single-module", "fastapi-single-module"),
            ("classic-layered", "fastapi-default"),
            ("domain-starter", "fastapi-domain-starter"),
        ],
    )
    def test_base_template_for_each_preset(
        self, preset_id: str, expected_base: str
    ) -> None:
        strategist = PresetLayoutStrategist(preset_id)
        assert strategist.base_template == expected_base

    def test_minimal_is_an_alias_of_single_module(self) -> None:
        """fastkit 1.x configs and project metadata name ``minimal``."""
        strategist = PresetLayoutStrategist("minimal")
        assert strategist.preset_id == "single-module"
        assert strategist.base_template == "fastapi-single-module"
        assert PresetLayoutStrategist(" minimal ").preset_id == "single-module"

    def test_unknown_preset_falls_back_to_single_module(self) -> None:
        strategist = PresetLayoutStrategist("not-a-real-preset")
        assert strategist.preset_id == "single-module"
        assert strategist.base_template == "fastapi-single-module"

    def test_none_preset_falls_back_to_single_module(self) -> None:
        strategist = PresetLayoutStrategist(None)
        assert strategist.preset_id == "single-module"

    @pytest.mark.parametrize("preset_id", ["", "   "])
    def test_empty_preset_falls_back_to_single_module(self, preset_id: str) -> None:
        strategist = PresetLayoutStrategist(preset_id)
        assert strategist.preset_id == "single-module"


class TestRegenerationPolicy:
    """No preset regenerates main.py: the template's module is wired instead."""

    @pytest.mark.parametrize(
        "preset_id",
        ["minimal", "single-module", "classic-layered", "domain-starter"],
    )
    def test_main_py_is_never_a_generated_file(
        self, preset_id: str, tmp_path: Path
    ) -> None:
        strategist = PresetLayoutStrategist(preset_id)
        generator = DynamicConfigGenerator(
            {"database": {"type": "SQLite"}, "authentication": "JWT"},
            str(tmp_path),
            **strategist.generator_options(),
        )
        assert strategist.profile.main_py_relpath not in generator.build_artifacts()

    @pytest.mark.parametrize(
        "preset_id, settings_in_main, sql_items, items_layout",
        [
            ("minimal", True, False, "domain"),
            ("single-module", True, False, "domain"),
            ("classic-layered", False, True, "classic"),
            ("domain-starter", False, True, "domain"),
        ],
    )
    def test_generator_options_carry_the_layout(
        self,
        preset_id: str,
        settings_in_main: bool,
        sql_items: bool,
        items_layout: str,
    ) -> None:
        strategist = PresetLayoutStrategist(preset_id)
        options = strategist.generator_options()

        assert options["main_py_relpath"] == strategist.profile.main_py_relpath
        assert options["settings_relpath"] == strategist.profile.settings_relpath
        assert options["shipped_paths"] == ("/health",)
        assert options["settings_in_main"] is settings_in_main
        assert options["sql_items"] is sql_items
        assert options["items_layout"] == items_layout


class TestFileTargets:
    """Generated files land at preset-appropriate paths."""

    @pytest.mark.parametrize(
        "preset_id, expected_main, expected_db, expected_auth",
        [
            (
                "minimal",
                "src/main.py",
                "src/core/database.py",
                "src/auth",
            ),
            (
                "single-module",
                "src/main.py",
                "src/core/database.py",
                "src/auth",
            ),
            (
                "classic-layered",
                "src/main.py",
                "src/core/database.py",
                "src/auth",
            ),
            (
                "domain-starter",
                "src/app/main.py",
                "src/app/core/database.py",
                "src/app/domains/auth",
            ),
        ],
    )
    def test_targets_match_documented_matrix(
        self,
        preset_id: str,
        expected_main: str,
        expected_db: str,
        expected_auth: str,
    ) -> None:
        strategist = PresetLayoutStrategist(preset_id)
        project = "/proj"

        assert strategist.main_py_target(project) == Path(project) / expected_main
        assert strategist.db_config_target(project) == Path(project) / expected_db
        assert strategist.profile.auth_package_relpath == expected_auth


class TestAppModule:
    """The ``app_module`` property must match each preset's main.py path."""

    @pytest.mark.parametrize(
        "preset_id, expected_app_module",
        [
            ("minimal", "src.main:app"),
            ("single-module", "src.main:app"),
            ("classic-layered", "src.main:app"),
            ("domain-starter", "src.app.main:app"),
        ],
    )
    def test_app_module_matches_main_py_path(
        self, preset_id: str, expected_app_module: str
    ) -> None:
        strategist = PresetLayoutStrategist(preset_id)
        assert strategist.app_module == expected_app_module


class TestCompatibilityWarnings:
    """Warnings list the selections a missing main.py could not take."""

    def test_minimal_warns_like_single_module(self) -> None:
        strategist = PresetLayoutStrategist("minimal")
        config = {"utilities": ["CORS", "Rate-Limiting"], "monitoring": "Prometheus"}
        warnings = strategist.compatibility_warnings(config)
        assert "Rate-Limiting, Prometheus" in warnings[1]
        assert "CORS" not in warnings[1]

    def test_single_module_cors_needs_no_warning(self) -> None:
        strategist = PresetLayoutStrategist("single-module")
        config = {"utilities": ["CORS"]}
        assert strategist.compatibility_warnings(config) == []

    def test_classic_layered_warns_on_rate_limiting(self) -> None:
        strategist = PresetLayoutStrategist("classic-layered")
        config = {"utilities": ["Rate-Limiting"], "monitoring": "None"}
        warnings = strategist.compatibility_warnings(config)
        # Two lines: the manual-wiring note and the affected-features list.
        assert len(warnings) == 2
        assert any("Rate-Limiting" in line for line in warnings)
        assert any("classic-layered" in line for line in warnings)

    def test_domain_starter_warns_on_prometheus(self) -> None:
        strategist = PresetLayoutStrategist("domain-starter")
        config = {"utilities": [], "monitoring": "Prometheus"}
        warnings = strategist.compatibility_warnings(config)
        assert any("Prometheus" in line for line in warnings)
        assert any("domain-starter" in line for line in warnings)

    def test_preserve_main_silent_for_cors_only(self) -> None:
        """CORS alone must NOT fire a warning on preserve-main presets.

        Both fastapi-default and fastapi-domain-starter already wire
        CORSMiddleware in their shipped main.py, conditional on
        ``settings.all_cors_origins`` — picking CORS in the wizard only
        means the user needs to populate BACKEND_CORS_ORIGINS in .env.
        """
        for preset_id in ("classic-layered", "domain-starter"):
            strategist = PresetLayoutStrategist(preset_id)
            config = {"utilities": ["CORS"], "monitoring": "None"}
            assert (
                strategist.compatibility_warnings(config) == []
            ), f"{preset_id} should not warn for CORS-only selection"

    def test_classic_layered_silent_when_no_overlay_features(self) -> None:
        strategist = PresetLayoutStrategist("classic-layered")
        # Database / auth only: mounting the readiness probe and the auth
        # routes is all main.py needs, and the anchors take care of both.
        config = {
            "database": {"type": "PostgreSQL"},
            "authentication": "JWT",
            "utilities": [],
            "monitoring": "None",
        }
        wired = ["Database lifespan", "Readiness probe", "Authentication routes"]
        assert strategist.compatibility_warnings(config, wired=wired) == []
        assert (
            strategist.compatibility_warnings(
                {"authentication": "JWT"}, wired=["Authentication routes"]
            )
            == []
        )

    def test_domain_starter_collects_multiple_warnings(self) -> None:
        strategist = PresetLayoutStrategist("domain-starter")
        config = {
            # CORS is intentionally included here too: it must NOT show up
            # in the *affected-selections* line, since the shipped main.py
            # already wires it. (The leading manual-wiring note may still
            # mention CORS informationally — "CORS is already wired —
            # set BACKEND_CORS_ORIGINS in .env" — so we scope the strict
            # check to the affected-features line.)
            "utilities": ["CORS", "Rate-Limiting"],
            "monitoring": "Prometheus",
        }
        warnings = strategist.compatibility_warnings(config)
        affected_line = next(
            (line for line in warnings if line.startswith("Affected selections")),
            "",
        )
        assert affected_line, f"expected an 'Affected selections' line, got: {warnings}"
        assert "CORS" not in affected_line, (
            "CORS is pre-wired in the shipped main.py; affected-selections "
            "list must omit it"
        )
        assert "Rate-Limiting" in affected_line
        assert "Prometheus" in affected_line


class TestNewOverlayWarningTargets:
    """Presets preserving main.py must warn about every overlay-only feature."""

    @pytest.mark.parametrize(
        "config,expected",
        [
            ({"async_tasks": "Celery"}, "Background tasks"),
            ({"caching": "Redis"}, "Caching (Redis)"),
            ({"utilities": ["WebSocket"]}, "WebSocket"),
            ({"authentication": "OAuth2"}, "Session middleware"),
            ({"authentication": "Session-based"}, "Authentication routes"),
            ({"monitoring": "Loguru"}, "Loguru"),
            ({"database": {"type": "SQLite"}}, "Readiness probe"),
            ({"database": {"type": "MongoDB"}}, "Database lifespan"),
            ({"logging": "structured"}, "Structured logging"),
            ({"monitoring": "OpenTelemetry"}, "OpenTelemetry"),
        ],
    )
    def test_classic_layered_warns(self, config: dict, expected: str) -> None:
        # given / when
        warnings = PresetLayoutStrategist("classic-layered").compatibility_warnings(
            config
        )

        # then
        assert any(expected in line for line in warnings), warnings

    def test_domain_starter_warns_on_celery(self) -> None:
        warnings = PresetLayoutStrategist("domain-starter").compatibility_warnings(
            {"async_tasks": "Dramatiq"}
        )
        assert any("Background tasks" in line for line in warnings)

    def test_wired_features_are_not_warned_about(self) -> None:
        strategist = PresetLayoutStrategist("classic-layered")
        config = {"utilities": ["WebSocket"], "monitoring": "Prometheus"}

        warnings = strategist.compatibility_warnings(config, wired=["WebSocket"])

        affected = next(
            line for line in warnings if line.startswith("Affected selections")
        )
        assert "WebSocket" not in affected
        assert "Prometheus" in affected


class TestWireGeneratedRouters:
    """The anchor-based auto-registration of generated feature routers."""

    MAIN_PY = (
        "from fastapi import FastAPI\n"
        "\n"
        "# fastkit:imports\n"
        "\n"
        "app = FastAPI()\n"
        "\n"
        "# fastkit:routes\n"
        "app.include_router(api_router)\n"
    )

    def test_single_module_without_main_py_wires_nothing(self, tmp_path: Path) -> None:
        strategist = PresetLayoutStrategist("minimal")
        assert (
            strategist.wire_generated_routers(str(tmp_path), {"async_tasks": "Celery"})
            == []
        )

    def test_missing_main_py_is_a_no_op(self, tmp_path: Path) -> None:
        strategist = PresetLayoutStrategist("classic-layered")
        assert (
            strategist.wire_generated_routers(str(tmp_path), {"async_tasks": "Celery"})
            == []
        )

    def test_routers_are_inserted_at_anchors(self, tmp_path: Path) -> None:
        # given
        main_py = tmp_path / "src" / "main.py"
        main_py.parent.mkdir(parents=True)
        main_py.write_text(self.MAIN_PY, encoding="utf-8")
        strategist = PresetLayoutStrategist("classic-layered")

        # when
        wired = strategist.wire_generated_routers(
            str(tmp_path),
            {"async_tasks": "Celery", "utilities": ["WebSocket", "Pagination"]},
        )

        # then
        content = main_py.read_text(encoding="utf-8")
        assert wired == ["Background tasks", "WebSocket"]
        assert "from src.features.tasks import router as tasks_router" in content
        assert "from src.features import websocket" in content
        assert "from src.core.config import settings" in content
        # F10: business routers under the API prefix, the WebSocket at the root.
        assert (
            "app.include_router(tasks_router, prefix=settings.API_V1_PREFIX)" in content
        )
        assert "app.include_router(websocket.router)\n" in content
        assert (
            "app.include_router(websocket.api_router, prefix=settings.API_V1_PREFIX)"
            in content
        )
        assert "pagination" not in content
        # Declared order is kept below the anchor, above the template's router.
        assert (
            content.index("tasks_router, prefix")
            < content.index("websocket.router)")
            < content.index("websocket.api_router")
            < content.index("app.include_router(api_router)")
        )

    def test_domain_starter_uses_nested_package_root(self, tmp_path: Path) -> None:
        # given
        main_py = tmp_path / "src" / "app" / "main.py"
        main_py.parent.mkdir(parents=True)
        main_py.write_text(self.MAIN_PY, encoding="utf-8")
        strategist = PresetLayoutStrategist("domain-starter")

        # when
        wired = strategist.wire_generated_routers(
            str(tmp_path), {"async_tasks": "Celery"}
        )

        # then
        content = main_py.read_text(encoding="utf-8")
        assert wired == ["Background tasks"]
        assert "from src.app.features.tasks import router as tasks_router" in content
        assert "from src.app.core.config import settings" in content

    def test_module_level_setup_is_wired_after_the_app_exists(
        self, tmp_path: Path
    ) -> None:
        main_py = tmp_path / "src" / "main.py"
        main_py.parent.mkdir(parents=True)
        main_py.write_text(self.MAIN_PY, encoding="utf-8")
        config = {
            "caching": "Redis",
            "monitoring": "Prometheus",
            "logging": "structured",
            "utilities": ["Rate-Limiting"],
        }

        wired = PresetLayoutStrategist("classic-layered").wire_generated_routers(
            str(tmp_path), config
        )

        content = main_py.read_text(encoding="utf-8")
        assert wired == [
            "Structured logging",
            "Rate-Limiting",
            "Prometheus",
            "Caching (Redis)",
            "Readiness probe",
        ]
        for statement in (
            "setup_logging(app)",
            "setup_rate_limiting(app)",
            'Instrumentator().instrument(app).expose(app, tags=["monitoring"])',
            "app.include_router(cache_router, prefix=settings.API_V1_PREFIX)",
            "app.include_router(readiness_router)",
        ):
            assert content.index("app = FastAPI()") < content.index(statement)
        assert "from prometheus_fastapi_instrumentator import Instrumentator" in content
        ast.parse(content)
        assert (
            PresetLayoutStrategist("classic-layered").compatibility_warnings(
                config, wired=wired
            )
            == []
        )

    def test_wiring_twice_changes_nothing_and_keeps_crlf(self, tmp_path: Path) -> None:
        main_py = tmp_path / "src" / "main.py"
        main_py.parent.mkdir(parents=True)
        main_py.write_bytes(self.MAIN_PY.replace("\n", "\r\n").encode())
        strategist = PresetLayoutStrategist("classic-layered")
        config = {"utilities": ["WebSocket", "Rate-Limiting"]}

        strategist.wire_generated_routers(str(tmp_path), config)
        once = main_py.read_bytes()
        strategist.wire_generated_routers(str(tmp_path), config)

        assert main_py.read_bytes() == once
        assert once.count(b"\n") == once.count(b"\r\n")
        assert once.count(b"setup_rate_limiting(app)\r\n") == 1

    def test_template_serving_ready_gets_no_generated_probe(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        strategist = PresetLayoutStrategist("classic-layered")
        monkeypatch.setattr(
            strategist,
            "profile",
            dataclasses.replace(
                strategist.profile, shipped_paths=("/health", "/ready")
            ),
        )
        main_py = tmp_path / "src" / "main.py"
        main_py.parent.mkdir(parents=True)
        main_py.write_text(self.MAIN_PY, encoding="utf-8")
        config = {"database": {"type": "SQLite"}}

        wired = strategist.wire_generated_routers(str(tmp_path), config)

        assert wired == ["Database lifespan"]
        assert strategist.compatibility_warnings(config, wired=wired) == []
        assert "readiness" not in main_py.read_text(encoding="utf-8")


class TestDatabaseLifespanWiring:
    """The database module's lifespan router is included, nothing is manual."""

    MAIN_PY = TestWireGeneratedRouters.MAIN_PY

    @pytest.mark.parametrize(
        ("preset", "main_relpath", "module"),
        [
            ("classic-layered", "src/main.py", "src.core.database"),
            ("domain-starter", "src/app/main.py", "src.app.core.database"),
        ],
    )
    @pytest.mark.parametrize("database", ["MongoDB", "SQLite", "PostgreSQL", "Redis"])
    def test_lifespan_router_is_included_before_feature_routers(
        self, tmp_path: Path, preset: str, main_relpath: str, module: str, database: str
    ) -> None:
        # given
        main_py = tmp_path.joinpath(*main_relpath.split("/"))
        main_py.parent.mkdir(parents=True)
        main_py.write_text(self.MAIN_PY, encoding="utf-8")
        strategist = PresetLayoutStrategist(preset)
        config = {"database": {"type": database}, "authentication": "JWT"}

        # when
        wired = strategist.wire_generated_routers(str(tmp_path), config)

        # then
        content = main_py.read_text(encoding="utf-8")
        assert wired[0] == "Database lifespan"
        assert f"from {module} import lifespan_router as database_lifespan" in content
        # First included: it starts before the auth router's table creation
        # and shuts down after it.
        assert (
            content.index("app.include_router(database_lifespan)")
            < content.index("app.include_router(readiness_router)")
            < content.index("app.include_router(auth_router")
        )
        assert strategist.compatibility_warnings(config, wired=wired) == []
        ast.parse(content)

    def test_mongodb_leaves_no_manual_step(self) -> None:
        config = {"database": {"type": "MongoDB"}, "authentication": "JWT"}
        strategist = PresetLayoutStrategist("classic-layered")

        notes = strategist.generation_notes(config)

        assert not any("yourself" in note for note in notes)

    def test_no_database_wires_no_lifespan(self, tmp_path: Path) -> None:
        main_py = tmp_path / "src" / "main.py"
        main_py.parent.mkdir(parents=True)
        main_py.write_text(self.MAIN_PY, encoding="utf-8")

        wired = PresetLayoutStrategist("classic-layered").wire_generated_routers(
            str(tmp_path), {"authentication": "JWT"}
        )

        assert "Database lifespan" not in wired
        assert "lifespan" not in main_py.read_text(encoding="utf-8")


class TestGenerationNotes:
    @pytest.mark.parametrize("preset", PresetLayoutStrategist.supported_presets())
    def test_pagination_prints_one_info_line(self, preset: str) -> None:
        strategist = PresetLayoutStrategist(preset)

        notes = strategist.generation_notes({"utilities": ["Pagination"]})

        assert notes == [PAGINATION_NOTE]
        assert "core/pagination.py" in notes[0]
        assert strategist.generation_notes({"utilities": ["CORS"]}) == []


class TestProfiles:
    @pytest.mark.parametrize(
        ("preset", "settings", "pagination"),
        [
            ("minimal", "src/core/config.py", True),
            ("single-module", "src/core/config.py", True),
            ("classic-layered", "src/core/config.py", False),
            ("domain-starter", "src/app/core/config.py", False),
        ],
    )
    def test_settings_module_and_pagination(
        self, preset: str, settings: str, pagination: bool
    ) -> None:
        profile = PresetLayoutStrategist(preset).profile

        assert profile.settings_relpath == settings
        assert profile.provide_pagination is pagination


# --------------------------------------------------------------------------
# Authentication wiring for presets that keep the template main.py
# --------------------------------------------------------------------------

CORS_MAIN_PY = (
    "from fastapi import FastAPI\n"
    "from starlette.middleware.cors import CORSMiddleware\n"
    "\n"
    "from src.core.config import settings\n"
    "\n"
    "# fastkit:imports\n"
    "\n"
    "app = FastAPI()\n"
    "\n"
    "# CORS comment that belongs to the block below.\n"
    "if settings.all_cors_origins:\n"
    "    app.add_middleware(CORSMiddleware, allow_origins=settings.all_cors_origins)\n"
    "\n"
    "# fastkit:routes\n"
)


def _wire(tmp_path: Path, preset: str, config: dict) -> str:
    strategist = PresetLayoutStrategist(preset)
    main_py = tmp_path / strategist.profile.main_py_relpath
    main_py.parent.mkdir(parents=True, exist_ok=True)
    main_py.write_text(CORS_MAIN_PY, encoding="utf-8")
    strategist.wire_generated_routers(str(tmp_path), config)
    return main_py.read_text(encoding="utf-8")


class TestAuthWiring:
    @pytest.mark.parametrize(
        ("preset", "package"),
        [("classic-layered", "src.auth"), ("domain-starter", "src.app.domains.auth")],
    )
    @pytest.mark.parametrize("auth", ["JWT", "Session-based", "OAuth2"])
    def test_auth_router_is_mounted_under_the_api_prefix(
        self, tmp_path: Path, preset: str, package: str, auth: str
    ) -> None:
        source = _wire(tmp_path, preset, {"authentication": auth})

        assert f"from {package}.router import router as auth_router" in source
        statements = [ast.unparse(node) for node in ast.parse(source).body]
        assert (
            "app.include_router(auth_router, prefix=settings.API_V1_PREFIX)"
            in statements
        )

    @pytest.mark.parametrize("auth", ["Session-based", "OAuth2"])
    def test_session_middleware_is_added_before_cors(
        self, tmp_path: Path, auth: str
    ) -> None:
        source = _wire(
            tmp_path,
            "classic-layered",
            {"authentication": auth, "utilities": ["Rate-Limiting"]},
        )

        lines = source.split("\n")
        session = lines.index("add_session_middleware(app)")
        rate_limit = lines.index("setup_rate_limiting(app)")
        comment = lines.index("# CORS comment that belongs to the block below.")
        # Added earlier = inner: CORS (added last) wraps both.
        assert rate_limit < session < comment
        assert "from src.auth.middleware import add_session_middleware" in source

    def test_jwt_adds_no_session_middleware(self, tmp_path: Path) -> None:
        source = _wire(tmp_path, "classic-layered", {"authentication": "JWT"})

        assert "add_session_middleware" not in source

    def test_wiring_is_idempotent(self, tmp_path: Path) -> None:
        strategist = PresetLayoutStrategist("classic-layered")
        config = {"authentication": "Session-based"}
        once = _wire(tmp_path, "classic-layered", config)

        strategist.wire_generated_routers(str(tmp_path), config)

        assert (tmp_path / "src" / "main.py").read_text(encoding="utf-8") == once

    def test_fastapi_users_without_sql_database_is_not_wired(
        self, tmp_path: Path
    ) -> None:
        config = {"authentication": "FastAPI-Users", "database": {"type": "MongoDB"}}

        source = _wire(tmp_path, "classic-layered", config)

        assert "auth_router" not in source
        assert generated_auth(config) == "None"
        assert generated_auth({**config, "database": {"type": "SQLite"}}) == (
            "FastAPI-Users"
        )

    def test_no_auth_option_needs_manual_wiring(self) -> None:
        for auth in ("JWT", "Session-based", "OAuth2"):
            warnings = PresetLayoutStrategist("domain-starter").compatibility_warnings(
                {"authentication": auth},
                wired=["Authentication routes", "Session middleware"],
            )
            assert warnings == [], auth


class TestInsertBeforeCors:
    def test_goes_above_the_comment_attached_to_the_cors_block(self) -> None:
        updated = insert_before_cors(CORS_MAIN_PY, "setup(app)")

        assert updated is not None
        assert "app = FastAPI()\n\nsetup(app)\n# CORS comment" in updated

    def test_unchanged_when_the_statement_is_present(self) -> None:
        once = insert_before_cors(CORS_MAIN_PY, "setup(app)")

        assert insert_before_cors(once or "", "setup(app)") == once

    @pytest.mark.parametrize(
        "content", ["app = FastAPI()\n", "def broken(:\n", "app.add_middleware()\n"]
    )
    def test_none_without_a_cors_block(self, content: str) -> None:
        assert insert_before_cors(content, "setup(app)") is None

    def test_falls_back_to_the_routes_anchor_without_cors(self, tmp_path: Path) -> None:
        strategist = PresetLayoutStrategist("classic-layered")
        main_py = tmp_path / "src" / "main.py"
        main_py.parent.mkdir(parents=True)
        main_py.write_text(
            "from fastapi import FastAPI\n\n# fastkit:imports\n\napp = FastAPI()\n"
            "\n# fastkit:routes\n",
            encoding="utf-8",
        )

        strategist.wire_generated_routers(str(tmp_path), {"authentication": "OAuth2"})

        source = main_py.read_text(encoding="utf-8")
        assert source.index("# fastkit:routes") < source.index(
            "add_session_middleware(app)"
        )


class TestAuthRouteConflicts:
    def test_template_router_with_auth_prefix_is_reported(self, tmp_path: Path) -> None:
        routes = tmp_path / "src" / "api" / "routes"
        routes.mkdir(parents=True)
        (routes / "users.py").write_text(
            'from fastapi import APIRouter\nrouter = APIRouter(prefix="/users")\n',
            encoding="utf-8",
        )
        (routes / "login.py").write_text(
            "from fastapi import APIRouter\nrouter = APIRouter()\n"
            '@router.post("/auth/login")\ndef login(): ...\n',
            encoding="utf-8",
        )
        (routes / "broken.py").write_text("def (:\n", encoding="utf-8")
        generated = tmp_path / "src" / "auth"
        generated.mkdir()
        (generated / "router.py").write_text(
            'from fastapi import APIRouter\nrouter = APIRouter(prefix="/auth")\n',
            encoding="utf-8",
        )

        warnings = PresetLayoutStrategist("classic-layered").auth_route_conflicts(
            str(tmp_path), {"authentication": "JWT"}
        )

        assert len(warnings) == 2
        assert warnings[0].startswith("src/api/routes/login.py already defines /auth")
        assert warnings[1].startswith("src/api/routes/users.py already defines /users")

    def test_nothing_is_scanned_without_auth(self, tmp_path: Path) -> None:
        routes = tmp_path / "src"
        routes.mkdir()
        (routes / "users.py").write_text(
            'router = APIRouter(prefix="/users")\n', encoding="utf-8"
        )
        strategist = PresetLayoutStrategist("classic-layered")

        assert strategist.auth_route_conflicts(str(tmp_path), {}) == []
        assert (
            strategist.auth_route_conflicts(
                str(tmp_path / "missing"), {"authentication": "JWT"}
            )
            == []
        )


class TestAuthGenerationNotes:
    def test_in_memory_store_is_labelled_non_persistent(self) -> None:
        notes = auth_generation_notes({"authentication": "JWT"}, "src/auth")

        assert notes[0] == "Authentication (JWT): generated in src/auth/."
        assert any("IN MEMORY" in note for note in notes)

    def test_mongodb_store(self) -> None:
        notes = auth_generation_notes(
            {"authentication": "Session-based", "database": {"type": "MongoDB"}},
            "src/auth",
        )

        assert any("'users' collection" in note for note in notes)
        assert any("ENABLE_DEMO_USERS=true" in note for note in notes)

    @pytest.mark.parametrize(
        ("migrations", "expected"),
        [("Alembic", "alembic upgrade head"), ("None", "created on startup")],
    )
    def test_sql_table_creation(self, migrations: str, expected: str) -> None:
        notes = auth_generation_notes(
            {
                "authentication": "FastAPI-Users",
                "database": {"type": "PostgreSQL"},
                "migrations": migrations,
            },
            "src/auth",
        )

        assert any(expected in note for note in notes)
        assert not any("IN MEMORY" in note for note in notes)

    def test_oauth2_and_no_auth(self) -> None:
        notes = auth_generation_notes({"authentication": "OAuth2"}, "src/auth")

        assert any("GOOGLE_*" in note for note in notes)
        assert auth_generation_notes({}, "src/auth") == []

    def test_strategist_adds_them_to_the_summary(self) -> None:
        notes = PresetLayoutStrategist("domain-starter").generation_notes(
            {"authentication": "JWT"}
        )

        assert notes[0] == "Authentication (JWT): generated in src/app/domains/auth/."
