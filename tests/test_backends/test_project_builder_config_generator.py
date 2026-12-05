# --------------------------------------------------------------------------
# Test cases for backend/project_builder/config_generator.py
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import itertools
import json
import os
import re
import tempfile
import tomllib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import isort
import pytest

from fastapi_fastkit.backend.project_builder.config_generator import (
    DynamicConfigGenerator,
    compose_image_name,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)
from fastapi_fastkit.backend.route_generators import shared_core_source
from fastapi_fastkit.backend.transducer import copy_and_convert_template
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.utils.messages import capture_messages

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)


def _overlay(
    preset: str, config: Dict[str, Any], project: Path
) -> Tuple[PresetLayoutStrategist, List[str]]:
    """Deploy the preset's template into ``project`` and run the overlay on it.

    What generation does, without the dependency files and metadata: the
    template copy, every generated file and the wiring into ``main.py``.
    """
    strategist = PresetLayoutStrategist(preset)
    copy_and_convert_template(
        str(TEMPLATE_ROOT / strategist.base_template),
        str(project),
        skip=strategist.skipped_template_files(config),
    )
    generator = DynamicConfigGenerator(
        {**config, "architecture_preset": preset},
        str(project),
        **strategist.generator_options(),
    )
    written = generator.generate_all_files()
    strategist.wire_generated_routers(str(project), config)
    return strategist, written


class TestDynamicConfigGeneratorInitialization:
    """Test cases for DynamicConfigGenerator initialization."""

    def test_initialization_with_config(self) -> None:
        """Test DynamicConfigGenerator initialization."""
        # given
        config = {"project_name": "test-project"}
        project_dir = "/tmp/test-project"

        # when
        generator = DynamicConfigGenerator(config, project_dir)

        # then
        assert generator.config is not None
        assert generator.project_dir.name == "test-project"


class TestGenerateDatabaseConfig:
    """Test cases for generate_database_config method."""

    def test_generate_database_config_none(self) -> None:
        """Test that None database returns None config."""
        # given
        config = {"database": {"type": "None"}}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_database_config()

        # then
        assert content is None

    def test_generate_database_config_postgresql(self) -> None:
        """Test generating PostgreSQL database config."""
        # given
        config = {"database": {"type": "PostgreSQL"}}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_database_config()

        # then
        assert content is not None
        assert "Database Configuration" in content
        assert "AsyncSession" in content
        # F4: URL and echo come from the project settings, DeclarativeBase.
        assert "from src.core.config import settings" in content
        assert "settings.DATABASE_URL" in content
        assert "echo=settings.DB_ECHO" in content
        assert "echo=True" not in content
        assert "class Base(DeclarativeBase):" in content
        assert "declarative_base()" not in content
        assert "postgresql+asyncpg" in generator.generate_settings_module()

    def test_generate_database_config_mysql(self) -> None:
        """Test generating MySQL database config."""
        # given
        config = {"database": {"type": "MySQL"}}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_database_config()

        # then
        assert content is not None
        assert "mysql+aiomysql" in generator.generate_settings_module()

    def test_generate_database_config_sqlite(self) -> None:
        """Test generating SQLite database config."""
        # given
        config = {"database": {"type": "SQLite"}}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_database_config()

        # then
        assert content is not None
        assert "sqlite+aiosqlite" in generator.generate_settings_module()

    def test_generate_database_config_mongodb(self) -> None:
        """Test generating MongoDB database config."""
        # given
        config = {"database": {"type": "MongoDB"}}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_database_config()

        # then
        assert content is not None
        assert "MongoDB Configuration" in content
        # F13: PyMongo's native async client, not the deprecated Motor.
        assert "from pymongo import AsyncMongoClient" in content
        assert "motor_asyncio" not in content
        assert "MongoDatabaseDep = Annotated[" in content


class TestGenerateAuthFiles:
    """Test cases for generate_auth_files method."""

    def test_no_auth_generates_nothing(self) -> None:
        generator = DynamicConfigGenerator({"authentication": "None"}, "/tmp/test")

        assert generator.generate_auth_files() == {}

    def test_jwt_generates_the_auth_package(self) -> None:
        generator = DynamicConfigGenerator({"authentication": "JWT"}, "/tmp/test")

        files = generator.generate_auth_files()

        assert sorted(files) == [
            f"src/auth/{name}.py"
            for name in (
                "__init__",
                "dependencies",
                "models",
                "repository",
                "router",
                "schemas",
                "security",
                "service",
            )
        ]
        for name, content in files.items():
            ast.parse(content, filename=name)
        assert "import jwt" in files["src/auth/security.py"]
        assert "PasswordHash.recommended()" in files["src/auth/security.py"]
        assert "settings.SECRET_KEY" in files["src/auth/security.py"]

    def test_fastapi_users_needs_a_sql_database(self) -> None:
        without_db = DynamicConfigGenerator(
            {"authentication": "FastAPI-Users"}, "/tmp/test"
        )
        with_db = DynamicConfigGenerator(
            {"authentication": "FastAPI-Users", "database": {"type": "SQLite"}},
            "/tmp/test",
        )

        assert without_db.generate_auth_files() == {}
        files = with_db.generate_auth_files()
        assert sorted(files) == [
            "src/auth/__init__.py",
            "src/auth/models.py",
            "src/auth/router.py",
            "src/auth/schemas.py",
            "src/auth/users.py",
        ]
        assert "FastAPIUsers[User, uuid.UUID]" in files["src/auth/users.py"]


