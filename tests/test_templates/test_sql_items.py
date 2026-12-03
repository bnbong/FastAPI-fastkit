# --------------------------------------------------------------------------
# SQL-backed example items at the domain and production levels.
#
# With PostgreSQL, MySQL or SQLite the domain starter's /items API stores
# its items in that database (fragments/items_sql): an ORM model, a
# repository that commits each write, an async service and router, tests on
# in-memory SQLite, and the items table in the Alembic revision or created
# on startup. MongoDB and Redis keep the in-memory items (and say so). Also
# what the README's feature sections are built from (feature_files,
# feature_settings, guide_layout) and the addroute note on these projects.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import pytest

from fastapi_fastkit.backend.main import add_new_route
from fastapi_fastkit.backend.project_builder.config_generator import (
    DATABASE_TREE_LINE,
    MEMORY_TREE_LINES,
    DynamicConfigGenerator,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    ITEMS_MEMORY_NOTE,
    PresetLayoutStrategist,
)
from fastapi_fastkit.backend.route_generators import (
    _with_sql_items_pointer,
    plan_new_route,
    sql_items_dir,
)
from fastapi_fastkit.backend.transducer import copy_and_convert_template
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    ProjectChoice,
    ProjectInfo,
    choice_spec,
    generate,
    plan,
    seeded_secret_factory,
    spec_from_config,
)
from fastapi_fastkit.utils.config_file import load_project_config

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "configs_1x"
PROJECT = ProjectInfo("shop", "bnbong", "bbbong9@gmail.com", "items test")

SQL_DATABASES = ["PostgreSQL", "MySQL", "SQLite"]
ITEMS = "src/app/domains/items"
ITEM_MODULES = [
    f"{ITEMS}/{name}" for name in ("models", "repository", "service", "router")
]


def _generate(
    target: Path,
    level: str = "domain",
    database: Optional[str] = None,
    features: Optional[Mapping[str, Any]] = None,
) -> Tuple[Path, Any]:
    spec = choice_spec(
        ProjectChoice(PROJECT, level=level, database=database, features=features)
    )
    result = generate(spec, target, secret_factory=seeded_secret_factory("items"))
    return target, result


def _read(project: Path, relpath: str) -> str:
    return (project / relpath).read_text(encoding="utf-8")


def _messages(result: Any) -> List[str]:
    return [message.text for message in result.messages]


def _run_tool(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )


# --------------------------------------------------------------------------
# domain x {PostgreSQL, MySQL, SQLite} x {Alembic, none}
# --------------------------------------------------------------------------

_MATRIX = [
    (database, alembic) for database in SQL_DATABASES for alembic in (False, True)
]


@pytest.fixture(scope="module")
def matrix(tmp_path_factory: Any) -> Dict[Tuple[str, bool], Tuple[Path, Any]]:
    root = tmp_path_factory.mktemp("sql-items")
    projects = {}
    for database, alembic in _MATRIX:
        features = {"migrations": "Alembic"} if alembic else None
        name = f"{database}-{'alembic' if alembic else 'startup'}"
        projects[(database, alembic)] = _generate(
            root / name, database=database, features=features
        )
    return projects


