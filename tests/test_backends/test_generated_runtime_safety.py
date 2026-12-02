# --------------------------------------------------------------------------
# Runtime-safety contracts of the generated application code.
#
# - Nothing that changes the app's middleware stack or routes runs inside the
#   lifespan handler (Starlette refuses middleware once the app has started,
#   which made every Prometheus project crash at startup).
# - The CORS setup takes its origins from BACKEND_CORS_ORIGINS only and never
#   combines a wildcard origin with credentials.
# - Auth modules carry no usable public default secret and refuse the known
#   example values outside development; the local .env gets a unique
#   SECRET_KEY.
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
import warnings
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

import pytest

import fastapi_fastkit
from fastapi_fastkit.backend.project_builder.config_generator import (
    PUBLIC_EXAMPLE_SECRET_KEYS,
    DynamicConfigGenerator,
    get_environment,
)
from fastapi_fastkit.backend.project_builder.config_schema import ConfigSchemaError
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
        "changethis-please-generate-a-real-32-byte-key",
        "changethis-please-use-openssl-rand-hex-32",
        "change-me-in-production",
        "your-secret-key-here",
        "your-secret-key-here-change-in-production",
    }
)

#: Auth choices whose module signs tokens or cookies.
SIGNING_AUTHS = ["JWT", "OAuth2", "Session-based"]

PRESETS = ["single-module", "classic-layered", "domain-starter"]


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


def _parse_origins_function() -> Any:
    """``parse_cors`` of the generated settings module, without pydantic."""
    source = DynamicConfigGenerator(_config(), "/tmp/test").generate_settings_module()
    (function,) = [
        node
        for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "parse_cors"
    ]
    namespace: Dict[str, Any] = {"Any": Any, "json": __import__("json")}
    exec(compile(ast.Module([function], []), "config.py", "exec"), namespace)
    return namespace["parse_cors"]


class _RecordingApp:
    """Stand-in for ``FastAPI`` that records ``add_middleware`` calls."""

    def __init__(self) -> None:
        self.middleware: List[Dict[str, Any]] = []

    def add_middleware(self, cls: Any, **options: Any) -> None:
        self.middleware.append({"cls": cls, **options})