class TestGenerateTestConfig:
    """Test cases for generate_test_config method."""

    def test_generate_test_config_none(self) -> None:
        """Test that None testing returns None."""
        # given
        config = {"testing": "None"}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_test_config()

        # then
        assert content is None

    def test_generate_test_config_basic(self) -> None:
        """Test generating basic pytest config."""
        # given
        config = {"testing": "Basic"}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_test_config()

        # then
        assert content is not None
        tables = tomllib.loads(content)["tool"]
        assert tables["pytest"]["ini_options"]["testpaths"] == ["tests"]
        assert tables["pytest"]["ini_options"]["asyncio_mode"] == "auto"
        assert "coverage" not in tables

    def test_generate_test_config_coverage(self) -> None:
        """Test generating pytest config with coverage."""
        # given
        config = {"testing": "Coverage"}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_test_config()

        # then
        assert content is not None
        coverage = tomllib.loads(content)["tool"]["coverage"]
        assert coverage["run"]["source"] == ["src"]
        assert coverage["report"]["show_missing"] is True
        # No async SQLAlchemy without a SQL database.
        assert "concurrency" not in coverage["run"]

    def test_coverage_follows_async_sqlalchemy_into_greenlets(self) -> None:
        """With a SQL database coverage traces the greenlets SQLAlchemy uses."""
        # given
        config = {"testing": "Coverage", "database": "SQLite"}
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_test_config()

        # then
        assert content is not None
        run = tomllib.loads(content)["tool"]["coverage"]["run"]
        assert run["concurrency"] == ["greenlet", "thread"]

    def test_test_config_merges_into_the_template_pyproject(self) -> None:
        """No pytest.ini: the tables replace the template's, extra keys stay."""
        # given
        template = (
            '[project]\nname = "p"\n\n'
            "[tool.pytest.ini_options]\n"
            'testpaths = ["tests"]\n'
            'addopts = "-v --tb=short"\n\n'
            "[tool.coverage.run]\n"
            'source = ["."]\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_bytes(
                template.replace("\n", "\r\n").encode("utf-8")
            )
            generator = DynamicConfigGenerator({"testing": "Advanced"}, tmp)

            # when
            target = generator.apply_test_configuration()

            # then
            raw = (Path(tmp) / "pyproject.toml").read_bytes().decode("utf-8")
            assert target == "pyproject.toml"
            assert raw.count("\r\n") == raw.count("\n")
            tables = tomllib.loads(raw)["tool"]
            options = tables["pytest"]["ini_options"]
            assert options["addopts"] == "-v --tb=short"
            assert options["asyncio_mode"] == "auto"
            assert tables["coverage"]["run"]["source"] == ["src"]
            assert not (Path(tmp) / "pytest.ini").exists()

    TEMPLATE_PYPROJECT = (
        '[project]\nname = "p"\n\n'
        "[tool.pytest.ini_options]\n"
        'testpaths = ["tests"]\n'
        'asyncio_mode = "strict"\n'
        "filterwarnings = [\n"
        "    # keep: a known dependency warning\n"
        '    "ignore::DeprecationWarning:pydantic",\n'
        '    "error::UserWarning",\n'
        "]\n\n"
        "# Coverage of the application package.\n"
        "[tool.coverage.run]\n"
        'source = ["src"]\n'
        'omit = ["src/legacy/*"]  # not worth testing\n\n'
        "[tool.coverage.report]\n"
        'exclude_lines = ["pragma: no cover"]\n'
    )

    def _merged(self, testing: str = "Coverage", text: str = "") -> str:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pyproject.toml"
            path.write_text(text or self.TEMPLATE_PYPROJECT, encoding="utf-8")
            DynamicConfigGenerator({"testing": testing}, tmp).apply_test_configuration()
            return path.read_text(encoding="utf-8")

    def test_merge_keeps_template_keys_filters_and_comments(self) -> None:
        merged = self._merged()

        tables = tomllib.loads(merged)["tool"]
        options = tables["pytest"]["ini_options"]
        assert options["asyncio_mode"] == "auto"
        assert options["filterwarnings"] == [
            "ignore::DeprecationWarning:pydantic",
            "error::UserWarning",
            "ignore:Using `httpx` with `starlette.testclient` is deprecated:"
            "starlette.exceptions.StarletteDeprecationWarning",
        ]
        assert tables["coverage"]["run"] == {
            "source": ["src"],
            "omit": ["src/legacy/*"],
        }
        assert tables["coverage"]["report"] == {
            "exclude_lines": ["pragma: no cover"],
            "show_missing": True,
        }
        for comment in (
            "# keep: a known dependency warning\n",
            "# Coverage of the application package.\n[tool.coverage.run]\n",
            "# not worth testing",
        ):
            assert comment in merged

    def test_merging_twice_changes_nothing(self) -> None:
        once = self._merged()

        assert self._merged(text=once) == once

    def test_an_appended_table_keeps_the_snippet_text(self) -> None:
        merged = self._merged(text='[project]\nname = "p"\n')

        assert merged.startswith('[project]\nname = "p"\n\n[tool.pytest.ini_options]\n')
        assert "# Starlette's TestClient prefers httpx2" in merged
        assert tomllib.loads(merged)["tool"]["coverage"]["report"]["show_missing"]

    def test_a_filter_list_with_a_trailing_comment_is_rewritten(self) -> None:
        text = "[tool.pytest.ini_options]\n" 'filterwarnings = ["error"  # strict\n]\n'

        merged = self._merged("Basic", text)

        assert (
            tomllib.loads(merged)["tool"]["pytest"]["ini_options"]["filterwarnings"][0]
            == "error"
        )
        assert (
            len(
                tomllib.loads(merged)["tool"]["pytest"]["ini_options"]["filterwarnings"]
            )
            == 2
        )

    def test_an_empty_table_gets_the_keys(self) -> None:
        text = "[tool.coverage.report]\n# reports\n\n[tool.other]\nx = 1\n"

        merged = self._merged("Coverage", text)

        assert "[tool.coverage.report]\nshow_missing = true\n# reports\n" in merged
        assert tomllib.loads(merged)["tool"]["other"] == {"x": 1}

    def test_a_dotted_key_table_is_left_alone(self) -> None:
        text = '[tool]\npytest.ini_options.testpaths = ["checks"]\n'

        merged = self._merged("Basic", text)

        assert tomllib.loads(merged)["tool"]["pytest"]["ini_options"] == {
            "testpaths": ["checks"]
        }

    @pytest.mark.parametrize(
        "existing, testing, warned",
        [
            ("pytest.ini", "Basic", True),
            (".pytest.ini", "Basic", True),
            (".coveragerc", "Coverage", True),
            (".coveragerc", "Basic", False),
        ],
    )
    def test_files_that_shadow_pyproject_are_kept_with_a_warning(
        self, existing: str, testing: str, warned: bool
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / existing).write_text("[pytest]\n", encoding="utf-8")
            generator = DynamicConfigGenerator({"testing": testing}, tmp)

            with capture_messages() as messages:
                generator.apply_test_configuration()

            assert (Path(tmp) / existing).read_text(encoding="utf-8") == "[pytest]\n"
            texts = [message.text for message in messages]
            assert any(existing in text for text in texts) is warned

    def test_test_config_without_pyproject_creates_one(self) -> None:
        """A project without pyproject.toml gets one holding the tool tables."""
        # given
        with tempfile.TemporaryDirectory() as tmp:
            generator = DynamicConfigGenerator({"testing": "Basic"}, tmp)

            # when
            target = generator.apply_test_configuration()

            # then
            content = (Path(tmp) / "pyproject.toml").read_text(encoding="utf-8")
            assert target == "pyproject.toml"
            assert set(tomllib.loads(content)["tool"]) == {"pytest"}

    def test_no_testing_leaves_pyproject_alone(self) -> None:
        """Without testing nothing is merged."""
        with tempfile.TemporaryDirectory() as tmp:
            generator = DynamicConfigGenerator({"testing": "None"}, tmp)

            assert generator.apply_test_configuration() is None
            assert not (Path(tmp) / "pyproject.toml").exists()


class TestGenerateDockerFiles:
    """Test cases for generate_docker_files method."""

    def test_generated_dockerfile_uses_exec_form_cmd(self) -> None:
        """Dockerfile CMD must be JSON exec form, not shell form with single quotes."""
        # given
        with tempfile.TemporaryDirectory() as tmp:
            config = {"deployment": ["Docker"]}
            generator = DynamicConfigGenerator(config, tmp)

            # when
            generator.generate_docker_files()

            # then
            dockerfile = Path(tmp) / "Dockerfile"
            assert dockerfile.exists()
            content = dockerfile.read_text(encoding="utf-8")

            # Find the CMD line and validate it parses as JSON array (exec form)
            cmd_lines = [
                line for line in content.splitlines() if line.startswith("CMD ")
            ]
            assert len(cmd_lines) == 1
            cmd_payload = cmd_lines[0][len("CMD ") :]

            # Single quotes are Docker shell form; exec form requires double quotes.
            assert "'" not in cmd_payload, (
                "Generated Dockerfile CMD still uses single quotes (shell form): "
                f"{cmd_payload!r}"
            )
            parsed = json.loads(cmd_payload)
            assert parsed[0] == "uvicorn"
            assert "src.main:app" in parsed

    def test_generated_dockerfile_honors_custom_app_module(self) -> None:
        """The Dockerfile CMD must target the caller-supplied app module.

        Regression for the Codex P1 finding on PR #55: domain-starter
        ships ``src/app/main.py``, so the default ``src.main:app`` would
        produce a container that fails at startup. Callers (like the
        interactive init flow, via ``PresetLayoutStrategist.app_module``)
        thread the layout-correct module through ``generate_docker_files``.
        """
        # given
        with tempfile.TemporaryDirectory() as tmp:
            config = {"deployment": ["Docker"]}
            generator = DynamicConfigGenerator(config, tmp)

            # when
            generator.generate_docker_files(app_module="src.app.main:app")

            # then
            dockerfile = Path(tmp) / "Dockerfile"
            content = dockerfile.read_text(encoding="utf-8")
            cmd_lines = [
                line for line in content.splitlines() if line.startswith("CMD ")
            ]
            assert len(cmd_lines) == 1
            parsed = json.loads(cmd_lines[0][len("CMD ") :])
            assert "src.app.main:app" in parsed
            # The bogus default must not leak in alongside the override.
            assert "src.main:app" not in parsed


class TestHelperMethods:
    """Test cases for helper methods."""

    def test_build_header(self) -> None:
        """Test _build_header static method."""
        # given
        title = "Test File"

        # when
        header = DynamicConfigGenerator._build_header(title)

        # then
        assert isinstance(header, list)
        assert "Test File" in header[1]
        assert "FastAPI-fastkit" in header[2]

    def test_join_lines(self) -> None:
        """Test _join_lines static method."""
        # given
        lines = ["line1", "line2", "line3"]

        # when
        result = DynamicConfigGenerator._join_lines(lines)

        # then
        assert "line1\nline2\nline3\n" == result

    def test_build_code_block(self) -> None:
        """Test _build_code_block static method."""
        # given
        indent = "    "
        lines = ("line1", "line2")

        # when
        result = DynamicConfigGenerator._build_code_block(indent, *lines)

        # then
        assert result == ["    line1", "    line2"]