@pytest.mark.parametrize(("database", "alembic"), _MATRIX)
def test_items_modules_use_the_database(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]], database: str, alembic: bool
) -> None:
    project, result = matrix[(database, alembic)]

    for module in ITEM_MODULES:
        assert f"{module}.py" in result.files
        ast.parse(_read(project, f"{module}.py"))
    models = _read(project, f"{ITEMS}/models.py")
    repository = _read(project, f"{ITEMS}/repository.py")
    service = _read(project, f"{ITEMS}/service.py")
    router = _read(project, f"{ITEMS}/router.py")
    assert '__tablename__ = "items"' in models
    assert "from src.app.core.database import Base" in models
    assert "select(Item).order_by(Item.id).offset(offset).limit(limit)" in repository
    assert repository.count("await self.session.commit()") == 3
    assert "reset_store" not in service
    assert "async def create_item" in service
    assert "def get_item_service(session: SessionDep) -> ItemService:" in router
    assert router.count("async def ") >= 6
    assert "https://fastapi.tiangolo.com/async/" in router
    # The schemas are the template's: the wire format does not change.
    assert (project / f"{ITEMS}/schemas.py").read_text(encoding="utf-8") == (
        (
            TEMPLATE_ROOT / "fastapi-domain-starter" / f"{ITEMS}/schemas.py-tpl"
        ).read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(("database", "alembic"), _MATRIX)
def test_table_comes_from_the_revision_or_the_startup(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]], database: str, alembic: bool
) -> None:
    project, result = matrix[(database, alembic)]
    router = _read(project, f"{ITEMS}/router.py")
    revisions = [path for path in result.files if path.startswith("alembic/versions/")]

    if alembic:
        assert "create_item_table" not in router
        assert "lifespan" not in router
        (revision,) = revisions
        text = _read(project, revision)
        assert 'op.create_table(\n        "items",' in text
        assert 'op.drop_table("items")' in text
        assert "import src.app.domains.items.models  # noqa: F401" in _read(
            project, "alembic/env.py"
        )
    else:
        assert revisions == []
        assert "async def create_item_table() -> None:" in router
        assert 'APIRouter(prefix="/items", tags=["items"], lifespan=lifespan)' in router


@pytest.mark.parametrize(("database", "alembic"), _MATRIX)
def test_tests_run_on_in_memory_sqlite(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]], database: str, alembic: bool
) -> None:
    project, _ = matrix[(database, alembic)]
    conftest = _read(project, "tests/conftest.py")
    tests = _read(project, "tests/test_items.py")

    assert (
        'create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)' in conftest
    )
    assert "app.dependency_overrides[get_db] = get_test_db" in conftest
    assert "def reset_stores() -> None:" in conftest
    assert ("create_item_table" in conftest) is not alembic
    assert "ThreadPoolExecutor" not in tests
    assert "ItemRepository" not in tests
    assert "InMemoryStore" not in _read(project, "tests/test_pagination.py")
    assert "def test_created_item_is_committed_to_the_database" in tests
    assert 'paths[f"{ITEMS_URL}/{{item_id}}"]' in tests
    assert ("def test_startup_creates_the_items_table" in tests) is not alembic
    assert 'os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"' in _read(
        project, "conftest.py"
    )


@pytest.mark.parametrize(("database", "alembic"), _MATRIX)
def test_plan_lists_what_generation_writes(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
    database: str,
    alembic: bool,
    tmp_path: Path,
) -> None:
    _, result = matrix[(database, alembic)]
    features = {"migrations": "Alembic"} if alembic else None
    spec = choice_spec(
        ProjectChoice(PROJECT, level="domain", database=database, features=features)
    )

    planned = plan(spec, tmp_path / "fresh")

    assert set(planned.files) == set(result.files)


def test_readme_tree_describes_the_database(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
) -> None:
    project, result = matrix[("PostgreSQL", False)]
    readme = _read(project, "README.md")

    assert "README.md" in result.files
    assert MEMORY_TREE_LINES[1] not in readme
    assert DATABASE_TREE_LINE in readme
    lines = readme.splitlines()
    assert lines[lines.index(DATABASE_TREE_LINE) - 1].endswith(
        "# pydantic-settings configuration"
    )
    assert "# SQLAlchemy model (items table)" in readme
    assert "# entity dataclass" not in readme


def test_generated_items_code_is_lint_clean(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
) -> None:
    for (database, alembic), (project, _) in matrix.items():
        label = f"{database}/{alembic}"
        black = _run_tool(project, "black", "--check", ".")
        isort = _run_tool(project, "isort", "--check-only", ".")
        assert black.returncode == 0, f"{label}: {black.stdout}{black.stderr}"
        assert isort.returncode == 0, f"{label}: {isort.stdout}{isort.stderr}"
        if importlib.util.find_spec("ruff") is not None:
            ruff = _run_tool(project, "ruff", "check", "--no-cache", ".")
            assert ruff.returncode == 0, f"{label}: {ruff.stdout}"


