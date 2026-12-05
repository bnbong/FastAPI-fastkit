# --------------------------------------------------------------------------
# Test cases for backend/project_builder/dependency_collector.py
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------

import itertools
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.backend.package_managers.poetry_manager import (
    _parse_pip_requirement,
)
from fastapi_fastkit.backend.project_builder import (
    DynamicConfigGenerator,
    PresetLayoutStrategist,
)
from fastapi_fastkit.backend.project_builder.config_generator import SQL_DATABASES
from fastapi_fastkit.backend.project_builder.config_schema import (
    normalize_project_config,
)
from fastapi_fastkit.backend.project_builder.dependency_collector import (
    DependencyCollector,
    DependencySet,
    merge_requirements,
)
from fastapi_fastkit.core.settings import (
    AuthChoice,
    FastkitConfig,
    FeatureAxis,
    MigrationsChoice,
)


class TestDependencyCollectorInitialization:
    """Test cases for DependencyCollector initialization."""

    def test_initialization_with_settings(self) -> None:
        """Test DependencyCollector initialization with settings."""
        # given
        settings = FastkitConfig()

        # when
        collector = DependencyCollector(settings)

        # then
        assert collector.settings is not None
        assert len(collector.dependencies) == 0

    def test_initialization_dependencies_empty(self) -> None:
        """Test that dependencies start empty."""
        # given
        settings = FastkitConfig()

        # when
        collector = DependencyCollector(settings)

        # then
        assert isinstance(collector.dependencies, set)
        assert len(collector.dependencies) == 0


class TestCollectFromConfig:
    """Test cases for collect_from_config method."""

    def test_collect_minimal_config(self) -> None:
        """Test dependency collection with minimal config."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        assert len(dependencies) > 0
        assert "fastapi" in dependencies
        assert "uvicorn" in dependencies
        assert "pydantic" in dependencies
        assert "pydantic-settings" in dependencies

    def test_collect_with_postgresql(self) -> None:
        """Test dependency collection with PostgreSQL."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "PostgreSQL"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        assert "sqlalchemy[asyncio]" in dependencies
        assert "asyncpg" in dependencies
        assert "fastapi" in dependencies

    def test_collect_with_mongodb(self) -> None:
        """Test dependency collection with MongoDB."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "MongoDB"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        assert "pymongo>=4.13" in dependencies  # AsyncMongoClient GA
        assert "motor" not in dependencies
        assert "fastapi" in dependencies

    def test_collect_with_jwt_authentication(self) -> None:
        """Test dependency collection with JWT authentication."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "JWT",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        assert "pyjwt[crypto]" in dependencies
        assert "pwdlib[argon2]" in dependencies

    def test_collect_with_celery(self) -> None:
        """Test dependency collection with Celery."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "async_tasks": "Celery",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        # Celery comes with redis extra
        assert any("celery" in dep for dep in dependencies)
        assert any("redis" in dep for dep in dependencies)

    def test_collect_with_redis_caching(self) -> None:
        """Test dependency collection with Redis caching."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "Redis",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        # Redis may come with hiredis extra
        assert any("redis" in dep for dep in dependencies)

    def test_collect_with_prometheus_monitoring(self) -> None:
        """Test dependency collection with Prometheus monitoring."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "Prometheus",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        assert "prometheus-fastapi-instrumentator" in dependencies

    def test_collect_with_pytest_testing(self) -> None:
        """Test dependency collection with pytest testing."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "Basic",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        assert "pytest" in dependencies
        assert "pytest-asyncio" in dependencies
        assert "httpx" in dependencies

    def test_collect_with_custom_packages(self) -> None:
        """Test dependency collection with custom packages."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": ["requests", "aiohttp"],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        assert "requests" in dependencies
        assert "aiohttp" in dependencies

    def test_collect_full_stack_config(self) -> None:
        """Test dependency collection with full stack configuration."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "PostgreSQL"},
            "authentication": "JWT",
            "async_tasks": "Celery",
            "caching": "Redis",
            "monitoring": "Prometheus",
            "testing": "Coverage",
            "utilities": ["Rate-Limiting"],
            "custom_packages": ["requests"],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        # Base dependencies
        assert "fastapi" in dependencies
        assert "uvicorn" in dependencies
        # Database
        assert "sqlalchemy[asyncio]" in dependencies
        assert "asyncpg" in dependencies
        # Authentication
        assert "pyjwt[crypto]" in dependencies
        # Tasks
        assert any("celery" in dep for dep in dependencies)
        assert any("redis" in dep for dep in dependencies)
        # Monitoring
        assert "prometheus-fastapi-instrumentator" in dependencies
        # Testing
        assert "pytest" in dependencies
        assert "pytest-cov" in dependencies
        # Custom
        assert "requests" in dependencies


