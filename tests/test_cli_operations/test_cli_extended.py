# --------------------------------------------------------------------------
# Testcases of CLI extended operations (extended test cases).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from fastapi_fastkit.cli import fastkit_cli


class TestCLIExtended:
    """Extended test cases for CLI operations."""

    def setup_method(self) -> None:
        """Setup method for each test."""
        self.runner = CliRunner()
        self.current_workspace = os.getcwd()

    def teardown_method(self) -> None:
        """Cleanup method for each test."""
        os.chdir(self.current_workspace)

    def test_help_command(self) -> None:
        """Test help command."""
        # given & when
        result = self.runner.invoke(fastkit_cli, ["--help"])

        # then
        assert result.exit_code == 0
        assert "Commands:" in result.output or "Usage:" in result.output

    def test_version_command(self) -> None:
        """Test version command if available."""
        # given & when
        result = self.runner.invoke(fastkit_cli, ["--version"])

        # then
        # Version command might not exist, but shouldn't crash
        assert result.exit_code in [0, 2]  # 0 for success, 2 for no such option

    @patch("subprocess.run")
    @patch("fastapi_fastkit.backend.package_managers.uv_manager.UvManager.is_available")
    def test_init_layered_with_database(
        self,
        mock_uv_available: MagicMock,
        mock_subprocess: MagicMock,
        temp_dir: str,
        terminal: None,
    ) -> None:
        """Test init with a level and a database (the old stack question is gone)."""
        # given
        os.chdir(temp_dir)
        mock_uv_available.return_value = True

        # Mock subprocess.run to simulate venv creation and dependency installation
        def mock_subprocess_side_effect(*args, **kwargs) -> MagicMock:  # type: ignore
            cmd = args[0] if args else kwargs.get("args", [])
            if isinstance(cmd, list) and len(cmd) > 0:
                # Simulate venv creation by creating the directory
                if cmd[0] == "uv" and "venv" in cmd:
                    venv_path = Path(temp_dir) / "test-standard" / ".venv"
                    venv_path.mkdir(parents=True, exist_ok=True)
                    # Create bin directory for Unix-like systems
                    (venv_path / "bin").mkdir(exist_ok=True)
                    (venv_path / "Scripts").mkdir(
                        exist_ok=True
                    )  # For Windows compatibility

            return MagicMock(returncode=0, stdout="", stderr="")

        mock_subprocess.side_effect = mock_subprocess_side_effect

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["init"],
            input="\n".join(
                [
                    "test-standard",
                    "3",  # level: layered
                    "5",  # database: SQLite
                    "n",  # no customising
                    "Y",  # create the project
                ]
            )
            + "\n",
        )

        # then
        assert result.exit_code == 0, result.output
        project_path = Path(temp_dir) / "test-standard"
        assert project_path.exists()
        assert "Success" in result.output
        assert "Select stack" not in result.output
        pyproject = (project_path / "pyproject.toml").read_text(encoding="utf-8")
        assert "aiosqlite" in pyproject

        # Verify that subprocess.run was called for venv and dependency operations
        assert mock_subprocess.call_count >= 2

    def test_addroute_command(self, temp_dir: str) -> None:
        """Test addroute command behavior."""
        # given
        os.chdir(temp_dir)
        project_name = "test-project"
        route_name = "users"

        # Create a dummy project directory with fastkit structure
        project_path = Path(temp_dir) / project_name
        project_path.mkdir(exist_ok=True)

        # Create setup.py to make it a valid fastkit project
        setup_py = project_path / "setup.py"
        setup_py.write_text("""
from setuptools import setup, find_packages

setup(
    name="test-project",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "fastapi>=0.100.0",
        "uvicorn[standard]>=0.23.0",
    ],
    description="Created with FastAPI-fastkit",
    author="Test Author",
    author_email="test@example.com",
)
""")

        # when
        result = self.runner.invoke(
            fastkit_cli, ["addroute", route_name, project_name], input="Y"
        )

        # then
        # The project has no src/ package: the command refuses with one plain
        # error line (no traceback) and writes nothing.
        assert result.exit_code == 1
        output = " ".join(result.output.split())
        assert "Error during route addition" in output
        assert "Source" in output
        assert "Traceback" not in result.output
        assert sorted(p.name for p in project_path.iterdir()) == ["setup.py"]

    def test_addroute_command_cancel(self, temp_dir: str) -> None:
        """Test addroute command with cancellation."""
        # given
        os.chdir(temp_dir)
        project_name = "test-project"
        route_name = "users"

        # Create a minimal fastkit project with an entrypoint
        project_path = Path(temp_dir) / "test-project-cancel"
        (project_path / "src").mkdir(parents=True, exist_ok=True)
        (project_path / "src" / "main.py").write_text(
            "from fastapi import FastAPI\n\napp = FastAPI()\n", encoding="utf-8"
        )
        (project_path / "setup.py").write_text(
            "from setuptools import setup\n"
            "setup(description='Created with FastAPI-fastkit')\n",
            encoding="utf-8",
        )

        # when
        result = self.runner.invoke(
            fastkit_cli, ["addroute", route_name, project_path.name], input="N"
        )

        # then
        assert "Operation cancelled" in result.output or "Aborted" in result.output
        assert not (project_path / "src" / "api").exists()

    def test_startdemo_with_different_templates(self, temp_dir: str) -> None:
        """Test startdemo with different template types."""
        # given
        os.chdir(temp_dir)

        templates_to_test = [
            "fastapi-default",
            "fastapi-custom-response",
            "fastapi-sqlmodel",
        ]

        for template in templates_to_test:
            # Create a subdirectory for each template test
            template_test_dir = Path(temp_dir) / f"test_{template}"
            template_test_dir.mkdir(exist_ok=True)
            os.chdir(template_test_dir)

            # when
            result = self.runner.invoke(
                fastkit_cli,
                ["startdemo", template],
                input="\n".join(
                    [
                        f"test-{template}",
                        "Test Author",
                        "test@example.com",
                        f"Test project for {template}",
                        "Y",  # Proceed with project creation
                        "Y",  # Create new project folder
                    ]
                ),
            )

            # then
            # Should not crash, even if template doesn't exist
            assert result.exit_code in [0, 1]

            # Return to temp_dir for next iteration
            os.chdir(temp_dir)

    def test_runserver_command(self, temp_dir: str) -> None:
        """Test runserver command."""
        # given
        os.chdir(temp_dir)

        # Create a minimal project structure
        src_dir = Path(temp_dir) / "src"
        src_dir.mkdir(exist_ok=True)
        main_py = src_dir / "main.py"
        main_py.write_text("""
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def read_root():
    return {"Hello": "World"}
""")

        # when
        with patch("subprocess.Popen") as mock_popen:
            mock_process = MagicMock()
            mock_popen.return_value = mock_process

            result = self.runner.invoke(fastkit_cli, ["runserver"])

            # then
            # Should attempt to run the server
            assert result.exit_code in [0, 1]

    def test_deleteproject_nonexistent(self, temp_dir: str) -> None:
        """Test deleteproject with non-existent project."""
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(
            fastkit_cli, ["deleteproject", "nonexistent-project"], input="Y"
        )

        # then
        assert (
            "not found" in result.output.lower()
            or "does not exist" in result.output.lower()
        )

    def test_list_templates_detailed(self, temp_dir: str) -> None:
        """Test list-templates command in detail."""
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(fastkit_cli, ["list-templates"])

        # then
        assert result.exit_code == 0
        assert "Available Templates" in result.output

        # Should list common templates
        expected_templates = [
            "fastapi-default",
            "fastapi-empty",
            "fastapi-custom-response",
            "fastapi-sqlmodel",
            "fastapi-domain-starter",
        ]

        # At least some templates should be listed
        template_found = any(
            template in result.output for template in expected_templates
        )
        assert template_found

    def test_startdemo_invalid_template(self, temp_dir: str) -> None:
        """Test startdemo with invalid template name."""
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "invalid-template-name"],
            input="\n".join(
                [
                    "test-project",
                    "Test Author",
                    "test@example.com",
                    "Test description",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )

        # then
        # Refused: an unknown template is a failure, reported without a traceback
        assert result.exit_code == 1
        assert result.exception is None or isinstance(result.exception, SystemExit)

    def test_init_with_existing_directory(self, temp_dir: str) -> None:
        """Test init command when directory already exists."""
        # given
        os.chdir(temp_dir)
        project_name = "existing-project"

        # Create existing directory
        existing_dir = Path(temp_dir) / project_name
        existing_dir.mkdir()

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["init"],
            input="\n".join(
                [
                    project_name,
                    "Test Author",
                    "test@example.com",
                    "Test description",
                    "minimal",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )

        # then
        # Should handle existing directory appropriately
        assert result.exit_code in [0, 1]

    @patch("fastapi_fastkit.backend.inspector.inspect_fastapi_template")
    def test_inspect_command_if_exists(
        self, mock_inspect: MagicMock, temp_dir: str
    ) -> None:
        """Test inspect command if it exists in CLI."""
        # given
        os.chdir(temp_dir)
        mock_inspect.return_value = {"is_valid": True, "errors": [], "warnings": []}

        # Create a dummy template directory
        template_dir = Path(temp_dir) / "test-template"
        template_dir.mkdir()

        # when
        # Try to run inspect command (might not exist)
        result = self.runner.invoke(fastkit_cli, ["inspect", str(template_dir)])

        # then
        # Should either work or fail gracefully
        assert result.exit_code in [0, 1, 2]  # 2 for command not found

    def test_echo_command_output_format(self) -> None:
        """Test echo command output format in detail."""
        # given & when
        result = self.runner.invoke(fastkit_cli, ["echo"])

        # then
        assert result.exit_code == 0

        # Check for basic content that should be in echo output
        expected_content = ["FastAPI-fastkit", "bnbong", "github.com"]

        for content in expected_content:
            assert content.lower() in result.output.lower()


class TestCleanupFailedProject:
    """Regression tests for the init error-cleanup helper.

    The original code called ``shutil.rmtree(project_dir, ignore_errors=True)`` on
    failure, which could wipe the entire user workspace when the project was
    deployed in-place (create_project_folder=False).
    """

    def test_in_place_init_failure_does_not_delete_workspace(
        self, temp_dir: str
    ) -> None:
        """If the init was in-place, the workspace must not be removed."""
        from fastapi_fastkit.cli import _cleanup_failed_project

        # given: simulate an in-place deploy where project_dir == USER_WORKSPACE
        workspace = Path(temp_dir)
        sibling_file = workspace / "unrelated_user_file.txt"
        sibling_file.write_text("precious user data")

        # when
        _cleanup_failed_project(
            project_dir=str(workspace),
            user_workspace=str(workspace),
            create_project_folder=False,
        )

        # then
        assert workspace.exists()
        assert sibling_file.exists()
        assert sibling_file.read_text(encoding="utf-8") == "precious user data"

    def test_folder_init_failure_deletes_only_project_folder(
        self, temp_dir: str
    ) -> None:
        """Folder-mode failures should remove the project folder but nothing else."""
        from fastapi_fastkit.cli import _cleanup_failed_project

        # given
        workspace = Path(temp_dir)
        sibling_file = workspace / "unrelated_user_file.txt"
        sibling_file.write_text("precious user data")

        project_dir = workspace / "new-project"
        project_dir.mkdir()
        (project_dir / "marker.txt").write_text("partial project artifact")

        # when
        _cleanup_failed_project(
            project_dir=str(project_dir),
            user_workspace=str(workspace),
            create_project_folder=True,
        )

        # then
        assert not project_dir.exists()
        assert workspace.exists()
        assert sibling_file.exists()

    def test_cleanup_refuses_to_delete_workspace_even_with_create_flag(
        self, temp_dir: str
    ) -> None:
        """Defensive check: identical project_dir == user_workspace is never removed."""
        from fastapi_fastkit.cli import _cleanup_failed_project

        # given
        workspace = Path(temp_dir)
        (workspace / "keepme.txt").write_text("keep")

        # when: even if called with create_project_folder=True, don't remove workspace
        _cleanup_failed_project(
            project_dir=str(workspace),
            user_workspace=str(workspace),
            create_project_folder=True,
        )

        # then
        assert workspace.exists()
        assert (workspace / "keepme.txt").exists()

    def test_cleanup_returns_when_project_dir_missing(self, temp_dir: str) -> None:
        """If the project folder was never created, cleanup must be a no-op."""
        from fastapi_fastkit.cli import _cleanup_failed_project

        # given: a path inside the workspace that does not exist
        workspace = Path(temp_dir)
        missing_project = workspace / "never-created"
        assert not missing_project.exists()

        # when / then: must not raise
        _cleanup_failed_project(
            project_dir=str(missing_project),
            user_workspace=str(workspace),
            create_project_folder=True,
        )
        _cleanup_failed_project(
            project_dir="",
            user_workspace=str(workspace),
            create_project_folder=True,
        )

        assert workspace.exists()
