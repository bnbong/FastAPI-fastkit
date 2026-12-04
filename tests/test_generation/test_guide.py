# --------------------------------------------------------------------------
# Test cases for generation/guide.py: next steps, feature sections, the
# README block and its insertion.
#
# The five projects of the stage-4 design (hello, untouched layered, domain
# + PostgreSQL, production, the sqlmodel example) are pinned as data, for a
# fresh checkout (README) and for a CLI run.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from typing import List, Optional, Tuple

import pytest

import fastapi_fastkit.generation.concepts as concepts_module
import fastapi_fastkit.generation.guide as guide_module
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.generation.guide import (
    README_BLOCK_END,
    README_BLOCK_START,
    README_MARKER,
    Command,
    Environment,
    FeatureSection,
    ProjectFacts,
    Step,
    feature_sections,
    features_intro,
    insert_into_readme,
    next_steps,
    render_markdown,
)

CATALOG = load_catalog()
GUIDE = CATALOG.guide

HELLO = ProjectFacts(
    template="fastapi-hello",
    level="hello",
    preset=None,
    app_module="main:app",
    package_manager="uv",
    has_tests=True,
    project_name="hello_api",
)
LAYERED = ProjectFacts(
    template="fastapi-default",
    level="layered",
    preset=None,
    app_module="src.main:app",
    package_manager="uv",
    has_env_example=True,
    has_tests=True,
    addroute="classic",
    project_name="shop",
)
DOMAIN_FILES = (
    "tests/test_readiness.py",
    "conftest.py",
    "src/app/core/database.py",
    "src/app/domains/items/models.py",
    "src/app/domains/items/repository.py",
    "src/app/domains/items/router.py",
    "src/app/domains/items/service.py",
    "src/app/features/readiness.py",
    "tests/conftest.py",
    "tests/test_items.py",
)
DOMAIN_PG = ProjectFacts(
    template="fastapi-domain-starter",
    level="domain",
    preset="domain-starter",
    app_module="src.app.main:app",
    package_manager="uv",
    selection={"database": "PostgreSQL", "testing": "Coverage", "utilities": ()},
    has_env_example=True,
    has_tests=True,
    addroute="domain",
    sql_items=True,
    items_api="memory",
    services=("PostgreSQL",),
    feature_files=MappingProxyType(
        {"database:PostgreSQL": DOMAIN_FILES, "testing:Coverage": ("pytest.ini",)}
    ),
    feature_settings=MappingProxyType(
        {"database:PostgreSQL": ("DATABASE_URL", "DB_ECHO")}
    ),
    project_name="api",
)
PRODUCTION = ProjectFacts(
    template="fastapi-domain-starter",
    level="production",
    preset="domain-starter",
    app_module="src.app.main:app",
    package_manager="uv",
    selection=dict(CATALOG.level("production").bundle),
    has_env_example=True,
    has_tests=True,
    addroute="domain",
    sql_items=True,
    items_api="memory",
    uses_alembic=True,
    services=("PostgreSQL",),
    compose=True,
    feature_notes=MappingProxyType(
        {
            "authentication:JWT": (
                "Accounts are stored in the database; the users table is "
                "created by the initial Alembic revision.",
            )
        }
    ),
    project_name="Shop",
)
SQLMODEL = ProjectFacts(
    template="fastapi-sqlmodel",
    level=None,
    preset=None,
    app_module="src.app.main:app",
    package_manager="pip",
    has_env_example=True,
    has_tests=True,
    uses_alembic=True,
    project_name="notes",
)

INSTALLED = Environment(folder=None, venv="installed", env_file="absent", windows=False)


def _env(
    folder: Optional[str], venv: str = "installed", env_file: str = "absent"
) -> Environment:
    return Environment(folder=folder, venv=venv, env_file=env_file, windows=False)  # type: ignore[arg-type]


def _shape(steps: Tuple[Step, ...]) -> List[Tuple[str, str, Tuple[str, ...]]]:
    return [(s.id, s.text, tuple(c.text for c in s.commands)) for s in steps]


# ---------------------------------------------------------------- 2.5 cases