# --------------------------------------------------------------------------
# production, testing=None, MongoDB / Redis, 1.x configs
# --------------------------------------------------------------------------


def test_production_stores_items_and_users_in_the_revision(tmp_path: Path) -> None:
    project, result = _generate(tmp_path / "prod", level="production")
    (revision,) = [p for p in result.files if p.startswith("alembic/versions/")]
    text = _read(project, revision)

    assert text.index('"items",') < text.index('"users",')
    assert text.index('op.drop_table("users")') < text.index('op.drop_table("items")')
    assert "lifespan" not in _read(project, f"{ITEMS}/router.py")
    env = _read(project, "alembic/env.py")
    assert "import src.app.domains.auth.models  # noqa: F401" in env
    assert "import src.app.domains.items.models  # noqa: F401" in env


def _items_column_types(source: str) -> Dict[str, str]:
    """Column name -> SQLAlchemy type of the ``items`` table in a model or a
    revision, read from the source (``Double`` and ``sa.Double`` match)."""
    tree = ast.parse(source)
    types: Dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            value = node.value
            if isinstance(value, ast.Call) and getattr(value.func, "id", "") == (
                "mapped_column"
            ):
                if value.args:
                    types[node.target.id] = ast.unparse(value.args[0])
        elif (
            isinstance(node, ast.Call)
            and ast.unparse(node.func) == "sa.Column"
            and isinstance(node.args[0], ast.Constant)
        ):
            types[node.args[0].value] = ast.unparse(node.args[1])
    return {
        name: kind.removeprefix("sa.").removesuffix("()")
        for name, kind in types.items()
    }


def test_price_is_double_precision_in_the_model_and_the_revision(
    tmp_path: Path,
) -> None:
    """A plain Float is single precision on MySQL (9.1 comes back as
    9.100000381); model and migration must agree on the type."""
    project, result = _generate(tmp_path / "prod", level="production")
    (revision,) = [p for p in result.files if p.startswith("alembic/versions/")]

    model = _items_column_types(_read(project, f"{ITEMS}/models.py"))
    migration = _items_column_types(_read(project, revision))

    assert model["price"] == migration["price"] == "Double"
    assert "from sqlalchemy import Double, String, true" in _read(
        project, f"{ITEMS}/models.py"
    )
    schemas = _read(project, f"{ITEMS}/schemas.py")
    assert "price: float" in schemas


def test_items_tests_are_isolated_without_the_testing_option(tmp_path: Path) -> None:
    project, result = _generate(
        tmp_path / "bare", database="PostgreSQL", features={"testing": "None"}
    )

    assert "conftest.py" in result.files
    assert "tests/test_items.py" in result.files
    assert "pytest.ini" not in result.files
    assert 'os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"' in _read(
        project, "conftest.py"
    )


@pytest.mark.parametrize("database", ["MongoDB", "Redis"])
def test_other_databases_keep_the_memory_items(database: str, tmp_path: Path) -> None:
    project, result = _generate(tmp_path / database, database=database)

    assert "from src.app.db.memory import InMemoryStore" in _read(
        project, f"{ITEMS}/repository.py"
    )
    assert (project / "src" / "app" / "db" / "memory.py").is_file()
    assert ITEMS_MEMORY_NOTE in _messages(result)
    assert "ThreadPoolExecutor" in _read(project, "tests/test_items.py")
    assert MEMORY_TREE_LINES[1] in _read(project, "README.md")


def test_sql_items_print_no_items_note(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
) -> None:
    _, result = matrix[("SQLite", False)]

    assert not [text for text in _messages(result) if "/items API" in text]


def test_1x_domain_starter_config_gets_the_same_items(tmp_path: Path) -> None:
    spec = spec_from_config(
        load_project_config(str(FIXTURES / "save_domain_starter.json"))
    )

    result = generate(
        spec, tmp_path / "legacy", secret_factory=seeded_secret_factory("x")
    )

    assert f"{ITEMS}/repository.py" in result.files
    assert '__tablename__ = "items"' in (
        tmp_path / "legacy" / ITEMS / "models.py"
    ).read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# The template copy leaves out the in-memory store
