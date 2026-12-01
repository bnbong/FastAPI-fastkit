# --------------------------------------------------------------------------
# Runtime-safety contracts of the generated application code.
#
# - Nothing that changes the app's middleware stack or routes runs inside the
#   lifespan handler (Starlette refuses middleware once the app has started,
#   which made every Prometheus project crash at startup).
# - The CORS setup takes its origins from BACKEND_CORS_ORIGINS only and never
#   combines a wildcard origin with credentials.
# - Auth modules carry no usable public default secret and refuse the known
#   example values in production; the local .env gets a unique SECRET_KEY.
#
# The repository's virtualenv does not have the generated projects'
# dependencies, so these checks work on the rendered source (AST) and on
# the CORS snippet executed against stubs.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import itertools
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

import fastapi_fastkit
from fastapi_fastkit.backend.project_builder.config_generator import (
    DynamicConfigGenerator,
    get_environment,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.core.settings import FastkitConfig

#: Calls that add middleware, routes or instrumentation to the app.
APP_MUTATING_CALLS = frozenset(
    {
        "add_middleware",
        "include_router",
        "mount",
        "instrument",
        "instrument_app",
        "expose",
    }
)

#: Every public example secret that fragments, templates or docs have shipped.
KNOWN_EXAMPLE_SECRETS = frozenset(
    {
        "changethis",
        "change-me-in-production",
        "your-secret-key-here",
        "your-secret-key-here-change-in-production",
    }
)

#: Auth choices whose module signs tokens or cookies.
SIGNING_AUTHS = ["JWT", "OAuth2", "Session-based"]

PRESETS = ["minimal", "single-module", "classic-layered", "domain-starter"]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _lifespan_functions(tree: ast.Module) -> List[ast.AST]:
    """Functions used as a lifespan: passed as ``lifespan=`` or named so."""
    passed = {
        keyword.value.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for keyword in node.keywords
        if keyword.arg == "lifespan" and isinstance(keyword.value, ast.Name)
    }
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and (node.name in passed or node.name == "lifespan")
    ]


def app_calls_inside_lifespan(source: str) -> List[str]:
    """Names of app-mutating calls nested anywhere in a lifespan function."""
    found: List[str] = []
    for function in _lifespan_functions(ast.parse(source)):
        for node in ast.walk(function):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in APP_MUTATING_CALLS
            ):
                found.append(node.func.attr)
    return found


def _config(**overrides: Any) -> Dict[str, Any]:
    config: Dict[str, Any] = {
        "project_name": "SafetyProject",
        "description": "runtime safety",
        "database": {"type": "None"},
        "authentication": "None",
        "monitoring": "None",
        "utilities": [],
    }
    config.update(overrides)
    return config


def _template_main(preset: str) -> str:
    """The template-shipped ``main.py`` a preserve-main preset keeps."""
    profile = PresetLayoutStrategist(preset).profile
    root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT) / profile.base_template
    return (root / f"{profile.main_py_relpath}-tpl").read_text(encoding="utf-8")


def _generated_main(preset: str, config: Dict[str, Any], tmp: Path) -> str:
    """The ``main.py`` a project of ``preset`` ends up with for ``config``."""
    strategist = PresetLayoutStrategist(preset)
    profile = strategist.profile
    if profile.regenerate_main:
        return DynamicConfigGenerator(
            config, str(tmp), main_py_relpath=profile.main_py_relpath
        ).generate_main_py()

    main_path = tmp / profile.main_py_relpath
    main_path.parent.mkdir(parents=True, exist_ok=True)
    main_path.write_text(_template_main(preset), encoding="utf-8")
    strategist.wire_generated_routers(str(tmp), config)
    return main_path.read_text(encoding="utf-8")


def _render_cors_fragment() -> str:
    return get_environment().get_template("main/setup/cors.j2").render()


class _RecordingApp:
    """Stand-in for ``FastAPI`` that records ``add_middleware`` calls."""

    def __init__(self) -> None:
        self.middleware: List[Dict[str, Any]] = []

    def add_middleware(self, cls: Any, **options: Any) -> None:
        self.middleware.append({"cls": cls, **options})