def _run_cors_setup(origins: List[str]) -> _RecordingApp:
    """Execute the rendered CORS setup with a stub app and stub settings."""
    app = _RecordingApp()
    namespace = {
        "settings": SimpleNamespace(all_cors_origins=origins),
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
        assert (
            "Instrumentator().instrument(app).expose(app, tags=['monitoring'])"
            in module_level
        )
        assert app_calls_inside_lifespan(source) == []
        # After the app exists, so the statement has something to instrument.
        assert source.index("app = FastAPI(") < source.index("Instrumentator()")

    @pytest.mark.parametrize("preset", ["classic-layered", "domain-starter"])
    def test_preserved_main_gets_prometheus_at_module_level(
        self, preset: str, tmp_path: Path
    ) -> None:
        source = _generated_main(preset, _config(monitoring="Prometheus"), tmp_path)

        tree = ast.parse(source)
        module_level = [
            ast.unparse(node) for node in tree.body if isinstance(node, ast.Expr)
        ]
        assert (
            "Instrumentator().instrument(app).expose(app, tags=['monitoring'])"
            in module_level
        )
        assert source.index("app = FastAPI(") < source.index("Instrumentator()")
        assert app_calls_inside_lifespan(source) == []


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
        # Origins come from the settings module (which reads .env), not os.
        assert "settings.all_cors_origins" in source
        assert "os.getenv" not in source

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

    @pytest.mark.parametrize("origins", [[], [""]])
    def test_unset_or_empty_origins_add_no_middleware(self, origins: List[str]) -> None:
        # [""] is what a template's all_cors_origins used to return when only
        # an empty CLIENT_ORIGIN was set.
        app = _run_cors_setup(origins)

        assert app.middleware == []

    def test_listed_origins_allow_credentials(self) -> None:
        app = _run_cors_setup(["http://localhost:3000", "https://app.example.com"])

        (middleware,) = app.middleware
        assert middleware["allow_origins"] == [
            "http://localhost:3000",
            "https://app.example.com",
        ]
        assert middleware["allow_credentials"] is True

    @pytest.mark.parametrize("origins", [["*"], ["http://localhost:3000", "*"]])
    def test_wildcard_origin_never_allows_credentials(self, origins: List[str]) -> None:
        app = _run_cors_setup(origins)

        (middleware,) = app.middleware
        assert "*" in middleware["allow_origins"]
        assert middleware["allow_credentials"] is False

    @pytest.mark.parametrize(
        ("raw", "parsed"),
        [
            # Entries are stripped and blank ones dropped; pydantic then
            # validates each as a URL (or "*"), and all_cors_origins drops
            # the trailing "/".
            (
                " http://localhost:3000 , ,https://app.example.com/ ",
                [
                    "http://localhost:3000",
                    "https://app.example.com/",
                ],
            ),
            ('["http://a.example", "*"]', ["http://a.example", "*"]),
            ('[" http://a.example/ ", ""]', ["http://a.example/"]),
            ("", []),
            ("*", ["*"]),
        ],
    )
    def test_generated_settings_parse_comma_lists_and_json(
        self, raw: str, parsed: List[str]
    ) -> None:
        assert _parse_origins_function()(raw) == parsed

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

    def test_preserved_main_documents_the_variable_too(self, tmp_path: Path) -> None:
        """Every preset reads BACKEND_CORS_ORIGINS from its settings (.env)."""
        generator = DynamicConfigGenerator(_config(utilities=["CORS"]), str(tmp_path))

        assert [name for name, _ in generator.env_example_blocks(False)] == [
            "BACKEND_CORS_ORIGINS"
        ]
        assert ".env.example" in generator.planned_files(include_main=False)


# --------------------------------------------------------------------------
# F6 / convention 16: auth reads the one settings module, which guards
# staging and production; F7 / F8 / F14: the generated auth flows (AST checks)
# --------------------------------------------------------------------------

#: Every valid preset x auth x database combination the matrix covers.
AUTH_MATRIX = [
    (preset, auth, db)
    for preset in PRESETS
    for auth in ["JWT", "Session-based", "OAuth2", "FastAPI-Users"]
    for db in ["SQLite", "PostgreSQL", "MongoDB", "Redis", "None"]
    if auth != "FastAPI-Users" or db in ("SQLite", "PostgreSQL")
]


def _python_files(project: Path) -> Dict[str, ast.Module]:
    return {
        path.relative_to(project).as_posix(): ast.parse(
            path.read_text(encoding="utf-8")
        )
        for path in sorted(project.rglob("*.py"))
    }


def _settings_class(tree: ast.Module) -> ast.ClassDef:
    (cls,) = [
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef)
        and any(ast.unparse(base).endswith("BaseSettings") for base in node.bases)
    ]
    return cls


def _declared(cls: ast.ClassDef) -> set:
    names = set()
    for node in cls.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
    return names


def _settings_attributes(tree: ast.Module) -> set:
    """``settings.X`` names a module reads."""
    return {
        node.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "settings"
    }


#: The SECRET_KEY validators: the template's (or generated module's) own
#: SECRET_KEY rule and the guard the generator injects.
GUARD_METHODS = ("_check_secret_key", "_check_auth_settings_for_production")

#: Module-level names those validators read.
GUARD_CONSTANTS = (
    "KNOWN_EXAMPLE_SECRET_KEYS",
    "MIN_SECRET_KEY_BYTES",
    "_GENERATE_KEY_HINT",
)


def _guard_methods(cls: ast.ClassDef) -> List[ast.FunctionDef]:
    return [
        node
        for node in cls.body
        if isinstance(node, ast.FunctionDef) and node.name in GUARD_METHODS
    ]


def _guard(module: ast.Module, cls: ast.ClassDef) -> Any:
    """Every SECRET_KEY validator of ``cls``, run in order, without pydantic."""
    methods = _guard_methods(cls)
    constants = [
        node
        for node in module.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(t, ast.Name) and t.id in GUARD_CONSTANTS for t in node.targets
        )
    ]
    namespace: Dict[str, Any] = {
        "model_validator": lambda **_: (lambda f: f),
        "warnings": warnings,
    }
    exec(compile(ast.Module(constants + methods, []), "config.py", "exec"), namespace)

    def run(state: Any) -> Any:
        for method in methods:
            state = namespace[method.name](state)
        return state

    return run


def _matrix_project(
    tmp_path: Path, preset: str, auth: str, db: str, **extra: Any
) -> Path:
    config = {
        "authentication": auth,
        "database": {"type": db},
        "testing": "Basic",
        **extra,
    }
    name = f"p_{PRESETS.index(preset)}_{auth[:3]}_{db[:3]}".lower().replace("-", "")
    return _scaffold(tmp_path, preset, config, name)


