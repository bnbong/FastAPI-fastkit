# --------------------------------------------------------------------------
# Poetry Package Manager Implementation
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import subprocess
from typing import Any, Dict, List, Optional, Tuple

from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import DEFAULT_POETRY_PYTHON, settings
from fastapi_fastkit.utils.logging import debug_log, get_logger
from fastapi_fastkit.utils.main import console, handle_exception, print_success
from fastapi_fastkit.utils.platform import resolve_command
from fastapi_fastkit.utils.textio import write_generated_text

from .base import BasePackageManager
from .pyproject import (
    declared_requires_python,
    merge_pyproject_tables,
    parse_toml,
    toml_string,
    toml_string_array,
)

logger = get_logger(__name__)

#: Tables whose whole content (sub-tables included) the manager rewrites.
_POETRY_DEPENDENCY_TABLES = (
    "tool.poetry.dependencies",
    "tool.poetry.group.dev.dependencies",
)

# PEP 440 version specifier operators, longest-match first so "===" beats "==".
_PEP440_OPERATORS = ("===", "==", "!=", "<=", ">=", "~=", "<", ">")


def _parse_pip_requirement(
    requirement: str,
) -> Tuple[str, List[str], str, str]:
    """Parse a pip/PEP 508 requirement string.

    Returns ``(name, extras, version_spec, marker)`` where ``version_spec``
    includes the operator (e.g. ``">=1.2.3"``) or is empty when unspecified,
    and ``marker`` is the environment marker without the leading semicolon.
    """
    req = requirement.strip()

    marker = ""
    if ";" in req:
        req, marker = req.split(";", 1)
        req = req.strip()
        marker = marker.strip()

    version_spec = ""
    split_at = len(req)
    for op in _PEP440_OPERATORS:
        idx = req.find(op)
        if idx != -1 and idx < split_at:
            split_at = idx
    if split_at < len(req):
        version_spec = req[split_at:].strip()
        req = req[:split_at].strip()

    extras: List[str] = []
    if "[" in req and req.endswith("]"):
        bare_name, _, extras_part = req.partition("[")
        extras = [
            extra.strip() for extra in extras_part[:-1].split(",") if extra.strip()
        ]
        req = bare_name.strip()

    return req, extras, version_spec, marker


def _poetry_dependency_line(requirement: str) -> str:
    """Render one pip requirement as a Poetry dependency line ("" to skip)."""
    name_part, extras, version_spec, marker = _parse_pip_requirement(requirement)
    if not name_part:
        return ""

    if not version_spec:
        version_str = "*"
    elif version_spec.startswith("=="):
        # Poetry treats a bare version as a pin; keep the old formatting to
        # avoid churn in generated files.
        version_str = version_spec[2:].strip()
    else:
        version_str = version_spec

    if extras or marker:
        parts = [f"version = {toml_string(version_str)}"]
        if extras:
            parts.append(f"extras = {toml_string_array(extras)}")
        if marker:
            parts.append(f"markers = {toml_string(marker)}")
        return f"{name_part} = {{{', '.join(parts)}}}\n"
    return f"{name_part} = {toml_string(version_str)}\n"


def _dev_dependency_group(data: Dict[str, Any]) -> List[str]:
    """The string entries of a parsed pyproject's ``[dependency-groups].dev``."""
    groups = data.get("dependency-groups")
    if not isinstance(groups, dict):
        return []
    dev = groups.get("dev")
    if not isinstance(dev, list):
        return []
    return [entry for entry in dev if isinstance(entry, str)]


def _poetry_tables(
    dependencies: List[str],
    dev_dependencies: List[str],
    python: str,
    project_name: str,
    description: str,
    author: str,
    author_email: str,
) -> str:
    """Render the tables Poetry owns: ``[tool.poetry*]`` and ``[build-system]``.

    Each requirement is parsed as PEP 508 so non-``==`` specifiers (``>=``,
    ``~=``, ...), extras and environment markers all round-trip to valid
    TOML.
    """
    deps_section = "".join(_poetry_dependency_line(dep) for dep in dependencies)
    dev_section = "".join(_poetry_dependency_line(dep) for dep in dev_dependencies)
    authors = toml_string_array([f"{author} <{author_email}>"])
    return f"""[tool.poetry]
name = {toml_string(project_name)}
version = "0.1.0"
description = {toml_string(description)}
authors = {authors}
readme = "README.md"
license = "MIT"
packages = [{{include = "src"}}]

[tool.poetry.dependencies]
python = {toml_string(python)}
{deps_section}
[tool.poetry.group.dev.dependencies]
{dev_section}
[build-system]
requires = ["poetry-core"]
build-backend = "poetry.core.masonry.api"
"""