class TestDependencyDeduplication:
    """Test cases for dependency deduplication logic."""

    def test_deduplication_with_shared_redis(self) -> None:
        """Test that Redis is not duplicated when used for both cache and tasks."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "async_tasks": "Celery",  # Includes redis
            "caching": "Redis",  # Also redis
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        # Celery's broker extra and the cache backend resolve to the same
        # distribution, so it must be listed exactly once.
        redis_count = dependencies.count("redis[hiredis]")
        assert redis_count == 1, "Redis should appear only once"
        assert "aioredis" not in dependencies, "aioredis is abandoned"

    def test_deduplication_with_duplicate_custom_packages(self) -> None:
        """Test deduplication of duplicate custom packages."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": ["requests", "requests", "aiohttp"],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        requests_count = dependencies.count("requests")
        assert requests_count == 1, "requests should appear only once"

    def test_dependencies_are_sorted(self) -> None:
        """Test that returned dependencies are sorted."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config = {
            "database": {"type": "PostgreSQL"},
            "authentication": "JWT",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": ["zebra", "aardvark"],
        }

        # when
        dependencies = collector.collect_from_config(config)

        # then
        sorted_deps = sorted(dependencies)
        assert dependencies == sorted_deps


class TestIndividualDependencyMethods:
    """Test cases for individual add_*_dependencies methods."""

    def test_add_base_dependencies(self) -> None:
        """Test add_base_dependencies method."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)

        # when
        collector.add_base_dependencies()

        # then
        assert "fastapi" in collector.dependencies
        assert "uvicorn" in collector.dependencies
        assert "pydantic" in collector.dependencies
        assert "pydantic-settings" in collector.dependencies

    def test_add_database_dependencies_postgresql(self) -> None:
        """Test add_database_dependencies for PostgreSQL."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)

        # when
        collector.add_database_dependencies("PostgreSQL")

        # then
        assert "sqlalchemy[asyncio]" in collector.dependencies
        assert "asyncpg" in collector.dependencies

    def test_add_database_dependencies_mysql(self) -> None:
        """Test add_database_dependencies for MySQL."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)

        # when
        collector.add_database_dependencies("MySQL")

        # then
        assert "sqlalchemy[asyncio]" in collector.dependencies
        # The rsa extra brings cryptography, which MySQL 8's default
        # caching_sha2_password authentication needs over plain TCP.
        assert "aiomysql[rsa]" in collector.dependencies
        assert "aiomysql" not in collector.dependencies

    def test_add_authentication_dependencies_oauth2(self) -> None:
        """Test add_authentication_dependencies for OAuth2."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)

        # when
        collector.add_authentication_dependencies("OAuth2")

        # then
        assert "authlib" in collector.dependencies

    def test_add_utility_dependencies_rate_limiting(self) -> None:
        """Test add_utility_dependencies for Rate-Limiting."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)

        # when
        collector.add_utility_dependencies("Rate-Limiting")

        # then
        assert "limits>=3.4" in collector.dependencies