@pytest.fixture(scope="module")
def auth_projects(tmp_path_factory: pytest.TempPathFactory) -> Dict[tuple, Path]:
    """One scaffolded project (no install) per valid matrix combination."""
    root = tmp_path_factory.mktemp("auth-matrix")
    return {combo: _matrix_project(root, *combo) for combo in AUTH_MATRIX}


class TestAuthSettingsAndGuard:
    @pytest.mark.parametrize("combo", AUTH_MATRIX, ids=lambda c: "/".join(c))
    def test_one_settings_class_and_every_setting_declared(
        self, auth_projects: Dict[tuple, Path], combo: tuple
    ) -> None:
        trees = _python_files(auth_projects[combo])

        settings_classes = [
            relative
            for relative, tree in trees.items()
            for node in tree.body
            if isinstance(node, ast.ClassDef)
            and any(ast.unparse(base).endswith("BaseSettings") for base in node.bases)
        ]
        assert len(settings_classes) == 1, settings_classes
        declared = _declared(_settings_class(trees[settings_classes[0]]))
        used = set().union(*(_settings_attributes(tree) for tree in trees.values()))
        assert used - declared == set()

    @pytest.mark.parametrize("combo", AUTH_MATRIX, ids=lambda c: "/".join(c))
    def test_no_example_secret_getenv_or_noqa_import(
        self, auth_projects: Dict[tuple, Path], combo: tuple
    ) -> None:
        project = auth_projects[combo]
        trees = _python_files(project)
        settings_file = next(
            relative
            for relative, tree in trees.items()
            if any(
                isinstance(node, ast.ClassDef) and node.name == "Settings"
                for node in tree.body
            )
        )
        allowed = {
            id(node)
            for guard in ast.walk(trees[settings_file])
            if isinstance(guard, ast.FunctionDef) and guard.name in GUARD_METHODS
            for node in ast.walk(guard)
        }
        allowed |= {
            id(node)
            for tree in trees.values()
            for assign in tree.body
            if isinstance(assign, ast.Assign)
            and "KNOWN_EXAMPLE_SECRET_KEYS" in ast.unparse(assign.targets[0])
            for node in ast.walk(assign)
        }
        # Comparisons refuse a value (``if value == "changethis"``).
        allowed |= {
            id(node)
            for tree in trees.values()
            for compare in ast.walk(tree)
            if isinstance(compare, ast.Compare)
            for node in ast.walk(compare)
        }
        for relative, tree in trees.items():
            # Test code: the root conftest.py overrides settings on purpose.
            if relative.startswith("tests/") or relative == "conftest.py":
                continue
            leaked = [
                node.value
                for node in ast.walk(tree)
                if isinstance(node, ast.Constant)
                and node.value in KNOWN_EXAMPLE_SECRETS
                and id(node) not in allowed
            ]
            assert leaked == [], relative
            source = ast.unparse(tree)
            assert "os.getenv" not in source and "os.environ" not in source
        main_py = PresetLayoutStrategist(combo[0]).profile.main_py_relpath
        main_source = (project / main_py).read_text(encoding="utf-8")
        assert "noqa" not in main_source
        assert "auth_router" in main_source

    @pytest.mark.parametrize("combo", AUTH_MATRIX, ids=lambda c: "/".join(c))
    @pytest.mark.parametrize("environment", ["staging", "production"])
    def test_guard_refuses_missing_and_example_keys_outside_development(
        self, auth_projects: Dict[tuple, Path], combo: tuple, environment: str
    ) -> None:
        trees = _python_files(auth_projects[combo])
        settings_file = PresetLayoutStrategist(combo[0]).profile.settings_relpath
        cls = _settings_class(trees[settings_file])
        guard = _guard(trees[settings_file], cls)
        # The SECRET_KEY rule is enforced by exactly one validator: the
        # template's own when it has one, else the injected guard.
        assert [
            method.name
            for method in _guard_methods(cls)
            if "SECRET_KEY" in ast.unparse(method)
        ] in (["_check_secret_key"], ["_check_auth_settings_for_production"])
        fields = {
            node.target.id: ast.unparse(node.value)
            for node in cls.body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }

        def run(**values: Any) -> Any:
            state = {"ENABLE_DEMO_USERS": False, **values}
            state.setdefault("model_fields_set", set(values) - {"ENVIRONMENT"})
            return guard(SimpleNamespace(**state))

        assert fields["SECRET_KEY"] == "secrets.token_urlsafe(32)"
        strong = "x" * 43
        with warnings.catch_warnings():
            # templates warn about an example key in development
            warnings.simplefilter("ignore")
            assert run(ENVIRONMENT="development", SECRET_KEY="changethis") is not None
            if combo[1] == "Session-based":
                assert run(
                    ENVIRONMENT="development", SECRET_KEY=strong, ENABLE_DEMO_USERS=True
                ).ENABLE_DEMO_USERS
        assert run(ENVIRONMENT=environment, SECRET_KEY=strong).SECRET_KEY == strong
        named = f"ENVIRONMENT={environment}"
        with pytest.raises(ValueError, match=f"must be set explicitly when {named}"):
            run(ENVIRONMENT=environment, SECRET_KEY=strong, model_fields_set=set())
        with pytest.raises(ValueError, match=f"at least 32 bytes when {named}"):
            run(ENVIRONMENT=environment, SECRET_KEY="k" * 16)
        for example in sorted(KNOWN_EXAMPLE_SECRETS):
            with pytest.raises(ValueError, match="public example"):
                run(ENVIRONMENT=environment, SECRET_KEY=f" {example} ")
        if combo[1] == "Session-based":
            assert fields["ENABLE_DEMO_USERS"] == "False"
            with pytest.raises(ValueError, match=f"ENABLE_DEMO_USERS.*{named}"):
                run(ENVIRONMENT=environment, SECRET_KEY=strong, ENABLE_DEMO_USERS=True)

    def test_guard_is_added_once_and_keeps_template_validators(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "src" / "core").mkdir(parents=True)
        config_py = tmp_path / "src" / "core" / "config.py"
        config_py.write_text(
            "from pydantic_settings import BaseSettings\n\n\n"
            "class Settings(BaseSettings):\n"
            '    PROJECT_NAME: str = "demo"\n\n\n'
            "settings = Settings()\n",
            encoding="utf-8",
        )
        generator = DynamicConfigGenerator(_config(authentication="JWT"), str(tmp_path))

        generator.apply_settings_module()
        once = config_py.read_text(encoding="utf-8")
        generator.apply_settings_module()

        assert config_py.read_text(encoding="utf-8") == once
        tree = ast.parse(once)
        fields = _declared(_settings_class(tree))
        assert {"ENVIRONMENT", "SECRET_KEY", "JWT_ALGORITHM"} <= fields
        assert "_check_auth_settings_for_production" in fields
        assert "import secrets" in once
        assert "from typing import Literal" in once
        assert "from pydantic import model_validator" in once

    def test_the_guard_needs_no_unused_import_to_run(self) -> None:
        """The guard sits on the Settings class: importing settings runs it."""
        source = DynamicConfigGenerator(
            _config(authentication="Session-based"), "/tmp/test"
        ).generate_settings_module()

        cls = _settings_class(ast.parse(source))
        assert "_check_auth_settings_for_production" in _declared(cls)
        assert "ENABLE_DEMO_USERS" in _declared(cls)

    def test_no_fragment_ships_a_known_example_secret_as_a_value(self) -> None:
        fragments = Path(fastapi_fastkit.__file__).parent / "fragments"
        offenders = []
        for path in fragments.rglob("*.j2"):
            if path.name == "config.py.j2" and path.parent.name == "core":
                continue  # defines the KNOWN_EXAMPLE_SECRET_KEYS refusal list
            if path.parent.name == "test":
                continue  # generated tests assert that the values are refused
            text = path.read_text(encoding="utf-8")
            for secret in KNOWN_EXAMPLE_SECRETS - {"changethis"}:
                if secret in text:
                    offenders.append(f"{path.name}: {secret}")
        assert offenders == []

    def test_guard_lists_every_published_example(self) -> None:
        assert KNOWN_EXAMPLE_SECRETS <= set(PUBLIC_EXAMPLE_SECRET_KEYS)

    @pytest.mark.parametrize("auth", ["OAuth2", "Session-based"])
    def test_session_cookie_is_signed_with_secret_key(self, auth: str) -> None:
        files = DynamicConfigGenerator(
            _config(authentication=auth), "/tmp/test"
        ).generate_auth_files()
        middleware = files["src/auth/middleware.py"]

        assert "secret_key=settings.SECRET_KEY" in middleware
        assert 'same_site="lax"' in middleware
        assert (
            'https_only=settings.SESSION_HTTPS_ONLY or settings.ENVIRONMENT != "development"'
            in middleware
        )
        assert "SESSION_SECRET_KEY" not in "".join(files.values())


