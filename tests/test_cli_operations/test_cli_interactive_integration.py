# --------------------------------------------------------------------------
# Test cases for CLI interactive mode integration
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

    def test_init_help_mentions_architecture_preset(self, temp_dir: str) -> None:
        """``fastkit init --help`` must call out the new preset step.

        Regression guard for issue #44's "docs/help text reflect the new
        step" acceptance criterion — keeps the user-facing help in sync
        with the actual interactive flow.
        """
        # given / when
        result = self.runner.invoke(fastkit_cli, ["init", "--help"])

        # then
        assert result.exit_code == 0
        text = result.output.lower()
        assert "architecture preset" in text or "architecture" in text
        # The four canonical preset ids must all be discoverable from --help.
        for preset_id in (
            "minimal",
            "single-module",
            "classic-layered",
            "domain-starter",
        ):
            assert preset_id in text, (
                f"expected preset id {preset_id!r} in init --help output, "
                f"got:\n{result.output}"
            )

    def test_init_interactive_command_exists(self, temp_dir: str) -> None:
        """Test that init --interactive command is recognized."""
        # given
        os.chdir(temp_dir)

        # when - just test that command doesn't error on --help
        result = self.runner.invoke(fastkit_cli, ["init", "--help"])

        # then
        assert result.exit_code == 0
        assert "--interactive" in result.output

    @patch("fastapi_fastkit.backend.package_managers.uv_manager.UvManager.is_available")
    @patch("subprocess.run")
    def test_init_interactive(
        self, mock_subprocess: MagicMock, mock_uv_available: MagicMock, temp_dir: str
    ) -> None:
        """Test init --interactive with real stack selections (PostgreSQL + JWT)."""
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
            ["init", "--interactive"],
            input="\n".join(
                [
                    project_name,
                    author,
                    author_email,
                    description,
                    "",  # Architecture preset: accept default (domain-starter)
                    # Template selection removed - always Empty project
                    "1",  # Database: PostgreSQL (1st option)
                    "1",  # Authentication: JWT (1st option)
                    "1",  # Background Tasks: Celery (1st option)
                    "1",  # Caching: Redis (1st option)
                    "3",  # Monitoring: Prometheus (3rd option)
                    "1",  # Logging: structured (1st option)
                    "1",  # Testing: Basic (1st option)
                    "1",  # Migrations: Alembic (recommended for SQL)
                    "",  # Utilities: skip (CORS is built in)
                    "1,5",  # Tooling: ruff + makefile
                    "1",  # Deployment: Docker (1st option)
                    "2",  # Package manager: uv (2nd option)
                    "",  # Custom packages: skip
                    "Y",  # Proceed with project creation
                    "Y",  # Create project folder
                ]
            ),
        )

        # then
        project_path = Path(temp_dir) / project_name
        assert (
            project_path.exists() and project_path.is_dir()
        ), f"Project directory was not created. Output: {result.output}"

        # Check setup.py for project metadata
        setup_py = project_path / "setup.py"
        if setup_py.exists():
            with open(setup_py, "r") as f:
                setup_content = f.read()
                assert project_name in setup_content
                assert author in setup_content
                assert author_email in setup_content
                assert description in setup_content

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

        print("\n✅ Interactive mode created full-stack project successfully!")
        print(f"Project: {project_name}")
        print("Stack: PostgreSQL + JWT + Celery + Redis + Prometheus")
        print("Dependencies validated in pyproject.toml")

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
        # install. The domain-starter preset (the default accepted above)
        # roots the application package at ``src/app``.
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
        """When interactive init fails, the partial project folder must be removed."""
        # given
        os.chdir(temp_dir)
        project_name = "test-interactive-failure"
        mock_uv_available.return_value = True
        mock_create_venv.side_effect = RuntimeError(
            "simulated venv failure for cleanup test"
        )

        # when: reuse the same selections as the happy-path test so only the
        # patched create_venv_with_manager triggers the failure branch
        result = self.runner.invoke(
            fastkit_cli,
            ["init", "--interactive"],
            input="\n".join(
                [
                    project_name,
                    "Failure Test",
                    "failure@test.com",
                    "Triggers interactive cleanup branch",
                    "",  # Architecture preset: accept default (domain-starter)
                    "1",  # Database: PostgreSQL
                    "1",  # Authentication: JWT
                    "1",  # Background Tasks: Celery
                    "1",  # Caching: Redis
                    "3",  # Monitoring: Prometheus
                    "2",  # Logging: None (last option)
                    "1",  # Testing: Basic
                    "1",  # Migrations: Alembic (recommended for SQL)
                    "",  # Utilities: skip (CORS is built in)
                    "",  # Tooling: skip
                    "1",  # Deployment: Docker
                    "2",  # Package manager: uv
                    "",  # Custom packages: skip
                    "Y",  # Proceed
                    "Y",  # Create project folder
                ]
            ),
        )

        # then: the except block ran
        assert (
            "Error during project creation" in result.output
        ), f"Expected cleanup branch to print error. Output: {result.output}"
        assert "simulated venv failure" in result.output

        # and: the partially-created project folder was cleaned up
        project_path = Path(temp_dir) / project_name
        assert (
            not project_path.exists()
        ), "Failed interactive init must leave no partial project folder"

    # Each tuple: (preset prompt input, project name suffix,
    #              base template marker, marker file produced by the preset's
    #              base template, dynamic db config target relative path,
    #              should the dynamic main.py overlay overwrite the shipped one).
    _PRESET_LAYOUT_CASES = [
        (
            "1",
            "minimal",
            "fastapi-empty",
            "src/main.py",
            "src/config/database.py",
            True,
        ),
        (
            "2",
            "single-module",
            "fastapi-single-module",
            "src/main.py",
            "src/config/database.py",
            True,
        ),
        (
            "3",
            "classic-layered",
            "fastapi-default",
            "src/main.py",
            "src/core/database.py",
            False,
        ),
        (
            "4",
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

        # when — pick the domain-starter preset and Docker-only deployment.
        result = self.runner.invoke(
            fastkit_cli,
            ["init", "--interactive"],
            input="\n".join(
                [
                    project_name,
                    "Docker Tester",
                    "docker@test.com",
                    "Domain-starter Docker regression",
                    "4",  # Architecture preset: domain-starter
                    "6",  # Database: None (last option)
                    "5",  # Authentication: None (last option)
                    "3",  # Background Tasks: None (last option)
                    "2",  # Caching: None (last option)
                    "4",  # Monitoring: None (last option)
                    "2",  # Logging: None (last option)
                    "1",  # Testing: Basic
                    "2",  # Migrations: None (no SQL database selected)
                    "",  # Utilities: skip
                    "",  # Tooling: skip
                    "1",  # Deployment: Docker
                    "2",  # Package manager: uv
                    "",  # Custom packages: skip
                    "Y",  # Proceed
                    "Y",  # Create project folder
                ]
            ),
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
        "preset_choice,suffix,base_template_name,main_relpath,db_relpath,regenerates_main",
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
        preset_choice: str,
        suffix: str,
        base_template_name: str,
        main_relpath: str,
        db_relpath: str,
        regenerates_main: bool,
    ) -> None:
        """Each architecture preset deploys a different base template and
        writes generated database config into the preset-specific path.

        The dynamic main.py overlay only replaces the shipped main.py for
        presets that opt in (minimal, single-module); the richer presets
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
        # presets (CORS + Prometheus) so the same input string exercises
        # both code paths.
        result = self.runner.invoke(
            fastkit_cli,
            ["init", "--interactive"],
            input="\n".join(
                [
                    project_name,
                    "Layout Tester",
                    "layout@test.com",
                    f"Layout regression for {suffix}",
                    preset_choice,  # Architecture preset
                    "1",  # Database: PostgreSQL
                    "5",  # Authentication: None (last option)
                    "3",  # Background Tasks: None (last option)
                    "2",  # Caching: None (last option)
                    "3",  # Monitoring: Prometheus
                    "2",  # Logging: None (last option)
                    "1",  # Testing: Basic
                    "1",  # Migrations: Alembic (recommended for SQL)
                    "",  # Utilities: skip (CORS is built in)
                    "",  # Tooling: skip
                    "3",  # Deployment: None
                    "2",  # Package manager: uv
                    "",  # Custom packages: skip
                    "Y",  # Proceed
                    "Y",  # Create project folder
                ]
            ),
        )

        # then
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir(), (
            f"[{suffix}] project not created. exit_code={result.exit_code}\n"
            f"output:\n{result.output}"
        )

        # The confirmation summary must surface the architecture preset
        # row regardless of which preset the user picked. Issue #46
        # acceptance: "Tests fail if preset-specific output regresses in
        # key files OR DIRECTORIES" — the preset row in the summary table
        # is the single user-facing artefact that ties the choice to the
        # generated layout.
        #
        # Be careful with the slicing. The bare label "Architecture
        # Preset" appears earlier in the captured output (the prompt
        # header), and the chosen preset id + em-dash also appear LATER
        # in the captured output (e.g. inside the "Preset compatibility"
        # warning text for preserve-main presets). To isolate just the
        # summary table content, bound the section at the table title on
        # one side and at the "Total dependencies to install" line that
        # ``confirm_selections`` always prints right after the table on
        # the other.
        title_marker = "Project Configuration Summary"
        end_marker = "Total dependencies to install"
        assert title_marker in result.output, (
            f"[{suffix}] confirmation summary table missing entirely.\n"
            f"output:\n{result.output}"
        )
        assert end_marker in result.output, (
            f"[{suffix}] 'Total dependencies' marker missing — "
            f"summary table never closed.\n"
            f"output:\n{result.output}"
        )
        summary_section = result.output.split(title_marker, 1)[1].split(end_marker, 1)[
            0
        ]

        # All three summary-specific signals must appear inside the
        # bounded section: the row label, the chosen preset id, and the
        # em-dash separator from the cell's "<id> — <description>"
        # format. Neither the prompt header nor any later CLI output
        # provides all three at once.
        assert "Architecture Preset" in summary_section, (
            f"[{suffix}] summary section missing 'Architecture Preset' row.\n"
            f"summary section:\n{summary_section}"
        )
        assert suffix in summary_section, (
            f"[{suffix}] chosen preset id missing from summary section.\n"
            f"summary section:\n{summary_section}"
        )
        assert "—" in summary_section, (
            f"[{suffix}] em-dash separator missing from summary section "
            f"(expected '<id> — <description>' format).\n"
            f"summary section:\n{summary_section}"
        )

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