def _run_cors_setup(
    monkeypatch: pytest.MonkeyPatch, origins: Optional[str]
) -> _RecordingApp:
    """Execute the rendered CORS setup with a stub app and ``origins`` env."""
    if origins is None:
        monkeypatch.delenv("BACKEND_CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("BACKEND_CORS_ORIGINS", origins)
    app = _RecordingApp()
    namespace = {
        "os": __import__("os"),
        "app": app,
        "CORSMiddleware": "CORSMiddleware",
    }
    exec(compile(_render_cors_fragment(), "cors.j2", "exec"), namespace)
    return app


def _secret_key(content: str) -> str:
    match = re.search(r"^SECRET_KEY=(.*)$", content, re.M)
    assert match, content
    return match.group(1)


# --------------------------------------------------------------------------
# F1: nothing mutates the app inside the lifespan
# --------------------------------------------------------------------------


class TestNoAppMutationInLifespan:
    def test_detector_flags_middleware_added_in_lifespan(self) -> None:
        """Positive control: the pre-1.5.2 Prometheus fragment is caught."""
        source = (
            "from contextlib import asynccontextmanager\n"
            "@asynccontextmanager\n"
            "async def lifespan(app):\n"
            "    Instrumentator().instrument(app).expose(app)\n"
            "    yield\n"
            "app = FastAPI(lifespan=lifespan)\n"
        )
        assert app_calls_inside_lifespan(source) == ["expose", "instrument"]

    @pytest.mark.parametrize("preset", PRESETS)
    def test_every_feature_combination_keeps_the_lifespan_clean(
        self, preset: str, tmp_path: Path
    ) -> None:
        combinations = itertools.product(
            ["None", "PostgreSQL", "MongoDB"],
            ["None", "JWT", "FastAPI-Users", "OAuth2", "Session-based"],
            ["None", "Loguru", "Prometheus", "OpenTelemetry"],
            ["None", "Redis"],
            ["None", "Celery"],
            ["None", "structured"],
            [[], ["CORS", "Rate-Limiting", "WebSocket", "Pagination"]],
        )
        for index, (db, auth, monitoring, caching, tasks, logging, utils) in enumerate(
            combinations
        ):
            config = _config(
                database={"type": db},
                authentication=auth,
                monitoring=monitoring,
                caching=caching,
                async_tasks=tasks,
                logging=logging,
                utilities=utils,
            )
            workdir = tmp_path / str(index)
            workdir.mkdir()

            source = _generated_main(preset, config, workdir)

            label = f"{preset}/{db}/{auth}/{monitoring}/{caching}/{tasks}/{logging}"
            assert app_calls_inside_lifespan(source) == [], label

    def test_prometheus_is_instrumented_at_module_level(self) -> None:
        source = DynamicConfigGenerator(
            _config(monitoring="Prometheus"), "/tmp/test"
        ).generate_main_py()

        tree = ast.parse(source)
        module_level = [
            ast.unparse(node) for node in tree.body if isinstance(node, ast.Expr)
        ]
        assert "Instrumentator().instrument(app).expose(app)" in module_level
        assert app_calls_inside_lifespan(source) == []
        # After the app exists, so the statement has something to instrument.
        assert source.index("app = FastAPI(") < source.index("Instrumentator()")

    @pytest.mark.parametrize("preset", ["classic-layered", "domain-starter"])
    def test_preserved_main_explains_how_to_wire_prometheus(self, preset: str) -> None:
        warnings = PresetLayoutStrategist(preset).compatibility_warnings(
            {"monitoring": "Prometheus"}
        )

        hint = next(line for line in warnings if line.startswith("Prometheus:"))
        assert "Instrumentator().instrument(app).expose(app)" in hint
        assert "app = FastAPI(...)" in hint


# --------------------------------------------------------------------------
# F2: CORS origins come from configuration only
# --------------------------------------------------------------------------


class TestCorsSetup:
    def test_rendered_setup_has_no_wildcard_with_credentials(self) -> None:
        source = DynamicConfigGenerator(
            _config(utilities=["CORS"]), "/tmp/test"
        ).generate_main_py()
        tree = ast.parse(source)

        calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "add_middleware"
            and ast.unparse(node.args[0]) == "CORSMiddleware"
        ]
        assert len(calls) == 1
        keywords = {kw.arg: kw.value for kw in calls[0].keywords}
        assert ast.unparse(keywords["allow_origins"]) == "cors_origins"
        assert not (
            isinstance(keywords["allow_credentials"], ast.Constant)
            and keywords["allow_credentials"].value is True
        )
        assert '["*"],  # Configure' not in source
        assert "BACKEND_CORS_ORIGINS" in source

    def test_middleware_is_added_only_when_origins_are_configured(self) -> None:
        source = DynamicConfigGenerator(
            _config(utilities=["CORS"]), "/tmp/test"
        ).generate_main_py()
        tree = ast.parse(source)

        guarded = [
            node
            for node in tree.body
            if isinstance(node, ast.If) and ast.unparse(node.test) == "cors_origins"
        ]
        assert len(guarded) == 1
        assert "add_middleware" in ast.unparse(guarded[0])
        module_calls = [
            ast.unparse(node) for node in tree.body if isinstance(node, ast.Expr)
        ]
        assert not any("CORSMiddleware" in call for call in module_calls)

    @pytest.mark.parametrize("origins", [None, "", " , ,"])
    def test_unset_or_empty_origins_add_no_middleware(
        self, monkeypatch: pytest.MonkeyPatch, origins: Optional[str]
    ) -> None:
        app = _run_cors_setup(monkeypatch, origins)

        assert app.middleware == []

    def test_listed_origins_are_stripped_and_allow_credentials(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _run_cors_setup(
            monkeypatch, " http://localhost:3000 , ,https://app.example.com/ "
        )

        (middleware,) = app.middleware
        assert middleware["allow_origins"] == [
            "http://localhost:3000",
            "https://app.example.com",
        ]
        assert middleware["allow_credentials"] is True

    @pytest.mark.parametrize("origins", ["*", "http://localhost:3000,*"])
    def test_wildcard_origin_never_allows_credentials(
        self, monkeypatch: pytest.MonkeyPatch, origins: str
    ) -> None:
        app = _run_cors_setup(monkeypatch, origins)

        (middleware,) = app.middleware
        assert "*" in middleware["allow_origins"]
        assert middleware["allow_credentials"] is False

    def test_env_example_documents_the_variable_commented_out(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / ".env.example").write_text(
            "SECRET_KEY=changethis\n", encoding="utf-8"
        )

        DynamicConfigGenerator(
            _config(utilities=["CORS"]), str(tmp_path)
        ).generate_all_files()

        example = (tmp_path / ".env.example").read_text(encoding="utf-8")
        assert "# BACKEND_CORS_ORIGINS=http://localhost:3000" in example
        assert not re.search(r"^BACKEND_CORS_ORIGINS=", example, re.M)

    def test_preserved_main_gets_no_cors_entry(self, tmp_path: Path) -> None:
        """Template entrypoints configure CORS through their own settings."""
        generator = DynamicConfigGenerator(_config(utilities=["CORS"]), str(tmp_path))

        assert generator.env_example_blocks(include_main=False) == []
        assert ".env.example" not in generator.planned_files(include_main=False)


# --------------------------------------------------------------------------
# F6: no public default secret in the auth modules
# --------------------------------------------------------------------------


def _auth_module(auth: str) -> str:
    content = DynamicConfigGenerator(
        _config(authentication=auth), "/tmp/test"
    ).generate_auth_config()
    assert content is not None
    return content


def _example_set_node(tree: ast.Module) -> ast.AST:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "KNOWN_EXAMPLE_SECRET_KEYS"
            for target in node.targets
        ):
            return node
    raise AssertionError("KNOWN_EXAMPLE_SECRET_KEYS is not defined")