HELLO_README = """## Next steps

1. Create the virtual environment and install the dependencies.

   ```bash
   uv sync
   ```

2. Start the development server and open http://127.0.0.1:8000/docs. With fastkit installed, `fastkit runserver` does the same.

   ```bash
   uv run uvicorn main:app --reload
   ```

3. Run the tests.

   ```bash
   uv run pytest
   ```

4. Add a resource by imitation: copy the `Item` models, `create_item`, `read_item` and their tests, and rename them for `/users`.
5. Read `main.py` from top to bottom: each comment links the FastAPI tutorial page that explains it.
6. When you want more structure, create a project at the next level.

   ```bash
   fastkit init --level single-file
   ```
"""

DOMAIN_SECTIONS = """## Selected features

### Database: PostgreSQL

Async SQLAlchemy engine with a request-scoped session (`SessionDep`) for PostgreSQL through asyncpg. Set `DATABASE_URL` in `.env`; `GET /ready` checks the connection. The example `/items` API stores its items in this database. The tables are created when the app starts (no migrations selected).

- Files: `conftest.py`, `src/app/core/database.py`, `src/app/domains/items/models.py`, `src/app/domains/items/repository.py`, `src/app/domains/items/router.py`, `src/app/domains/items/service.py`, `src/app/features/readiness.py`, `tests/conftest.py`, `tests/test_items.py`, `tests/test_readiness.py`
- Settings: `DATABASE_URL`, `DB_ECHO`
- Learn more: https://fastapi.tiangolo.com/tutorial/sql-databases/

### Testing: Coverage

pytest with a test module per feature (in-memory SQLite for SQL databases); `pytest --cov` reports coverage.

- Files: `pytest.ini`
- Learn more: https://fastapi.tiangolo.com/tutorial/testing/
"""

READ_LAYERED = CATALOG.level("layered").read_first
READ_DOMAIN = CATALOG.level("domain").read_first


