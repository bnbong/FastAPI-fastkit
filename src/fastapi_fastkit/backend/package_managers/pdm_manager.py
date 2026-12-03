# --------------------------------------------------------------------------
# PDM Package Manager Implementation
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Union

from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import DEFAULT_REQUIRES_PYTHON, settings
from fastapi_fastkit.utils.logging import debug_log, get_logger
from fastapi_fastkit.utils.output import print_success
from fastapi_fastkit.utils.platform import resolve_command
from fastapi_fastkit.utils.textio import write_generated_text

from .base import BasePackageManager
from .pyproject import (
    append_tool_table_to_file,
    render_dependency_array,
    render_pep621_authors,
    replace_dev_declarations,
    toml_string,
    update_pep621_pyproject,
)

logger = get_logger(__name__)

#: PDM's environment variable for its ``venv.in_project`` setting. It wins
#: over the user's global and project configuration.
PDM_IN_PROJECT_ENV_VAR = "PDM_VENV_IN_PROJECT"


def pdm_environment() -> Dict[str, str]:
    """The environment fastkit runs PDM in.

    fastkit creates and later looks for the project's ``.venv``. A user who
    set ``venv.in_project = false`` would otherwise get the environment in
    PDM's central directory, and ``pdm install`` would then fail to find it.
    The override applies to fastkit's own PDM commands only; the user's
    configuration is not changed. ``pdm install`` records the interpreter
    in ``.pdm-python``, so later PDM commands use ``.venv`` as well.
    """
    return {**os.environ, PDM_IN_PROJECT_ENV_VAR: "true"}


def _pdm_pyproject(
    dependencies: List[str],
    project_name: str,
    description: str,
    author: str,
    author_email: str,
) -> str:
    """Render a standalone pyproject.toml for a PDM project.

    Empty author fields are left out, and so is ``authors`` when both are
    empty: build backends reject an author entry without name and email.
    """
    authors = render_pep621_authors(author, author_email)
    return f"""[project]
name = {toml_string(project_name)}
version = "0.1.0"
description = {toml_string(description)}
{authors}dependencies = {render_dependency_array(dependencies)}
requires-python = {toml_string(DEFAULT_REQUIRES_PYTHON)}
readme = "README.md"
license = {{text = "MIT"}}

[build-system]
requires = ["pdm-backend"]
build-backend = "pdm.backend"

[tool.hatch.build.targets.wheel]
packages = ["src"]

[tool.pdm]
"""


def prepare_template_pyproject(project_dir: Union[str, Path]) -> bool:
    """Keep PDM from installing a template that has nothing to install.

    A template pyproject.toml without ``[build-system]`` (``fastapi-hello``:
    one ``main.py``, no package) gets ``distribution = false`` under
    ``[tool.pdm]``, so ``pdm install`` installs the dependencies only instead
    of building the project with setuptools' fallback (an ``.egg-info``
    folder and packaging warnings). Templates that declare a build backend,
    and files that already define ``[tool.pdm]`` itself, are left alone; a
    file with only sub-tables (``[tool.pdm.scripts]``, ...) gets the
    ``[tool.pdm]`` table inserted before them. No tool is run.

    :param project_dir: Project root
    :return: Whether the file was changed
    :raises OSError: if the file cannot be read or written
    :raises UnicodeDecodeError: if the file is not UTF-8
    """
    return append_tool_table_to_file(
        Path(project_dir) / "pyproject.toml",
        "pdm",
        ["distribution = false"],
        only_without_build_system=True,
    )