class TestAuthModuleSecrets:
    @pytest.mark.parametrize("auth", SIGNING_AUTHS)
    def test_example_secrets_appear_only_in_the_refusal_list(self, auth: str) -> None:
        tree = ast.parse(_auth_module(auth))
        allowed = {id(node) for node in ast.walk(_example_set_node(tree))}

        leaked = [
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and node.value in KNOWN_EXAMPLE_SECRETS
            and id(node) not in allowed
        ]
        assert leaked == []

    @pytest.mark.parametrize("auth", SIGNING_AUTHS)
    def test_refusal_list_covers_every_published_example(self, auth: str) -> None:
        tree = ast.parse(_auth_module(auth))
        listed = {
            node.value
            for node in ast.walk(_example_set_node(tree))
            if isinstance(node, ast.Constant)
        }
        assert KNOWN_EXAMPLE_SECRETS <= listed

    @pytest.mark.parametrize("auth", SIGNING_AUTHS)
    def test_secret_key_has_no_literal_default(self, auth: str) -> None:
        tree = ast.parse(_auth_module(auth))

        (field,) = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "SECRET_KEY"
        ]
        assert field.value is not None
        assert ast.unparse(field.value) == "secrets.token_urlsafe(32)"

    @pytest.mark.parametrize("auth", SIGNING_AUTHS)
    def test_production_guard_is_present(self, auth: str) -> None:
        source = _auth_module(auth)

        assert '@model_validator(mode="after")' in source
        assert 'self.ENVIRONMENT != "production"' in source
        assert '"SECRET_KEY" not in self.model_fields_set' in source
        assert "in KNOWN_EXAMPLE_SECRET_KEYS" in source
        assert 'env_file=".env"' in source

    @pytest.mark.parametrize("auth", ["OAuth2", "Session-based"])
    def test_session_middleware_signs_with_secret_key(self, auth: str) -> None:
        main_py = DynamicConfigGenerator(
            _config(authentication=auth), "/tmp/test"
        ).generate_main_py()

        assert "secret_key=auth_settings.SECRET_KEY" in main_py
        assert "SESSION_SECRET_KEY" not in main_py
        assert "SESSION_SECRET_KEY" not in _auth_module(auth)

    def test_jwt_settings_are_validated_at_startup(self) -> None:
        """main.py imports the JWT settings, so the guard runs on startup."""
        main_py = DynamicConfigGenerator(
            _config(authentication="JWT"), "/tmp/test"
        ).generate_main_py()

        assert "from src.config.auth import auth_settings  # noqa: F401" in main_py

    def test_no_fragment_ships_a_known_example_secret_as_a_value(self) -> None:
        """Across every fragment, example secrets only sit in the refusal list."""
        fragments = Path(fastapi_fastkit.__file__).parent / "fragments"
        offenders = []
        for path in fragments.rglob("*.j2"):
            if path.name == "settings.j2" and path.parent.name == "auth":
                continue  # defines KNOWN_EXAMPLE_SECRET_KEYS
            text = path.read_text(encoding="utf-8")
            for secret in KNOWN_EXAMPLE_SECRETS - {"changethis"}:
                if secret in text:
                    offenders.append(f"{path.name}: {secret}")
        assert offenders == []