class TestDesignCases:
    def test_a_hello_cli(self) -> None:
        steps = next_steps(HELLO, _env("hello_api"))

        assert _shape(steps) == [
            ("open", GUIDE["open"], ("cd hello_api",)),
            ("run", GUIDE["run"], ("fastkit runserver",)),
            ("test", "Run the tests.", ("uv run pytest",)),
            ("extend", CATALOG.level("hello").extend, ()),
            ("read", CATALOG.level("hello").read_first, ()),
            ("next_level", GUIDE["next_level"], ("fastkit init --level single-file",)),
        ]

    def test_a_hello_readme(self) -> None:
        steps = next_steps(HELLO)

        assert [step.id for step in steps] == [
            "install",
            "run",
            "test",
            "extend",
            "read",
            "next_level",
        ]
        assert render_markdown(steps, feature_sections(HELLO)) == HELLO_README

    def test_b_layered_cli(self) -> None:
        steps = next_steps(LAYERED, _env("shop", env_file="written"))

        assert _shape(steps) == [
            ("open", GUIDE["open"], ("cd shop",)),
            ("env", GUIDE["env_written"], ()),
            ("run", GUIDE["run"], ("fastkit runserver",)),
            ("test", GUIDE["test"], ("uv run pytest",)),
            ("extend", GUIDE["extend_classic"], ("fastkit addroute orders",)),
            ("read", READ_LAYERED, ()),
            ("next_level", GUIDE["next_level"], ("fastkit init --level domain",)),
        ]

    def test_b_layered_readme_with_pip(self) -> None:
        facts = replace(LAYERED, package_manager="pip")
        steps = next_steps(facts)

        assert _shape(steps)[:4] == [
            (
                "install",
                GUIDE["install_pip"],
                (
                    "python3 -m venv .venv",
                    "source .venv/bin/activate",
                    "pip install -r requirements-dev.txt",
                ),
            ),
            ("env", GUIDE["env"], ("cp .env.example .env",)),
            (
                "run",
                f"{GUIDE['run']} {GUIDE['run_readme_alternative']}",
                ("uvicorn src.main:app --reload",),
            ),
            ("test", GUIDE["test"], ("pytest",)),
        ]
        assert [step.id for step in steps][4:] == ["extend", "read", "next_level"]
        markdown = render_markdown(steps, feature_sections(facts))
        assert (
            "   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate\n"
            in (markdown)
        )
        assert (
            "   cp .env.example .env  # Windows: copy .env.example .env\n" in markdown
        )
        assert "## Selected features" not in markdown

    def test_c_domain_postgresql_no_venv_cli(self) -> None:
        steps = next_steps(DOMAIN_PG, _env("api", venv="none", env_file="written"))

        assert _shape(steps) == [
            ("open", GUIDE["open"], ("cd api",)),
            ("install", GUIDE["install"], ("uv sync",)),
            ("env", GUIDE["env_written"], ()),
            (
                "services",
                "Start PostgreSQL, then set the URL settings in .env to match.",
                (),
            ),
            ("run", GUIDE["run"], ("fastkit runserver",)),
            ("test", GUIDE["test"], ("uv run pytest",)),
            ("extend", GUIDE["extend_domain"], ("fastkit addroute orders",)),
            ("read", READ_DOMAIN, ()),
            ("next_level", GUIDE["next_level"], ("fastkit init --level production",)),
        ]

    def test_c_domain_postgresql_sections(self) -> None:
        steps = next_steps(DOMAIN_PG)
        markdown = render_markdown(steps, feature_sections(DOMAIN_PG))

        assert markdown.endswith("\n\n" + DOMAIN_SECTIONS)

    def test_d_production_cli(self) -> None:
        steps = next_steps(PRODUCTION, _env("shop", env_file="written"))

        assert _shape(steps) == [
            ("open", GUIDE["open"], ("cd shop",)),
            ("env", GUIDE["env_written"], ()),
            (
                "services",
                "Start PostgreSQL, then set the URL settings in .env to match.",
                (),
            ),
            ("migrate", GUIDE["migrate"], ("uv run alembic upgrade head",)),
            (
                "run",
                f"{GUIDE['run']} {GUIDE['run_compose']}",
                ("fastkit runserver",),
            ),
            ("test", GUIDE["test"], ("uv run pytest",)),
            ("extend", GUIDE["extend_domain"], ("fastkit addroute orders",)),
            ("read", CATALOG.level("production").read_first, ()),
        ]

    def test_d_production_sections(self) -> None:
        sections = feature_sections(PRODUCTION)

        assert [section.heading for section in sections] == [
            "Database: PostgreSQL",
            "Authentication: JWT",
            "Testing: Coverage",
            "Migrations: Alembic",
            "Developer tooling: ruff",
            "Developer tooling: github-actions",
            "Logging: structured",
            "Deployment: Docker",
            "Deployment: docker-compose",
        ]
        database, auth = sections[0], sections[1]
        assert database.text.endswith(f"{GUIDE['items_sql']} {GUIDE['tables_alembic']}")
        assert auth.text.endswith("created by the initial Alembic revision.")
        assert "`docker build -t shop .`" in sections[7].text
        assert sections[8].text == (
            f"{CATALOG.axis('deployment').option('docker-compose').guide} "
            f"{GUIDE['compose_urls']} {GUIDE['compose_migrate']}"
        )
        assert sections[4].link == "https://docs.astral.sh/ruff/"

    def test_d_production_readme_offers_compose(self) -> None:
        run = next(step for step in next_steps(PRODUCTION) if step.id == "run")

        assert run.text == (
            f"{GUIDE['run']} {GUIDE['run_readme_alternative']} {GUIDE['run_compose']}"
        )
        assert "`docker compose up --build`" in GUIDE["run_compose"]

    @pytest.mark.parametrize(
        ("database", "alembic", "expected"),
        [
            ("PostgreSQL", False, ["compose_urls"]),
            ("PostgreSQL", True, ["compose_urls", "compose_migrate"]),
            ("SQLite", True, ["compose_migrate", "compose_sqlite"]),
            ("SQLite", False, ["compose_sqlite"]),
            ("MongoDB", False, ["compose_urls"]),
        ],
    )
    def test_compose_section_says_what_compose_does(
        self, database: str, alembic: bool, expected: List[str]
    ) -> None:
        facts = replace(
            PRODUCTION,
            selection={
                "database": database,
                "deployment": ("Docker", "docker-compose"),
            },
            uses_alembic=alembic,
            # SQLite has no server to start.
            services=() if database == "SQLite" else (database,),
        )

        compose = feature_sections(facts)[-1]

        assert compose.key == "deployment:docker-compose"
        option = CATALOG.axis("deployment").option("docker-compose").guide
        assert compose.text == " ".join([option] + [GUIDE[key] for key in expected])

    def test_compose_section_says_when_containers_run_in_development(self) -> None:
        facts = replace(
            PRODUCTION,
            selection={
                "database": "MongoDB",
                "deployment": ("Docker", "docker-compose"),
            },
            uses_alembic=False,
            services=("MongoDB",),
            compose_development=True,
        )

        compose = feature_sections(facts)[-1]

        assert compose.text.endswith(GUIDE["compose_environment"])
        assert "`ENVIRONMENT=production`" in GUIDE["compose_environment"]

    def test_without_compose_the_run_step_does_not_mention_it(self) -> None:
        facts = replace(PRODUCTION, compose=False)

        for environment in (None, _env("shop")):
            run = next(s for s in next_steps(facts, environment) if s.id == "run")
            assert GUIDE["run_compose"] not in run.text

    def test_e_sqlmodel_pip_installed_cli(self) -> None:
        steps = next_steps(SQLMODEL, _env("notes", env_file="written"))

        assert _shape(steps) == [
            ("open", GUIDE["open"], ("cd notes",)),
            ("activate", GUIDE["activate"], ("source .venv/bin/activate",)),
            ("env", GUIDE["env_written"], ()),
            ("migrate", GUIDE["migrate"], ("alembic upgrade head",)),
            ("run", GUIDE["run"], ("fastkit runserver",)),
            ("test", GUIDE["test"], ("pytest",)),
            ("read", CATALOG.template("fastapi-sqlmodel").read_first, ()),
        ]
        assert steps[1].commands[0].windows == ".venv\\Scripts\\activate"