class PdmManager(BasePackageManager):
    """PDM package manager implementation."""

    def is_available(self) -> bool:
        """Check if PDM is available on the system."""
        return self._check_command_available(["pdm", "--version"])

    def get_dependency_file_name(self) -> str:
        """Get the dependency file name for PDM."""
        return "pyproject.toml"

    def create_virtual_environment(self) -> str:
        """
        Create a virtual environment using PDM.

        :return: Path to the virtual environment
        :raises: BackendExceptions if virtual environment creation fails
        """
        venv_path = str(self.project_dir / ".venv")

        # Without ``--name`` and with venv.in_project forced on, PDM creates
        # the in-project ``.venv`` that ``pdm install`` then uses; ``--name``
        # would create a named environment under PDM's central venv location.
        self._run_checked(
            ["pdm", "venv", "create", sys.executable],
            status_msg="Creating virtual environment with PDM...",
            error_prefix="Failed to create venv with PDM",
            timeout=settings.get_subprocess_timeout("venv"),
            env=pdm_environment(),
        )

        debug_log(f"Virtual environment created at {venv_path}", "info")
        print_success("Virtual environment created successfully with PDM")
        return venv_path

    def install_dependencies(self, venv_path: str) -> None:
        """
        Install dependencies using PDM.

        :param venv_path: Path to the virtual environment
        :raises: BackendExceptions if dependency installation fails
        """
        venv_path = self._ensure_venv(venv_path)
        self._require_dependency_file()

        self._run_checked(
            ["pdm", "install"],
            status_msg="Installing dependencies with PDM...",
            error_prefix="Failed to install dependencies with PDM",
            timeout=settings.get_subprocess_timeout("install"),
            summarize_output=True,
            env=pdm_environment(),
        )

        debug_log("Dependencies installed successfully with PDM", "info")
        print_success("Dependencies installed successfully with PDM")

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
        Write the dependencies and metadata into pyproject.toml.

        A pyproject.toml the template already shipped is updated in place:
        only ``[project].dependencies`` is replaced (and ``requires-python``
        filled in when missing), so the template's Python floor, dependency
        groups, build backend, ``[tool.*]`` tables and fastkit marker are
        kept. Without an existing file a standalone PDM pyproject.toml is
        written.

        :param dependencies: List of dependency specifications
        :param project_name: Name of the project
        :param author: Author name
        :param author_email: Author email
        :param description: Project description
        :param dev_dependencies: Development dependencies written as
            ``[dependency-groups].dev`` (the table is created when missing)
            and to an existing ``dev`` extra (:func:`replace_dev_declarations`);
            ``None`` leaves the development declarations as they are
        """
        pyproject_path = self.get_dependency_file_path()

        def with_dev_group(content: str) -> str:
            if dev_dependencies is None:
                return content
            return replace_dev_declarations(content, dev_dependencies)

        try:
            fresh_content = with_dev_group(
                _pdm_pyproject(
                    dependencies,
                    project_name or "fastapi-project",
                    description or "A FastAPI project",
                    author,
                    author_email,
                )
            )
            self._write_pyproject(
                lambda existing: with_dev_group(
                    update_pep621_pyproject(existing, fresh_content, dependencies)
                ),
                fresh_content,
            )

            debug_log(
                f"Generated {pyproject_path} with {len(dependencies)} dependencies",
                "info",
            )

        except (OSError, UnicodeError) as e:
            debug_log(f"Error generating pyproject.toml: {e}", "error")
            raise BackendExceptions(f"Failed to generate pyproject.toml: {str(e)}")

    def add_dependency(self, dependency: str, dev: bool = False) -> None:
        """
        Add a new dependency using PDM.

        :param dependency: Dependency specification
        :param dev: Whether this is a development dependency
        """
        try:
            # Use PDM's add command to add dependency
            cmd = ["pdm", "add"]
            if dev:
                cmd.append("--dev")
            cmd.append(dependency)

            subprocess.run(
                resolve_command(cmd),
                cwd=str(self.project_dir),
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=settings.get_subprocess_timeout("install"),
                env=pdm_environment(),
            )

            debug_log(
                f"Added {'dev ' if dev else ''}dependency '{dependency}' with PDM",
                "info",
            )

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            debug_log(f"Error adding dependency with PDM: {e}", "error")
            raise BackendExceptions(f"Failed to add dependency with PDM: {str(e)}")
        except OSError as e:
            debug_log(f"System error adding dependency with PDM: {e}", "error")
            raise BackendExceptions(f"Failed to add dependency with PDM: {str(e)}")

    def initialize_project(
        self, project_name: str, author: str, author_email: str, description: str
    ) -> None:
        """
        Initialize a new PDM project with metadata.

        :param project_name: Name of the project
        :param author: Author name
        :param author_email: Author email
        :param description: Project description
        """
        try:
            # Use PDM init command for interactive setup
            subprocess.run(
                resolve_command(["pdm", "init", "--non-interactive"]),
                cwd=str(self.project_dir),
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=settings.get_subprocess_timeout(),
                env=pdm_environment(),
            )

            # Create or update pyproject.toml with provided metadata
            pyproject_path = self.get_dependency_file_path()

            pyproject_content = _pdm_pyproject(
                [], project_name, description, author, author_email
            )
            write_generated_text(pyproject_path, pyproject_content)

            debug_log(f"Initialized PDM project: {project_name}", "info")

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            debug_log(f"Error initializing PDM project: {e}", "error")
            raise BackendExceptions(f"Failed to initialize PDM project: {str(e)}")
        except (OSError, UnicodeEncodeError) as e:
            debug_log(f"Error updating project metadata: {e}", "error")
            raise BackendExceptions(f"Failed to update project metadata: {str(e)}")