class PoetryManager(BasePackageManager):
    """Poetry package manager implementation."""

    def is_available(self) -> bool:
        """Check if Poetry is available on the system."""
        return self._check_command_available(["poetry", "--version"])

    def get_dependency_file_name(self) -> str:
        """Get the dependency file name for Poetry."""
        return "pyproject.toml"

    def create_virtual_environment(self) -> str:
        """
        Create a virtual environment using Poetry.

        :return: Path to the virtual environment
        :raises: BackendExceptions if virtual environment creation fails
        """
        # Poetry automatically creates a virtual environment when installing,
        # so make sure a pyproject.toml exists before asking Poetry about it.
        if not self.get_dependency_file_path().exists():
            self._create_minimal_pyproject()

        venv_timeout = settings.get_subprocess_timeout("venv")

        try:
            with console.status("[bold green]Querying Poetry environment..."):
                result = subprocess.run(
                    resolve_command(["poetry", "env", "info", "--path"]),
                    cwd=str(self.project_dir),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    check=False,  # Don't fail if venv doesn't exist yet
                    timeout=venv_timeout,
                )
        except subprocess.CalledProcessError as e:
            debug_log(f"Error querying Poetry environment: {e}", "error")
            handle_exception(e, f"Error creating virtual environment: {str(e)}")
            raise BackendExceptions("Failed to create venv with Poetry")
        except subprocess.TimeoutExpired as e:
            message = (
                f"Failed to create venv with Poetry: command timed out after "
                f"{venv_timeout}s. Set {settings.SUBPROCESS_TIMEOUT_ENV_VAR} "
                f"to raise the limit."
            )
            debug_log(message, "error")
            handle_exception(e, message)
            raise BackendExceptions(message)
        except OSError as e:
            debug_log(f"System error creating virtual environment: {e}", "error")
            handle_exception(e, f"Error creating virtual environment: {str(e)}")
            raise BackendExceptions(f"Failed to create venv with Poetry: {str(e)}")

        if result.returncode != 0:
            self._run_checked(
                ["poetry", "install", "--no-deps"],
                status_msg="Creating virtual environment with Poetry...",
                error_prefix="Failed to create venv with Poetry",
                timeout=settings.get_subprocess_timeout("install"),
            )
            result = self._run_checked(
                ["poetry", "env", "info", "--path"],
                status_msg="Resolving Poetry environment path...",
                error_prefix="Failed to create venv with Poetry",
                timeout=venv_timeout,
            )

        venv_path = result.stdout.strip() if isinstance(result.stdout, str) else ""

        debug_log(f"Virtual environment created at {venv_path}", "info")
        print_success("Virtual environment created successfully with Poetry")
        return venv_path

    def _create_minimal_pyproject(self) -> None:
        """Create a minimal pyproject.toml for Poetry."""
        pyproject_content = f"""[tool.poetry]
name = "temp-project"
version = "0.1.0"
description = ""
authors = ["Author <author@example.com>"]

[tool.poetry.dependencies]
python = "{DEFAULT_POETRY_PYTHON}"

[tool.poetry.group.dev.dependencies]

[build-system]
requires = ["poetry-core"]
build-backend = "poetry.core.masonry.api"
"""
        pyproject_path = self.get_dependency_file_path()
        write_generated_text(pyproject_path, pyproject_content)

    def install_dependencies(self, venv_path: str) -> None:
        """
        Install dependencies using Poetry.

        :param venv_path: Path to the virtual environment
        :raises: BackendExceptions if dependency installation fails
        """
        self._require_dependency_file()

        self._run_checked(
            ["poetry", "install"],
            status_msg="Installing dependencies with Poetry...",
            error_prefix="Failed to install dependencies with Poetry",
            timeout=settings.get_subprocess_timeout("install"),
            summarize_output=True,
        )

        debug_log("Dependencies installed successfully with Poetry", "info")
        print_success("Dependencies installed successfully with Poetry")

    def generate_dependency_file(
        self,
        dependencies: List[str],
        project_name: str = "",
        author: str = "",
        author_email: str = "",
        description: str = "",
    ) -> None:
        """
        Write the Poetry tables for the given dependencies into pyproject.toml.

        Poetry owns ``[tool.poetry]``, ``[tool.poetry.dependencies]``,
        ``[tool.poetry.group.dev.dependencies]`` and ``[build-system]``;
        those are replaced (keys of ``[tool.poetry]`` fastkit does not set
        are kept). Every other table of a pyproject.toml the template
        already shipped is kept, including ``[project]``, other
        ``[tool.poetry.*]`` tables, ``[tool.*]`` and the fastkit marker. Poetry's
        ``python`` constraint is the template's ``requires-python`` (the
        shared default when the template declares none), and the dev group
        is filled from the template's ``[dependency-groups].dev``.

        :param dependencies: List of dependency specifications
        :param project_name: Name of the project
        :param author: Author name
        :param author_email: Author email
        :param description: Project description
        """
        pyproject_path = self.get_dependency_file_path()

        def render(existing: Optional[str]) -> str:
            python = DEFAULT_POETRY_PYTHON
            dev_dependencies: List[str] = []
            if existing is not None and existing.strip():
                python = declared_requires_python(existing) or python
                dev_dependencies = _dev_dependency_group(parse_toml(existing))
            tables = _poetry_tables(
                dependencies,
                dev_dependencies,
                python,
                project_name or "fastapi-project",
                description or "A FastAPI project",
                author or "Author",
                author_email or "author@example.com",
            )
            if existing is None or not existing.strip():
                return tables
            # Owned: [tool.poetry], [build-system] and the two dependency
            # tables (with their sub-tables, which are dependency entries).
            # Other [tool.poetry.*] tables ([[tool.poetry.source]],
            # [tool.poetry.scripts], other groups, ...) are kept. Inside
            # [tool.poetry] only the keys _poetry_tables sets (name, version,
            # description, authors, readme, license, packages) are
            # regenerated; every other key of the existing table is kept.
            return merge_pyproject_tables(
                existing,
                tables,
                owned_prefixes=_POETRY_DEPENDENCY_TABLES,
                preserve_keys_in=("tool.poetry",),
            )

        try:
            self._write_pyproject(render, render(None))

            debug_log(
                f"Generated {pyproject_path} with {len(dependencies)} dependencies",
                "info",
            )

        except (OSError, UnicodeError) as e:
            debug_log(f"Error generating pyproject.toml: {e}", "error")
            raise BackendExceptions(f"Failed to generate pyproject.toml: {str(e)}")

    def add_dependency(self, dependency: str, dev: bool = False) -> None:
        """
        Add a new dependency using Poetry.

        :param dependency: Dependency specification
        :param dev: Whether this is a development dependency
        """
        try:
            # Use Poetry's add command to add dependency
            cmd = ["poetry", "add"]
            if dev:
                cmd.append("--group=dev")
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
            )

            debug_log(
                f"Added {'dev ' if dev else ''}dependency '{dependency}' with Poetry",
                "info",
            )

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            debug_log(f"Error adding dependency with Poetry: {e}", "error")
            raise BackendExceptions(f"Failed to add dependency with Poetry: {str(e)}")
        except OSError as e:
            debug_log(f"System error adding dependency with Poetry: {e}", "error")
            raise BackendExceptions(f"Failed to add dependency with Poetry: {str(e)}")

    def initialize_project(
        self, project_name: str, author: str, author_email: str, description: str
    ) -> None:
        """
        Initialize a new Poetry project with metadata.

        :param project_name: Name of the project
        :param author: Author name
        :param author_email: Author email
        :param description: Project description
        """
        try:
            # Use Poetry init command with non-interactive mode
            subprocess.run(
                resolve_command(
                    [
                        "poetry",
                        "init",
                        "--name",
                        project_name,
                        "--description",
                        description,
                        "--author",
                        f"{author} <{author_email}>",
                        "--license",
                        "MIT",
                        "--python",
                        DEFAULT_POETRY_PYTHON,
                        "--no-interaction",
                    ]
                ),
                cwd=str(self.project_dir),
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=settings.get_subprocess_timeout(),
            )

            debug_log(f"Initialized Poetry project: {project_name}", "info")

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            debug_log(f"Error initializing Poetry project: {e}", "error")
            raise BackendExceptions(f"Failed to initialize Poetry project: {str(e)}")
        except OSError as e:
            debug_log(f"System error initializing Poetry project: {e}", "error")
            raise BackendExceptions(f"Failed to initialize Poetry project: {str(e)}")

    def lock_dependencies(self) -> None:
        """
        Generate Poetry lock file.

        :raises: BackendExceptions if lock generation fails
        """
        self._run_checked(
            ["poetry", "lock"],
            status_msg="Generating Poetry lock file...",
            error_prefix="Failed to generate Poetry lock file",
            timeout=settings.get_subprocess_timeout("install"),
        )

        debug_log("Poetry lock file generated successfully", "info")
        print_success("Poetry lock file generated successfully")

    def run_script(self, script_command: str) -> None:
        """
        Run a script using Poetry.

        :param script_command: Command to run
        :raises: BackendExceptions if script execution fails
        """
        try:
            subprocess.run(
                resolve_command(["poetry", "run"] + script_command.split()),
                cwd=str(self.project_dir),
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=settings.get_subprocess_timeout(),
            )

            debug_log(f"Poetry script executed successfully: {script_command}", "info")

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            debug_log(f"Error running Poetry script: {e.stderr!r}", "error")
            raise BackendExceptions(f"Failed to run Poetry script: {str(e)}")
        except OSError as e:
            debug_log(f"System error running Poetry script: {e}", "error")
            raise BackendExceptions(f"Failed to run Poetry script: {str(e)}")

    def show_dependencies(self) -> str:
        """
        Show project dependencies using Poetry.

        :return: Dependencies information
        :raises: BackendExceptions if showing dependencies fails
        """
        try:
            result = subprocess.run(
                resolve_command(["poetry", "show"]),
                cwd=str(self.project_dir),
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=settings.get_subprocess_timeout(),
            )

            return result.stdout

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            debug_log(f"Error showing Poetry dependencies: {e.stderr!r}", "error")
            raise BackendExceptions(f"Failed to show Poetry dependencies: {str(e)}")
        except OSError as e:
            debug_log(f"System error showing Poetry dependencies: {e}", "error")
            raise BackendExceptions(f"Failed to show Poetry dependencies: {str(e)}")