# --------------------------------------------------------------------------


def test_strategist_names_the_store_files_to_skip() -> None:
    domain = PresetLayoutStrategist("domain-starter")
    sql = {"database": {"type": "SQLite"}}

    assert domain.skipped_template_files(sql) == (
        "src/app/db/__init__.py",
        "src/app/db/memory.py",
    )
    assert domain.skipped_template_dirs(sql) == ("src/app/db",)
    assert domain.skipped_template_files({"database": {"type": "MongoDB"}}) == ()
    assert domain.skipped_template_dirs({"database": {"type": "MongoDB"}}) == ()
    assert PresetLayoutStrategist("single-module").skipped_template_files(sql) == ()


def test_copy_without_the_store_creates_no_empty_directory(tmp_path: Path) -> None:
    strategist = PresetLayoutStrategist("domain-starter")
    template = TEMPLATE_ROOT / strategist.base_template

    copied = copy_and_convert_template(
        str(template),
        str(tmp_path),
        skip=strategist.skipped_template_files({"database": {"type": "MySQL"}}),
    )

    assert not (tmp_path / "src" / "app" / "db").exists()
    assert (tmp_path / "src" / "app" / "domains" / "items" / "router.py").is_file()
    assert not [path for path in copied if "/db/" in path.replace("\\", "/")]


def test_copy_still_creates_directories_the_template_ships_empty(
    tmp_path: Path,
) -> None:
    template = tmp_path / "template"
    (template / "empty").mkdir(parents=True)
    (template / "nested" / "leaf").mkdir(parents=True)
    (template / "skipped").mkdir()
    (template / "skipped" / "only.py-tpl").write_text("", encoding="utf-8")

    copy_and_convert_template(
        str(template), str(tmp_path / "out"), skip=["skipped/only.py"]
    )

    assert (tmp_path / "out" / "empty").is_dir()
    assert (tmp_path / "out" / "nested" / "leaf").is_dir()
    assert not (tmp_path / "out" / "skipped").exists()


# --------------------------------------------------------------------------
# Generator details
# --------------------------------------------------------------------------


def _domain_generator(config: Dict[str, Any], project: Path) -> DynamicConfigGenerator:
    options = PresetLayoutStrategist("domain-starter").generator_options()
    return DynamicConfigGenerator(config, str(project), **options)


def test_items_are_generated_only_for_a_sql_database(tmp_path: Path) -> None:
    assert (
        _domain_generator(
            {"database": {"type": "MongoDB"}}, tmp_path
        ).generate_items_files()
        == {}
    )
    assert (
        DynamicConfigGenerator(
            {"database": {"type": "SQLite"}}, str(tmp_path), sql_items=False
        ).generate_items_files()
        == {}
    )
    files = _domain_generator(
        {"database": {"type": "SQLite"}}, tmp_path
    ).generate_items_files()
    assert sorted(files) == sorted(
        [f"{module}.py" for module in ITEM_MODULES]
        + ["tests/conftest.py", "tests/test_items.py", "tests/test_pagination.py"]
    )


def test_readme_structure_needs_the_memory_lines(tmp_path: Path) -> None:
    generator = _domain_generator({"database": {"type": "SQLite"}}, tmp_path)

    assert generator.apply_readme_structure() == []  # no README
    (tmp_path / "README.md").write_text("# Project\n", encoding="utf-8")
    assert generator.apply_readme_structure() == []  # no memory lines
    (tmp_path / "README.md").write_bytes(
        ("# Project\r\n" + "\r\n".join(MEMORY_TREE_LINES) + "\r\n").encode("utf-8")
    )
    assert generator.apply_readme_structure() == ["README.md"]
    # No core/ block to add database.py to: the store lines still go.
    assert (tmp_path / "README.md").read_bytes() == b"# Project\r\n"


