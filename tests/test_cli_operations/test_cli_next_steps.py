# --------------------------------------------------------------------------
# Testcases of the "Next steps" panel ``fastkit init`` and ``fastkit
# startdemo`` print after a project was created: true for the run (folder,
# virtualenv, .env, package manager after fallback) and for the OS.
#
# Virtualenv creation and installation are replaced by stand-ins; the
# package manager lookup is fixed, so the tests do not depend on what is
# installed.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import os
from contextlib import ExitStack
from pathlib import Path
from typing import Iterator, List, Optional, Sequence
from unittest.mock import patch

import pytest
from click.testing import CliRunner, Result

from fastapi_fastkit.backend.package_managers import PackageManagerFactory
from fastapi_fastkit.cli import fastkit_cli

from .init_helpers import flat, run_init

SCAFFOLDER = "fastapi_fastkit.backend.scaffolder"
WINDOWS = "fastapi_fastkit.utils.platform.is_windows"

TITLE = "Next steps"
README_LINE = "README.md lists the steps for a fresh checkout of the project."
RUN = (
    "Start the development server and open http://127.0.0.1:8000/docs. "
    "fastkit runserver"
)
ENV_WRITTEN = (
    "Review .env: fastkit wrote it from .env.example with a unique SECRET_KEY."
)
ENV_KEPT = "Your existing .env was kept; compare it with .env.example for new settings."
HELLO_EXTEND = (
    "Add a resource by imitation: copy the `Item` models, `create_item`, "
    "`read_item` and their tests, and rename them for `/users`."
)
HELLO_READ = (
    "Read `main.py` from top to bottom: each comment links the FastAPI "
    "tutorial page that explains it."
)
LAYERED_READ = (
    "Read `src/main.py`, then `src/api/routes/items.py`, `src/crud/items.py` "
    "and `src/schemas/items.py`."
)
DOMAIN_READ = (
    "Read `src/app/main.py`, then `src/app/domains/items/`: `router.py`, "
    "`service.py` and `repository.py`."
)
NEXT_LEVEL = "When you want more structure, create a project at the next level."
EXTEND_CLASSIC = (
    "Add a resource with its route, schemas, data layer and tests. "
    "fastkit addroute orders"
)
EXTEND_DOMAIN = (
    "Add a domain with its router, schemas, service, repository and tests. "
    "fastkit addroute orders"
)


def panel(output: str) -> str:
    """The flattened text of the "Next steps" panel (to the end of output)."""
    text = flat(output)
    assert text.count(f"{TITLE} 1. ") == 1, text
    return text[text.index(f"{TITLE} 1. ") + len(TITLE) + 1 :]


def numbered(*steps: str) -> str:
    """``"1. a 2. b"``: steps as the flattened panel shows them."""
    return " ".join(f"{number}. {step}" for number, step in enumerate(steps, 1))


class Setup:
    """Records what the stand-in setup was asked to do."""

    def __init__(self) -> None:
        self.created: List[str] = []
        self.installed: List[str] = []

    def create(self, project_dir: str, manager: str = "pip") -> str:
        self.created.append(manager)
        return os.path.join(project_dir, ".venv")

    def install(self, project_dir: str, venv_path: str, manager: str = "pip") -> None:
        self.installed.append(manager)


@pytest.fixture
def setup() -> Iterator[Setup]:
    """Stand-ins for virtualenv creation and installation; uv is installed."""
    recorder = Setup()
    with ExitStack() as stack:
        stack.enter_context(
            patch(f"{SCAFFOLDER}.create_venv_with_manager", side_effect=recorder.create)
        )
        stack.enter_context(
            patch(
                f"{SCAFFOLDER}.install_dependencies_with_manager",
                side_effect=recorder.install,
            )
        )
        stack.enter_context(patch(f"{SCAFFOLDER}.check_package_manager_supported"))
        stack.enter_context(
            patch.object(
                PackageManagerFactory,
                "detect_manager",
                side_effect=lambda project_dir, prefer=None: prefer,
            )
        )
        yield recorder


def installed_managers(*names: str) -> object:
    """Only ``names`` are installed: the first one is the fallback."""

    def detect(project_dir: str, prefer: Optional[str] = None) -> str:
        return prefer if prefer in names else names[0]

    return patch.object(PackageManagerFactory, "detect_manager", side_effect=detect)


