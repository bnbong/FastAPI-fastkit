# --------------------------------------------------------------------------
# SQL-backed example items at the layered level.
#
# With PostgreSQL, MySQL or SQLite the layered level (fastapi-default) stores
# its /items in that database (fragments/items_sql_classic): an ORM model in
# src/models/items.py, an async CRUD module, the item store dependency on the
# request's session, async routes, tests on in-memory SQLite, and the items
# table in the Alembic revision or created on startup. The JSON file store,
# its mock data and its tests are left out. Without a SQL database (none,
# MongoDB, Redis) the project is the one fastkit generated before.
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
    CLASSIC_README_EDITS,
    DynamicConfigGenerator,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)
from fastapi_fastkit.backend.route_generators import (
    _with_classic_sql_items_pointer,
    classic_sql_items,
    plan_new_route,
)
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    ProjectChoice,
    ProjectInfo,
    choice_spec,
    generate,
    plan,
    seeded_secret_factory,
)
from fastapi_fastkit.generation.pipeline import template_directories

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
TEMPLATE = TEMPLATE_ROOT / "fastapi-default"
PROJECT = ProjectInfo("shop", "bnbong", "bbbong9@gmail.com", "layered items test")
GUIDE = load_catalog().guide

SQL_DATABASES = ["PostgreSQL", "MySQL", "SQLite"]
#: The project's item modules SQL-backed items write (added or replaced).
ITEM_FILES = [
    "src/models/__init__.py",
    "src/models/items.py",
    "src/crud/items.py",
    "src/api/deps.py",
    "src/api/routes/items.py",
    "tests/conftest.py",
    "tests/test_items.py",
]
#: The JSON file store's files, left out with a SQL database.
STORE_FILES = [
    "src/mocks/__init__.py",
    "src/mocks/mock_items.json",
    "tests/test_item_store.py",
]


def _generate(
    target: Path,
    database: Optional[str] = None,
    features: Optional[Mapping[str, Any]] = None,
) -> Tuple[Path, Any]:
    spec = choice_spec(
        ProjectChoice(PROJECT, level="layered", database=database, features=features)
    )
    result = generate(spec, target, secret_factory=seeded_secret_factory("layered"))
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


def _generator(config: Dict[str, Any], project: Path) -> DynamicConfigGenerator:
    options = PresetLayoutStrategist("classic-layered").generator_options()
    return DynamicConfigGenerator(config, str(project), **options)


# --------------------------------------------------------------------------
# layered x {PostgreSQL, MySQL, SQLite} x {Alembic, none}
# --------------------------------------------------------------------------

_MATRIX = [
    (database, alembic) for database in SQL_DATABASES for alembic in (False, True)
]


@pytest.fixture(scope="module")
def matrix(tmp_path_factory: Any) -> Dict[Tuple[str, bool], Tuple[Path, Any]]:
    root = tmp_path_factory.mktemp("layered-sql-items")
    projects = {}
    for database, alembic in _MATRIX:
        features = {"migrations": "Alembic"} if alembic else None
        name = f"{database}-{'alembic' if alembic else 'startup'}"
        projects[(database, alembic)] = _generate(
            root / name, database=database, features=features
        )
    return projects


@pytest.mark.parametrize(("database", "alembic"), _MATRIX)
def test_item_modules_use_the_database(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]], database: str, alembic: bool
) -> None:
    project, result = matrix[(database, alembic)]

    for relpath in ITEM_FILES:
        assert relpath in result.files
        ast.parse(_read(project, relpath))
    models = _read(project, "src/models/items.py")
    crud = _read(project, "src/crud/items.py")
    deps = _read(project, "src/api/deps.py")
    routes = _read(project, "src/api/routes/items.py")
    assert '__tablename__ = "items"' in models
    assert "from src.core.database import Base" in models
    assert "description: Mapped[str | None] = mapped_column(String(1000))" in models
    assert "select(Item).order_by(Item.id).offset(offset).limit(limit)" in crud
    assert crud.count("await self.session.commit()") == 3
    assert "json" not in crud and "MOCK_FILE" not in crud
    assert "def get_item_store(session: SessionDep) -> ItemStore:" in deps
    assert "from src.core.database import SessionDep" in deps
    assert routes.count("async def ") >= 6
    assert "await store.list_page(offset=offset, limit=limit)" in routes
    assert "https://fastapi.tiangolo.com/async/" in routes
    assert _read(project, "src/models/__init__.py") == ""
    # The schemas are the template's: the wire format does not change.
    assert _read(project, "src/schemas/items.py") == (
        (TEMPLATE / "src/schemas/items.py-tpl").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(("database", "alembic"), _MATRIX)
def test_the_json_file_store_is_left_out(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]], database: str, alembic: bool
) -> None:
    project, result = matrix[(database, alembic)]

    for relpath in STORE_FILES:
        assert relpath not in result.files
        assert not (project / relpath).exists()
    assert not (project / "src" / "mocks").exists()
    for path in project.rglob("*"):
        if path.is_file() and path.suffix in (".py", ".md", ".toml", ""):
            text = path.read_text(encoding="utf-8", errors="replace")
            assert "mock_items" not in text, path
            assert "src/mocks" not in text, path