class TestGetFinalDependencies:
    """Test cases for get_final_dependencies method."""

    def test_get_final_dependencies_returns_list(self) -> None:
        """Test that get_final_dependencies returns a list."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        collector.add_base_dependencies()

        # when
        result = collector.get_final_dependencies()

        # then
        assert isinstance(result, list)

    def test_get_dependency_count(self) -> None:
        """Test get_dependency_count method."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        collector.add_base_dependencies()

        # when
        count = collector.get_dependency_count()

        # then
        assert count == 4  # fastapi, uvicorn, pydantic, pydantic-settings

    def test_collect_resets_dependencies(self) -> None:
        """Test that collect_from_config resets dependencies each time."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)
        config1 = {
            "database": {"type": "PostgreSQL"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }
        config2 = {
            "database": {"type": "MongoDB"},
            "authentication": "None",
            "async_tasks": "None",
            "caching": "None",
            "monitoring": "None",
            "testing": "None",
            "utilities": [],
            "custom_packages": [],
        }

        # when
        deps1 = collector.collect_from_config(config1)
        deps2 = collector.collect_from_config(config2)

        # then
        # Should have MongoDB dependencies, not PostgreSQL
        assert "pymongo>=4.13" in deps2
        assert "asyncpg" not in deps2
        # But PostgreSQL was in first collection
        assert "asyncpg" in deps1


class TestNewFeatureAxes:
    """The axes added in #57 must contribute their packages like any other."""

    @staticmethod
    def _collect(**overrides: object) -> list:
        settings = FastkitConfig()
        config = {
            "database": {"type": "None"},
            "authentication": "None",
            "utilities": [],
        }
        config.update(overrides)
        return DependencyCollector(settings).collect_from_config(config)

    def test_alembic_is_collected_from_the_migrations_axis(self) -> None:
        """Alembic moved out of the database lists onto its own axis."""
        # given / when
        dependencies = self._collect(migrations="Alembic")

        # then
        assert "alembic" in dependencies

    def test_tooling_is_multi_select(self) -> None:
        """Several tooling options can be picked at once."""
        # given / when
        dependencies = self._collect(tooling=["ruff", "pre-commit"])

        # then
        assert "ruff" in dependencies
        assert "pre-commit" in dependencies

    def test_structured_logging_adds_no_dependency(self) -> None:
        """Structured logging is implemented on the standard library alone."""
        # given / when
        baseline = self._collect()
        with_logging = self._collect(logging="structured")

        # then
        assert with_logging == baseline

    def test_oauth2_pulls_in_session_support(self) -> None:
        """SessionMiddleware signs its cookie with itsdangerous."""
        # given / when
        dependencies = self._collect(authentication="OAuth2")

        # then
        assert "authlib" in dependencies
        assert "itsdangerous" in dependencies

    def test_opentelemetry_includes_an_exporter(self) -> None:
        """Tracing without an exporter emits nothing anywhere."""
        # given / when
        dependencies = self._collect(monitoring="OpenTelemetry")

        # then
        assert "opentelemetry-instrumentation-fastapi" in dependencies
        assert "opentelemetry-exporter-otlp-proto-http" in dependencies

    def test_every_catalog_axis_is_walked(self) -> None:
        """A new catalog axis must not need a new branch in the collector."""
        # given
        settings = FastkitConfig()
        config = {
            "database": {"type": "PostgreSQL"},
            "authentication": "JWT",
            "async_tasks": "Celery",
            "caching": "Redis",
            "monitoring": "Loguru",
            "testing": "Advanced",
            "migrations": "Alembic",
            "logging": "structured",
            "utilities": ["Rate-Limiting", "Pagination"],
            "tooling": ["ruff", "pre-commit"],
        }

        # when
        dependencies = DependencyCollector(settings).collect_from_config(config)

        # then — one representative package per axis that ships any
        for expected in (
            "asyncpg",
            "pyjwt[crypto]",
            "celery[redis]",
            "fastapi-cache2",
            "loguru",
            "factory-boy",
            "alembic",
            "limits>=3.4",
            "ruff",
            "pre-commit",
        ):
            assert expected in dependencies, expected
        # Pagination is built in: selecting it installs nothing.
        assert "fastapi-pagination" not in dependencies
        assert "slowapi" not in dependencies

    def test_add_feature_dependencies_replays_metadata_strings(self) -> None:
        """Project metadata records ``"<axis>:<choice>"`` — replay it back."""
        # given
        settings = FastkitConfig()
        collector = DependencyCollector(settings)

        # when
        collector.add_feature_dependencies(
            [
                "database:PostgreSQL",
                "migrations:Alembic",
                "tooling:ruff",
                "caching:None",
            ]
        )

        # then
        dependencies = collector.get_final_dependencies()
        assert "asyncpg" in dependencies
        assert "alembic" in dependencies
        assert "ruff" in dependencies
        assert "fastapi-cache2" not in dependencies