def test_readme_structure_without_a_config_line(tmp_path: Path) -> None:
    core = "│       ├── core/"
    (tmp_path / "README.md").write_text(
        "\n".join([core, *MEMORY_TREE_LINES, ""]), encoding="utf-8"
    )

    _domain_generator(
        {"database": {"type": "SQLite"}}, tmp_path
    ).apply_readme_structure()

    assert (tmp_path / "README.md").read_text(encoding="utf-8").splitlines() == [
        core,
        DATABASE_TREE_LINE,
    ]


def test_migration_revision_variants(tmp_path: Path) -> None:
    def revision(config: Dict[str, Any]) -> str:
        files = _domain_generator(
            {"database": {"type": "SQLite"}, "migrations": "Alembic", **config},
            tmp_path,
        ).generate_migration_files()
        (text,) = [v for k, v in files.items() if k.startswith("alembic/versions/")]
        ast.parse(text)
        return text

    items_only = revision({})
    both = revision({"authentication": "Session-based"})
    users_only = DynamicConfigGenerator(
        {
            "database": {"type": "SQLite"},
            "migrations": "Alembic",
            "authentication": "JWT",
        },
        str(tmp_path),
    ).generate_migration_files()

    assert '"""Create the ``items`` table of the example items API."""' in items_only
    assert '"""Drop the ``items`` table."""' in items_only
    assert "users" not in items_only
    assert "Create the ``items`` table and the ``users`` table" in both
    assert '"""Drop the ``users`` and ``items`` tables."""' in both
    assert '"session_version"' in both
    (users_text,) = [
        v for k, v in users_only.items() if k.startswith("alembic/versions/")
    ]
    assert '"items"' not in users_text
    assert '"""Drop the ``users`` table."""' in users_text


# --------------------------------------------------------------------------
# What the README's feature sections are built from
# --------------------------------------------------------------------------


def test_feature_files_and_settings_for_domain_postgresql(tmp_path: Path) -> None:
    """Design case (c): domain + PostgreSQL, Coverage, no Alembic, no compose."""
    project, result = _generate(tmp_path / "api", database="PostgreSQL")
    generator = _domain_generator(_spec_config("domain", "PostgreSQL"), project)

    files = generator.feature_files(result.files)
    settings = generator.feature_settings()

    assert files == {
        "database:PostgreSQL": (
            "conftest.py",
            "src/app/core/database.py",
            f"{ITEMS}/models.py",
            f"{ITEMS}/repository.py",
            f"{ITEMS}/router.py",
            f"{ITEMS}/service.py",
            "src/app/features/readiness.py",
            "tests/conftest.py",
            "tests/test_items.py",
            "tests/test_pagination.py",
            "tests/test_readiness.py",
        ),
        "testing:Coverage": ("pytest.ini",),
    }
    assert settings == {"database:PostgreSQL": ("DATABASE_URL", "DB_ECHO")}
    assert generator.guide_layout() == {
        "services": ("PostgreSQL",),
        "compose_services": (),
        "compose": False,
        "worker_command": (),
        "sql_items": True,
        "uses_alembic": False,
        "single_file_split": False,
    }


def _spec_config(level: str, database: Optional[str] = None) -> Dict[str, Any]:
    """The config ``_generate`` generates from."""
    return choice_spec(
        ProjectChoice(PROJECT, level=level, database=database)
    ).to_config()


def test_production_layout_and_settings(tmp_path: Path) -> None:
    project, result = _generate(tmp_path / "prod", level="production")
    generator = _domain_generator(_spec_config("production"), project)

    layout = generator.guide_layout()
    files = generator.feature_files(result.files)
    settings = generator.feature_settings()

    assert layout["services"] == ("PostgreSQL",)
    assert layout["compose_services"] == ("postgres",)
    assert layout["compose"] is True
    assert layout["uses_alembic"] is True and layout["sql_items"] is True
    assert files["deployment:Docker"] == (".dockerignore", "Dockerfile")
    assert files["deployment:docker-compose"] == ("docker-compose.yml",)
    assert "alembic/env.py" in files["migrations:Alembic"]
    assert "scripts/migrate.sh" in files["migrations:Alembic"]
    assert "src/app/domains/auth/router.py" in files["authentication:JWT"]
    assert "tests/test_auth.py" in files["authentication:JWT"]
    assert files["logging:structured"] == ("src/app/logging_config.py",)
    assert files["tooling:github-actions"] == (".github/workflows/test.yml",)
    assert "tooling:ruff" not in files  # merged into pyproject.toml (shared)
    assert settings["authentication:JWT"][:2] == ("SECRET_KEY", "ENVIRONMENT")
    assert "JWT_ALGORITHM" in settings["authentication:JWT"]
    assert settings["logging:structured"] == ("LOG_LEVEL",)