def init(workspace: Path, *args: str, windows: bool = False) -> Result:
    """``fastkit init`` without a terminal, with ``-y``."""
    with patch(WINDOWS, return_value=windows):
        result = run_init(workspace, ["-y", *args])
    assert result.exit_code == 0, result.output
    return result


# ------------------------------------------------------------------
# The five cases of the design
# ------------------------------------------------------------------


def test_hello_with_installed_venv(setup: Setup, tmp_path: Path) -> None:
    # when
    result = init(tmp_path, "--project-name", "hello_api", "--package-manager", "uv")

    # then: no install step, no .env step (hello has no .env.example)
    assert setup.created == ["uv"] and setup.installed == ["uv"]
    assert panel(result.output) == (
        numbered(
            "Go to the project folder. cd hello_api",
            RUN,
            "Run the tests. uv run pytest",
            HELLO_EXTEND,
            HELLO_READ,
            f"{NEXT_LEVEL} fastkit init --level single-file",
        )
        + f" {README_LINE}"
    )
    assert "To start your project" not in flat(result.output)


def test_layered_template_mode_with_installed_venv(
    setup: Setup, tmp_path: Path
) -> None:
    # when
    result = init(
        tmp_path,
        "--project-name",
        "shop",
        "--level",
        "layered",
        "--package-manager",
        "uv",
    )

    # then
    assert panel(result.output) == (
        numbered(
            "Go to the project folder. cd shop",
            ENV_WRITTEN,
            RUN,
            "Run the tests. uv run pytest",
            EXTEND_CLASSIC,
            LAYERED_READ,
            f"{NEXT_LEVEL} fastkit init --level domain",
        )
        + f" {README_LINE}"
    )


def test_domain_postgresql_without_venv(tmp_path: Path) -> None:
    # when
    result = init(
        tmp_path,
        "--project-name",
        "api",
        "--level",
        "domain",
        "--database",
        "PostgreSQL",
        "--package-manager",
        "uv",
        "--no-venv",
    )

    # then
    assert panel(result.output) == (
        numbered(
            "Go to the project folder. cd api",
            "Create the virtual environment and install the dependencies. uv sync",
            ENV_WRITTEN,
            "Start PostgreSQL, then set the URL settings in .env to match.",
            RUN,
            "Run the tests. uv run pytest",
            EXTEND_DOMAIN,
            DOMAIN_READ,
            f"{NEXT_LEVEL} fastkit init --level production",
        )
        + f" {README_LINE}"
    )


def test_production_with_installed_venv(setup: Setup, tmp_path: Path) -> None:
    # when
    result = init(
        tmp_path,
        "--project-name",
        "shop",
        "--level",
        "production",
        "--package-manager",
        "uv",
    )

    # then: the last level has no next level
    text = panel(result.output)
    assert text.startswith(
        numbered(
            "Go to the project folder. cd shop",
            ENV_WRITTEN,
            "Start PostgreSQL, then set the URL settings in .env to match.",
            "Create the database tables. uv run alembic upgrade head",
            "Start the development server and open http://127.0.0.1:8000/docs. "
            "Or run it in containers with Docker Compose: "
            "`docker compose up --build`. fastkit runserver",
            "Run the tests. uv run pytest",
            EXTEND_DOMAIN,
        )
        + " 8. Read `src/app/main.py`, then `src/app/domains/items/`"
    )
    assert "9. " not in text
    assert "fastkit init --level" not in text


@pytest.mark.parametrize(
    ("windows", "activate"),
    [(False, "source .venv/bin/activate"), (True, ".venv\\Scripts\\activate")],
    ids=["posix", "windows"],
)
def test_sqlmodel_template_with_pip_fallback(
    setup: Setup, tmp_path: Path, windows: bool, activate: str
) -> None:
    # when: uv asked for, only pip installed
    with installed_managers("pip"):
        result = init(
            tmp_path,
            "--template",
            "fastapi-sqlmodel",
            "--project-name",
            "notes",
            "--package-manager",
            "uv",
            windows=windows,
        )

    # then: generated and set up for pip, so pip's commands are shown
    assert setup.created == ["pip"] and setup.installed == ["pip"]
    assert "uv is not installed; the project is set up for pip" in flat(result.output)
    text = panel(result.output)
    assert text == (
        numbered(
            "Go to the project folder. cd notes",
            f"Activate the virtual environment. {activate}",
            ENV_WRITTEN,
            "Create the database tables. alembic upgrade head",
            RUN,
            "Run the tests. pytest",
            "Read `src/app/main.py`, then `src/app/domains/items/` and "
            "`src/app/db/session.py`; the README explains how to switch to "
            "PostgreSQL or MySQL.",
        )
        + f" {README_LINE}"
    )
    # only the line for this OS
    other = ".venv\\Scripts\\activate" if not windows else "source .venv/bin"
    assert other not in text