class TestMergeRequirements:
    """Test cases for merge_requirements (extras-aware de-duplication)."""

    def test_bare_name_folds_into_extras_form(self) -> None:
        """``sqlalchemy`` and ``sqlalchemy[asyncio]`` collapse into one entry."""
        assert merge_requirements(["sqlalchemy", "sqlalchemy[asyncio]"]) == [
            "sqlalchemy[asyncio]"
        ]

    def test_extras_are_unioned_and_pin_is_kept(self) -> None:
        """Extras merge across spellings; the pinned entry's spelling wins."""
        merged = merge_requirements(
            ["SQLAlchemy==2.0.52", "sqlalchemy[asyncio]", "sqlalchemy[mypy]"]
        )
        assert merged == ["SQLAlchemy[asyncio,mypy]==2.0.52"]

    def test_names_are_compared_canonically(self) -> None:
        """``fastapi_users`` and ``fastapi-users[sqlalchemy]`` are one package."""
        merged = merge_requirements(["fastapi_users", "fastapi-users[sqlalchemy]"])
        assert len(merged) == 1
        assert merged[0].endswith("[sqlalchemy]")

    def test_conflicting_specifiers_are_left_alone(self) -> None:
        """Different version specifiers are kept so the resolver reports them."""
        assert merge_requirements(["httpx>=0.27", "httpx<0.28"]) == [
            "httpx<0.28",
            "httpx>=0.27",
        ]

    def test_markers_and_direct_urls_pass_through(self) -> None:
        """Entries under different markers, and URL requirements, are untouched."""
        merged = merge_requirements(
            [
                "uvloop; sys_platform != 'win32'",
                "uvloop",
                "pkg @ https://example.com/pkg.whl",
                "fastapi",
                "fastapi",
            ]
        )
        assert merged == [
            "fastapi",
            "pkg @ https://example.com/pkg.whl",
            "uvloop",
            "uvloop; sys_platform != 'win32'",
        ]

    def test_blank_entries_are_dropped_and_whitespace_trimmed(self) -> None:
        """Blank strings never become requirements; padding is stripped."""
        assert merge_requirements(["", "   ", "  fastapi  ", "\tuvicorn\n"]) == [
            "fastapi",
            "uvicorn",
        ]

    def test_collector_does_not_duplicate_sqlalchemy(self) -> None:
        """A custom ``sqlalchemy`` package does not sit next to the extras form."""
        # given
        collector = DependencyCollector(FastkitConfig())

        # when
        dependencies = collector.collect_from_config(
            {"database": {"type": "SQLite"}, "custom_packages": ["sqlalchemy"]}
        )

        # then
        names = [_parse_pip_requirement(dep)[0].lower() for dep in dependencies]
        assert names.count("sqlalchemy") == 1
        assert "sqlalchemy[asyncio]" in dependencies


def _ships_greenlet(dependencies: List[str]) -> bool:
    """Whether a dependency set installs greenlet on a fresh resolve."""
    for dependency in dependencies:
        name, extras, _, _ = _parse_pip_requirement(dependency)
        name = name.lower()
        if name == "greenlet":
            return True
        if name == "sqlalchemy" and "asyncio" in extras:
            return True
    return False


def _sql_asyncio_cases() -> List[Any]:
    """Every database x auth x migrations x preset combination, from the catalog.

    Alembic is only offered for relational databases, so it is paired with
    the databases that have a SQLAlchemy URL.
    """
    catalog = FastkitConfig.PACKAGE_CATALOG
    return [
        pytest.param(
            preset,
            database,
            auth,
            migrations,
            id=f"{preset}-{database}-{auth}-{migrations}",
        )
        for preset, database, auth, migrations in itertools.product(
            PresetLayoutStrategist.supported_presets(),
            catalog[FeatureAxis.DATABASE],
            catalog[FeatureAxis.AUTHENTICATION],
            catalog[FeatureAxis.MIGRATIONS],
        )
        if migrations != MigrationsChoice.ALEMBIC or database in SQL_DATABASES
        # FastAPI-Users without a SQL database is rejected by validation.
        if auth != AuthChoice.FASTAPI_USERS or database in SQL_DATABASES
    ]