#: Overlay files that belong to no single feature.
SHARED = {
    ".env.example",
    ".gitignore",
    "pyproject.toml",
    "README.md",
    "src/main.py",
    "src/app/main.py",
    "src/core/__init__.py",
    "src/core/config.py",
    "src/core/pagination.py",
    "src/core/responses.py",
    "src/app/core/config.py",
    "src/app/core/responses.py",
    "src/features/__init__.py",
    "src/app/features/__init__.py",
}

_ATTRIBUTION_SWEEP: List[Tuple[str, Optional[str], Dict[str, Any]]] = [
    ("domain", "SQLite", {}),
    ("domain", "MongoDB", {"authentication": "JWT", "testing": "Advanced"}),
    ("domain", "Redis", {"caching": "Redis", "async_tasks": "Celery"}),
    (
        "domain",
        "PostgreSQL",
        {
            "authentication": "Session-based",
            "async_tasks": "Dramatiq",
            "caching": "Redis",
            "monitoring": "OpenTelemetry",
            "utilities": ("Rate-Limiting", "WebSocket", "CORS"),
            "migrations": "Alembic",
            "logging": "structured",
            "tooling": (
                "ruff",
                "pre-commit",
                "github-actions",
                "devcontainer",
                "makefile",
            ),
            "deployment": ("docker-compose",),
        },
    ),
    ("layered", "MySQL", {"monitoring": "Loguru", "authentication": "OAuth2"}),
    ("single-file", "SQLite", {"utilities": ("Rate-Limiting",)}),
    ("single-file", None, {"caching": "Redis", "monitoring": "OpenTelemetry"}),
    ("single-file", None, {"monitoring": "OpenTelemetry"}),
    ("production", None, {}),
]


@pytest.mark.parametrize(
    ("level", "database", "features"),
    _ATTRIBUTION_SWEEP,
    ids=[f"{lvl}-{db}-{len(f)}" for lvl, db, f in _ATTRIBUTION_SWEEP],
)
def test_every_overlay_file_belongs_to_one_feature_or_is_shared(
    level: str,
    database: Optional[str],
    features: Dict[str, Any],
    tmp_path: Path,
) -> None:
    spec = choice_spec(
        ProjectChoice(
            PROJECT, level=level, database=database, features=features or None
        )
    )
    template = generate(
        choice_spec(ProjectChoice(PROJECT, template=spec.template)),
        tmp_path / "template",
        secret_factory=seeded_secret_factory("t"),
    )
    project = tmp_path / "project"
    result = generate(spec, project, secret_factory=seeded_secret_factory("t"))
    strategist = PresetLayoutStrategist(spec.preset)
    generator = DynamicConfigGenerator(
        spec.to_config(), str(project), **strategist.generator_options()
    )

    files = generator.feature_files(result.files)

    owners: Dict[str, List[str]] = {}
    for key, paths in files.items():
        assert list(paths) == sorted(paths)
        for path in paths:
            owners.setdefault(path, []).append(key)
    assert not {path: keys for path, keys in owners.items() if len(keys) > 1}
    selected = set(result.metadata["features"])
    assert set(files) <= selected
    overlay = (
        set(result.files)
        - set(template.files)
        - {
            "requirements.txt",
            "requirements-dev.txt",
            ".env",
        }
    )
    replaced = {
        path for path in set(result.files) & set(template.files) if path in owners
    }
    unattributed = overlay - set(owners) - SHARED
    assert not unattributed, sorted(unattributed)
    assert replaced <= set(owners)