def _declared_settings(path: Path) -> set:
    """Fields and properties of the ``Settings`` class in a settings module."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    (cls,) = [
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "Settings"
    ]
    names = set()
    for node in cls.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, ast.FunctionDef):
            names.add(node.name)
    return names


class TestRenderedOutputIsValidPython:
    """Every rendered Python artifact must parse.

    Covers the full feature matrix (database x auth x docker x monitoring)
    so a broken fragment fails here instead of in a generated project.
    """

    DATABASES = ["None", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis"]
    AUTHS = ["None", "JWT", "FastAPI-Users", "OAuth2", "Session-based"]
    MONITORING = ["None", "Loguru", "Prometheus", "OpenTelemetry"]
    ASYNC_TASKS = ["None", "Celery", "Dramatiq"]

    def test_all_feature_combinations_render_valid_python(self) -> None:
        """Every artifact of every combination parses and stays coherent.

        The combinations take turns on the presets, so every preset's
        template (and the SQL-backed items of the domain starter) is wired.
        """
        combinations = itertools.product(
            self.DATABASES,
            self.AUTHS,
            [True, False],
            self.MONITORING,
            self.ASYNC_TASKS,
        )
        presets = PresetLayoutStrategist.supported_presets()

        for index, (db, auth, with_docker, monitoring, tasks) in enumerate(
            combinations
        ):
            preset = presets[index % len(presets)]
            # given
            config = {
                "project_name": "MatrixProject",
                "description": "Matrix test",
                "database": {"type": db},
                "authentication": auth,
                "monitoring": monitoring,
                "async_tasks": tasks,
                "caching": "Redis",
                "logging": "structured",
                "migrations": "Alembic",
                "utilities": ["CORS", "Rate-Limiting", "WebSocket", "Pagination"],
                "tooling": ["ruff", "pre-commit", "makefile"],
                "deployment": ["Docker", "docker-compose"] if with_docker else [],
                "testing": "Advanced",
            }

            label = f"{preset}/{db}/{auth}/{with_docker}/{monitoring}/{tasks}"

            with tempfile.TemporaryDirectory() as tmp:
                # when
                strategist, written = _overlay(preset, config, Path(tmp))
                profile = strategist.profile
                package = profile.main_py_relpath.rsplit("/", 1)[0]

                # then — every generated Python module is syntactically valid
                for relative in written:
                    if relative.endswith(".py"):
                        ast.parse(
                            (Path(tmp) / relative).read_text(encoding="utf-8"),
                            filename=f"{label}:{relative}",
                        )

                main_py = (Path(tmp) / profile.main_py_relpath).read_text(
                    encoding="utf-8"
                )
                ast.parse(main_py, filename=f"{label}:main.py")
                assert "# fastkit:imports" in main_py, label
                assert "# fastkit:routes" in main_py, label
                # Caching is always Redis here, so /ready is always mounted.
                assert "app.include_router(readiness_router)" in main_py, label
                assert "on_event" not in main_py, label
                assert "fastapi_pagination" not in main_py, label
                if profile.sql_items and db in ("PostgreSQL", "MySQL", "SQLite"):
                    items = (
                        f"{package}/models/items.py"
                        if profile.items_layout == "classic"
                        else f"{package}/domains/items/repository.py"
                    )
                    assert items in written, label

                # Every router the app mounts must have been generated.
                for module, path in (
                    ("tasks", f"{package}/features/tasks.py"),
                    ("cache", f"{package}/features/cache.py"),
                    ("websocket", f"{package}/features/websocket.py"),
                    ("readiness", f"{package}/features/readiness.py"),
                ):
                    if f"{module}_router" in main_py or f"{module}.router" in main_py:
                        assert path in written, f"{label}: {path} not generated"

                # Every setting a generated module reads is declared, and no
                # generated module reads the environment directly.
                declared = _declared_settings(Path(tmp) / profile.settings_relpath)
                for relative in written:
                    if not relative.endswith(".py"):
                        continue
                    source = (Path(tmp) / relative).read_text(encoding="utf-8")
                    used = set(
                        re.findall(r"\bsettings\.([A-Za-z_][A-Za-z0-9_]*)", source)
                    )
                    assert used <= declared, f"{label}:{relative}: {used - declared}"
                    if "/auth" not in relative:
                        assert "os.getenv" not in source, f"{label}:{relative}"

                dockerfile = Path(tmp) / "Dockerfile"
                compose = Path(tmp) / "docker-compose.yml"
                assert dockerfile.exists() is with_docker, label
                assert compose.exists() is with_docker, label
                if with_docker:
                    assert "FROM python:3.12-slim" in dockerfile.read_text(
                        encoding="utf-8"
                    ), label
                    compose_text = compose.read_text(encoding="utf-8")
                    # Caching is always Redis here, so the service is mandatory.
                    assert "redis:" in compose_text, label
                    if tasks != "None":
                        assert "worker:" in compose_text, label

    def test_project_name_with_quotes_is_escaped(self) -> None:
        """A hostile project name must not break the rendered settings module."""
        # given
        config = {
            "project_name": 'Weird "Quoted" Name',
            "description": "line1\nline2",
            "database": {"type": "None"},
            "authentication": "None",
            "monitoring": "None",
            "utilities": [],
        }
        generator = DynamicConfigGenerator(config, "/tmp/test")

        # when
        content = generator.generate_settings_module()

        # then
        assert 'PROJECT_NAME: str = "Weird \\"Quoted\\" Name"' in content
        ast.parse(content)

    def test_test_config_renders_for_every_testing_choice(self) -> None:
        """pytest config renders (or is skipped) for each testing option."""
        # given / when / then
        for testing in ["None", "Basic", "Coverage", "Advanced"]:
            generator = DynamicConfigGenerator({"testing": testing}, "/tmp/test")
            content = generator.generate_test_config()

            if testing == "None":
                assert content is None
            else:
                assert content is not None
                assert "ini_options" in tomllib.loads(content)["tool"]["pytest"]


class TestFeatureModuleGeneration:
    """Every catalog choice must produce real, importable code.

    Before #57 the interactive catalog offered selections (Celery, caching,
    WebSocket, OAuth2, ...) that installed packages but generated nothing —
    a "false promise". These tests pin each one to an actual artifact.
    """

    @staticmethod
    def _generate(**overrides: object) -> dict:
        """Render every artifact for a config, keyed by relative path.

        ``src/main.py`` is the single-module template's module with the
        features wired into it.
        """
        config: Dict[str, Any] = {
            "project_name": "FeatureProject",
            "description": "Feature coverage",
            "database": {"type": "None"},
            "authentication": "None",
            "utilities": [],
        }
        config.update(overrides)
        artifacts = DynamicConfigGenerator(config, "/tmp/test").build_artifacts()
        with tempfile.TemporaryDirectory() as tmp:
            _overlay("single-module", config, Path(tmp))
            artifacts["src/main.py"] = (Path(tmp) / "src" / "main.py").read_text(
                encoding="utf-8"
            )
        return artifacts

    def test_celery_generates_worker_and_task_routes(self) -> None:
        """Celery must ship a worker module and the submit/poll routes."""
        # given / when
        artifacts = self._generate(async_tasks="Celery")

        # then
        worker = artifacts["src/worker.py"]
        routes = artifacts["src/features/tasks.py"]
        ast.parse(worker)
        ast.parse(routes)
        assert "Celery(" in worker
        assert "broker=settings.CELERY_BROKER_URL" in worker
        assert "os.getenv" not in worker
        assert "autoretry_for=(Exception,)" in worker
        assert "max_retries=3" in worker
        # F10: the router carries only its resource prefix ...
        assert 'APIRouter(prefix="/tasks", tags=["tasks"])' in routes
        # ... and main.py mounts it under the versioned API prefix.
        assert (
            "app.include_router(tasks_router, prefix=settings.API_V1_PREFIX)"
            in artifacts["src/main.py"]
        )
        assert "example_task.delay" in routes
        assert "AsyncResult" in routes
        # Broker calls block: plain ``def`` handlers run in the threadpool.
        assert "async def" not in routes
        assert '"Location"' in routes

    def test_dramatiq_generates_equivalent_worker_and_routes(self) -> None:
        """Dramatiq must reach the same shape as the Celery option."""
        # given / when
        artifacts = self._generate(async_tasks="Dramatiq")

        # then
        worker = artifacts["src/worker.py"]
        routes = artifacts["src/features/tasks.py"]
        ast.parse(worker)
        ast.parse(routes)
        assert "RedisBroker" in worker
        assert "settings.DRAMATIQ_BROKER_URL" in worker
        assert "@dramatiq.actor" in worker
        assert 'APIRouter(prefix="/tasks", tags=["tasks"])' in routes
        # The status lives in the result backend (shared, expiring), not in
        # a process-local registry.
        assert "result_backend.store_result(message, PENDING_MARKER, TASK_TTL_MS)" in (
            routes
        )
        assert "example_task.broker.enqueue(message)" in routes
        assert "_MESSAGES" not in routes
        assert "result_ttl=TASK_TTL_MS" in worker
        assert "async def" not in routes
        assert 'detail="Task not found"' in routes
        assert "status.HTTP_503_SERVICE_UNAVAILABLE" in routes

    def test_async_tasks_add_worker_and_redis_compose_services(self) -> None:
        """docker-compose must run the worker beside the API."""
        # given
        config = {
            "project_name": "P",
            "database": {"type": "PostgreSQL"},
            "async_tasks": "Celery",
            "deployment": ["Docker", "docker-compose"],
        }

        # when
        with tempfile.TemporaryDirectory() as tmp:
            DynamicConfigGenerator(config, tmp).generate_docker_files()
            compose = (Path(tmp) / "docker-compose.yml").read_text(encoding="utf-8")

        # then
        assert "worker:" in compose
        assert "src.worker.celery_app" in compose
        assert "redis:" in compose
        assert "image: redis:7-alpine" in compose

    def test_caching_initializes_backend_and_ships_cached_endpoint(self) -> None:
        """Redis caching is initialised by the cache router's lifespan."""
        # given / when
        artifacts = self._generate(caching="Redis")

        # then
        main_py = artifacts["src/main.py"]
        cache_module = artifacts["src/features/cache.py"]
        ast.parse(main_py)
        ast.parse(cache_module)
        assert "FastAPICache.init(RedisBackend(redis_client)" in cache_module
        assert "aioredis.from_url(settings.REDIS_URL)" in cache_module
        assert "await redis_client.aclose()" in cache_module
        assert (
            'APIRouter(prefix="/cache", tags=["cache"], lifespan=cache_lifespan)'
            in cache_module
        )
        assert "@cache(expire=60)" in cache_module
        assert (
            "app.include_router(cache_router, prefix=settings.API_V1_PREFIX)" in main_py
        )
        assert "FastAPICache" not in main_py

    def test_websocket_utility_generates_connection_manager(self) -> None:
        """The WebSocket utility must produce a real /ws endpoint."""
        # given / when
        artifacts = self._generate(utilities=["WebSocket"])

        # then
        module = artifacts["src/features/websocket.py"]
        ast.parse(module)
        assert "class ConnectionManager" in module
        assert '@router.websocket("/ws")' in module
        assert "async def broadcast" in module
        assert 'api_router = APIRouter(prefix="/connections"' in module
        assert '"/api/v1' not in module
        main_py = artifacts["src/main.py"]
        # The WebSocket stays at the root, its HTTP companion is versioned.
        assert "app.include_router(websocket.router)\n" in main_py
        assert (
            "app.include_router(websocket.api_router, prefix=settings.API_V1_PREFIX)"
            in main_py
        )

    def test_pagination_utility_generates_no_demo_router(self) -> None:
        """Pagination is built into list endpoints: nothing extra is generated."""
        # given / when
        artifacts = self._generate(utilities=["Pagination"])

        # then
        assert not any("pagination" in path for path in artifacts)
        assert "pagination" not in artifacts["src/main.py"]

    def test_pagination_module_is_written_only_when_missing(
        self, tmp_path: Path
    ) -> None:
        """Shared core modules (and the test) fill a gap, never overwrite."""
        # given
        config = {"project_name": "p", "testing": "Basic"}
        generator = DynamicConfigGenerator(
            config, str(tmp_path), provide_pagination=True
        )

        # when
        planned = generator.planned_files()
        written = generator.generate_all_files()

        # then: the canonical content addroute also writes
        for path in (
            "src/core/pagination.py",
            "src/core/responses.py",
            "tests/test_pagination.py",
        ):
            assert path in planned
            assert path in written
        module = (tmp_path / "src/core/pagination.py").read_text(encoding="utf-8")
        assert module == shared_core_source("pagination.py")
        assert "fastapi_pagination" not in module
        assert (tmp_path / "src/core/__init__.py").exists()
        test_module = (tmp_path / "tests/test_pagination.py").read_text("utf-8")
        ast.parse(test_module)
        imported = re.search(
            r"from src\.core\.pagination import \((.*?)\)", test_module, re.S
        )
        assert imported is not None
        names = {name.strip() for name in imported.group(1).split(",") if name.strip()}
        assert names <= set(re.findall(r"^(\w+)\b", module, re.M)) | {"Page"}

        # and a template-shipped module is kept as it is
        (tmp_path / "src/core/pagination.py").write_text("# mine\n", encoding="utf-8")
        (tmp_path / "tests/test_pagination.py").unlink()
        again = DynamicConfigGenerator(config, str(tmp_path), provide_pagination=True)
        assert again.planned_files() == sorted(
            set(again.planned_files()) - {"src/core/pagination.py"}
        )
        assert again.generate_all_files().count("src/core/pagination.py") == 0
        assert (tmp_path / "src/core/pagination.py").read_text(
            encoding="utf-8"
        ) == "# mine\n"
        assert not (tmp_path / "tests/test_pagination.py").exists()

    def test_presets_with_their_own_lists_get_no_pagination_module(
        self, tmp_path: Path
    ) -> None:
        generator = DynamicConfigGenerator({"project_name": "p"}, str(tmp_path))

        assert generator.apply_pagination_module() == []
        assert not (tmp_path / "src/core/pagination.py").exists()

    def test_opentelemetry_instruments_the_app(self) -> None:
        """OpenTelemetry must instrument the app and configure an exporter."""
        # given / when
        artifacts = self._generate(monitoring="OpenTelemetry")

        # then
        main_py = artifacts["src/main.py"]
        telemetry = artifacts["src/telemetry.py"]
        ast.parse(main_py)
        ast.parse(telemetry)
        assert "\nsetup_telemetry(app)\n" in main_py
        assert "FastAPIInstrumentor.instrument_app(app" in telemetry
        assert "OTLPSpanExporter" in telemetry
        assert "settings.OTEL_EXPORTER_OTLP_ENDPOINT" in telemetry
        assert "settings.OTEL_SERVICE_NAME" in telemetry

    def test_oauth2_generates_provider_routes_and_session_middleware(self) -> None:
        """OAuth2 must produce Google/GitHub routes plus session wiring."""
        # given / when
        artifacts = self._generate(authentication="OAuth2")

        # then
        auth_module = artifacts["src/auth/router.py"]
        middleware = artifacts["src/auth/middleware.py"]
        main_py = artifacts["src/main.py"]
        ast.parse(auth_module)
        ast.parse(main_py)
        assert '"google": {' in auth_module
        assert '"github": {' in auth_module
        assert '"/login/{provider}",' in auth_module
        assert "app.add_middleware(\n        SessionMiddleware" in middleware
        assert "add_session_middleware(app)" in main_py

    def test_session_auth_generates_login_logout(self) -> None:
        """Session-based auth must produce a working login/logout cycle."""
        # given / when
        artifacts = self._generate(authentication="Session-based")

        # then
        auth_module = artifacts["src/auth/router.py"]
        main_py = artifacts["src/main.py"]
        ast.parse(auth_module)
        ast.parse(main_py)
        assert '    "/login",' in auth_module
        assert (
            '@auth_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)'
            in (auth_module)
        )
        assert "request.session" in auth_module
        assert "add_session_middleware(app)" in main_py

    def test_redis_database_generates_async_client(self) -> None:
        """Selecting Redis as the database must yield a client module."""
        # given / when
        artifacts = self._generate(database={"type": "Redis"})

        # then
        module = artifacts["src/config/database.py"]
        ast.parse(module)
        assert "import redis.asyncio as redis" in module
        assert "async def get_redis(" in module
        assert "redis.from_url(settings.REDIS_URL" in module
        # The client closes with the app: the module's lifespan router is
        # included in main.py.
        assert "lifespan_router = APIRouter(lifespan=" in module
        assert "app.include_router(database_lifespan)" in artifacts["src/main.py"]

    def test_mysql_gets_a_compose_service(self) -> None:
        """MySQL used to be silently dropped from docker-compose."""
        # given
        config = {
            "project_name": "P",
            "database": {"type": "MySQL"},
            "deployment": ["Docker", "docker-compose"],
        }

        # when
        with tempfile.TemporaryDirectory() as tmp:
            DynamicConfigGenerator(config, tmp).generate_docker_files()
            compose = (Path(tmp) / "docker-compose.yml").read_text(encoding="utf-8")

        # then
        assert "mysql:" in compose
        assert "image: mysql:8" in compose
        assert "mysql_data" in compose

    def test_advanced_testing_generates_factories(self) -> None:
        """The Advanced tier promises factory-boy/faker fixtures."""
        # given / when
        artifacts = self._generate(testing="Advanced")

        # then
        factories = artifacts["tests/factories.py"]
        tests = artifacts["tests/test_factories.py"]
        ast.parse(factories)
        ast.parse(tests)
        assert "class UserFactory(factory.Factory)" in factories
        assert "Faker()" in factories
        assert "from tests.factories import" in tests

    def test_structured_logging_generates_json_logger_and_request_id(self) -> None:
        """Structured logging must ship both the formatter and middleware."""
        # given / when
        artifacts = self._generate(logging="structured")

        # then
        module = artifacts["src/logging_config.py"]
        main_py = artifacts["src/main.py"]
        ast.parse(module)
        ast.parse(main_py)
        assert "class JsonFormatter(logging.Formatter)" in module
        assert "class RequestIDMiddleware" in module
        assert "X-Request-ID" in module
        assert "configure_logging(settings.LOG_LEVEL.upper())" in module
        assert "app.add_middleware(RequestIDMiddleware)" in module
        assert "\nsetup_logging(app)\n" in main_py

    def test_structured_logging_writes_its_own_access_line(self) -> None:
        """uvicorn's access log cannot carry the request id: it is replaced."""
        # given / when
        module = self._generate(logging="structured")["src/logging_config.py"]

        # then
        assert 'logging.getLogger("uvicorn.access").disabled = True' in module
        assert 'access_logger = logging.getLogger("app.access")' in module
        assert '"color_message"' in module
        assert '"duration_ms"' in module
        assert "access_logger.setLevel(logging.INFO)" in module
        assert 'r"[A-Za-z0-9._-]{1,64}"' in module

    def test_health_is_always_generated_and_ready_only_with_a_dependency(
        self,
    ) -> None:
        """F12: /health always, /ready only when there is something to check."""
        # given / when
        bare = self._generate()
        with_db = self._generate(database={"type": "SQLite"}, testing="Basic")

        # then
        main_py = bare["src/main.py"]
        assert '@app.get("/health", tags=["health"])' in main_py
        assert '"status": "healthy"' not in main_py
        assert "readiness" not in main_py
        assert "src/features/readiness.py" not in bare
        assert "app.include_router(readiness_router)" in with_db["src/main.py"]
        readiness = with_db["src/features/readiness.py"]
        assert '@router.get(\n    "/ready",' in readiness
        assert 'text("SELECT 1")' in readiness
        assert "HTTP_503_SERVICE_UNAVAILABLE" in readiness
        assert "CHECKS: list[Check] = [check_database]" in readiness
        assert "tests/test_readiness.py" in with_db

    @pytest.mark.parametrize(
        ("overrides", "checks"),
        [
            ({"database": {"type": "PostgreSQL"}}, "[check_database]"),
            ({"database": {"type": "MongoDB"}}, "[check_mongodb]"),
            ({"database": {"type": "Redis"}}, "[check_redis]"),
            ({"caching": "Redis"}, "[check_cache]"),
            (
                {"database": {"type": "MySQL"}, "caching": "Redis"},
                "[check_database, check_cache]",
            ),
        ],
    )
    def test_readiness_checks_follow_the_selection(
        self, overrides: dict, checks: str
    ) -> None:
        readiness = self._generate(**overrides)["src/features/readiness.py"]

        ast.parse(readiness)
        assert f"CHECKS: list[Check] = {checks}" in readiness

    def test_preserved_template_serving_ready_gets_no_generated_probe(
        self, tmp_path: Path
    ) -> None:
        generator = DynamicConfigGenerator(
            {"project_name": "p", "database": {"type": "SQLite"}},
            str(tmp_path),
            shipped_paths=["/health", "/ready"],
        )

        assert not generator.generates_readiness
        assert "src/features/readiness.py" not in generator.build_artifacts()

    def test_rate_limiting_generates_a_limiting_middleware(self) -> None:
        """F9: the default limit is enforced by a middleware, from settings."""
        artifacts = self._generate(utilities=["Rate-Limiting"], testing="Basic")

        module = artifacts["src/rate_limiting.py"]
        ast.parse(module)
        assert "parse(settings.RATE_LIMIT_DEFAULT)" in module
        assert "app.add_middleware(RateLimitMiddleware" in module
        assert "HTTP_429_TOO_MANY_REQUESTS" in module
        assert "Retry-After" in module
        assert "--forwarded-allow-ips" in module
        assert "slowapi" not in artifacts["src/main.py"]
        test = artifacts["tests/test_rate_limiting.py"]
        assert "blocked.status_code == 429" in test

    def test_loguru_is_configured_not_only_imported(self) -> None:
        artifacts = self._generate(monitoring="Loguru")

        module = artifacts["src/loguru_config.py"]
        ast.parse(module)
        assert "class InterceptHandler(logging.Handler)" in module
        assert "level=settings.LOG_LEVEL.upper()" in module
        assert "serialize" not in module
        assert "noqa" not in artifacts["src/main.py"]
        assert "\nsetup_loguru()\n" in artifacts["src/main.py"]
        # With structured logging too, Loguru writes JSON lines.
        both = self._generate(monitoring="Loguru", logging="structured")
        assert "serialize=True" in both["src/loguru_config.py"]

    def test_generated_main_py_imports_are_isort_ordered(self) -> None:
        """Fragments compose freely, so the generator has to sort imports."""
        # given / when
        artifacts = self._generate(
            database={"type": "PostgreSQL"},
            authentication="OAuth2",
            async_tasks="Celery",
            caching="Redis",
            monitoring="OpenTelemetry",
            logging="structured",
            utilities=["CORS", "Rate-Limiting", "WebSocket", "Pagination"],
        )

        # then — the wired module's imports are what isort writes.
        main_py = artifacts["src/main.py"]
        assert isort.check_code(
            main_py, profile="black", known_first_party=["src"], show_diff=True
        )
        assert "from src.core.config import settings" in main_py


