# --------------------------------------------------------------------------
# Pip Package Manager Implementation
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import sys
from typing import List, Optional, Sequence

from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import settings
from fastapi_fastkit.utils.logging import debug_log, get_logger
from fastapi_fastkit.utils.output import print_success
from fastapi_fastkit.utils.textio import (
    UNTRANSLATED,
    read_text_preserving_newlines,
    write_generated_text,
    write_text_preserving_newlines,
)

from .base import BasePackageManager
from .pyproject import sync_pyproject_dev_file
from .requirements import REQUIREMENTS_DEV_FILE, write_requirements_files

logger = get_logger(__name__)


class PipManager(BasePackageManager):
    """Pip package manager implementation."""

    def is_available(self) -> bool:
        """Check if a pip-managed virtual environment can be set up.

        The project's venv is created with ``python -m venv``, which installs
        pip into it through ``ensurepip``, and dependencies are installed with
        that venv's own pip. pip does not have to be installed next to fastkit
        itself (a ``uv tool install`` / pipx environment usually has none),
        so either a usable host pip or ``venv`` + ``ensurepip`` is enough.
        Without this, an explicit ``--package-manager pip`` silently fell back
        to uv whenever fastkit's interpreter lacked pip.
        """
        if self._check_command_available([sys.executable, "-m", "pip", "--version"]):
            return True
        return self._check_command_available(
            [sys.executable, "-c", "import ensurepip, venv"]
        )

    def get_dependency_file_name(self) -> str:
        """Get the dependency file name for pip."""
        return "requirements.txt"

    def create_virtual_environment(self) -> str:
        """
        Create a Python virtual environment using venv module.

        :return: Path to the virtual environment
        :raises: BackendExceptions if virtual environment creation fails
        """
        venv_path = str(self.project_dir / ".venv")

        self._run_checked(
            [sys.executable, "-m", "venv", venv_path],
            status_msg="Creating virtual environment...",
            error_prefix="Failed to create venv",
            timeout=settings.get_subprocess_timeout("venv"),
        )

        debug_log(f"Virtual environment created at {venv_path}", "info")
        print_success("Virtual environment created successfully")
        return venv_path

    def install_dependencies(self, venv_path: str, upgrade_pip: bool = False) -> None:
        """
        Install dependencies using pip in the virtual environment.

        :param venv_path: Path to the virtual environment
        :param upgrade_pip: Upgrade pip inside the venv before installing
        :raises: BackendExceptions if dependency installation fails
        """
        venv_path = self._ensure_venv(venv_path)
        requirements_path = self._require_dependency_file("Requirements file not found")
        # requirements-dev.txt pulls in requirements.txt and adds the
        # development tools, as uv / PDM / Poetry install the dev group.
        dev_requirements_path = self.project_dir / REQUIREMENTS_DEV_FILE
        if dev_requirements_path.is_file():
            requirements_path = dev_requirements_path

        pip_path = self.get_executable_path("pip", venv_path)

        if upgrade_pip:
            self._run_checked(
                [pip_path, "install", "--upgrade", "pip"],
                status_msg="Upgrading pip...",
                error_prefix="Failed to upgrade pip",
                timeout=settings.get_subprocess_timeout("install"),
            )

        self._run_checked(
            [pip_path, "install", "-r", str(requirements_path.name)],
            status_msg="Installing dependencies...",
            error_prefix="Failed to install dependencies",
            timeout=settings.get_subprocess_timeout("install"),
            summarize_output=True,
        )

        debug_log("Dependencies installed successfully", "info")
        print_success("Dependencies installed successfully")

    def generate_dependency_file(
        self,
        dependencies: List[str],
        project_name: str = "",
        author: str = "",
        author_email: str = "",
        description: str = "",
        *,
        dev_dependencies: Optional[Sequence[str]] = None,
    ) -> None:
        """
        Generate a requirements.txt file with the given dependencies.

        With ``dev_dependencies`` a ``requirements-dev.txt`` is written next
        to it (``-r requirements.txt`` plus the development dependencies), and
        the dev declarations a project ``pyproject.toml`` already has are set
        to the same list (:func:`sync_pyproject_dev_file`).

        :param dependencies: List of runtime dependency specifications
        :param project_name: Name of the project (not used for pip)
        :param author: Author name (not used for pip)
        :param author_email: Author email (not used for pip)
        :param description: Project description (not used for pip)
        :param dev_dependencies: Development dependencies for
            ``requirements-dev.txt``; ``None`` writes requirements.txt only
        """
        if dev_dependencies is not None:
            write_requirements_files(
                self.project_dir, dependencies, list(dev_dependencies)
            )
            sync_pyproject_dev_file(self.project_dir, dev_dependencies)
            return

        requirements_path = self.get_dependency_file_path()

        try:
            write_generated_text(
                requirements_path, "".join(f"{dep}\n" for dep in dependencies)
            )

            debug_log(
                f"Generated {requirements_path} with {len(dependencies)} dependencies",
                "info",
            )

        except (OSError, UnicodeEncodeError) as e:
            debug_log(f"Error generating requirements.txt: {e}", "error")
            raise BackendExceptions(f"Failed to generate requirements.txt: {str(e)}")

    def add_dependency(self, dependency: str, dev: bool = False) -> None:
        """
        Add a new dependency to requirements.txt.

        Note: pip doesn't have built-in support for dev dependencies,
        so we'll add them to the main requirements.txt file.

        :param dependency: Dependency specification
        :param dev: Whether this is a development dependency (ignored for pip)
        """
        requirements_path = self.get_dependency_file_path()

        try:
            # Read existing dependencies, remembering the file's own line
            # endings so the rewrite keeps them.
            existing_deps = []
            newline = UNTRANSLATED
            if requirements_path.exists():
                content, newline = read_text_preserving_newlines(requirements_path)
                existing_deps = [
                    line.strip() for line in content.splitlines() if line.strip()
                ]

            # Add new dependency if not already present
            if dependency not in existing_deps:
                existing_deps.append(dependency)

                write_text_preserving_newlines(
                    requirements_path,
                    "".join(f"{dep}\n" for dep in existing_deps),
                    newline,
                )

                debug_log(
                    f"Added dependency '{dependency}' to requirements.txt", "info"
                )
            else:
                debug_log(
                    f"Dependency '{dependency}' already exists in requirements.txt",
                    "info",
                )

        except (OSError, UnicodeEncodeError, UnicodeDecodeError) as e:
            debug_log(f"Error adding dependency: {e}", "error")
            raise BackendExceptions(f"Failed to add dependency: {str(e)}")