# ------------------------------------------------------------ condition rows


class TestConditions:
    def test_in_place_run_has_no_cd(self) -> None:
        assert "open" not in [step.id for step in next_steps(HELLO, INSTALLED)]

    def test_readme_never_has_a_cd(self) -> None:
        assert next_steps(HELLO)[0].id == "install"

    @pytest.mark.parametrize(
        ("manager", "install", "run"),
        [
            ("uv", "uv sync", "uv run pytest"),
            ("pdm", "pdm install", "pdm run pytest"),
            ("poetry", "poetry install", "poetry run pytest"),
        ],
    )
    def test_managers(self, manager: str, install: str, run: str) -> None:
        facts = replace(HELLO, package_manager=manager)

        readme = next_steps(facts)
        created = next_steps(facts, _env(None, venv="created"))
        installed = next_steps(facts, INSTALLED)

        assert readme[0] == Step("install", GUIDE["install"], (Command(install),))
        assert created[0] == Step(
            "install", GUIDE["install_into_venv"], (Command(install),)
        )
        assert installed[0].id == "run"
        assert next(s for s in readme if s.id == "test").commands == (Command(run),)

    def test_pip_after_no_install_activates_and_installs(self) -> None:
        steps = next_steps(replace(HELLO, package_manager="pip"), _env(None, "created"))

        assert _shape(steps)[0] == (
            "install",
            GUIDE["install_into_venv"],
            ("source .venv/bin/activate", "pip install -r requirements-dev.txt"),
        )

    def test_pip_after_no_venv_creates_the_environment(self) -> None:
        steps = next_steps(replace(HELLO, package_manager="pip"), _env(None, "none"))

        assert steps[0].commands[0] == Command(
            "python3 -m venv .venv", windows="python -m venv .venv"
        )

    def test_kept_env(self) -> None:
        steps = next_steps(LAYERED, _env(None, env_file="kept"))

        assert steps[0] == Step("env", GUIDE["env_kept"])

    def test_absent_env_next_to_an_example_shows_the_copy(self) -> None:
        steps = next_steps(LAYERED, INSTALLED)

        assert steps[0].id == "env"
        assert steps[0].text == GUIDE["env"]
        assert steps[0].commands == (
            Command("cp .env.example .env", windows="copy .env.example .env"),
        )

    def test_no_env_step_without_an_example(self) -> None:
        assert "env" not in [step.id for step in next_steps(HELLO)]

    def test_several_services_without_compose(self) -> None:
        facts = replace(DOMAIN_PG, services=("PostgreSQL", "MongoDB", "Redis"))

        step = next(s for s in next_steps(facts) if s.id == "services")

        assert step.text == (
            "Start PostgreSQL, MongoDB and Redis, then set the URL settings in "
            ".env to match."
        )
        assert step.commands == ()

    @pytest.mark.parametrize(("manager", "prefix"), [("uv", "uv run "), ("pip", "")])
    def test_worker(self, manager: str, prefix: str) -> None:
        facts = replace(
            DOMAIN_PG,
            package_manager=manager,
            worker_command=("celery", "-A", "src.app.worker.celery_app", "worker"),
        )

        steps = next_steps(facts)

        ids = [step.id for step in steps]
        assert ids.index("worker") == ids.index("services") + 1
        assert steps[ids.index("worker")] == Step(
            "worker",
            GUIDE["worker"],
            (Command(f"{prefix}celery -A src.app.worker.celery_app worker"),),
        )

    def test_no_tests_no_test_step(self) -> None:
        assert "test" not in [s.id for s in next_steps(replace(HELLO, has_tests=False))]

    @pytest.mark.parametrize(
        ("facts", "key"), [(LAYERED, "extend_classic"), (DOMAIN_PG, "extend_domain")]
    )
    def test_readme_extend_step_says_it_needs_fastkit(
        self, facts: ProjectFacts, key: str
    ) -> None:
        readme = next(s for s in next_steps(facts) if s.id == "extend")
        cli = next(s for s in next_steps(facts, INSTALLED) if s.id == "extend")

        assert readme.text == f"{GUIDE[key]} {GUIDE['needs_fastkit']}"
        assert cli.text == GUIDE[key]
        assert readme.commands == cli.commands == (Command("fastkit addroute orders"),)

    def test_template_extend_text_without_a_level(self) -> None:
        steps = next_steps(replace(HELLO, level=None))

        assert [step.id for step in steps] == [
            "install",
            "run",
            "test",
            "extend",
            "read",
        ]
        assert steps[3].text == CATALOG.template("fastapi-hello").extend
        assert steps[4].text == CATALOG.template("fastapi-hello").read_first

    def test_no_extend_without_addroute_or_text(self) -> None:
        assert "extend" not in [step.id for step in next_steps(SQLMODEL)]

    def test_unknown_template_and_level_give_no_catalog_text(self) -> None:
        facts = replace(HELLO, template="my-template", level="expert")

        assert [step.id for step in next_steps(facts)] == ["install", "run", "test"]

    def test_level_read_first_wins_over_the_template(self) -> None:
        steps = next_steps(PRODUCTION)

        assert steps[-1].text == CATALOG.level("production").read_first

    def test_translated_catalog(self) -> None:
        from fastapi_fastkit.catalog import apply_overlay

        french = apply_overlay(CATALOG, {"guide": {"test": "Lancer les tests."}}, "fr")

        steps = next_steps(HELLO, catalog=french)

        assert next(s for s in steps if s.id == "test").text == "Lancer les tests."