class TestAsyncSqlalchemyDependencies:
    """Generated code that imports sqlalchemy.ext.asyncio must ship greenlet.

    SQLAlchemy 2.1 only installs greenlet through the ``asyncio`` extra, so a
    plain ``sqlalchemy`` requirement produces a project that fails at import
    with "the greenlet library is required".
    """

    @pytest.mark.parametrize("preset,database,auth,migrations", _sql_asyncio_cases())
    def test_asyncio_imports_resolve_greenlet(
        self, preset: str, database: str, auth: str, migrations: str
    ) -> None:
        # given
        config: Dict[str, Any] = normalize_project_config(
            {
                "project_name": "asyncio-check",
                "architecture_preset": preset,
                "database": {"type": database},
                "authentication": auth,
                "migrations": migrations,
            }
        )
        strategist = PresetLayoutStrategist(preset)
        generator = DynamicConfigGenerator(
            config,
            "/tmp/asyncio-check",
            app_module=strategist.app_module,
            main_py_relpath=strategist.profile.main_py_relpath,
            db_config_relpath=strategist.profile.db_config_relpath,
            auth_package_relpath=strategist.profile.auth_package_relpath,
        )

        # when
        artifacts = generator.build_artifacts()
        uses_asyncio = any(
            "sqlalchemy.ext.asyncio" in content for content in artifacts.values()
        )
        dependencies = DependencyCollector(FastkitConfig()).collect_from_config(config)

        # then
        if uses_asyncio:
            assert _ships_greenlet(dependencies), (
                f"{sorted(artifacts)} import sqlalchemy.ext.asyncio but "
                f"{dependencies} would not install greenlet"
            )

    def test_every_sql_database_uses_asyncio(self) -> None:
        """Guard the parametrised test above against silently checking nothing."""
        catalog = FastkitConfig.PACKAGE_CATALOG[FeatureAxis.DATABASE]
        checked = []
        for database in catalog:
            config = normalize_project_config(
                {"project_name": "p", "database": {"type": database}}
            )
            artifacts = DynamicConfigGenerator(config, "/tmp/p").build_artifacts()
            if any("sqlalchemy.ext.asyncio" in c for c in artifacts.values()):
                checked.append(database)
        assert set(checked) >= {"PostgreSQL", "MySQL", "SQLite"}


class TestCombinationDependencies:
    """Packages one selection needs only together with another."""

    @pytest.mark.parametrize(
        ("database", "auth", "testing", "expected"),
        [
            ("PostgreSQL", "JWT", "Basic", True),
            ("MySQL", "Session-based", "Coverage", True),
            ("PostgreSQL", "FastAPI-Users", "Advanced", True),
            ("SQLite", "JWT", "Basic", True),
            # The template's tests of a SQL-backed /items API need aiosqlite
            # without a testing selection too (catalog rule sqlite-for-tests).
            ("PostgreSQL", "JWT", "None", True),
            ("PostgreSQL", "OAuth2", "Basic", True),
            ("MySQL", "None", "Basic", True),
            ("MongoDB", "JWT", "Basic", False),
            ("None", "JWT", "Basic", False),
        ],
    )
    def test_sql_database_tests_get_aiosqlite(
        self, database: str, auth: str, testing: str, expected: bool
    ) -> None:
        config = {
            "database": {"type": database},
            "authentication": auth,
            "testing": testing,
        }

        dependencies = DependencyCollector(FastkitConfig()).collect_from_config(config)

        assert ("aiosqlite" in dependencies) is expected

    def test_fastapi_users_is_pinned_to_the_generated_api(self) -> None:
        dependencies = DependencyCollector(FastkitConfig()).collect_from_config(
            {"database": {"type": "SQLite"}, "authentication": "FastAPI-Users"}
        )

        assert "fastapi-users[sqlalchemy]>=15.0.5,<16" in dependencies


class TestDependencySet:
    """Runtime / dev split of a dependency set."""

    def test_from_lists_sorts_merges_and_drops_dev_names_in_runtime(self) -> None:
        deps = DependencySet.from_lists(
            ["uvicorn", "sqlalchemy", "sqlalchemy[asyncio]", "aiosqlite"],
            ["pytest", "aiosqlite", "Pytest", "ruff"],
        )

        assert deps.runtime == ("aiosqlite", "sqlalchemy[asyncio]", "uvicorn")
        assert deps.dev == ("pytest", "ruff")

    def test_conditional_runtime_entry_keeps_the_dev_entry(self) -> None:
        # given: httpx at runtime on Windows only, the test client everywhere
        marked = 'httpx>=0.27; sys_platform == "win32"'

        deps = DependencySet.from_lists(["fastapi", marked], ["httpx", "pytest"])

        assert deps.runtime == ("fastapi", marked)
        assert deps.dev == ("httpx", "pytest")

    def test_unconditional_runtime_entry_removes_conditional_dev_entries(
        self,
    ) -> None:
        deps = DependencySet.from_lists(
            ["httpx"], ['httpx; sys_platform == "win32"', "pytest"]
        )

        assert deps.dev == ("pytest",)

    def test_classify_keeps_a_dev_tool_next_to_a_conditional_runtime_pin(
        self,
    ) -> None:
        marked = 'pytest>=8; sys_platform == "win32"'

        deps = DependencySet.from_lists([marked], ["pytest"])

        assert deps.dev == ("pytest",)

    def test_all_merges_both_parts(self) -> None:
        deps = DependencySet(runtime=("fastapi",), dev=("pytest", "fastapi"))

        assert deps.all() == ["fastapi", "pytest"]

    def test_defaults_are_empty(self) -> None:
        assert DependencySet().all() == []