def test_settings_tags_cover_every_documented_variable(tmp_path: Path) -> None:
    config = {
        "database": {"type": "Redis"},
        "caching": "Redis",
        "async_tasks": "Celery",
        "monitoring": "Loguru",
        "authentication": "OAuth2",
        "utilities": ["CORS", "Rate-Limiting"],
    }
    generator = DynamicConfigGenerator(config, str(tmp_path))

    settings = generator.feature_settings()

    assert settings["database:Redis"] == ("REDIS_URL",)
    assert "caching:Redis" not in settings  # one Redis group: the database's
    assert settings["async_tasks:Celery"] == (
        "CELERY_BROKER_URL",
        "CELERY_RESULT_BACKEND",
    )
    assert settings["monitoring:Loguru"] == ("LOG_LEVEL",)
    assert settings["utilities:CORS"] == ("BACKEND_CORS_ORIGINS",)
    assert settings["utilities:Rate-Limiting"] == (
        "RATE_LIMIT_DEFAULT",
        "RATE_LIMIT_STORAGE_URI",
    )
    # every variable of the provider block, not only its first one
    oauth = settings["authentication:OAuth2"]
    start = oauth.index("GOOGLE_CLIENT_ID")
    assert oauth[start : start + 4] == (
        "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET",
        "GITHUB_CLIENT_ID",
        "GITHUB_CLIENT_SECRET",
    )
    documented = {name for name, _ in generator.env_example_blocks()}
    tagged = [name for names in settings.values() for name in names]
    assert documented <= set(tagged)
    assert len(tagged) == len(set(tagged))


def _sweep_configs() -> List[Dict[str, Any]]:
    """Every option of every axis on its own, on top of a SQL database."""
    catalog = load_catalog()
    configs: List[Dict[str, Any]] = []
    for axis in catalog.axes:
        for option in axis.options:
            if option.none:
                continue
            value: Any = [option.id] if axis.multi else option.id
            if axis.id == "database":
                value = {"type": option.id}
            base: Dict[str, Any] = {"database": {"type": "PostgreSQL"}}
            configs.append({**base, axis.id: value})
    return configs


@pytest.mark.parametrize("config", _sweep_configs(), ids=lambda c: str(c))
def test_every_env_example_variable_belongs_to_one_feature(
    tmp_path: Path, config: Dict[str, Any]
) -> None:
    import re

    generator = DynamicConfigGenerator(config, str(tmp_path))
    generator.apply_env_example()
    path = tmp_path / ".env.example"
    written = (
        re.findall(
            r"(?m)^[ \t]*#?[ \t]*([A-Z][A-Z0-9_]*)[ \t]*=",
            path.read_text(encoding="utf-8"),
        )
        if path.exists()
        else []
    )

    settings = generator.feature_settings()
    shared = {name for name, lines, feature in generator._env_blocks() if not feature}
    for name in written:
        owners = [key for key, names in settings.items() if name in names]
        assert len(owners) == 1 or (not owners and name in shared), (name, owners)
    # every attributed name is one the file documents, in its order
    for names in settings.values():
        assert [n for n in written if n in names] == list(names)


def test_guide_layout_services(tmp_path: Path) -> None:
    def layout(config: Dict[str, Any]) -> Dict[str, Any]:
        return DynamicConfigGenerator(config, str(tmp_path)).guide_layout()

    cache_and_mongo = layout(
        {
            "database": {"type": "MongoDB"},
            "caching": "Redis",
            "async_tasks": "Celery",
            "deployment": ["docker-compose"],
        }
    )
    redis_twice = layout({"database": {"type": "Redis"}, "caching": "Redis"})
    sqlite = layout({"database": {"type": "SQLite"}, "async_tasks": "Dramatiq"})

    assert cache_and_mongo["services"] == ("MongoDB", "Redis")
    assert cache_and_mongo["compose_services"] == ("mongodb", "redis")
    assert cache_and_mongo["worker_command"] == (
        "celery",
        "-A",
        "src.worker.celery_app",
        "worker",
        "--loglevel=info",
    )
    assert redis_twice["services"] == ("Redis",)
    assert redis_twice["compose_services"] == ()
    assert sqlite["services"] == ("Redis",)  # the Dramatiq broker
    assert sqlite["worker_command"] == ("dramatiq", "src.worker")
    assert sqlite["sql_items"] is False


