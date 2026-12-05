# NOTE: For panel outputs, assertions may not work properly due to ANSI output issues even when output strings are identical.
# --------------------------------------------------------------------------
# Testcases of base CLI operations.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.utils.platform import venv_python


class TestCLI:
    def setup_method(self) -> None:
        self.runner = CliRunner()
        self.current_workspace = os.getcwd()

    def teardown_method(self, console: Any) -> None:
        os.chdir(self.current_workspace)

    def test_echo(self) -> None:
        # given

        # when
        result = self.runner.invoke(fastkit_cli, ["echo"])

        # then
        assert "About FastAPI-fastkit" in result.output
        assert "⚡️ FastAPI fastkit - fastest FastAPI initializer. ⚡️" in result.output
        assert "Deploy FastAPI app foundation instantly at your local!" in result.output
        assert "Project Maintainer : bnbong(JunHyeok Lee)" in result.output
        assert "Github : https://github.com/bnbong/FastAPI-fastkit" in result.output

    def test_startdemo(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default"],
            input="\n".join(
                [
                    "test-project",
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )

        # then
        project_path = Path(temp_dir) / "test-project"
        assert project_path.exists() and project_path.is_dir()
        assert "Success" in result.output
        # The real install is what creates the virtual environment.
        assert (project_path / ".venv").is_dir()

        # Check core module files. Templates are pyproject-first: metadata
        # lives in pyproject.toml, not a setup.py shim.
        expected_files = {
            "main": ["src/main.py", "main.py"],
            "pyproject": ["pyproject.toml"],
            "config": {
                "files": ["settings.py", "config.py"],
                "paths": ["src/core", "src", ""],
            },
        }

        found_files = {"main": False, "pyproject": False, "config": False}

        # Check main.py
        for main_path in expected_files["main"]:
            file_path = project_path / main_path
            if file_path.exists() and file_path.is_file():
                found_files["main"] = True
                break

        # Check pyproject.toml carries the injected metadata
        for pyproject_path in expected_files["pyproject"]:
            file_path = project_path / pyproject_path
            if file_path.exists() and file_path.is_file():
                found_files["pyproject"] = True
                with open(file_path, "r") as f:
                    content = f.read()
                    assert "test-project" in content
                    assert "bnbong" in content
                    assert "bbbong9@gmail.com" in content
                break

        # No template may reintroduce a setup.py shim.
        assert not (project_path / "setup.py").exists()

        # Check config files
        for config_path in expected_files["config"]["paths"]:  # type: ignore
            for config_file in expected_files["config"]["files"]:  # type: ignore
                file_path = project_path / config_path / config_file
                if file_path.exists() and file_path.is_file():
                    found_files["config"] = True
                    break
            if found_files["config"]:
                break

        assert all(found_files.values()), "Not all core module files were found"

    def test_startdemo_invalid_template(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "invalid-template"],
            input="\n".join(
                [
                    "test-project",
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )

        # then
        assert result.exit_code == 1
        assert isinstance(result.exception, SystemExit)
        assert "does not exist" in result.output

    def test_startdemo_cancel_confirmation(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default"],
            input="\n".join(
                [
                    "test-project-cancel",
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "N",
                ]
            ),
        )

        # then
        # Declining the confirmation is a cancel, not a failure: exit status 0
        assert result.exit_code == 0
        assert "Project creation aborted!" in result.output

    def test_startdemo_backend_error(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)

        # Test with invalid template to simulate backend error
        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "non-existent-template"],
            input="\n".join(
                [
                    "test-startdemo-error",
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )

        # then
        assert result.exit_code == 1
        assert "does not exist" in result.output

    def test_delete_demoproject(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-project-delete"
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default", "--no-venv"],
            input="\n".join(
                [
                    project_name,
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir()
        assert "Success" in result.output

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["deleteproject", project_name],
            input="Y",
        )

        # then
        assert "Success" in result.output
        assert not project_path.exists()

    def test_delete_demoproject_cancel(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-project-delete-cancel"
        self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default", "--no-venv"],
            input="\n".join(
                [
                    project_name,
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir()

        # when
        self.runner.invoke(
            fastkit_cli,
            ["deleteproject", project_name],
            input="N",
        )

        # then
        assert project_path.exists()  # Should still exist

    def test_delete_demoproject_nonexistent(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "nonexistent-project"

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["deleteproject", project_name],
            input="Y",
        )

        # then
        assert result.exit_code == 1
        assert "does not exist" in result.output

    def test_list_templates(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(fastkit_cli, ["list-templates"])

        # then
        assert "Available Templates" in result.output
        assert "fastapi-default" in result.output
        assert "fastapi-sqlmodel" in result.output
        for removed in ("fastapi-async-crud", "fastapi-dockerized", "fastapi-psql-orm"):
            assert removed not in result.output

    @patch("fastapi_fastkit.backend.package_managers.uv_manager.UvManager.is_available")
    @patch("subprocess.run")
    def test_init_hello(
        self,
        mock_subprocess: MagicMock,
        mock_uv_available: MagicMock,
        temp_dir: str,
        terminal: None,
    ) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-hello"
        author = "test-author"
        author_email = "test@example.com"
        description = "A hello FastAPI project"

        # Mock package manager as available and subprocess calls
        mock_uv_available.return_value = True
        mock_subprocess.side_effect = _venv_creating_run(Path(temp_dir) / project_name)

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["init"],
            input="\n".join(
                [
                    project_name,
                    "",  # level: hello (default)
                    "y",  # customise package manager and project details
                    "",  # package manager: uv (default)
                    author,
                    author_email,
                    description,
                    "",  # new folder
                    "",  # create the project
                ]
            )
            + "\n",
        )

        # then
        assert result.exit_code == 0, result.output
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir()
        assert "Success" in result.output

        # Metadata is injected into pyproject.toml (pyproject-first templates).
        pyproject = project_path / "pyproject.toml"
        assert pyproject.exists()
        pyproject_content = pyproject.read_text(encoding="utf-8")
        assert project_name in pyproject_content
        assert author in pyproject_content
        assert author_email in pyproject_content
        assert description in pyproject_content
        assert "fastapi" in pyproject_content
        assert "uvicorn" in pyproject_content
        assert "sqlalchemy" not in pyproject_content

        venv_path = project_path / ".venv"
        assert venv_path.exists() and venv_path.is_dir()

        # venv creation + dependency installation (mocked)
        assert mock_subprocess.call_count >= 2

    @patch("fastapi_fastkit.backend.package_managers.uv_manager.UvManager.is_available")
    @patch("subprocess.run")
    def test_init_production(
        self,
        mock_subprocess: MagicMock,
        mock_uv_available: MagicMock,
        temp_dir: str,
        terminal: None,
    ) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-production"
        mock_uv_available.return_value = True
        mock_subprocess.side_effect = _venv_creating_run(Path(temp_dir) / project_name)

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["init", "--level", "production", "--author", "test-author"],
            input="\n".join(
                [
                    project_name,
                    "",  # database: PostgreSQL (the level's default)
                    "n",  # customise features
                    "",  # create the project
                ]
            )
            + "\n",
        )

        # then
        assert result.exit_code == 0, result.output
        project_path = Path(temp_dir) / project_name
        pyproject_content = (project_path / "pyproject.toml").read_text(
            encoding="utf-8"
        )
        assert project_name in pyproject_content
        assert "test-author" in pyproject_content
        assert "fastapi" in pyproject_content
        assert "sqlalchemy" in pyproject_content
        assert "alembic" in pyproject_content
        assert (project_path / ".venv").is_dir()
        assert mock_subprocess.call_count >= 2

    def test_init_cancel_confirmation(self, temp_dir: str, terminal: None) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-cancel"

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["init"],
            input="\n".join([project_name, "", "n", "n"]),
        )

        # then
        assert result.exit_code == 0
        assert "Project creation aborted!" in result.output
        project_path = Path(temp_dir) / project_name
        assert not project_path.exists()

    def test_init_backend_error(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)

        # Test with existing project to simulate backend error scenario
        project_name = "test-backend-error"
        project_path = Path(temp_dir) / project_name
        project_path.mkdir()

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["init", "--project-name", project_name, "--no-venv"],
        )

        # then
        # CLI refuses to overwrite and reports the failure in its exit status
        assert result.exit_code == 1
        assert "already exists" in result.output

    def test_init_existing_project(self, temp_dir: str, terminal: None) -> None:
        # given: in a terminal, an existing name is refused and asked again
        os.chdir(temp_dir)
        project_name = "test-existing"
        project_path = Path(temp_dir) / project_name
        project_path.mkdir()

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["init", "--no-venv"],
            input="\n".join([project_name, "test-fresh", "", "n", "n"]),
        )

        # then
        assert result.exit_code == 0, result.output
        assert "already exists" in result.output
        assert list(project_path.iterdir()) == []
        assert not (Path(temp_dir) / "test-fresh").exists()

    def test_is_fastkit_project_function(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-project-isfastkit"
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default", "--no-venv"],
            input="\n".join(
                [
                    project_name,
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir()
        assert "Success" in result.output

        # when & then
        # Test the is_fastkit_project function directly since no CLI command exists
        from fastapi_fastkit.utils.main import is_fastkit_project

        assert is_fastkit_project(str(project_path)) is True

    def test_is_fastkit_project_function_not_fastkit(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_path = Path(temp_dir) / "regular-project"
        project_path.mkdir()

        # when & then
        # Test the is_fastkit_project function directly since no CLI command exists
        from fastapi_fastkit.utils.main import is_fastkit_project

        assert is_fastkit_project(str(project_path)) is False

    def test_runserver_command(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-project-runserver"
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default", "--no-venv"],
            input="\n".join(
                [
                    project_name,
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir()
        assert "Success" in result.output

        # A fake virtual environment: what runserver needs is a .venv with an
        # interpreter in it (test_startdemo covers the real install).
        venv_path = project_path / ".venv"
        interpreter = Path(venv_python(venv_path))
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text("")

        os.chdir(project_path)

        # when
        with patch("fastapi_fastkit.cli.subprocess.run") as mock_run:
            mock_run.return_value.returncode = 0
            result = self.runner.invoke(fastkit_cli, ["runserver"])

        # then
        if result.exit_code != 0:
            print(f"Command output: {result.output}")
            print(f"Exception: {result.exception}")
            print(f"Virtual environment path: {venv_path}")
        assert result.exit_code == 0, f"runserver failed with output: {result.output}"
        assert mock_run.called
        assert mock_run.call_args[0][0][0] == str(interpreter)

    def test_runserver_no_venv_project(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_path = Path(temp_dir) / "regular-project2"
        project_path.mkdir()
        os.chdir(project_path)

        # when
        # Answer 'N' to "Do you want to continue with system Python?"
        result = self.runner.invoke(fastkit_cli, ["runserver"], input="N")

        # then
        # CLI returns 0 even when user declines to continue (just returns)
        assert result.exit_code == 0
        assert "Virtual environment not found" in result.output

    def test_derive_app_module_handles_all_supported_layouts(self) -> None:
        """Regression: nested layouts like src/app/main.py must map correctly.

        ``runserver`` previously mapped any ``src/`` main file to
        ``src.main:app``, which silently mis-targeted the
        ``fastapi-domain-starter`` layout (``src/app/main.py``).
        """
        from fastapi_fastkit.cli import _derive_app_module

        proj = "/proj"
        assert _derive_app_module(proj, os.path.join(proj, "main.py")) == "main:app"
        assert (
            _derive_app_module(proj, os.path.join(proj, "src", "main.py"))
            == "src.main:app"
        )
        assert (
            _derive_app_module(proj, os.path.join(proj, "src", "app", "main.py"))
            == "src.app.main:app"
        )

    def test_addroute_command(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-project-addroute"
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default", "--no-venv"],
            input="\n".join(
                [
                    project_name,
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir()
        assert "Success" in result.output

        # when
        # addroute command requires route_name and project_dir as arguments
        result = self.runner.invoke(
            fastkit_cli, ["addroute", "test_route", project_name], input="Y"
        )

        # then
        assert result.exit_code == 0
        assert "Successfully added new route" in result.output

    def test_addroute_nonexistent_project(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "nonexistent-project"

        # when
        result = self.runner.invoke(
            fastkit_cli, ["addroute", "test_route", project_name], input="Y"
        )

        # then
        assert result.exit_code == 1
        assert "does not exist" in result.output

    def test_addroute_cancel_confirmation(self, temp_dir: str) -> None:
        # given
        os.chdir(temp_dir)
        project_name = "test-project-addroute-cancel"
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default", "--no-venv"],
            input="\n".join(
                [
                    project_name,
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir()
        assert "Success" in result.output

        # when
        # addroute command requires route_name and project_dir as arguments
        result = self.runner.invoke(
            fastkit_cli, ["addroute", "test_route", project_name], input="N"
        )

        # then
        # Declining the confirmation is not an error.
        assert result.exit_code == 0
        assert "Operation cancelled!" in result.output

    def test_addroute_current_directory(self, temp_dir: str) -> None:
        """Test addroute command with current directory (.)"""
        # given
        os.chdir(temp_dir)
        project_name = "test-project-addroute-cwd"

        # First create a project
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default", "--no-venv"],
            input="\n".join(
                [
                    project_name,
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "Y",  # Create new project folder
                ]
            ),
        )
        project_path = Path(temp_dir) / project_name
        assert project_path.exists() and project_path.is_dir()
        assert "Success" in result.output

        # Change to project directory
        os.chdir(project_path)

        # when
        # addroute command with current directory (.)
        result = self.runner.invoke(fastkit_cli, ["addroute", "user", "."], input="Y")

        # then
        assert result.exit_code == 0
        assert (
            "Successfully added new route 'user' to the current project!"
            in result.output
        )

    def test_addroute_current_directory_not_fastkit_project(
        self, temp_dir: str
    ) -> None:
        """Test addroute command with current directory when it's not a fastkit project"""
        # given
        os.chdir(temp_dir)

        # when
        # addroute command with current directory (.) but no fastkit project
        result = self.runner.invoke(fastkit_cli, ["addroute", "user", "."], input="Y")

        # then
        assert result.exit_code == 1
        assert "Current directory is not a FastAPI-fastkit project." in result.output

    def test_startdemo_no_project_folder(self, tmp_path: Path) -> None:
        """Test startdemo with no project folder creation (deploy to current directory)."""
        # given
        # A directory of its own: the session-wide temp_dir already holds
        # files from other in-place deployments, which a non-interactive
        # run without --yes now refuses to overwrite.
        temp_dir = str(tmp_path)
        os.chdir(temp_dir)

        # when
        result = self.runner.invoke(
            fastkit_cli,
            ["startdemo", "fastapi-default", "--no-venv"],
            input="\n".join(
                [
                    "test-project-no-folder",
                    "bnbong",
                    "bbbong9@gmail.com",
                    "test project",
                    "uv",
                    "Y",  # Proceed with project creation
                    "N",  # Do not create new project folder
                ]
            ),
        )

        # then
        # Files should be deployed directly to temp_dir, not in a subfolder
        assert result.exit_code == 0
        assert "Success" in result.output

        # Check that main files exist directly in temp_dir
        main_py_paths = [Path(temp_dir) / "src" / "main.py", Path(temp_dir) / "main.py"]
        main_py_found = any(path.exists() for path in main_py_paths)
        assert main_py_found, "main.py should exist directly in current directory"

        # Ensure no project folder was created
        project_folder = Path(temp_dir) / "test-project-no-folder"
        assert (
            not project_folder.exists()
        ), "Project folder should not be created when user selects 'N'"

    def test_init_no_project_folder(self, tmp_path: Path, terminal: None) -> None:
        """Test init with no project folder creation (deploy to current directory)."""
        # given
        temp_dir = str(tmp_path)
        os.chdir(temp_dir)

        # Mock subprocess for venv creation
        with patch("subprocess.run") as mock_subprocess:
            mock_subprocess.side_effect = _venv_creating_run(Path(temp_dir))

            # when
            result = self.runner.invoke(
                fastkit_cli,
                ["init"],
                input="\n".join(
                    [
                        "test-project-no-folder",
                        "",  # level: hello
                        "y",  # customise
                        "",  # package manager
                        "bnbong",
                        "bbbong9@gmail.com",
                        "test project",
                        "N",  # Do not create new project folder
                        "",  # create the project
                    ]
                )
                + "\n",
            )

        # then
        # Files should be deployed directly to temp_dir, not in a subfolder
        assert result.exit_code == 0, result.output
        assert "Success" in result.output

        # Check that main files exist directly in temp_dir
        main_py_paths = [Path(temp_dir) / "src" / "main.py", Path(temp_dir) / "main.py"]
        main_py_found = any(path.exists() for path in main_py_paths)
        assert main_py_found, "main.py should exist directly in current directory"

        # Check venv was created in current directory
        venv_path = Path(temp_dir) / ".venv"
        assert (
            venv_path.exists()
        ), "Virtual environment should be created in current directory"

        # Ensure no project folder was created
        project_folder = Path(temp_dir) / "test-project-no-folder"
        assert (
            not project_folder.exists()
        ), "Project folder should not be created when user selects 'N'"


def _venv_creating_run(project_dir: Path) -> Any:
    """A ``subprocess.run`` stand-in that creates ``.venv`` when asked to."""

    def run(*args: Any, **kwargs: Any) -> MagicMock:
        if "venv" in str(args[0]):
            venv_path = project_dir / ".venv"
            venv_path.mkdir(parents=True, exist_ok=True)
            # Also create Scripts/bin directory for pip path checks
            if os.name == "nt":
                (venv_path / "Scripts").mkdir(exist_ok=True)
            else:
                (venv_path / "bin").mkdir(exist_ok=True)
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = ""
        mock_result.stderr = ""
        return mock_result

    return run