class TestMigrationsAndTooling:
    """Coverage for the axes added in #57."""

    @staticmethod
    def _generate(**overrides: object) -> dict:
        config = {
            "project_name": "ToolProject",
            "description": "Tooling coverage",
            "database": {"type": "PostgreSQL"},
            "authentication": "None",
            "utilities": [],
        }
        config.update(overrides)
        return DynamicConfigGenerator(config, "/tmp/test").build_artifacts()

    def test_alembic_generates_async_environment(self) -> None:
        """Alembic must be wired for SQLAlchemy's async engine."""
        # given / when
        artifacts = self._generate(migrations="Alembic")

        # then
        env_py = artifacts["alembic/env.py"]
        ast.parse(env_py)
        assert "async_engine_from_config" in env_py
        assert "asyncio.run(run_async_migrations())" in env_py
        # The URL and the metadata come from the project's own modules.
        assert "from src.config.database import Base" in env_py
        assert "from src.core.config import settings" in env_py
        assert "settings.DATABASE_URL" in env_py
        assert "target_metadata = Base.metadata" in env_py
        assert "os.getenv" not in env_py
        assert "script_location = alembic" in artifacts["alembic.ini"]
        assert "alembic upgrade" in artifacts["scripts/migrate.sh"]

        initial = next(
            content
            for path, content in artifacts.items()
            if path.startswith("alembic/versions/")
        )
        ast.parse(initial)
        assert "down_revision: str | None = None" in initial

    def test_alembic_is_skipped_without_a_relational_database(self) -> None:
        """MongoDB has no schema for Alembic to migrate."""
        # given / when
        artifacts = self._generate(migrations="Alembic", database={"type": "MongoDB"})

        # then
        assert not any(path.startswith("alembic") for path in artifacts)

    def test_each_tooling_option_produces_its_file(self) -> None:
        """Every tooling checkbox maps to exactly one generated file."""
        # given
        expected = {
            "pre-commit": ".pre-commit-config.yaml",
            "github-actions": ".github/workflows/test.yml",
            "devcontainer": ".devcontainer/devcontainer.json",
            "makefile": "Makefile",
        }

        # when / then
        for choice, path in expected.items():
            artifacts = self._generate(tooling=[choice])
            assert path in artifacts, choice

    def test_generated_ci_workflow_pins_python_312(self) -> None:
        """The repo standardises on Python 3.12; CI must match."""
        # given / when
        workflow = self._generate(tooling=["github-actions"])[
            ".github/workflows/test.yml"
        ]

        # then
        assert 'python-version: "3.12"' in workflow
        assert "pytest" in workflow

    def test_makefile_exposes_the_documented_targets(self) -> None:
        """install/test/lint/format/run are the advertised entry points."""
        # given / when
        makefile = self._generate(tooling=["makefile"])["Makefile"]

        # then
        for target in ("install:", "test:", "lint:", "format:", "run:"):
            assert target in makefile, target
        assert "src.main:app" in makefile

    def test_tooling_installs_the_dev_requirements(self) -> None:
        """CI, Makefile and devcontainer need the test tools: requirements-dev.txt."""
        # given / when
        artifacts = self._generate(
            tooling=["github-actions", "makefile", "devcontainer"]
        )

        # then
        for path in (
            ".github/workflows/test.yml",
            "Makefile",
            ".devcontainer/devcontainer.json",
        ):
            assert "install -r requirements-dev.txt" in artifacts[path], path
            assert "-r requirements.txt" not in artifacts[path], path

    def test_dockerfile_installs_runtime_requirements_only(self) -> None:
        """The image gets runtime packages; dev tools stay out of it."""
        # given / when
        with tempfile.TemporaryDirectory() as tmp:
            generator = DynamicConfigGenerator(
                {"project_name": "P", "deployment": ["Docker"]}, tmp
            )
            generator.generate_all_files()
            dockerfile = (Path(tmp) / "Dockerfile").read_text(encoding="utf-8")

        # then
        assert "-r requirements.txt" in dockerfile
        assert "requirements-dev.txt" not in dockerfile

    def test_devcontainer_is_valid_json(self) -> None:
        """A malformed devcontainer.json silently breaks the whole feature."""
        # given / when
        content = self._generate(tooling=["devcontainer"])[
            ".devcontainer/devcontainer.json"
        ]

        # then
        parsed = json.loads(content)
        assert parsed["image"] == "mcr.microsoft.com/devcontainers/python:3.12"

    def test_ruff_configuration_is_merged_into_pyproject(self) -> None:
        """ruff replaces black+isort, so its config belongs in pyproject."""
        # given
        config = {
            "project_name": "P",
            "database": {"type": "None"},
            "tooling": ["ruff"],
        }

        # when
        with tempfile.TemporaryDirectory() as tmp:
            pyproject = Path(tmp) / "pyproject.toml"
            pyproject.write_text('[project]\nname = "p"\n', encoding="utf-8")
            target = DynamicConfigGenerator(config, tmp).apply_ruff_configuration()
            content = pyproject.read_text(encoding="utf-8")

        # then
        assert target == "pyproject.toml"
        assert '[project]\nname = "p"' in content
        assert "[tool.ruff]" in content
        assert 'target-version = "py312"' in content
        assert "[tool.ruff.format]" in content

    def test_ruff_falls_back_to_a_standalone_file(self) -> None:
        """A requirements.txt-only project still gets ruff configured."""
        # given
        config = {"project_name": "P", "database": {"type": "None"}}

        # when
        with tempfile.TemporaryDirectory() as tmp:
            target = DynamicConfigGenerator(config, tmp).apply_ruff_configuration()
            content = (Path(tmp) / "ruff.toml").read_text(encoding="utf-8")

        # then
        assert target == "ruff.toml"
        assert "[tool.ruff]" not in content
        assert 'target-version = "py312"' in content

    def test_pre_commit_swaps_black_for_ruff_when_ruff_is_selected(self) -> None:
        """The two formatter choices must not both be configured."""
        # given / when
        with_ruff = self._generate(tooling=["pre-commit", "ruff"])[
            ".pre-commit-config.yaml"
        ]
        without_ruff = self._generate(tooling=["pre-commit"])[".pre-commit-config.yaml"]

        # then
        assert "ruff-pre-commit" in with_ruff
        assert "psf/black" not in with_ruff
        assert "psf/black" in without_ruff
        assert "ruff" not in without_ruff

    @pytest.mark.parametrize(
        "tooling", [["pre-commit"], ["pre-commit", "ruff"]], ids=["black", "ruff"]
    )
    def test_pre_commit_does_not_depend_on_the_hook_shell(
        self, tooling: List[str]
    ) -> None:
        """Hooks must run from a Git GUI shell with no venv and a bare PATH.

        A ``default_language_version`` pin fails every hook on a machine
        without that exact ``python3.X``, and a ``language: system`` (or
        ``repo: local``) hook needs the tool on the hook shell's PATH.
        """
        # given / when
        content = self._generate(tooling=tooling)[".pre-commit-config.yaml"]

        # then
        assert "default_language_version" not in content
        assert "language_version" not in content
        assert "python3.12" not in content
        # black reads its target version from pyproject.toml instead.
        assert "--target-version" not in content
        assert not re.search(r"^\s*language:\s*system\b", content, re.M)
        assert not re.search(r"^\s*-?\s*repo:\s*(local|meta)\b", content, re.M)
        assert re.search(r"^\s*-\s*id:\s*\S", content, re.M)

    def test_black_target_version_moves_into_pyproject(self) -> None:
        """Without the hook argument, black must find py312 in pyproject."""
        # given
        config = {
            "project_name": "P",
            "database": {"type": "None"},
            "tooling": ["pre-commit"],
        }

        # when
        with tempfile.TemporaryDirectory() as tmp:
            pyproject = Path(tmp) / "pyproject.toml"
            pyproject.write_text(
                '[project]\nname = "p"\nrequires-python = ">=3.12"', encoding="utf-8"
            )
            written = DynamicConfigGenerator(config, tmp).generate_all_files()
            content = pyproject.read_text(encoding="utf-8")

        # then
        assert "pyproject.toml" in written
        assert '[project]\nname = "p"' in content
        assert '[tool.black]\nline-length = 88\ntarget-version = ["py312"]' in content
        assert tomllib.loads(content)["tool"]["black"]["target-version"] == ["py312"]

    def test_black_configuration_keeps_an_existing_table(self) -> None:
        """A template-shipped ``[tool.black]`` is not duplicated."""
        # given
        config = {"project_name": "P", "database": {"type": "None"}}
        original = '[project]\nname = "p"\n\n[tool.black]\ntarget-version = ["py313"]\n'

        # when
        with tempfile.TemporaryDirectory() as tmp:
            pyproject = Path(tmp) / "pyproject.toml"
            pyproject.write_text(original, encoding="utf-8")
            target = DynamicConfigGenerator(config, tmp).apply_black_configuration()
            content = pyproject.read_text(encoding="utf-8")

        # then
        assert target == "pyproject.toml"
        assert content == original

    def test_black_configuration_needs_a_pyproject(self) -> None:
        """black only reads pyproject.toml, so nothing is written without it."""
        # given
        config = {"project_name": "P", "database": {"type": "None"}}

        # when
        with tempfile.TemporaryDirectory() as tmp:
            target = DynamicConfigGenerator(config, tmp).apply_black_configuration()
            leftovers = list(Path(tmp).iterdir())

        # then
        assert target is None
        assert leftovers == []

    def test_ruff_tooling_writes_no_black_table(self) -> None:
        """ruff replaces black, so pyproject must not configure both."""
        # given
        config = {
            "project_name": "P",
            "database": {"type": "None"},
            "tooling": ["pre-commit", "ruff"],
        }

        # when
        with tempfile.TemporaryDirectory() as tmp:
            pyproject = Path(tmp) / "pyproject.toml"
            pyproject.write_text('[project]\nname = "p"\n', encoding="utf-8")
            DynamicConfigGenerator(config, tmp).generate_all_files()
            content = pyproject.read_text(encoding="utf-8")

        # then
        assert "[tool.ruff]" in content
        assert "[tool.black]" not in content

    @pytest.mark.parametrize("with_pyproject", [True, False])
    def test_planned_files_lists_the_black_table_only_with_a_pyproject(
        self, with_pyproject: bool
    ) -> None:
        """``--dry-run`` reports the pyproject black edit exactly when it happens."""
        # given
        config = {
            "project_name": "P",
            "database": {"type": "None"},
            "tooling": ["pre-commit"],
        }
        with tempfile.TemporaryDirectory() as tmp:
            if with_pyproject:
                (Path(tmp) / "pyproject.toml").write_text(
                    '[project]\nname = "p"\n', encoding="utf-8"
                )
            generator = DynamicConfigGenerator(config, tmp)

            # when
            planned = generator.planned_files()
            written = generator.generate_all_files()

        # then
        assert planned == written
        assert ("pyproject.toml" in planned) is with_pyproject

    @pytest.mark.parametrize(
        ("tail", "keeps_original"),
        [
            ("[tool.black]\nline-length = 100\n", True),
            ("[tool.black.extra]\nflag = true\n", True),
            ("[tool.other]\nflag = true\n", False),
        ],
        ids=["declared", "declared-subtable", "absent"],
    )
    def test_black_table_detection_survives_invalid_toml(
        self, tail: str, keeps_original: bool
    ) -> None:
        """A pyproject that does not parse falls back to a header search."""
        # given: a duplicate key makes the file invalid TOML
        config = {"project_name": "P", "database": {"type": "None"}}
        original = '[project]\nname = "p"\nname = "q"\n\n' + tail

        # when
        with tempfile.TemporaryDirectory() as tmp:
            pyproject = Path(tmp) / "pyproject.toml"
            pyproject.write_text(original, encoding="utf-8")
            target = DynamicConfigGenerator(config, tmp).apply_black_configuration()
            content = pyproject.read_text(encoding="utf-8")

        # then: an existing [tool.black] is never declared a second time
        assert target == "pyproject.toml"
        if keeps_original:
            assert content == original
        else:
            assert content.startswith(original)
            assert content.count("[tool.black]") == 1