@pytest.mark.parametrize(("database", "alembic"), _MATRIX)
def test_table_comes_from_the_revision_or_the_startup(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]], database: str, alembic: bool
) -> None:
    project, result = matrix[(database, alembic)]
    routes = _read(project, "src/api/routes/items.py")
    revisions = [path for path in result.files if path.startswith("alembic/versions/")]

    if alembic:
        assert "create_item_table" not in routes
        assert "lifespan" not in routes
        (revision,) = revisions
        text = _read(project, revision)
        assert 'op.create_table(\n        "items",' in text
        assert '"category", sa.String(length=50), nullable=False' in text
        assert '"in_stock"' not in text
        assert 'op.drop_table("items")' in text
        assert "import src.models.items  # noqa: F401" in _read(
            project, "alembic/env.py"
        )
    else:
        assert revisions == []
        assert "async def create_item_table() -> None:" in routes
        assert 'APIRouter(prefix="/items", tags=["items"], lifespan=lifespan)' in routes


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
    # test_main.py imports these from the conftest, as with the file store.
    assert 'ITEMS_URL = f"{settings.API_V1_PREFIX}/items"' in conftest
    assert "def client(" in conftest
    assert ("create_item_table" in conftest) is not alembic
    assert "ThreadPoolExecutor" not in tests
    assert "MOCK_FILE" not in tests
    assert "def test_created_item_is_committed_to_the_database" in tests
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
        ProjectChoice(PROJECT, level="layered", database=database, features=features)
    )

    planned = plan(spec, tmp_path / "fresh")

    assert set(planned.files) == set(result.files)
    assert "src/mocks" not in template_directories(spec)
    assert "tests" in template_directories(spec)


def test_price_is_double_precision_in_the_model_and_the_revision(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
) -> None:
    """A plain Float is single precision on MySQL; model and migration agree."""
    project, result = matrix[("MySQL", True)]
    (revision,) = [p for p in result.files if p.startswith("alembic/versions/")]

    assert "price: Mapped[float] = mapped_column(Double)" in _read(
        project, "src/models/items.py"
    )
    assert 'sa.Column("price", sa.Double(), nullable=False)' in _read(project, revision)


def test_readme_describes_the_database(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
) -> None:
    project, result = matrix[("PostgreSQL", False)]
    readme = _read(project, "README.md")

    assert "README.md" in result.files
    for _, new in CLASSIC_README_EDITS:
        assert "\n".join(new) in readme
    assert "mock data" not in readme
    lines = readme.splitlines()
    database = lines.index("│   │   ├── database.py")
    assert lines[database - 1].endswith("config.py")
    assert GUIDE["items_sql"] in readme
    assert GUIDE["tables_startup"] in readme
    assert GUIDE["items_file"] not in readme
    assert GUIDE["read_layered_sql_items"] in readme


def test_next_steps_read_the_model(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
) -> None:
    _, result = matrix[("SQLite", True)]

    (read,) = [step for step in result.next_steps if step.id == "read"]
    assert read.text == GUIDE["read_layered_sql_items"]
    assert "`src/models/items.py`" in read.text
    assert [step.id for step in result.next_steps].count("migrate") == 1


def test_sql_items_print_no_items_note(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
) -> None:
    _, result = matrix[("SQLite", False)]

    assert not [text for text in _messages(result) if "/items API" in text]


def test_items_files_belong_to_the_database(
    matrix: Dict[Tuple[str, bool], Tuple[Path, Any]],
) -> None:
    project, result = matrix[("MySQL", False)]
    config = choice_spec(
        ProjectChoice(PROJECT, level="layered", database="MySQL")
    ).to_config()

    files = _generator(config, project).feature_files(result.files)

    assert set(ITEM_FILES) <= set(files["database:MySQL"])
    assert result.facts.sql_items is True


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


