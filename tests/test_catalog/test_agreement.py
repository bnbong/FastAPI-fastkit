# --------------------------------------------------------------------------
# The catalog and the code that branches on it agree.
#
# Enums, presets, templates on disk, package managers and the generator must
# match ``catalog.toml``; the settings derived from the catalog must equal
# the literals they replaced (golden values copied from fastkit 1.x).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.backend.package_managers.factory import PackageManagerFactory
from fastapi_fastkit.backend.project_builder import (
    DynamicConfigGenerator,
    PresetLayoutStrategist,
)
from fastapi_fastkit.backend.project_builder.config_generator import SQL_DATABASES
from fastapi_fastkit.backend.project_builder.config_schema import (
    FASTAPI_USERS_DATABASES,
    combination_errors,
    normalize_project_config,
)
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.cli import TEMPLATE_DISPLAY_ORDER, available_templates
from fastapi_fastkit.core import settings as settings_module
from fastapi_fastkit.core.settings import (
    MULTI_SELECT_AXES,
    AsyncTaskChoice,
    AuthChoice,
    CachingChoice,
    DatabaseChoice,
    FastkitConfig,
    FeatureAxis,
    LoggingChoice,
    MigrationsChoice,
    MonitoringChoice,
    TestingChoice,
    ToolingChoice,
    UtilityChoice,
)

CATALOG = load_catalog()

CHOICE_ENUMS: Dict[str, Any] = {
    FeatureAxis.DATABASE: DatabaseChoice,
    FeatureAxis.AUTHENTICATION: AuthChoice,
    FeatureAxis.ASYNC_TASKS: AsyncTaskChoice,
    FeatureAxis.TESTING: TestingChoice,
    FeatureAxis.CACHING: CachingChoice,
    FeatureAxis.MONITORING: MonitoringChoice,
    FeatureAxis.UTILITIES: UtilityChoice,
    FeatureAxis.MIGRATIONS: MigrationsChoice,
    FeatureAxis.TOOLING: ToolingChoice,
    FeatureAxis.LOGGING: LoggingChoice,
}

# fmt: off
GOLDEN_PACKAGE_CATALOG = {'database': {'PostgreSQL': ['asyncpg', 'sqlalchemy[asyncio]'], 'MySQL': ['aiomysql', 'sqlalchemy[asyncio]'], 'MongoDB': ['pymongo>=4.13'], 'Redis': ['redis[hiredis]'], 'SQLite': ['sqlalchemy[asyncio]', 'aiosqlite'], 'None': []}, 'authentication': {'JWT': ['pyjwt[crypto]', 'pwdlib[argon2]', 'email-validator', 'python-multipart'], 'OAuth2': ['authlib', 'itsdangerous', 'httpx2'], 'FastAPI-Users': ['fastapi-users[sqlalchemy]>=15.0.5,<16'], 'Session-based': ['itsdangerous', 'pwdlib[argon2]', 'email-validator'], 'None': []}, 'async_tasks': {'Celery': ['celery[redis]', 'redis[hiredis]'], 'Dramatiq': ['dramatiq[redis]', 'redis[hiredis]'], 'None': []}, 'testing': {'Basic': ['pytest', 'pytest-asyncio', 'httpx', 'httpx2'], 'Coverage': ['pytest', 'pytest-asyncio', 'pytest-cov', 'httpx', 'httpx2'], 'Advanced': ['pytest', 'pytest-asyncio', 'pytest-cov', 'httpx', 'httpx2', 'faker', 'factory-boy'], 'None': []}, 'caching': {'Redis': ['redis[hiredis]', 'fastapi-cache2', 'jinja2'], 'None': []}, 'monitoring': {'Loguru': ['loguru'], 'OpenTelemetry': ['opentelemetry-api', 'opentelemetry-sdk', 'opentelemetry-instrumentation-fastapi', 'opentelemetry-exporter-otlp-proto-http'], 'Prometheus': ['prometheus-client', 'prometheus-fastapi-instrumentator'], 'None': []}, 'utilities': {'CORS': [], 'Rate-Limiting': ['limits>=3.4'], 'Pagination': [], 'WebSocket': ['websockets'], 'None': []}, 'migrations': {'Alembic': ['alembic'], 'None': []}, 'tooling': {'ruff': ['ruff'], 'pre-commit': ['pre-commit'], 'github-actions': [], 'devcontainer': [], 'makefile': [], 'None': []}, 'logging': {'structured': [], 'None': []}}
GOLDEN_FEATURE_DESCRIPTIONS = {'database': 'Database and ORM selection', 'authentication': 'User authentication and authorization', 'async_tasks': 'Background task processing', 'testing': 'Testing framework and tools', 'caching': 'Response and data caching', 'monitoring': 'Application monitoring and logging', 'utilities': 'Additional utilities and middleware', 'migrations': 'Database schema migrations', 'tooling': 'Developer tooling and CI configuration', 'logging': 'Application logging format'}
GOLDEN_ARCHITECTURE_PRESETS = {'single-module': 'Everything in one module; ideal for tiny scripts and prototypes.', 'classic-layered': 'Layered split: api/routes, crud, schemas, core (a la fastapi-default).', 'domain-starter': 'Domain-oriented: src/app/domains/<concept>/ with router/service/repository (recommended).'}
GOLDEN_PACKAGE_MANAGER_CONFIG = {'pip': {'dependency_file': 'requirements.txt', 'executable': 'pip', 'description': 'Standard Python package manager'}, 'uv': {'dependency_file': 'pyproject.toml', 'executable': 'uv', 'description': 'Fast Python package manager'}, 'pdm': {'dependency_file': 'pyproject.toml', 'executable': 'pdm', 'description': 'Modern Python dependency management'}, 'poetry': {'dependency_file': 'pyproject.toml', 'executable': 'poetry', 'description': 'Python dependency management and packaging'}}
GOLDEN_SUPPORTED_PACKAGE_MANAGERS = ['pip', 'uv', 'pdm', 'poetry']
GOLDEN_DEFAULT_PACKAGE_MANAGER = 'uv'
GOLDEN_DEFAULT_ARCHITECTURE_PRESET = 'domain-starter'
GOLDEN_MULTI_SELECT_AXES = ('utilities', 'tooling')
# fmt: on