# ------------------------------------------------------------ feature sections


class TestFeatureSections:
    def test_template_mode_has_none(self) -> None:
        assert feature_sections(HELLO) == ()
        assert features_intro(HELLO) == ""

    def test_none_and_built_in_options_have_none(self) -> None:
        facts = replace(
            DOMAIN_PG,
            selection={
                "database": "None",
                "utilities": ("CORS", "Pagination", "WebSocket"),
                "deployment": (),
            },
        )

        sections = feature_sections(facts)

        assert [section.key for section in sections] == ["utilities:WebSocket"]
        assert sections[0].link == "https://fastapi.tiangolo.com/advanced/websockets/"
        assert sections[0].files == () and sections[0].settings == ()

    def test_multi_axis_values_follow_catalog_order(self) -> None:
        facts = replace(
            DOMAIN_PG,
            selection={"tooling": ("makefile", "ruff"), "deployment": "Docker"},
        )

        assert [section.key for section in feature_sections(facts)] == [
            "tooling:ruff",
            "tooling:makefile",
            "deployment:Docker",
        ]

    @pytest.mark.parametrize(
        ("database", "changes", "tail"),
        [
            ("SQLite", {"sql_items": True}, ["items_sql", "tables_startup"]),
            (
                "MySQL",
                {"sql_items": True, "uses_alembic": True},
                ["items_sql", "tables_alembic"],
            ),
            ("PostgreSQL", {"sql_items": False, "items_api": "file"}, ["items_file"]),
            (
                "SQLite",
                {"sql_items": False, "items_api": "file", "uses_alembic": True},
                ["items_file", "tables_alembic"],
            ),
            ("SQLite", {"sql_items": False, "items_api": "none"}, []),
            ("MongoDB", {"sql_items": False}, ["items_memory"]),
            ("Redis", {"sql_items": False, "items_api": "file"}, ["items_file"]),
            (
                "Redis",
                {"sql_items": False, "items_api": "none", "uses_alembic": True},
                [],
            ),
        ],
    )
    def test_database_sentences(
        self, database: str, changes: dict, tail: List[str]
    ) -> None:
        facts = replace(DOMAIN_PG, selection={"database": database}, **changes)

        (section,) = feature_sections(facts)

        guide = CATALOG.axis("database").option(database).guide
        assert section.text == " ".join([guide, *(GUIDE[key] for key in tail)])

    def test_notes_files_and_settings(self) -> None:
        facts = replace(
            DOMAIN_PG,
            selection={"authentication": "JWT"},
            feature_files=MappingProxyType({"authentication:JWT": ("b.py", "a.py")}),
            feature_settings=MappingProxyType({"authentication:JWT": ("Z", "A")}),
            feature_notes=MappingProxyType({"authentication:JWT": ("One.", "Two.")}),
        )

        (section,) = feature_sections(facts)

        assert section == FeatureSection(
            key="authentication:JWT",
            heading="Authentication: JWT",
            text=f"{CATALOG.axis('authentication').option('JWT').guide} One. Two.",
            files=("a.py", "b.py"),
            settings=("Z", "A"),
            link="https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/",
        )

    def test_single_file_split_changes_the_read_step(self) -> None:
        facts = replace(
            DOMAIN_PG,
            template="fastapi-single-module",
            level="single-file",
            single_file_split=True,
        )

        read = next(s for s in next_steps(facts) if s.id == "read")

        assert read.text == GUIDE["read_single_file_split"]
        unsplit = next(
            s
            for s in next_steps(replace(facts, single_file_split=False))
            if s.id == "read"
        )
        assert unsplit.text == CATALOG.level("single-file").read_first

    def test_layered_sql_items_add_the_model_to_the_read_step(self) -> None:
        def read(facts: ProjectFacts) -> str:
            return next(s for s in next_steps(facts) if s.id == "read").text

        layered_sql = replace(
            LAYERED,
            preset="classic-layered",
            selection={"database": "SQLite"},
            sql_items=True,
            items_api="file",
        )

        assert read(layered_sql) == GUIDE["read_layered_sql_items"]
        assert "`src/models/items.py`" in read(layered_sql)
        file_store = replace(layered_sql, sql_items=False)
        assert read(file_store) == CATALOG.level("layered").read_first
        # The domain text already names the SQL-backed modules.
        assert read(DOMAIN_PG) == CATALOG.level("domain").read_first

    def test_single_file_intro(self) -> None:
        facts = replace(DOMAIN_PG, single_file_split=True)

        intro = features_intro(facts)
        markdown = render_markdown(
            next_steps(facts), feature_sections(facts), intro=intro
        )

        assert intro == GUIDE["single_file_split"]
        assert f"## Selected features\n\n{intro}\n\n### Database" in markdown
        assert features_intro(replace(HELLO, single_file_split=True)) == ""