def test_items_tests_are_isolated_without_the_testing_option(tmp_path: Path) -> None:
    project, result = _generate(
        tmp_path / "bare", database="PostgreSQL", features={"testing": "None"}
    )

    assert "conftest.py" in result.files
    assert "tests/test_items.py" in result.files
    assert "pytest.ini" not in result.files


def test_compose_runs_the_migrations_before_the_app(tmp_path: Path) -> None:
    project, result = _generate(
        tmp_path / "compose",
        database="PostgreSQL",
        features={"migrations": "Alembic", "deployment": ("Docker", "docker-compose")},
    )
    compose = _read(project, "docker-compose.yml")
    dockerfile = _read(project, "Dockerfile")

    assert 'command: ["alembic", "upgrade", "head"]' in compose
    assert "condition: service_completed_successfully" in compose
    assert "COPY alembic/ alembic/" in dockerfile
    assert "mocks" not in dockerfile
    readme = _read(project, "README.md")
    assert f"{GUIDE['compose_urls']} {GUIDE['compose_migrate']}" in readme
    # The containers never take the localhost URL of .env.
    assert "${DATABASE_URL" not in compose
    assert compose.count("@postgres:5432/") == 2  # app and migrate
    assert compose.count("image: shop-app") == 2
    assert compose.count("build: .") == 1


def test_auth_and_items_share_the_revision(tmp_path: Path) -> None:
    project, result = _generate(
        tmp_path / "auth",
        database="SQLite",
        features={"authentication": "JWT", "migrations": "Alembic"},
    )
    (revision,) = [p for p in result.files if p.startswith("alembic/versions/")]
    text = _read(project, revision)

    assert text.index('"items",') < text.index('"users",')
    env = _read(project, "alembic/env.py")
    assert "import src.auth.models  # noqa: F401" in env
    assert "import src.models.items  # noqa: F401" in env


# --------------------------------------------------------------------------
# Without a SQL database: the project fastkit generated before
# --------------------------------------------------------------------------


@pytest.mark.parametrize("database", [None, "MongoDB", "Redis"])
def test_other_selections_keep_the_json_file_store(
    database: Optional[str], tmp_path: Path
) -> None:
    project, result = _generate(tmp_path / str(database), database=database)

    for relpath in STORE_FILES:
        assert relpath in result.files
    assert "src/models/items.py" not in result.files
    for relpath in (
        "src/crud/items.py",
        "src/api/deps.py",
        "src/api/routes/items.py",
        "tests/conftest.py",
        "tests/test_items.py",
    ):
        assert _read(project, relpath) == (TEMPLATE / f"{relpath}-tpl").read_text(
            encoding="utf-8"
        ), relpath
    readme = _read(project, "README.md")
    for old, _ in CLASSIC_README_EDITS:
        assert "\n".join(old) in readme
    read = [step for step in result.next_steps if step.id == "read"]
    assert read[0].text == load_catalog().level("layered").read_first
    if database is None:
        assert not [text for text in _messages(result) if "/items API" in text]
    else:
        assert any(
            "keeps its items in the JSON file src/mocks/mock_items.json" in text
            for text in _messages(result)
        )
        assert GUIDE["items_file"] in readme


def test_template_readme_holds_the_lines_sql_items_replace() -> None:
    readme = (TEMPLATE / "README.md-tpl").read_text(encoding="utf-8")

    for old, _ in CLASSIC_README_EDITS:
        assert "\n".join(old) in readme


# --------------------------------------------------------------------------
# Generator and strategist details
# --------------------------------------------------------------------------


def test_strategist_names_the_json_store_files_to_skip() -> None:
    layered = PresetLayoutStrategist("classic-layered")
    sql = {"database": {"type": "PostgreSQL"}}

    assert layered.skipped_template_files(sql) == tuple(STORE_FILES)
    assert layered.skipped_template_dirs(sql) == ("src/mocks",)
    assert layered.skipped_template_files({"database": {"type": "Redis"}}) == ()
    assert layered.skipped_template_dirs({"database": {"type": "Redis"}}) == ()