class TestGenerateAllFiles:
    """``generate_all_files`` is the single write-everything entry point."""

    FULL_CONFIG = {
        "project_name": "Everything App",
        "description": "All features at once",
        "database": {"type": "PostgreSQL"},
        "authentication": "JWT",
        "async_tasks": "Celery",
        "caching": "Redis",
        "monitoring": "Prometheus",
        "logging": "structured",
        "testing": "Advanced",
        "migrations": "Alembic",
        "utilities": ["CORS", "Rate-Limiting", "WebSocket", "Pagination"],
        "tooling": ["ruff", "pre-commit", "github-actions", "devcontainer", "makefile"],
        "deployment": ["Docker", "docker-compose"],
    }

    def test_writes_every_artifact_to_disk(self) -> None:
        """Everything the config implies lands under the project directory."""
        # given
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text(
                '[project]\nname = "p"\n', encoding="utf-8"
            )
            generator = DynamicConfigGenerator(self.FULL_CONFIG, tmp)

            # when
            written = generator.generate_all_files()

            # then
            for relative in written:
                target = Path(tmp) / relative
                assert target.exists(), relative
                if relative.endswith(".py"):
                    ast.parse(target.read_text(encoding="utf-8"), filename=relative)

            assert "src/main.py" not in written
            for expected in (
                "src/worker.py",
                "src/features/tasks.py",
                "src/features/cache.py",
                "src/features/websocket.py",
                "src/features/readiness.py",
                "src/features/__init__.py",
                "src/logging_config.py",
                "src/rate_limiting.py",
                "src/core/config.py",
                "src/config/database.py",
                "src/auth/router.py",
                "tests/test_auth.py",
                "alembic/env.py",
                "scripts/migrate.sh",
                "Makefile",
                "Dockerfile",
                "docker-compose.yml",
                "pyproject.toml",
                "tests/factories.py",
            ):
                assert expected in written, expected
            assert "pytest.ini" not in written

    def test_migrate_script_is_executable(self) -> None:
        """``scripts/migrate.sh`` is useless without the executable bit."""
        # given
        with tempfile.TemporaryDirectory() as tmp:
            generator = DynamicConfigGenerator(self.FULL_CONFIG, tmp)

            # when
            generator.generate_all_files()

            # then
            script = Path(tmp) / "scripts" / "migrate.sh"
            assert b"\r\n" not in script.read_bytes()
            if os.name == "nt":
                pytest.skip("Windows has no POSIX executable bit to check")
            mode = script.stat().st_mode
            assert mode & 0o111, oct(mode)

    def test_planned_files_matches_what_gets_written(self) -> None:
        """``--dry-run`` must not lie about what a real run produces."""
        # given
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text(
                '[project]\nname = "p"\n', encoding="utf-8"
            )
            generator = DynamicConfigGenerator(self.FULL_CONFIG, tmp)

            # when
            planned = generator.planned_files()
            written = generator.generate_all_files()

            # then
            assert planned == written

    def test_the_template_entrypoint_is_never_clobbered(self) -> None:
        """No preset regenerates main.py."""
        # given
        with tempfile.TemporaryDirectory() as tmp:
            main_py = Path(tmp) / "src" / "main.py"
            main_py.parent.mkdir(parents=True)
            main_py.write_text("# template-shipped\n", encoding="utf-8")
            generator = DynamicConfigGenerator(self.FULL_CONFIG, tmp)

            # when
            written = generator.generate_all_files()

            # then
            assert "src/main.py" not in written
            assert main_py.read_text(encoding="utf-8") == "# template-shipped\n"

    def test_layout_paths_flow_into_generated_imports(self) -> None:
        """A domain-starter layout must import from ``src.app``, not ``src``."""
        # given
        with tempfile.TemporaryDirectory() as tmp:
            # when
            _, written = _overlay("domain-starter", self.FULL_CONFIG, Path(tmp))

            # then
            assert "src/app/worker.py" in written
            assert "src/app/features/tasks.py" in written
            assert "src/app/core/database.py" in written
            routes = (Path(tmp) / "src/app/features/tasks.py").read_text(
                encoding="utf-8"
            )
            assert "from src.app.worker import" in routes
            main_py = (Path(tmp) / "src/app/main.py").read_text(encoding="utf-8")
            assert "from src.app.features.tasks import router" in main_py