# ---------------------------------------------------------------- markdown


class TestRenderMarkdown:
    def test_ten_steps_indent_under_the_wider_marker(self) -> None:
        steps = tuple(Step(f"s{n}", f"Step {n}.", (Command("x"),)) for n in range(10))

        markdown = render_markdown(steps, ())

        assert "10. Step 9.\n\n    ```bash\n    x\n    ```\n" in markdown
        assert markdown.endswith("    ```\n")

    def test_sections_without_files_settings_or_link(self) -> None:
        section = FeatureSection("a:b", "A: B", "Text.", (), (), "")

        markdown = render_markdown((Step("run", "Run."),), (section,))

        assert markdown == (
            "## Next steps\n\n1. Run.\n\n## Selected features\n\n### A: B\n\nText.\n"
        )

    def test_headings_come_from_the_catalog(self) -> None:
        from fastapi_fastkit.catalog import apply_overlay

        german = apply_overlay(
            CATALOG,
            {
                "guide": {
                    "next_steps": "Nächste Schritte",
                    "selected_features": "Auswahl",
                }
            },
            "de",
        )
        section = FeatureSection("a:b", "A: B", "Text.", ("f.py",), ("X",), "u")

        markdown = render_markdown((Step("run", "Run."),), (section,), catalog=german)

        assert markdown.startswith("## Nächste Schritte\n")
        assert "## Auswahl\n" in markdown
        assert "- Files: `f.py`\n- Settings: `X`\n- Learn more: u\n" in markdown