def _ordered(value: Any) -> Any:
    """A dict as a list of pairs (recursively), so key order is compared too."""
    if isinstance(value, dict):
        return [(str(key), _ordered(item)) for key, item in value.items()]
    if isinstance(value, (list, tuple)):
        return [_ordered(item) for item in value]
    return value


class TestGoldenSettings:
    """Values derived from the catalog equal the literals they replaced."""

    @pytest.mark.parametrize(
        ("name", "golden"),
        [
            ("PACKAGE_CATALOG", GOLDEN_PACKAGE_CATALOG),
            ("FEATURE_DESCRIPTIONS", GOLDEN_FEATURE_DESCRIPTIONS),
            ("ARCHITECTURE_PRESETS", GOLDEN_ARCHITECTURE_PRESETS),
            ("PACKAGE_MANAGER_CONFIG", GOLDEN_PACKAGE_MANAGER_CONFIG),
            ("SUPPORTED_PACKAGE_MANAGERS", GOLDEN_SUPPORTED_PACKAGE_MANAGERS),
            ("DEFAULT_PACKAGE_MANAGER", GOLDEN_DEFAULT_PACKAGE_MANAGER),
            ("DEFAULT_ARCHITECTURE_PRESET", GOLDEN_DEFAULT_ARCHITECTURE_PRESET),
        ],
    )
    def test_derived_setting_equals_the_former_literal(
        self, name: str, golden: Any
    ) -> None:
        value = getattr(FastkitConfig, name)

        assert type(value) is type(golden)
        assert _ordered(value) == _ordered(golden)

    def test_multi_select_axes(self) -> None:
        assert MULTI_SELECT_AXES == GOLDEN_MULTI_SELECT_AXES
        assert all(isinstance(axis, FeatureAxis) for axis in MULTI_SELECT_AXES)

    def test_settings_read_the_bundled_catalog(self) -> None:
        assert settings_module._CATALOG is CATALOG


class TestEnumsAgree:
    """Hand-written enums mirror the catalog's axes and options."""

    def test_feature_axes_are_the_feature_axis_enum(self) -> None:
        assert [axis.id for axis in CATALOG.feature_axes()] == [
            str(axis) for axis in FeatureAxis
        ]
        assert {axis.id for axis in CATALOG.axes} == set(FeatureAxis) | {"deployment"}

    @pytest.mark.parametrize("axis_id", [str(axis) for axis in FeatureAxis])
    def test_choice_enum_matches_axis_options(self, axis_id: str) -> None:
        enum = CHOICE_ENUMS[axis_id]

        assert [str(member) for member in enum] == list(
            CATALOG.axis(axis_id).choice_ids
        )

    def test_multi_select_axes_match(self) -> None:
        assert list(MULTI_SELECT_AXES) == [
            axis.id for axis in CATALOG.feature_axes() if axis.multi
        ]

    def test_sql_tagged_options_are_the_generator_sql_databases(self) -> None:
        sql = [
            option.id
            for option in CATALOG.axis("database").options
            if "sql" in option.tags
        ]

        assert tuple(sql) == SQL_DATABASES
        assert set(FASTAPI_USERS_DATABASES) <= set(sql)