# --------------------------------------------------------------------------
# addroute on a SQL-backed domain project
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("level", "alembic"), [("domain", False), ("production", True)]
)
def test_addroute_says_the_new_domain_stays_in_memory(
    tmp_path: Path, level: str, alembic: bool
) -> None:
    project, _ = _generate(tmp_path / "api", level=level, database="PostgreSQL")

    routes = plan_new_route(str(project), "orders")

    table = (
        "; an Alembic revision in alembic/versions/ creates its table"
        if alembic
        else ""
    )
    note = (
        "orders keeps its records in memory "
        "(src/app/domains/orders/repository.py); src/app/domains/items/ shows "
        f"the SQL-backed version (model, repository, service and router){table}."
    )
    assert ("info", note) in routes.notes
    assert (project / "alembic").is_dir() is alembic
    add_new_route(str(project), "orders")
    repository = _read(project, "src/app/domains/orders/repository.py")
    header = (
        "# src/app/domains/items/ shows the SQL-backed version (model, "
        "repository, service\n"
    )
    header += (
        "# and router); an Alembic revision in alembic/versions/ creates\n"
        "# its table.\n"
        if alembic
        else "# and router).\n"
    )
    assert header in repository
    assert "migration" not in repository
    assert "reset_store" in _read(project, "src/app/domains/orders/service.py")
    ast.parse(repository)


@pytest.mark.parametrize(
    ("level", "database"),
    [
        ("domain", "MongoDB"),
        ("domain", None),
        ("layered", "MongoDB"),
        ("layered", None),
    ],
)
def test_addroute_adds_no_note_elsewhere(
    level: str, database: Optional[str], tmp_path: Path
) -> None:
    project, _ = _generate(tmp_path / "api", level=level, database=database)

    routes = plan_new_route(str(project), "orders")

    assert not [
        text for _, text in routes.notes if "keeps its records in memory" in text
    ]


def test_sql_items_dir_needs_metadata_and_a_table(tmp_path: Path) -> None:
    project, _ = _generate(tmp_path / "api", database="SQLite")
    package = str(project / "src" / "app")

    assert sql_items_dir(str(project), package) == str(project / ITEMS)
    models = project / ITEMS / "models.py"
    models.write_text("class Item: ...\n", encoding="utf-8")
    assert sql_items_dir(str(project), package) is None
    models.unlink()
    assert sql_items_dir(str(project), package) is None
    assert sql_items_dir(str(tmp_path / "missing"), package) is None


def test_repository_pointer_needs_the_memory_header_line() -> None:
    header = "# ---\n# orders repository.\n# ---\nimport threading\n"

    for alembic in (False, True):
        assert _with_sql_items_pointer(header, "src/app/domains/items", alembic) == (
            header
        )


def test_hello_refusal_points_to_the_next_level(tmp_path: Path) -> None:
    project, _ = _generate(tmp_path / "hello", level="hello")

    with pytest.raises(Exception) as caught:
        plan_new_route(str(project), "orders")

    message = str(caught.value)
    assert "`fastkit init --level layered`" in message
    assert "`fastkit list-templates` lists the templates" in message
    assert "fastapi-default" not in message


def test_mysql_project_installs_the_driver_with_cryptography(tmp_path: Path) -> None:
    """aiomysql needs cryptography (its ``rsa`` extra) for MySQL 8's default
    caching_sha2_password authentication over a plain connection."""
    project, _ = _generate(tmp_path / "api", database="MySQL")

    requirements = _read(project, "requirements.txt").split()
    assert "aiomysql[rsa]" in requirements
    assert "aiomysql" not in requirements