# ---------------------------------------------------------------- insertion

BLOCK = render_markdown(next_steps(HELLO), ())
OTHER_BLOCK = render_markdown(
    next_steps(replace(HELLO, has_tests=False)), feature_sections(DOMAIN_PG)
)


#: ``block`` as it appears in a README, between the comment pair.
def _wrapped(block: str) -> str:
    return f"{README_BLOCK_START}\n{block}{README_BLOCK_END}\n"


PIP_BLOCK = render_markdown(next_steps(replace(HELLO, package_manager="pip")), ())


class TestInsertIntoReadme:
    def test_marker_is_replaced(self) -> None:
        content = f"# Title\n\nIntro.\n\n{README_MARKER}\n\n## Structure\n\nTree.\n"

        updated = insert_into_readme(content, BLOCK)

        assert updated == (
            f"# Title\n\nIntro.\n\n{_wrapped(BLOCK)}\n## Structure\n\nTree.\n"
        )
        assert insert_into_readme(updated, BLOCK) == updated

    def test_a_previous_block_is_replaced(self) -> None:
        content = f"# Title\n\n{README_MARKER}\n\n## Structure\n\nTree.\n"
        first = insert_into_readme(content, OTHER_BLOCK)

        second = insert_into_readme(first, BLOCK)

        assert second == f"# Title\n\n{_wrapped(BLOCK)}\n## Structure\n\nTree.\n"
        assert insert_into_readme(second, OTHER_BLOCK) == first

    def test_another_package_manager_replaces_the_block(self) -> None:
        # uv and pip blocks differ from their first item on.
        content = f"# Title\n\n{README_MARKER}\n\n## Structure\n"
        uv = insert_into_readme(content, BLOCK)

        pip = insert_into_readme(uv, PIP_BLOCK)

        assert BLOCK.split("\n")[2] != PIP_BLOCK.split("\n")[2]
        assert pip == f"# Title\n\n{_wrapped(PIP_BLOCK)}\n## Structure\n"
        assert pip.count("## Next steps") == 1

    def test_text_after_the_block_survives(self) -> None:
        user = (
            "A note of mine.\n\n### My subsection\n\nDetails.\n\n"
            "## Selected features\n\nMy own list, not fastkit's.\n"
        )
        content = f"# Title\n\n{_wrapped(OTHER_BLOCK)}{user}"

        updated = insert_into_readme(content, BLOCK)

        assert updated == f"# Title\n\n{_wrapped(BLOCK)}{user}"

    def test_a_users_selected_features_section_elsewhere_is_untouched(self) -> None:
        mine = "## Selected features\n\nWhat I chose.\n\n"
        content = f"# Title\n\n{mine}{README_MARKER}\n\n## End\n"

        first = insert_into_readme(content, OTHER_BLOCK)
        second = insert_into_readme(first, BLOCK)

        assert second == f"# Title\n\n{mine}{_wrapped(BLOCK)}\n## End\n"

    def test_text_before_and_an_unpaired_comment_are_kept(self) -> None:
        # A stray end comment before the pair, a stray start after it.
        content = (
            f"{README_BLOCK_END}\nIntro.\n\n{_wrapped(OTHER_BLOCK)}"
            f"Tail.\n{README_BLOCK_START}\nMore.\n"
        )

        updated = insert_into_readme(content, BLOCK)

        assert updated == (
            f"{README_BLOCK_END}\nIntro.\n\n{_wrapped(BLOCK)}"
            f"Tail.\n{README_BLOCK_START}\nMore.\n"
        )

    def test_a_start_without_end_is_not_a_block(self) -> None:
        content = f"# Title\n\n{README_BLOCK_START}\nMine.\n\n{README_MARKER}\n"

        updated = insert_into_readme(content, BLOCK)

        assert updated == (
            f"# Title\n\n{README_BLOCK_START}\nMine.\n\n{_wrapped(BLOCK)}"
        )
        assert insert_into_readme(updated, BLOCK) == updated

    def test_without_marker_before_project_origin(self) -> None:
        content = "# Title\n\nText.\n# Project Origin\n\nfastkit.\n"

        updated = insert_into_readme(content, BLOCK)

        assert updated == (
            f"# Title\n\nText.\n\n{_wrapped(BLOCK)}\n# Project Origin\n\nfastkit.\n"
        )
        assert insert_into_readme(updated, BLOCK) == updated

    def test_second_level_project_origin(self) -> None:
        content = "# Title\n\n## Project Origin\n"

        assert insert_into_readme(content, BLOCK) == (
            f"# Title\n\n{_wrapped(BLOCK)}\n## Project Origin\n"
        )

    def test_otherwise_at_the_end(self) -> None:
        updated = insert_into_readme("# Title\n\nText.", BLOCK)

        assert updated == f"# Title\n\nText.\n\n{_wrapped(BLOCK)}"
        assert insert_into_readme(updated, BLOCK) == updated

    def test_empty_readme(self) -> None:
        assert insert_into_readme("", BLOCK) == _wrapped(BLOCK)