class TestPresetsTemplatesManagersAgree:
    def test_presets_match_the_strategist(self) -> None:
        assert [preset.id for preset in CATALOG.presets] == (
            PresetLayoutStrategist.supported_presets()
        )
        for preset in CATALOG.presets:
            strategist = PresetLayoutStrategist(preset.id)
            assert strategist.preset_id == preset.id
            assert strategist.base_template == preset.template

    def test_preset_aliases_resolve_in_the_strategist(self) -> None:
        for alias, target in CATALOG.preset_aliases.items():
            strategist = PresetLayoutStrategist(alias)
            assert strategist.preset_id == target
            assert strategist.base_template == CATALOG.preset(target).template
            assert alias not in PresetLayoutStrategist.supported_presets()

    def test_templates_match_the_directories_on_disk(self) -> None:
        on_disk = available_templates(FastkitConfig().FASTKIT_TEMPLATE_ROOT)

        assert [template.id for template in CATALOG.templates] == on_disk
        # Four level templates and five examples (fastapi-empty is gone).
        assert len(on_disk) == 9
        assert list(TEMPLATE_DISPLAY_ORDER) == on_disk

    @pytest.mark.parametrize("template", [t.id for t in CATALOG.templates])
    def test_template_description_is_the_readme_heading(self, template: str) -> None:
        readme = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT, template, "README.md-tpl")
        first_line = readme.read_text(encoding="utf-8").splitlines()[0]

        assert first_line == f"# {CATALOG.template(template).description}"

    def test_package_managers_match_the_factory(self) -> None:
        ids = [manager.id for manager in CATALOG.package_managers]

        assert sorted(ids) == sorted(PackageManagerFactory.get_supported_managers())
        assert ids == FastkitConfig.SUPPORTED_PACKAGE_MANAGERS


def _offered_selections() -> List[Dict[str, Any]]:
    """One config per offered option of every feature axis."""
    configs: List[Dict[str, Any]] = []
    for axis in CATALOG.feature_axes():
        for option in axis.offered:
            value: Any = [option.id] if axis.multi else option.id
            config: Dict[str, Any] = {axis.id: value}
            if axis.id == FeatureAxis.AUTHENTICATION:
                # FastAPI-Users needs a SQL database (catalog rule).
                config[FeatureAxis.DATABASE] = DatabaseChoice.SQLITE
            configs.append(config)
    return configs


class TestCodeHandlesEveryCatalogOption:
    @pytest.mark.parametrize("preset", [p.id for p in CATALOG.presets])
    @pytest.mark.parametrize(
        "selection",
        _offered_selections(),
        ids=lambda config: "-".join(
            str(v if isinstance(v, str) else v[0]) for v in config.values()
        ),
    )
    def test_option_builds_artifacts(
        self, preset: str, selection: Dict[str, Any], tmp_path: Path
    ) -> None:
        config = normalize_project_config(
            {"project_name": "demo", "architecture_preset": preset, **selection}
        )
        profile = PresetLayoutStrategist(preset).profile
        generator = DynamicConfigGenerator(
            config,
            str(tmp_path),
            app_module=PresetLayoutStrategist(preset).app_module,
            main_py_relpath=profile.main_py_relpath,
            db_config_relpath=profile.db_config_relpath,
            auth_package_relpath=profile.auth_package_relpath,
            settings_relpath=profile.settings_relpath,
            provide_pagination=profile.provide_pagination,
        )

        artifacts = generator.build_artifacts(include_main=profile.regenerate_main)

        assert isinstance(artifacts, dict)

    @pytest.mark.parametrize("level", [level for level in CATALOG.levels])
    def test_level_bundles_are_valid_configs(self, level: Any) -> None:
        config: Dict[str, Any] = {
            key: list(value) if isinstance(value, tuple) else value
            for key, value in level.bundle.items()
        }
        if level.preset is not None:
            config["architecture_preset"] = level.preset

        normalized = normalize_project_config(config)

        assert combination_errors(normalized) == []