class TestTestIsolation:
    """The root conftest.py keeps test runs away from real services."""

    @staticmethod
    def _conftest(config: dict, tmp_path: Path) -> str:
        files = DynamicConfigGenerator(config, str(tmp_path)).generate_test_isolation()
        return files.get("conftest.py", "")

    def test_sql_database_runs_tests_in_memory(self, tmp_path: Path) -> None:
        content = self._conftest(
            {"database": {"type": "PostgreSQL"}, "testing": "Basic"}, tmp_path
        )

        assert 'os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"' in content
        assert "OTEL_TRACES_EXPORTER" not in content
        assert "limiter" not in content
        ast.parse(content)

    def test_opentelemetry_and_rate_limits_are_isolated(self, tmp_path: Path) -> None:
        content = self._conftest(
            {
                "monitoring": "OpenTelemetry",
                "utilities": ["Rate-Limiting"],
                "testing": "Basic",
            },
            tmp_path,
        )

        assert 'os.environ["OTEL_TRACES_EXPORTER"] = "none"' in content
        assert 'os.environ["RATE_LIMIT_STORAGE_URI"] = "async+memory://"' in content
        assert "@pytest.fixture(autouse=True)" in content
        assert "from src.rate_limiting import limiter" in content
        assert "DATABASE_URL" not in content
        ast.parse(content)

    @pytest.mark.parametrize(
        "config",
        [
            {"database": {"type": "SQLite"}, "testing": "None"},
            {"database": {"type": "MongoDB"}, "testing": "Basic"},
            {"monitoring": "Prometheus", "testing": "Basic"},
        ],
    )
    def test_nothing_to_isolate_writes_no_conftest(
        self, config: dict, tmp_path: Path
    ) -> None:
        assert self._conftest(config, tmp_path) == ""

    def test_conftest_is_planned_and_written(self, tmp_path: Path) -> None:
        config = {"database": {"type": "SQLite"}, "testing": "Basic"}
        generator = DynamicConfigGenerator(config, str(tmp_path))

        planned = generator.planned_files()
        written = generator.generate_all_files()

        assert "conftest.py" in planned
        assert "conftest.py" in written
        assert (tmp_path / "conftest.py").is_file()

    def test_telemetry_export_can_be_turned_off(self, tmp_path: Path) -> None:
        generator = DynamicConfigGenerator(
            {"monitoring": "OpenTelemetry"}, str(tmp_path)
        )

        telemetry = generator.generate_feature_modules()["src/telemetry.py"]

        assert 'if settings.OTEL_TRACES_EXPORTER != "none":' in telemetry
        assert (
            'OTEL_TRACES_EXPORTER: str = "otlp"' in generator.generate_settings_module()
        )
        ast.parse(telemetry)