# -------------------------------------------------------------- import guard


@pytest.mark.parametrize(
    ("module", "allowed"),
    [
        (
            guide_module,
            ("fastapi_fastkit.catalog", "fastapi_fastkit.generation.spec"),
        ),
        (
            concepts_module,
            ("fastapi_fastkit.catalog", "fastapi_fastkit.utils.textio"),
        ),
    ],
)
def test_browser_modules_import_only_the_catalog_layer(
    module: object, allowed: Tuple[str, ...]
) -> None:
    """Both run in the browser build: no CLI, backend or tool imports."""
    path = Path(module.__file__)  # type: ignore[attr-defined]
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    allowed_stdlib = {"dataclasses", "types", "typing", "os"}
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            imported.append(node.module or "")

    offenders = [
        name
        for name in imported
        if name not in allowed_stdlib
        and not any(name == p or name.startswith(p + ".") for p in allowed)
    ]
    assert imported
    assert offenders == []


@pytest.mark.parametrize(
    "lang, services, expected",
    [
        ("en", ("PostgreSQL",), "Start PostgreSQL, then"),
        ("en", ("PostgreSQL", "Redis"), "Start PostgreSQL and Redis, then"),
        (
            "en",
            ("PostgreSQL", "MongoDB", "Redis"),
            "Start PostgreSQL, MongoDB and Redis",
        ),
        ("ko", ("PostgreSQL", "Redis"), "필요한 서비스(PostgreSQL 및 Redis)를"),
        (
            "ja",
            ("PostgreSQL", "MongoDB", "Redis"),
            "PostgreSQL、MongoDB と Redis を起動",
        ),
        ("de", ("PostgreSQL", "Redis"), "Starte PostgreSQL und Redis"),
    ],
)
def test_services_are_listed_in_the_guide_language(
    lang: str, services: Tuple[str, ...], expected: str
) -> None:
    catalog = load_catalog(lang)
    facts = replace(DOMAIN_PG, services=services)
    steps = next_steps(facts, catalog=catalog)
    text = next(step.text for step in steps if step.id == "services")
    assert text.startswith(expected)