# ------------------------------------------------------------------
# Virtualenv states and package managers
# ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("manager", "commands"),
    [
        ("uv", "uv sync"),
        ("pdm", "pdm install"),
        ("poetry", "poetry install"),
        ("pip", "source .venv/bin/activate pip install -r requirements-dev.txt"),
    ],
)
def test_no_install_installs_into_the_created_venv(
    setup: Setup, tmp_path: Path, manager: str, commands: str
) -> None:
    # when
    result = init(
        tmp_path,
        "--project-name",
        "demo",
        "--package-manager",
        manager,
        "--no-install",
    )

    # then
    assert setup.created == [manager] and setup.installed == []
    text = panel(result.output)
    assert text.startswith(
        numbered(
            "Go to the project folder. cd demo",
            "Install the dependencies into the virtual environment fastkit "
            f"created. {commands}",
            RUN,
        )
    )
    assert "-m venv" not in text


@pytest.mark.parametrize(
    ("windows", "commands"),
    [
        (
            False,
            "python3 -m venv .venv source .venv/bin/activate "
            "pip install -r requirements-dev.txt",
        ),
        (
            True,
            "python -m venv .venv .venv\\Scripts\\activate "
            "pip install -r requirements-dev.txt",
        ),
    ],
    ids=["posix", "windows"],
)
def test_no_venv_with_pip_shows_the_full_setup(
    tmp_path: Path, windows: bool, commands: str
) -> None:
    # when
    result = init(
        tmp_path,
        "--project-name",
        "demo",
        "--package-manager",
        "pip",
        "--no-venv",
        windows=windows,
    )

    # then: pip's tests run inside the activated venv
    text = panel(result.output)
    assert text.startswith(
        numbered(
            "Go to the project folder. cd demo",
            "Create a virtual environment, activate it and install the "
            f"dependencies. {commands}",
            RUN,
            "Run the tests. pytest",
        )
    )


def test_installed_venv_with_pip_activates_it(setup: Setup, tmp_path: Path) -> None:
    # when
    result = init(tmp_path, "--project-name", "demo", "--package-manager", "pip")

    # then
    assert panel(result.output).startswith(
        numbered(
            "Go to the project folder. cd demo",
            "Activate the virtual environment. source .venv/bin/activate",
            RUN,
            "Run the tests. pytest",
        )
    )


def test_installed_venv_with_uv_has_no_setup_step(setup: Setup, tmp_path: Path) -> None:
    # when
    result = init(tmp_path, "--project-name", "demo", "--package-manager", "uv")

    # then
    text = panel(result.output)
    assert text.startswith(
        numbered("Go to the project folder. cd demo", RUN, "Run the tests.")
    )
    assert "uv sync" not in text


# ------------------------------------------------------------------
# .env and in-place
# ------------------------------------------------------------------


def test_in_place_has_no_cd_and_keeps_an_existing_env(tmp_path: Path) -> None:
    # given
    (tmp_path / ".env").write_text("SECRET_KEY=mine\n", encoding="utf-8")

    # when
    result = init(
        tmp_path,
        "--project-name",
        "demo",
        "--level",
        "layered",
        "--package-manager",
        "uv",
        "--in-place",
        "--no-venv",
    )

    # then
    text = panel(result.output)
    assert "cd " not in text
    assert "Go to the project folder." not in text
    assert text.startswith(
        numbered(
            "Create the virtual environment and install the dependencies. uv sync",
            ENV_KEPT,
            RUN,
        )
    )
    assert (tmp_path / ".env").read_text(encoding="utf-8") == "SECRET_KEY=mine\n"