# --------------------------------------------------------------------------
# .env generation for the auth selections
# --------------------------------------------------------------------------


def _scaffold(tmp_path: Path, preset: str, config: Dict[str, Any], name: str) -> Path:
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(tmp_path)
    options = ScaffoldOptions(
        project_name=name,
        author="bnbong",
        author_email="bbbong9@gmail.com",
        description="runtime safety",
        package_manager="pip",
        template=PresetLayoutStrategist(preset).base_template,
        preset_id=preset,
        config=config,
        with_venv=False,
        with_install=False,
    )
    return Path(ProjectScaffolder(settings, options).run().project_dir)


class TestLocalEnvForAuth:
    @pytest.mark.parametrize("preset", PRESETS)
    @pytest.mark.parametrize("auth", SIGNING_AUTHS)
    def test_env_gets_a_unique_value_for_every_secret(
        self, tmp_path: Path, preset: str, auth: str
    ) -> None:
        config = {"authentication": auth, "utilities": ["CORS"]}

        first = _scaffold(tmp_path, preset, config, "first")
        second = _scaffold(tmp_path, preset, config, "second")

        keys = []
        for project in (first, second):
            example = (project / ".env.example").read_text(encoding="utf-8")
            env = (project / ".env").read_text(encoding="utf-8")
            # SECRET_KEY is the only secret the generated modules read.
            assert _secret_key(example) == "changethis"
            assert _secret_key(env) not in KNOWN_EXAMPLE_SECRETS
            assert len(_secret_key(env)) >= 32
            assert re.search(r"^ENVIRONMENT=development$", env, re.M)
            keys.append(_secret_key(env))
        assert keys[0] != keys[1]

    def test_env_example_entries_are_not_duplicated(self, tmp_path: Path) -> None:
        (tmp_path / ".env.example").write_bytes(
            b"SECRET_KEY=changethis\r\n# ENVIRONMENT=production\r\n"
        )
        generator = DynamicConfigGenerator(
            _config(authentication="OAuth2", utilities=["CORS"]), str(tmp_path)
        )

        generator.apply_env_example()
        once = (tmp_path / ".env.example").read_bytes()
        generator.apply_env_example()

        assert (tmp_path / ".env.example").read_bytes() == once
        text = once.decode("utf-8")
        assert text.count("SECRET_KEY=") == 1
        assert text.count("ENVIRONMENT=") == 1
        assert "GOOGLE_CLIENT_ID=" in text
        # The file's CRLF line endings are kept.
        assert text.count("\r\n") == text.count("\n")

    def test_entries_start_on_a_new_line_after_an_unterminated_file(
        self, tmp_path: Path
    ) -> None:
        # given: a template .env.example whose last line has no line break
        (tmp_path / ".env.example").write_bytes(b"APP_NAME=demo")

        # when
        DynamicConfigGenerator(
            _config(authentication="JWT"), str(tmp_path)
        ).apply_env_example()

        # then: the existing line is kept intact and a blank line separates it
        text = (tmp_path / ".env.example").read_text(encoding="utf-8")
        assert text.startswith("APP_NAME=demo\n\n# ")
        assert re.search(r"^APP_NAME=demo$", text, re.M)
        assert _secret_key(text) == "changethis"

    def test_missing_env_example_is_created(self, tmp_path: Path) -> None:
        DynamicConfigGenerator(
            _config(authentication="JWT"), str(tmp_path)
        ).apply_env_example()

        example = (tmp_path / ".env.example").read_text(encoding="utf-8")
        assert _secret_key(example) == "changethis"