class TestGitignore:
    """Local SQLite files are ignored by the generated project."""

    def test_sqlite_patterns_are_appended_once_keeping_crlf(
        self, tmp_path: Path
    ) -> None:
        gitignore = tmp_path / ".gitignore"
        gitignore.write_bytes(b"__pycache__\r\ntest.db")
        generator = DynamicConfigGenerator(
            {"database": {"type": "SQLite"}}, str(tmp_path)
        )

        assert ".gitignore" in generator.planned_files()
        assert generator.apply_gitignore() == ".gitignore"
        once = gitignore.read_bytes()

        assert once.endswith(b"*.db\r\n*.sqlite3\r\n")
        assert once.startswith(b"__pycache__\r\ntest.db\r\n\r\n# Local SQLite")
        assert once.count(b"\n") == once.count(b"\r\n")
        assert generator.apply_gitignore() is None
        assert gitignore.read_bytes() == once

    def test_missing_gitignore_is_created(self, tmp_path: Path) -> None:
        generator = DynamicConfigGenerator(
            {"database": {"type": "SQLite"}}, str(tmp_path)
        )

        assert generator.apply_gitignore() == ".gitignore"

        lines = (tmp_path / ".gitignore").read_text(encoding="utf-8").splitlines()
        assert lines[-2:] == ["*.db", "*.sqlite3"]

    def test_only_the_missing_pattern_is_added(self, tmp_path: Path) -> None:
        (tmp_path / ".gitignore").write_text("*.db\n", encoding="utf-8")
        generator = DynamicConfigGenerator(
            {"database": {"type": "SQLite"}}, str(tmp_path)
        )

        generator.apply_gitignore()

        content = (tmp_path / ".gitignore").read_text(encoding="utf-8")
        assert content.count("*.db") == 1
        assert content.endswith("*.sqlite3\n")

    @pytest.mark.parametrize("database", ["PostgreSQL", "MongoDB", "None"])
    def test_other_databases_leave_gitignore_alone(
        self, tmp_path: Path, database: str
    ) -> None:
        generator = DynamicConfigGenerator(
            {"database": {"type": database}}, str(tmp_path)
        )

        assert generator.apply_gitignore() is None
        assert not (tmp_path / ".gitignore").exists()