def test_kept_env_without_an_example_has_no_env_step(tmp_path: Path) -> None:
    # given: hello ships no .env.example
    (tmp_path / ".env").write_text("X=1\n", encoding="utf-8")

    # when
    result = init(
        tmp_path,
        "--project-name",
        "demo",
        "--package-manager",
        "uv",
        "--in-place",
        "--no-venv",
    )

    # then
    text = panel(result.output)
    assert ".env" not in text
    assert text.startswith(
        numbered(
            "Create the virtual environment and install the dependencies. uv sync",
            RUN,
        )
    )


# ------------------------------------------------------------------
# Other paths through init and startdemo
# ------------------------------------------------------------------


def test_dry_run_prints_no_panel(tmp_path: Path) -> None:
    # when
    result = init(tmp_path, "--project-name", "demo", "--level", "layered", "--dry-run")

    # then
    assert TITLE not in flat(result.output)
    assert list(tmp_path.iterdir()) == []


def test_1x_config_prints_a_panel(tmp_path: Path) -> None:
    # given
    config = tmp_path / "c.json"
    config.write_text(
        json.dumps(
            {
                "project_name": "legacy",
                "architecture_preset": "classic-layered",
                "database": {"type": "SQLite"},
                "package_manager": "uv",
            }
        ),
        encoding="utf-8",
    )

    # when
    result = init(tmp_path, "--config", str(config), "--no-venv")

    # then: features mode on a 1.x preset; no level, so no next level
    text = panel(result.output)
    assert text.startswith(
        numbered(
            "Go to the project folder. cd legacy",
            "Create the virtual environment and install the dependencies. uv sync",
            ENV_WRITTEN,
        )
    )
    assert RUN in text
    assert "fastkit init --level" not in text
    assert text.endswith(README_LINE)


def _startdemo(workspace: Path, args: Sequence[str], answers: str) -> Result:
    previous = os.getcwd()
    os.chdir(workspace)
    try:
        return CliRunner().invoke(fastkit_cli, ["startdemo", *args], input=answers)
    finally:
        os.chdir(previous)


def test_startdemo_prints_the_panel_of_init_template(tmp_path: Path) -> None:
    # given
    by_startdemo = tmp_path / "startdemo"
    by_init = tmp_path / "init"
    by_startdemo.mkdir()
    by_init.mkdir()

    # when: name, author, email, description; -y; new folder
    demo = _startdemo(
        by_startdemo,
        [
            "fastapi-sqlmodel",
            "--package-manager",
            "uv",
            "--no-venv",
            "-y",
        ],
        "notes\nAnn\nann@example.com\nd\ny\n",
    )
    template = init(
        by_init,
        "--template",
        "fastapi-sqlmodel",
        "--project-name",
        "notes",
        "--package-manager",
        "uv",
        "--no-venv",
    )

    # then
    assert demo.exit_code == 0, demo.output
    assert panel(demo.output) == panel(template.output)
    assert panel(demo.output).startswith(
        numbered(
            "Go to the project folder. cd notes",
            "Create the virtual environment and install the dependencies. uv sync",
        )
    )


def test_startdemo_dry_run_prints_no_panel(tmp_path: Path) -> None:
    result = _startdemo(
        tmp_path,
        ["fastapi-default", "--package-manager", "uv", "--dry-run", "-y"],
        "demo\nAnn\nann@example.com\nd\n",
    )

    assert result.exit_code == 0, result.output
    assert TITLE not in flat(result.output)


def test_failed_install_prints_no_panel(setup: Setup, tmp_path: Path) -> None:
    """A failed installation rolls the run back: nothing to take next steps on."""
    # given
    from fastapi_fastkit.core.exceptions import BackendExceptions

    with patch(
        f"{SCAFFOLDER}.install_dependencies_with_manager",
        side_effect=BackendExceptions("Failed to install dependencies: boom"),
    ):
        # when
        result = run_init(
            tmp_path, ["-y", "--project-name", "demo", "--package-manager", "uv"]
        )

    # then
    assert result.exit_code == 1
    assert TITLE not in flat(result.output)
    assert not (tmp_path / "demo").exists()


def test_a_result_without_generation_reports_nothing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from fastapi_fastkit.backend.scaffolder import ScaffoldResult
    from fastapi_fastkit.commands.common import report_next_steps

    report_next_steps(ScaffoldResult(project_dir="p", template="t", app_module="m"))

    assert capsys.readouterr().out == ""