def test_items_layout_follows_the_preset(tmp_path: Path) -> None:
    def layout(config: Dict[str, Any], **options: Any) -> str:
        return DynamicConfigGenerator(config, str(tmp_path), **options).items_layout

    assert layout({"architecture_preset": "classic-layered"}) == "classic"
    assert layout({"architecture_preset": "domain-starter"}) == "domain"
    assert layout({}) == "domain"
    assert layout({}, items_layout="classic") == "classic"


def test_classic_items_files(tmp_path: Path) -> None:
    files = _generator(
        {"database": {"type": "SQLite"}}, tmp_path
    ).generate_items_files()

    assert sorted(files) == sorted(ITEM_FILES)
    assert (
        _generator({"database": {"type": "MongoDB"}}, tmp_path).generate_items_files()
        == {}
    )


def test_classic_readme_edits_are_applied_once(tmp_path: Path) -> None:
    generator = _generator({"database": {"type": "SQLite"}}, tmp_path)
    readme = tmp_path / "README.md"
    original = "\r\n".join(
        ["# Project", *[line for old, _ in CLASSIC_README_EDITS for line in old], ""]
    )

    assert generator.apply_readme_structure() == []  # no README
    readme.write_text("# Project\n", encoding="utf-8")
    assert generator.apply_readme_structure() == []  # nothing to replace
    readme.write_bytes(original.encode("utf-8"))
    assert generator.apply_readme_structure() == ["README.md"]
    edited = readme.read_bytes()
    assert b"\r\n" in edited and b"mock" not in edited
    # A second run (in place) changes nothing.
    assert generator.apply_readme_structure() == []
    assert readme.read_bytes() == edited


def test_classic_migration_revision(tmp_path: Path) -> None:
    files = _generator(
        {"database": {"type": "SQLite"}, "migrations": "Alembic"}, tmp_path
    ).generate_migration_files()
    (text,) = [v for k, v in files.items() if k.startswith("alembic/versions/")]
    env = files["alembic/env.py"]

    ast.parse(text)
    assert '"""Create the ``items`` table of the example items API."""' in text
    assert 'sa.Column("description", sa.String(length=1000), nullable=True)' in text
    assert "import src.models.items  # noqa: F401" in env


# --------------------------------------------------------------------------
# addroute on a SQL-backed layered project
# --------------------------------------------------------------------------


@pytest.mark.parametrize("alembic", [False, True])
def test_addroute_says_the_new_resource_stays_in_memory(
    tmp_path: Path, alembic: bool
) -> None:
    features = {"migrations": "Alembic"} if alembic else None
    project, _ = _generate(tmp_path / "api", database="SQLite", features=features)

    routes = plan_new_route(str(project), "orders")

    table = (
        "; an Alembic revision in alembic/versions/ creates its table"
        if alembic
        else ""
    )
    note = (
        "orders keeps its records in memory (src/crud/orders.py); "
        "src/crud/items.py shows the SQL-backed version, with its model in "
        f"src/models/items.py{table}."
    )
    assert ("info", note) in routes.notes
    add_new_route(str(project), "orders")
    crud = _read(project, "src/crud/orders.py")
    header = "# src/crud/items.py shows the SQL-backed version, with its model in\n"
    header += (
        "# src/models/items.py; an Alembic revision in alembic/versions/ creates "
        "its table.\n"
        if alembic
        else "# src/models/items.py.\n"
    )
    assert header in crud
    assert all(len(line) <= 88 for line in crud.splitlines())
    ast.parse(crud)
    assert "keeps its records in memory" not in _read(
        project, "src/api/routes/orders.py"
    )


def test_classic_sql_items_needs_metadata_and_a_table(tmp_path: Path) -> None:
    project, _ = _generate(tmp_path / "api", database="SQLite")
    package = str(project / "src")

    assert classic_sql_items(str(project), package) == (
        str(project / "src" / "crud" / "items.py"),
        str(project / "src" / "models" / "items.py"),
    )
    models = project / "src" / "models" / "items.py"
    models.write_text("class Item: ...\n", encoding="utf-8")
    assert classic_sql_items(str(project), package) is None
    models.unlink()
    assert classic_sql_items(str(project), package) is None
    assert classic_sql_items(str(tmp_path / "missing"), package) is None


def test_crud_pointer_needs_the_memory_header_line() -> None:
    header = "# ---\n# orders data access.\n# ---\nimport threading\n"

    for alembic in (False, True):
        assert (
            _with_classic_sql_items_pointer(
                header, "src/crud/items.py", "src/models/items.py", alembic
            )
            == header
        )