class TestCollect:
    """``collect`` separates runtime from development dependencies."""

    def test_testing_and_lint_tools_are_dev(self) -> None:
        deps = DependencyCollector(FastkitConfig()).collect(
            {
                "database": {"type": "PostgreSQL"},
                "authentication": "JWT",
                "testing": "Advanced",
                "migrations": "Alembic",
                "tooling": ["ruff", "pre-commit", "makefile"],
            }
        )

        assert "pytest" in deps.dev
        assert "factory-boy" in deps.dev
        assert "ruff" in deps.dev
        assert "pre-commit" in deps.dev
        # aiosqlite only serves the in-memory test database here.
        assert "aiosqlite" in deps.dev
        assert "pytest" not in deps.runtime
        assert "ruff" not in deps.runtime
        for runtime in ("fastapi", "asyncpg", "alembic", "pyjwt[crypto]"):
            assert runtime in deps.runtime

    def test_package_listed_as_runtime_elsewhere_stays_runtime(self) -> None:
        deps = DependencyCollector(FastkitConfig()).collect(
            {"authentication": "OAuth2", "testing": "Basic"}
        )

        assert "httpx2" in deps.runtime
        assert "httpx2" not in deps.dev
        assert "httpx" in deps.dev

    def test_sqlite_keeps_aiosqlite_runtime(self) -> None:
        deps = DependencyCollector(FastkitConfig()).collect(
            {"database": {"type": "SQLite"}, "testing": "Basic"}
        )

        assert "aiosqlite" in deps.runtime
        assert "aiosqlite" not in deps.dev

    def test_custom_packages_are_sanitised_runtime_entries(self) -> None:
        deps = DependencyCollector(FastkitConfig()).collect(
            {"custom_packages": [" requests ", "requests", "", "not a package"]}
        )

        assert "requests" in deps.runtime
        assert "not a package" not in deps.all()

    def test_unknown_choice_installs_nothing(self) -> None:
        deps = DependencyCollector(FastkitConfig()).collect(
            {"caching": "Memcached", "utilities": ["Unknown"]}
        )

        assert deps.runtime == ("fastapi", "pydantic", "pydantic-settings", "uvicorn")
        assert deps.dev == ()

    def test_all_dependencies_are_not_read(self) -> None:
        deps = DependencyCollector(FastkitConfig()).collect(
            {"all_dependencies": ["motor"]}
        )

        assert "motor" not in deps.all()

    def test_collect_from_config_is_the_merged_set(self) -> None:
        config = {
            "database": {"type": "MySQL"},
            "testing": "Coverage",
            "tooling": ["ruff"],
        }
        collector = DependencyCollector(FastkitConfig())

        assert collector.collect_from_config(config) == collector.collect(config).all()
        assert collector.get_dependency_count() == len(collector.collect(config).all())


class TestClassify:
    """``classify`` routes free-form requirements by the catalog's dev names."""

    def test_stack_list_moves_pytest_to_dev(self) -> None:
        deps = DependencyCollector(FastkitConfig()).classify(
            [
                "fastapi",
                "uvicorn",
                "sqlalchemy",
                "alembic",
                "pytest",
                "pydantic",
                "pydantic-settings",
            ]
        )

        assert deps.dev == ("pytest",)
        assert "sqlalchemy" in deps.runtime
        assert "alembic" in deps.runtime

    def test_names_are_compared_canonically_with_specifiers(self) -> None:
        deps = DependencyCollector(FastkitConfig()).classify(
            ["PyTest>=8", "pytest_cov", "Ruff==0.5", "motor", "  "]
        )

        assert deps.dev == ("PyTest>=8", "Ruff==0.5", "pytest_cov")
        assert deps.runtime == ("motor",)

    def test_names_used_both_ways_are_runtime(self) -> None:
        deps = DependencyCollector(FastkitConfig()).classify(["httpx2", "aiosqlite"])

        assert deps.runtime == ("aiosqlite", "httpx2")
        assert deps.dev == ()

    def test_add_combination_dependencies_uses_the_catalog_rules(self) -> None:
        collector = DependencyCollector(FastkitConfig())

        collector.add_combination_dependencies(
            {"database": {"type": "PostgreSQL"}, "testing": "Basic"}
        )
        collector.add_combination_dependencies({"database": {"type": "SQLite"}})

        assert collector.get_final_dependencies() == ["aiosqlite"]