class TestMypyOverrides:
    """Templates running strict mypy accept the generated worker and OAuth2 code."""

    PYPROJECT = '[project]\nname = "p"\n\n[tool.mypy]\nstrict = true\n'

    def _generator(self, tmp_path: Path, config: dict, pyproject: str) -> Path:
        (tmp_path / "pyproject.toml").write_text(pyproject, encoding="utf-8")
        generator = DynamicConfigGenerator(
            config, str(tmp_path), main_py_relpath="src/app/main.py"
        )
        assert generator.apply_mypy_configuration() == "pyproject.toml"
        assert generator.apply_mypy_configuration() is None  # idempotent
        return tmp_path / "pyproject.toml"

    def test_celery_and_oauth2(self, tmp_path: Path) -> None:
        path = self._generator(
            tmp_path,
            {"async_tasks": "Celery", "authentication": "OAuth2"},
            self.PYPROJECT,
        )

        overrides = tomllib.loads(path.read_text(encoding="utf-8"))["tool"]["mypy"][
            "overrides"
        ]
        assert overrides == [
            {
                "module": ["celery", "celery.*", "authlib.*"],
                "ignore_missing_imports": True,
            },
            {
                "module": ["src.app.worker"],
                "disallow_untyped_calls": False,
                "disallow_untyped_decorators": False,
            },
        ]

    def test_dramatiq_relaxes_only_the_worker(self, tmp_path: Path) -> None:
        path = self._generator(tmp_path, {"async_tasks": "Dramatiq"}, self.PYPROJECT)

        overrides = tomllib.loads(path.read_text(encoding="utf-8"))["tool"]["mypy"][
            "overrides"
        ]
        assert overrides == [
            {
                "module": ["src.app.worker"],
                "disallow_untyped_calls": False,
                "disallow_untyped_decorators": False,
            }
        ]

    @pytest.mark.parametrize(
        ("config", "pyproject"),
        [
            ({"async_tasks": "Celery"}, '[project]\nname = "p"\n'),
            ({"authentication": "JWT"}, PYPROJECT),
            (
                {"async_tasks": "Celery"},
                PYPROJECT + '\n[[tool.mypy.overrides]]\nmodule = "celery"\n',
            ),
        ],
    )
    def test_nothing_to_add(self, tmp_path: Path, config: dict, pyproject: str) -> None:
        (tmp_path / "pyproject.toml").write_text(pyproject, encoding="utf-8")
        generator = DynamicConfigGenerator(config, str(tmp_path))

        assert generator.apply_mypy_configuration() is None
        assert "pyproject.toml" not in generator.planned_files()

    def test_without_pyproject(self, tmp_path: Path) -> None:
        generator = DynamicConfigGenerator({"async_tasks": "Celery"}, str(tmp_path))

        assert generator.apply_mypy_configuration() is None

    def test_unparseable_pyproject_is_left_alone(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text(
            "[tool.mypy]\nstrict = = true\n", encoding="utf-8"
        )
        generator = DynamicConfigGenerator({"async_tasks": "Celery"}, str(tmp_path))

        assert generator.apply_mypy_configuration() is None


class TestDockerDeployment:
    """Compose services reach each other by name; images keep secrets out."""

    @staticmethod
    def _compose(tmp_path: Path, **config: object) -> dict:
        yaml = pytest.importorskip("yaml")
        generator = DynamicConfigGenerator(
            {"deployment": ["Docker", "docker-compose"], **config}, str(tmp_path)
        )
        written = generator.generate_docker_files()
        assert ".dockerignore" in written
        loaded: dict = yaml.safe_load(
            (tmp_path / "docker-compose.yml").read_text(encoding="utf-8")
        )
        return loaded

    @pytest.mark.parametrize(
        ("database", "expected"),
        [
            (
                "PostgreSQL",
                "DATABASE_URL=postgresql+asyncpg://"
                "${POSTGRES_USER:-user}:${POSTGRES_PASSWORD:-password}"
                "@postgres:5432/${POSTGRES_DB:-dbname}",
            ),
            (
                "MySQL",
                "DATABASE_URL=mysql+aiomysql://"
                "${MYSQL_USER:-user}:${MYSQL_PASSWORD:-password}"
                "@mysql:3306/${MYSQL_DATABASE:-dbname}",
            ),
            ("MongoDB", "MONGODB_URL=mongodb://mongodb:27017"),
            ("Redis", "REDIS_URL=redis://redis:6379/0"),
        ],
    )
    @pytest.mark.parametrize("alembic", [False, True])
    def test_app_points_at_the_compose_service(
        self, tmp_path: Path, database: str, expected: str, alembic: bool
    ) -> None:
        """The service URL is fixed in the file: Compose fills ``${...}`` from
        ``.env``, whose DATABASE_URL points at localhost for the host."""
        migrations = "Alembic" if alembic else "None"
        compose = self._compose(
            tmp_path, database={"type": database}, migrations=migrations
        )

        services = compose["services"]
        assert services["app"]["environment"] == [expected]
        migrate = alembic and database in ("PostgreSQL", "MySQL")
        assert ("migrate" in services) is migrate
        if migrate:
            assert services["migrate"]["environment"] == [expected]

    @pytest.mark.parametrize(
        "config",
        [
            {"database": {"type": "PostgreSQL"}, "migrations": "Alembic"},
            {"database": {"type": "MySQL"}, "async_tasks": "Celery"},
            {"database": {"type": "MongoDB"}, "caching": "Redis"},
            {"database": {"type": "SQLite"}, "migrations": "Alembic"},
            {"database": {"type": "Redis"}, "async_tasks": "Dramatiq"},
        ],
        ids=lambda config: config["database"]["type"],
    )
    def test_no_service_url_comes_from_env_interpolation(
        self, tmp_path: Path, config: dict
    ) -> None:
        self._compose(tmp_path, **config)
        text = (tmp_path / "docker-compose.yml").read_text(encoding="utf-8")

        for name in ("DATABASE_URL", "MONGODB_URL", "REDIS_URL", "BROKER_URL"):
            assert "${" + name not in text
        assert "URLs in\n# .env (for running the app on your machine) do not apply" in (
            text
        )

    def test_services_share_one_image_built_once(self, tmp_path: Path) -> None:
        compose = self._compose(
            tmp_path,
            project_name="Shop API",
            database={"type": "PostgreSQL"},
            migrations="Alembic",
            async_tasks="Celery",
        )

        services = compose["services"]
        assert services["app"]["build"] == "."
        for name in ("app", "migrate", "worker"):
            assert services[name]["image"] == "shop-api-app"
            assert services[name]["pull_policy"] == "never"
        # Only the app builds: two builds of one tag leave an untagged copy.
        assert "build" not in services["migrate"]
        assert "build" not in services["worker"]
        assert services["postgres"]["image"] == "postgres:16"

    @pytest.mark.parametrize(
        ("name", "image"),
        [("shop", "shop-app"), ("My_Shop 2", "my-shop-2-app"), ("상점", "project-app")],
    )
    def test_compose_image_name_is_a_valid_docker_name(
        self, name: str, image: str
    ) -> None:
        assert compose_image_name(name) == image

    def test_worker_shares_the_settings_and_skips_the_api_healthcheck(
        self, tmp_path: Path
    ) -> None:
        compose = self._compose(
            tmp_path, database={"type": "PostgreSQL"}, async_tasks="Dramatiq"
        )

        app, worker = compose["services"]["app"], compose["services"]["worker"]
        assert app["environment"] == worker["environment"]
        assert "DRAMATIQ_BROKER_URL=redis://redis:6379/0" in app["environment"]
        assert not any("CELERY" in line for line in app["environment"])
        healthy = {"condition": "service_healthy"}
        assert worker["depends_on"] == {"postgres": healthy, "redis": healthy}
        assert app["depends_on"] == worker["depends_on"]
        assert worker["healthcheck"] == {"disable": True}
        assert app["env_file"] == worker["env_file"] == [".env"]
        # The services' own probes gate the app; no database port is published.
        for service in ("postgres", "redis"):
            assert "healthcheck" in compose["services"][service]
            assert "ports" not in compose["services"][service]

    def test_sqlite_points_the_app_at_the_mounted_file(self, tmp_path: Path) -> None:
        # No server: the URL names the file in the volume, not a .env value.
        compose = self._compose(tmp_path, database={"type": "SQLite"})

        app = compose["services"]["app"]
        assert app["environment"] == [
            "DATABASE_URL=sqlite+aiosqlite:////app/data/app.db"
        ]
        assert app["volumes"] == ["sqlite_data:/app/data"]
        assert list(compose["services"]) == ["app"]

    def test_dockerfile_checks_health_and_ignores_secrets(self, tmp_path: Path) -> None:
        generator = DynamicConfigGenerator({"deployment": ["Docker"]}, str(tmp_path))

        assert ".dockerignore" in generator.planned_files()
        generator.generate_docker_files()

        dockerfile = (tmp_path / "Dockerfile").read_text(encoding="utf-8")
        assert "http://127.0.0.1:8000/health" in dockerfile
        ignored = (tmp_path / ".dockerignore").read_text(encoding="utf-8").split()
        assert {".env", ".venv", "*.db"} <= set(ignored)
        assert "!.env.example" in ignored

    def test_existing_dockerignore_is_kept(self, tmp_path: Path) -> None:
        (tmp_path / ".dockerignore").write_text("custom\n", encoding="utf-8")
        generator = DynamicConfigGenerator({"deployment": ["Docker"]}, str(tmp_path))

        written = generator.generate_docker_files()

        assert ".dockerignore" not in written
        assert (tmp_path / ".dockerignore").read_text(encoding="utf-8") == "custom\n"

    def test_overrides_are_planned_and_join_an_unterminated_file(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "pyproject.toml").write_text(
            TestMypyOverrides.PYPROJECT.rstrip("\n"), encoding="utf-8"
        )
        generator = DynamicConfigGenerator({"async_tasks": "Celery"}, str(tmp_path))

        assert "pyproject.toml" in generator.planned_files()
        generator.apply_mypy_configuration()

        parsed = tomllib.loads((tmp_path / "pyproject.toml").read_text("utf-8"))
        assert parsed["tool"]["mypy"]["strict"] is True
        assert len(parsed["tool"]["mypy"]["overrides"]) == 2


def test_isort_header_with_a_comment_is_left_alone(tmp_path: Path) -> None:
    """The alembic hint is only added to a plain ``[tool.isort]`` header."""
    (tmp_path / "pyproject.toml").write_text(
        '[tool.isort]  # sorted like black\nprofile = "black"\n', encoding="utf-8"
    )
    generator = DynamicConfigGenerator(
        {"database": {"type": "SQLite"}, "migrations": "Alembic"}, str(tmp_path)
    )

    assert generator.apply_isort_configuration() is None
    assert "known_third_party" not in (tmp_path / "pyproject.toml").read_text(
        encoding="utf-8"
    )


class TestComposeEnvironmentNote:
    """docker-compose.yml says when .env makes the containers run in development."""

    @staticmethod
    def _compose(tmp: Path, env_example: Optional[str]) -> DynamicConfigGenerator:
        if env_example is not None:
            (tmp / ".env.example").write_text(env_example, encoding="utf-8")
        return DynamicConfigGenerator(
            {"project_name": "shop", "deployment": ["Docker", "docker-compose"]},
            str(tmp),
        )

    @pytest.mark.parametrize(
        "env_example, development",
        [
            ("SECRET_KEY=changethis\nENVIRONMENT=development\n", True),
            ("SECRET_KEY=changethis\n# ENVIRONMENT=development\n", False),
            ("ENVIRONMENT=production\n", False),
            (None, False),
        ],
    )
    def test_note_follows_env_example(
        self, tmp_path: Path, env_example: Optional[str], development: bool
    ) -> None:
        generator = self._compose(tmp_path, env_example)

        generator.generate_docker_files()

        compose = (tmp_path / "docker-compose.yml").read_text(encoding="utf-8")
        assert ("runs the app in development" in compose) is development
        assert generator.env_sets_development is development
        assert generator.guide_layout()["compose_development"] is development

    def test_without_compose_there_is_no_compose_fact(self, tmp_path: Path) -> None:
        (tmp_path / ".env.example").write_text(
            "ENVIRONMENT=development\n", encoding="utf-8"
        )
        generator = DynamicConfigGenerator({"deployment": ["Docker"]}, str(tmp_path))

        assert generator.guide_layout()["compose_development"] is False
