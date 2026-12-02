# --------------------------------------------------------------------------
# Test cases for the guided ``fastkit init`` and the feature wiring it
# produces (the dialogue in a terminal, flags without one).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import os
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.settings import FastkitConfig


class TestCLIInteractiveMode:
    """Test cases for interactive mode CLI operations."""

    def setup_method(self) -> None:
        self.runner = CliRunner()
        self.current_workspace = os.getcwd()

    def teardown_method(self, console: Any) -> None:
        os.chdir(self.current_workspace)

    def test_list_features_command(self, temp_dir: str) -> None:
        """Test fastkit list-features command."""
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(fastkit_cli, ["list-features"])

        # then
        assert result.exit_code == 0
        # Should display feature categories
        output_lower = result.output.lower()
        assert (
            "database" in output_lower
            or "authentication" in output_lower
            or "catalog" in output_lower
        )

    def test_list_features_shows_built_in_utilities_as_built_in(
        self, temp_dir: str
    ) -> None:
        """CORS and Pagination are built in, as interactive init says.

        They are listed below the utilities table, not as rows to pick, and
        stay in the catalog so saved configs that name them still load.
        """
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(fastkit_cli, ["list-features"])

        # then
        assert result.exit_code == 0, result.output
        rows = [
            line.strip("│ ").split("│")[0].strip()
            for line in result.output.splitlines()
            if line.startswith("│")
        ]
        assert "Rate-Limiting" in rows
        assert "WebSocket" in rows
        assert "ruff" in rows
        assert "CORS" not in rows
        assert "Pagination" not in rows
        assert "Built into every project: CORS, Pagination." in result.output
        utilities = FastkitConfig().PACKAGE_CATALOG["utilities"]
        assert "CORS" in utilities and "Pagination" in utilities

    def test_init_help_mentions_levels(self, temp_dir: str) -> None:
        """``fastkit init --help`` names the levels it offers."""
        # given / when
        result = self.runner.invoke(fastkit_cli, ["init", "--help"])

        # then
        assert result.exit_code == 0
        for level_id in ("hello", "single-file", "layered", "domain", "production"):
            assert level_id in result.output, (
                f"expected level {level_id!r} in init --help output, "
                f"got:\n{result.output}"
            )

    def test_init_interactive_flag_is_hidden_but_accepted(self, temp_dir: str) -> None:
        """``--interactive`` is accepted for 1.x scripts and not advertised."""
        # given
        os.chdir(temp_dir)

        # when
        help_result = self.runner.invoke(fastkit_cli, ["init", "--help"])
        result = self.runner.invoke(
            fastkit_cli,
            ["init", "--interactive", "--project-name", "accepted", "--no-venv"],
        )

        # then
        assert "--interactive" not in help_result.output
        assert result.exit_code == 0, result.output
        assert (Path(temp_dir) / "accepted").is_dir()

    @patch("fastapi_fastkit.backend.package_managers.uv_manager.UvManager.is_available")
    @patch("subprocess.run")
    def test_init_interactive(
        self,
        mock_subprocess: MagicMock,
        mock_uv_available: MagicMock,
        temp_dir: str,
        terminal: None,
    ) -> None:
        """The guided init with customised features (PostgreSQL + JWT + ...)."""
        # given
        os.chdir(temp_dir)
        project_name = "test-interactive-fullstack"
        author = "Interactive Test"
        author_email = "interactive@test.com"
        description = "Full-stack project via interactive mode"

        # Mock package manager as available and subprocess calls
        mock_uv_available.return_value = True
        mock_subprocess.return_value.returncode = 0

        # Mock subprocess to create venv directory when called
        def mock_subprocess_side_effect(*args: Any, **kwargs: Any) -> MagicMock:
            if "venv" in str(args[0]):
                venv_path = Path(temp_dir) / project_name / ".venv"
                venv_path.mkdir(parents=True, exist_ok=True)
                # Create Scripts/bin directory for pip path checks
                if os.name == "nt":
                    (venv_path / "Scripts").mkdir(exist_ok=True)
                else:
                    (venv_path / "bin").mkdir(exist_ok=True)
            mock_result = MagicMock()
            mock_result.returncode = 0
            return mock_result

        mock_subprocess.side_effect = mock_subprocess_side_effect

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["init"],
            input="\n".join(
                [
                    project_name,
                    "4",  # Level: domain
                    "1",  # Database: PostgreSQL (1st option)
                    "y",  # Customise features
                    "1",  # Authentication: JWT (1st option)
                    "1",  # Background Tasks: Celery (1st option)
                    "1",  # Caching: Redis (1st option)
                    "3",  # Monitoring: Prometheus (3rd option)
                    "1",  # Logging: structured (1st option)
                    "1",  # Testing: Basic (1st option)
                    "1",  # Migrations: Alembic
                    "",  # Utilities: skip (CORS is built in)
                    "1,5",  # Tooling: ruff + makefile
                    "1",  # Deployment: Docker (1st option)
                    "",  # Custom packages: skip
                    "2",  # Package manager: uv (2nd option)
                    author,
                    author_email,
                    description,
                    "Y",  # Create project folder
                    "Y",  # Create the project
                ]
            )
            + "\n",
        )

        # then
        project_path = Path(temp_dir) / project_name
        assert (
            project_path.exists() and project_path.is_dir()
        ), f"Project directory was not created. Output: {result.output}"

        pyproject_text = (project_path / "pyproject.toml").read_text(encoding="utf-8")
        assert project_name in pyproject_text
        assert author in pyproject_text
        assert author_email in pyproject_text
        assert description in pyproject_text

        # Check dependency files for selected stack
        dependency_file_found = False
        deps_content = ""

        # Check pyproject.toml (for uv/poetry)
        if (project_path / "pyproject.toml").exists():
            dependency_file_found = True
            with open(project_path / "pyproject.toml", "r") as f:
                deps_content = f.read()
        # Check requirements.txt (for pip)
        elif (project_path / "requirements.txt").exists():
            dependency_file_found = True
            with open(project_path / "requirements.txt", "r") as f:
                deps_content = f.read()

        assert (
            dependency_file_found
        ), "No dependency file found (pyproject.toml or requirements.txt)"

        # Verify core dependencies
        deps_lower = deps_content.lower()
        assert "fastapi" in deps_lower, "fastapi should be in dependencies"
        assert "uvicorn" in deps_lower, "uvicorn should be in dependencies"

        # Verify selected stack dependencies based on interactive choices
        # Database: PostgreSQL
        assert (
            "psycopg2" in deps_lower
            or "asyncpg" in deps_lower
            or "sqlalchemy" in deps_lower
        ), "PostgreSQL dependencies (psycopg2/asyncpg/sqlalchemy) should be present"

        # Authentication: JWT
        assert (
            "python-jose" in deps_lower or "jose" in deps_lower or "pyjwt" in deps_lower
        ), "JWT authentication dependencies should be present"

        # Background Tasks: Celery
        assert "celery" in deps_lower, "Celery should be in dependencies"

        # Caching: Redis
        assert "redis" in deps_lower, "Redis should be in dependencies"

        # Monitoring: Prometheus
        assert (
            "prometheus" in deps_lower or "prometheus-client" in deps_lower
        ), "Prometheus monitoring dependencies should be present"

        # Testing: Basic (pytest)
        assert (
            "pytest" in deps_lower or "httpx" in deps_lower
        ), "Testing dependencies should be present"

        # Check venv was created
        venv_path = project_path / ".venv"
        assert (
            venv_path.exists() and venv_path.is_dir()
        ), "Virtual environment should be created"

        # Check Docker files were created (deployment option 1 = Docker)
        dockerfile_path = project_path / "Dockerfile"
        assert (
            dockerfile_path.exists()
        ), "Dockerfile should be created when Docker deployment is selected"

        # Verify Dockerfile content
        with open(dockerfile_path, "r") as f:
            dockerfile_content = f.read()
            assert "FROM python:" in dockerfile_content
            assert "WORKDIR /app" in dockerfile_content
            assert "uvicorn" in dockerfile_content

        # Pytest config must land in pytest.ini, not overwrite tests/conftest.py
        # (INI content in a Python module breaks the entire test suite).
        pytest_ini = project_path / "pytest.ini"
        assert pytest_ini.exists(), "Generated project should have a pytest.ini"
        ini_content = pytest_ini.read_text(encoding="utf-8")
        assert "[pytest]" in ini_content

        conftest_path = project_path / "tests" / "conftest.py"
        if conftest_path.exists():
            conftest_content = conftest_path.read_text(encoding="utf-8")
            assert (
                "[pytest]" not in conftest_content
            ), "conftest.py must remain a Python module, not INI content"

        # Every catalog selection must produce real code, not just a package
        # install. The domain level (domain-starter preset) roots the
        # application package at ``src/app``.
        for relative, marker in (
            ("src/app/worker.py", "Celery("),
            # Feature routers carry only their resource prefix; main.py
            # mounts them under settings.API_V1_PREFIX (checked below).
            ("src/app/features/tasks.py", 'APIRouter(prefix="/tasks", tags=["tasks"])'),
            ("src/app/features/cache.py", "@cache(expire=60)"),
            ("src/app/logging_config.py", "class RequestIDMiddleware"),
            ("src/app/core/database.py", "sqlalchemy"),
            ("src/app/domains/auth/router.py", '"/token",'),
            ("src/app/domains/auth/security.py", "import jwt"),
            ("alembic/env.py", "async_engine_from_config"),
            ("alembic.ini", "script_location = alembic"),
            ("scripts/migrate.sh", "alembic upgrade"),
            ("Makefile", "run:"),
        ):
            target = project_path / relative
            assert target.exists(), f"{relative} was promised but not generated"
            assert marker in target.read_text(
                encoding="utf-8"
            ), f"{relative} missing {marker!r}"

        tasks_source = (project_path / "src/app/features/tasks.py").read_text(
            encoding="utf-8"
        )
        assert "/api/v1" not in tasks_source
        main_statements = {
            ast.unparse(node)
            for node in ast.parse(
                (project_path / "src/app/main.py").read_text(encoding="utf-8")
            ).body
        }
        for statement in (
            "app.include_router(tasks_router, prefix=settings.API_V1_PREFIX)",
            "app.include_router(auth_router, prefix=settings.API_V1_PREFIX)",
            "Instrumentator().instrument(app).expose(app, tags=['monitoring'])",
        ):
            assert statement in main_statements, statement

        # ruff was selected, so its configuration belongs in pyproject.toml.
        assert "[tool.ruff]" in (project_path / "pyproject.toml").read_text(
            encoding="utf-8"
        )

        # Alembic ships on the migrations axis, so it must be installed too.
        assert "alembic" in deps_lower, "Alembic should be in dependencies"

        # Verify subprocess was called for venv and installation
        assert (
            mock_subprocess.call_count >= 2
        ), "subprocess should be called for venv creation and dependency installation"

    @patch("fastapi_fastkit.backend.scaffolder.create_venv_with_manager")
    @patch("fastapi_fastkit.backend.package_managers.uv_manager.UvManager.is_available")
    def test_init_interactive_cleans_up_on_failure(
        self,
        mock_uv_available: MagicMock,
        mock_create_venv: MagicMock,
        temp_dir: str,
    ) -> None:
        """When init fails, the partial project folder must be removed."""
        # given
        os.chdir(temp_dir)
        project_name = "test-interactive-failure"
        mock_uv_available.return_value = True
        mock_create_venv.side_effect = RuntimeError(
            "simulated venv failure for cleanup test"
        )

        # when: a rich selection, so only the patched create_venv_with_manager
        # triggers the failure branch
        result = self.runner.invoke(
            fastkit_cli,
            [
                "init",
                "--project-name",
                project_name,
                "--level",
                "domain",
                "--database",
                "PostgreSQL",
                "--feature",
                "authentication=JWT",
                "--feature",
                "async_tasks=Celery",
                "--feature",
                "caching=Redis",
                "--feature",
                "monitoring=Prometheus",
                "--feature",
                "testing=Basic",
                "--feature",
                "migrations=Alembic",
                "--feature",
                "deployment=Docker",
                "--package-manager",
                "uv",
            ],
        )

        # then: the except block ran and the exit status says so
        assert result.exit_code == 1
        assert (
            "Project creation failed" in result.output
        ), f"Expected cleanup branch to print error. Output: {result.output}"
        assert "simulated venv failure" in result.output

        # and: the partially-created project folder was cleaned up
        project_path = Path(temp_dir) / project_name
        assert (
            not project_path.exists()
        ), "Failed init must leave no partial project folder"

    # Each tuple: (level, preset id, base template, marker file produced by
    #              the preset's base template, dynamic db config target
    #              relative path, should the dynamic main.py overlay
    #              overwrite the shipped one).
    _PRESET_LAYOUT_CASES = [
        (
            "single-file",
            "single-module",
            "fastapi-single-module",
            "src/main.py",
            "src/config/database.py",
            True,
        ),
        (
            "layered",
            "classic-layered",
            "fastapi-default",
            "src/main.py",
            "src/core/database.py",
            False,
        ),
        (
            "domain",
            "domain-starter",
            "fastapi-domain-starter",
            "src/app/main.py",
            "src/app/core/database.py",
            False,
        ),
    ]

    @patch("fastapi_fastkit.cli.subprocess.run")
    @patch("fastapi_fastkit.backend.package_managers.uv_manager.UvManager.is_available")
    def test_domain_starter_dockerfile_targets_src_app_main(
        self,
        mock_uv_available: MagicMock,
        mock_subprocess: MagicMock,
        temp_dir: str,
    ) -> None:
        """Regression for Codex P1 on PR #55.

        domain-starter ships ``src/app/main.py``; the generated Dockerfile's
        ``CMD`` must target ``src.app.main:app``, not the legacy default
        ``src.main:app`` — otherwise the container fails to boot.
        """
        # given
        os.chdir(temp_dir)
        project_name = "docker-domain-starter"
        mock_uv_available.return_value = True

        def _mock_subprocess(*args: Any, **kwargs: Any) -> MagicMock:
            if args and "venv" in str(args[0]):
                venv_path = Path(temp_dir) / project_name / ".venv"
                venv_path.mkdir(parents=True, exist_ok=True)
                bin_dir = "Scripts" if os.name == "nt" else "bin"
                (venv_path / bin_dir).mkdir(exist_ok=True)
            mock_result = MagicMock()
            mock_result.returncode = 0
            return mock_result

        mock_subprocess.side_effect = _mock_subprocess

        # when — the domain level with Docker-only deployment.
        result = self.runner.invoke(
            fastkit_cli,
            [
                "init",
                "--project-name",
                project_name,
                "--level",
                "domain",
                "--feature",
                "testing=Basic",
                "--feature",
                "deployment=Docker",
                "--package-manager",
                "uv",
            ],
        )

        # then
        project_path = Path(temp_dir) / project_name
        assert project_path.exists(), (
            f"project not created. exit_code={result.exit_code}\n"
            f"output:\n{result.output}"
        )

        dockerfile = project_path / "Dockerfile"
        assert dockerfile.exists(), (
            f"Dockerfile missing despite Docker deployment selection.\n"
            f"output:\n{result.output}"
        )

        content = dockerfile.read_text(encoding="utf-8")
        assert "src.app.main:app" in content, (
            "Domain-starter Dockerfile must target src.app.main:app; "
            "the CMD currently reads:\n"
            + "\n".join(
                line for line in content.splitlines() if line.startswith("CMD ")
            )
        )
        assert '"src.main:app"' not in content, (
            "Bogus legacy default src.main:app leaked into the generated "
            "Dockerfile despite the preset override."
        )

    @pytest.mark.parametrize(
        "level,suffix,base_template_name,main_relpath,db_relpath,regenerates_main",
        _PRESET_LAYOUT_CASES,
        ids=[case[1] for case in _PRESET_LAYOUT_CASES],
    )
    @patch("fastapi_fastkit.cli.subprocess.run")
    @patch("fastapi_fastkit.backend.package_managers.uv_manager.UvManager.is_available")
    def test_init_interactive_layout_per_preset(
        self,
        mock_uv_available: MagicMock,
        mock_subprocess: MagicMock,
        temp_dir: str,
        level: str,
        suffix: str,
        base_template_name: str,
        main_relpath: str,
        db_relpath: str,
        regenerates_main: bool,
    ) -> None:
        """Each level's preset deploys a different base template and
        writes generated database config into the preset-specific path.

        The dynamic main.py overlay only replaces the shipped main.py for
        presets that opt in (single-module); the richer presets
        (classic-layered, domain-starter) preserve the template-shipped
        main.py as a sentinel that we don't clobber router-aware code.
        """
        # given
        os.chdir(temp_dir)
        project_name = f"layout-{suffix}"

        mock_uv_available.return_value = True

        def _mock_subprocess(*args: Any, **kwargs: Any) -> MagicMock:
            if args and "venv" in str(args[0]):
                venv_path = Path(temp_dir) / project_name / ".venv"
                venv_path.mkdir(parents=True, exist_ok=True)
                bin_dir = "Scripts" if os.name == "nt" else "bin"
                (venv_path / bin_dir).mkdir(exist_ok=True)
            mock_result = MagicMock()
            mock_result.returncode = 0
            return mock_result

        mock_subprocess.side_effect = _mock_subprocess

        # Pick a feature combination that triggers warnings on richer
        # presets (CORS + Prometheus) so the same flags exercise both code
        # paths.
        result = self.runner.invoke(
            fastkit_cli,
            [
                "init",
                "--project-name",
                project_name,
                "--level",
                level,
                "--database",
                "PostgreSQL",
                "--feature",
                "monitoring=Prometheus",
                "--feature",
                "testing=Basic",
                "--feature",
                "migrations=Alembic",
                "--package-manager",
                "uv",
            ],
        )

        # then
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir(), (
            f"[{suffix}] project not created. exit_code={result.exit_code}\n"
            f"output:\n{result.output}"
        )

        # The summary ties the level to the template it generates from.
        title_marker = "Project summary"
        assert title_marker in result.output, (
            f"[{suffix}] summary table missing entirely.\n" f"output:\n{result.output}"
        )
        summary_section = result.output.split(title_marker, 1)[1].split(
            "Environment", 1
        )[0]
        assert f"{level}:" in summary_section, summary_section
        assert base_template_name in summary_section, summary_section
        assert "Monitoring: Prometheus" in " ".join(summary_section.split())

        # The base template's signature file ends up in the project, which
        # is how we tell that the strategist picked the right template.
        main_py = project_path / main_relpath
        assert main_py.exists(), (
            f"[{suffix}] expected main.py at {main_relpath}; not found.\n"
            f"output:\n{result.output}"
        )

        # Database config lands at the preset-specific target path.
        db_config = project_path / db_relpath
        assert db_config.exists(), (
            f"[{suffix}] expected generated db config at {db_relpath}; "
            f"contents:\n{list(project_path.rglob('*'))}"
        )

        # Dynamic main.py marker is the FastAPI-fastkit header comment
        # that ``DynamicConfigGenerator.generate_main_py`` always emits.
        # Presence/absence is the contract: regenerated for minimal /
        # single-module, preserved for classic-layered / domain-starter.
        main_text = main_py.read_text(encoding="utf-8")
        if regenerates_main:
            assert "Generated by FastAPI-fastkit" in main_text, (
                f"[{suffix}] main.py was not regenerated by the dynamic "
                f"overlay. content head:\n{main_text[:400]}"
            )
        else:
            assert "Generated by FastAPI-fastkit" not in main_text, (
                f"[{suffix}] template-shipped main.py was overwritten by "
                f"the dynamic overlay; preserve-main contract violated. "
                f"content head:\n{main_text[:400]}"
            )

        # Nothing selected here needs manual wiring on any preset: the
        # regenerated main.py includes Prometheus itself, and preserve-main
        # presets get it spliced in at module level through the anchors
        # (CORS is already wired in their shipped main.py).
        assert "Preset compatibility" not in result.output, (
            f"[{suffix}] unexpected compatibility warning. " f"output:\n{result.output}"
        )
        module_level = [ast.unparse(node) for node in ast.parse(main_text).body]
        assert (
            "Instrumentator().instrument(app).expose(app, tags=['monitoring'])"
            in module_level
        ), (
            f"[{suffix}] Prometheus is not instrumented at module level.\n"
            f"{main_text}"
        )
        assert main_text.index("app = FastAPI(") < main_text.index("Instrumentator()")
        if not regenerates_main:
            assert "Wired generated features into" in result.output
            wired_line = next(
                line
                for line in result.output.splitlines()
                if "Wired generated features into" in line
            )
            assert "Prometheus" in wired_line and "CORS" not in wired_line