def _routes(tree: ast.Module) -> Dict[tuple, Dict[str, str]]:
    """``(router, method, path) -> decorator keywords`` of a router module."""
    routes: Dict[tuple, Dict[str, str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if (
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and decorator.args
            ):
                key = (
                    ast.unparse(decorator.func.value),
                    decorator.func.attr,
                    ast.literal_eval(decorator.args[0]),
                )
                routes[key] = {
                    str(kw.arg): ast.unparse(kw.value) for kw in decorator.keywords
                }
    return routes


def _routers(tree: ast.Module) -> Dict[str, str]:
    return {
        ast.unparse(node.targets[0]): ast.unparse(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and ast.unparse(node.value.func) == "APIRouter"
    }


class TestAuthFlowsShape:
    @pytest.mark.parametrize("combo", AUTH_MATRIX, ids=lambda c: "/".join(c))
    def test_every_401_carries_a_challenge_and_no_error_text_leaks(
        self, auth_projects: Dict[tuple, Path], combo: tuple
    ) -> None:
        package = (
            auth_projects[combo]
            / PresetLayoutStrategist(combo[0]).profile.auth_package_relpath
        )
        for path in package.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not (
                    isinstance(node, ast.Call)
                    and ast.unparse(node.func) == "HTTPException"
                ):
                    continue
                keywords = {kw.arg: ast.unparse(kw.value) for kw in node.keywords}
                assert "str(" not in keywords.get("detail", ""), path.name
                if keywords["status_code"] == "status.HTTP_401_UNAUTHORIZED":
                    assert "WWW-Authenticate" in keywords.get("headers", ""), path

    @pytest.mark.parametrize("db", ["SQLite", "MongoDB", "None"])
    def test_jwt_password_flow(self, auth_projects: Dict[tuple, Path], db: str) -> None:
        project = auth_projects[("single-module", "JWT", db)]
        router = ast.parse((project / "src/auth/router.py").read_text("utf-8"))
        deps = (project / "src/auth/dependencies.py").read_text("utf-8")

        routes = _routes(router)
        assert _routers(router) == {
            "auth_router": "APIRouter(prefix='/auth', tags=['auth'])",
            "users_router": "APIRouter(prefix='/users', tags=['users'])",
            "router": (
                "APIRouter()" if db != "SQLite" else "APIRouter(lifespan=lifespan)"
            ),
        }
        assert routes[("auth_router", "post", "/register")]["status_code"] == (
            "status.HTTP_201_CREATED"
        )
        assert "409" in routes[("auth_router", "post", "/register")]["responses"]
        assert "401, 403" in routes[("auth_router", "post", "/token")]["responses"]
        assert ("users_router", "get", "/me") in routes
        assert ("users_router", "get", "/{user_id}") in routes
        assert (
            'OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")'
            in deps
        )
        assert "CurrentUser = Annotated[User, Depends(get_current_user)]" in deps
        source = (project / "src/auth/router.py").read_text("utf-8")
        assert "OAuth2PasswordRequestForm" in source
        assert '"Cache-Control": "no-store"' in source
        assert "expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60" in source
        assert "passlib" not in source and "jose" not in source

    @pytest.mark.parametrize(
        ("db", "marker"),
        [
            ("SQLite", "class User(Base):"),
            ("PostgreSQL", "class User(Base):"),
            ("MongoDB", "@dataclass"),
            ("Redis", "@dataclass"),
            ("None", "@dataclass"),
        ],
    )
    def test_user_store_follows_the_database(
        self, auth_projects: Dict[tuple, Path], db: str, marker: str
    ) -> None:
        project = auth_projects[("classic-layered", "JWT", db)]
        models = (project / "src/auth/models.py").read_text("utf-8")
        repository = (project / "src/auth/repository.py").read_text("utf-8")

        assert marker in models
        if db in ("SQLite", "PostgreSQL"):
            assert "await self.session.commit()" in repository
            assert "except IntegrityError" in repository
        elif db == "MongoDB":
            assert 'create_index("email", unique=True)' in repository
            assert "except DuplicateKeyError" in repository
        else:
            assert "NOT PERSISTENT" in repository
            assert "threading.Lock()" in repository
            assert "with self._lock:" in repository

    @pytest.mark.parametrize("db", ["SQLite", "None"])
    def test_session_routes(self, auth_projects: Dict[tuple, Path], db: str) -> None:
        project = auth_projects[("domain-starter", "Session-based", db)]
        package = project / "src/app/domains/auth"
        routes = _routes(ast.parse((package / "router.py").read_text("utf-8")))
        deps = (package / "dependencies.py").read_text("utf-8")

        assert routes[("auth_router", "post", "/logout")]["status_code"] == (
            "status.HTTP_204_NO_CONTENT"
        )
        assert ("auth_router", "post", "/login") in routes
        assert '"WWW-Authenticate": "Cookie"' in deps
        assert "request.session.clear()" in (package / "router.py").read_text("utf-8")
        service = (package / "service.py").read_text("utf-8")
        assert "if not settings.ENABLE_DEMO_USERS:" in service

    def test_oauth2_routes(self, auth_projects: Dict[tuple, Path]) -> None:
        project = auth_projects[("single-module", "OAuth2", "None")]
        source = (project / "src/auth/router.py").read_text("utf-8")
        routes = _routes(ast.parse(source))

        assert routes[("auth_router", "post", "/logout")]["status_code"] == (
            "status.HTTP_204_NO_CONTENT"
        )
        assert routes[("auth_router", "get", "/callback/{provider}")]["responses"] == (
            "error_responses(401, 404)"
        )
        assert "str(exc)" not in source
        assert "authorize_access_token(request)" in source

    @pytest.mark.parametrize("migrations", ["Alembic", "None"])
    def test_fastapi_users_routers(self, tmp_path: Path, migrations: str) -> None:
        project = _matrix_project(
            tmp_path,
            "classic-layered",
            "FastAPI-Users",
            "PostgreSQL",
            migrations=migrations,
            utilities=["Rate-Limiting"],
        )
        router = (project / "src/auth/router.py").read_text("utf-8")
        users = (project / "src/auth/users.py").read_text("utf-8")

        for prefix, tag in (
            ("/auth/jwt", "auth"),
            ("/auth", "auth"),
            ("/users", "users"),
        ):
            assert f'prefix="{prefix}",\n    tags=["{tag}"],' in router
        assert "RateLimit(settings.RATE_LIMIT_AUTH)" in router
        assert 'tokenUrl=f"{settings.API_V1_PREFIX}/auth/jwt/login"' in users
        assert "secret=settings.SECRET_KEY" in users
        assert "current_active_user = fastapi_users.current_user(active=True)" in users
        assert ("lifespan=lifespan" in router) is (migrations == "None")
        if migrations == "Alembic":
            env = (project / "alembic/env.py").read_text("utf-8")
            assert "import src.auth.models  # noqa: F401" in env
            (revision,) = (project / "alembic/versions").glob("*_initial.py")
            text = revision.read_text("utf-8")
            assert 'op.create_table(\n        "users",' in text
            assert 'sa.Column("id", GUID(), nullable=False)' in text

    def test_jwt_alembic_revision_matches_the_model(self, tmp_path: Path) -> None:
        project = _matrix_project(
            tmp_path, "single-module", "JWT", "SQLite", migrations="Alembic"
        )
        (revision,) = (project / "alembic/versions").glob("*_initial.py")
        text = revision.read_text("utf-8")

        assert 'sa.Column("email", sa.String(length=320), nullable=False)' in text
        assert (
            'op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)'
            in text
        )
        assert "lifespan" not in (project / "src/auth/router.py").read_text("utf-8")

    def test_rate_limited_login_reads_its_own_setting(self, tmp_path: Path) -> None:
        project = _matrix_project(
            tmp_path,
            "single-module",
            "Session-based",
            "None",
            utilities=["Rate-Limiting"],
        )
        router = (project / "src/auth/router.py").read_text("utf-8")
        config = (project / "src/core/config.py").read_text("utf-8")

        assert (
            "_auth_rate_limit = [Depends(RateLimit(settings.RATE_LIMIT_AUTH))]"
            in router
        )
        # login and register (both hash a password) share the stricter budget
        assert router.count("dependencies=_auth_rate_limit,") == 2
        assert 'RATE_LIMIT_AUTH: str = "5/minute"' in config

    def test_invalid_combination_is_refused_before_generation(
        self, tmp_path: Path
    ) -> None:
        with pytest.raises(ConfigSchemaError, match="FastAPI-Users"):
            _matrix_project(tmp_path, "single-module", "FastAPI-Users", "MongoDB")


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
            # Documented (templates may leave it commented: it defaults to
            # development either way).
            assert re.search(r"^(# )?ENVIRONMENT=development$", env, re.M)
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
