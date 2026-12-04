# --------------------------------------------------------------------------
# Base Package Manager - Abstract class for package manager implementations
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import shutil
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import settings
from fastapi_fastkit.utils.logging import debug_log
from fastapi_fastkit.utils.output import (
    handle_exception,
    print_error,
    print_warning,
)
from fastapi_fastkit.utils.platform import resolve_command, venv_executable
from fastapi_fastkit.utils.textio import (
    UNTRANSLATED,
    read_text_preserving_newlines,
    write_generated_text,
    write_text_preserving_newlines,
)

from .pyproject import PyprojectMergeError, parse_toml


def _with_stderr_tail(message: str, stderr: str, max_lines: int = 5) -> str:
    """Append the last few non-empty stderr lines to an error message.

    :param message: Base error message
    :param stderr: Captured stderr of the failed command
    :param max_lines: Maximum number of trailing stderr lines to include
    :return: ``message`` unchanged when stderr carries nothing useful
    """
    lines = [line.strip() for line in (stderr or "").splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return message
    return f"{message}: " + " | ".join(lines[-max_lines:])


class BasePackageManager(ABC):
    """
    Abstract base class for package managers.

    All package manager implementations must inherit from this class
    and implement the required abstract methods.
    """

    def __init__(self, project_dir: str):
        """
        Initialize package manager for a specific project.

        :param project_dir: Path to the project directory
        """
        self.project_dir = Path(project_dir)
        self.name = self.__class__.__name__.replace("Manager", "").lower()

    @abstractmethod
    def is_available(self) -> bool:
        """
        Check if the package manager is available on the system.

        :return: True if package manager is installed and available
        """
        pass

    def check_supported(self) -> None:
        """
        Check that the installed tool can handle the projects fastkit generates.

        Called once before generation creates anything, so an unusable tool
        stops the run with a clear message instead of failing half-way. The
        default accepts every version.

        :raises BackendExceptions: if the installed tool cannot be used
        """

    @abstractmethod
    def get_dependency_file_name(self) -> str:
        """
        Get the name of the dependency file for this package manager.

        :return: Dependency file name (e.g., 'requirements.txt', 'pyproject.toml')
        """
        pass

    @abstractmethod
    def create_virtual_environment(self) -> str:
        """
        Create a virtual environment for the project.

        :return: Path to the created virtual environment
        :raises: Exception if virtual environment creation fails
        """
        pass

    @abstractmethod
    def install_dependencies(self, venv_path: str) -> None:
        """
        Install dependencies using the package manager.

        :param venv_path: Path to the virtual environment
        :raises: Exception if dependency installation fails
        """
        pass

    @abstractmethod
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
        Generate a dependency file with the given dependencies and metadata.

        :param dependencies: List of runtime dependency specifications
        :param project_name: Name of the project
        :param author: Author name
        :param author_email: Author email
        :param description: Project description
        :param dev_dependencies: Development dependencies. ``None`` leaves the
            development declarations as they are; a list (even an empty one)
            is written as the project's development dependencies, exactly as
            given (uv / PDM: ``[dependency-groups].dev``, Poetry:
            ``[tool.poetry.group.dev.dependencies]``, pip:
            ``requirements-dev.txt``)
        """
        pass

    @abstractmethod
    def add_dependency(self, dependency: str, dev: bool = False) -> None:
        """
        Add a new dependency to the project.

        :param dependency: Dependency specification
        :param dev: Whether this is a development dependency
        """
        pass

    def get_executable_path(
        self, executable_name: str, venv_path: Optional[str] = None
    ) -> str:
        """
        Get the full path to an executable, considering virtual environment.

        :param executable_name: Name of the executable
        :param venv_path: Path to virtual environment (optional)
        :return: Full path to the executable
        """
        if venv_path:
            return venv_executable(venv_path, executable_name)
        return executable_name

    def run_command(
        self, command: List[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[str]:
        """
        Run a command with proper error handling.

        :param command: Command to run as list of strings
        :param kwargs: Additional keyword arguments for subprocess.run
        :return: CompletedProcess instance
        :raises: subprocess.CalledProcessError on failure
        """
        default_kwargs: Dict[str, Any] = {
            "check": True,
            "capture_output": True,
            # Child output is decoded as UTF-8 whatever the console code page
            # is; undecodable bytes become U+FFFD instead of raising.
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "cwd": str(self.project_dir),
            "timeout": settings.get_subprocess_timeout(),
        }
        default_kwargs.update(kwargs)

        return subprocess.run(resolve_command(command), **default_kwargs)

    def _check_command_available(self, command: List[str]) -> bool:
        """
        Check whether a command can be executed on the current system.

        :param command: Version probe command (e.g. ``["uv", "--version"]``)
        :return: True if the command executed successfully
        """
        try:
            subprocess.run(
                resolve_command(command),
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=settings.get_subprocess_timeout("check"),
            )
            return True
        except (
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
            FileNotFoundError,
            OSError,
        ):
            return False

    def _run_checked(
        self,
        command: List[str],
        status_msg: str,
        error_prefix: str,
        cwd: Optional[str] = None,
        timeout: Optional[int] = None,
        summarize_output: bool = False,
        env: Optional[Mapping[str, str]] = None,
    ) -> subprocess.CompletedProcess[str]:
        """
        Run a command with a status spinner and uniform error handling.

        :param command: Command to run as list of strings
        :param status_msg: Message shown while the command runs
        :param error_prefix: Message used for the raised ``BackendExceptions``
        :param cwd: Working directory (defaults to the project directory)
        :param timeout: Timeout in seconds (defaults to the general timeout)
        :param summarize_output: Print the command output on success (with
            ``--debug`` only)
        :param env: Environment of the command (defaults to fastkit's own)
        :return: CompletedProcess instance
        :raises BackendExceptions: if the command fails, times out or cannot run
        """
        timeout = timeout if timeout is not None else settings.get_subprocess_timeout()
        extra: Dict[str, Any] = {} if env is None else {"env": dict(env)}

        # Imported here: generation imports this module and must not load rich.
        from fastapi_fastkit.utils.main import console

        try:
            with console.status(f"[bold green]{status_msg}"):
                result: subprocess.CompletedProcess[str] = subprocess.run(
                    resolve_command(command),
                    cwd=cwd if cwd is not None else str(self.project_dir),
                    check=True,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                    **extra,
                )

            if summarize_output and settings.DEBUG_MODE:
                # Only with --debug, and then all of it: a few trailing lines
                # (a part of the installed packages) explain nothing.
                self._print_output_summary(result, max_lines=None)

            return result

        except subprocess.TimeoutExpired as e:
            message = (
                f"{error_prefix}: command timed out after {timeout}s "
                f"({' '.join(command)}). "
                f"Set {settings.SUBPROCESS_TIMEOUT_ENV_VAR} to raise the limit."
            )
            debug_log(message, "error")
            handle_exception(e, message)
            raise BackendExceptions(message)
        except subprocess.CalledProcessError as e:
            stderr = e.stderr if isinstance(e.stderr, str) else ""
            debug_log(f"{error_prefix}: {stderr or e}", "error")
            handle_exception(e, f"{error_prefix}: {str(e)}")
            if stderr:
                print_error(f"Error details: {stderr}")
            # Carry the tail of stderr into the exception message: the raised
            # BackendExceptions is what callers (and the CLI) surface, and a
            # bare prefix leaves "why did it fail?" unanswerable from a log.
            raise BackendExceptions(_with_stderr_tail(error_prefix, stderr))
        except OSError as e:
            debug_log(f"{error_prefix}: {e}", "error")
            handle_exception(e, f"{error_prefix}: {str(e)}")
            raise BackendExceptions(f"{error_prefix}: {str(e)}")

    @staticmethod
    def _print_output_summary(
        result: subprocess.CompletedProcess[str], max_lines: Optional[int] = 5
    ) -> None:
        """
        Print the tail of a completed command's output.

        Keeps the user informed about long running installs without dumping the
        whole log. Silently does nothing when there is no textual output.

        :param result: Completed process whose output should be summarized
        :param max_lines: Maximum number of trailing lines to print (None:
            every line)
        """
        chunks = [
            chunk
            for chunk in (
                getattr(result, "stdout", None),
                getattr(result, "stderr", None),
            )
            if isinstance(chunk, str)
        ]
        lines = [line.strip() for chunk in chunks for line in chunk.splitlines()]
        lines = [line for line in lines if line]
        if not lines:
            return

        from fastapi_fastkit.utils.main import console

        for line in lines if max_lines is None else lines[-max_lines:]:
            console.print(f"[dim]  {line}[/dim]")

    def _ensure_venv(self, venv_path: str) -> str:
        """
        Make sure a virtual environment exists, creating it when missing.

        :param venv_path: Path to the virtual environment
        :return: Path to an existing virtual environment
        :raises BackendExceptions: if the virtual environment cannot be created
        """
        if os.path.exists(venv_path):
            return venv_path

        debug_log("Virtual environment does not exist. Creating it first.", "warning")
        print_error("Virtual environment does not exist. Creating it first.")
        created = self.create_virtual_environment()
        if not created:
            raise BackendExceptions("Failed to create venv")
        return created

    def _require_dependency_file(self, error_message: Optional[str] = None) -> Path:
        """
        Return the dependency file path, failing when it is missing.

        :param error_message: Message used for the raised exception
        :return: Path to the dependency file
        :raises BackendExceptions: if the dependency file does not exist
        """
        dependency_path = self.get_dependency_file_path()
        if not dependency_path.exists():
            file_name = self.get_dependency_file_name()
            debug_log(f"{file_name} file not found at {dependency_path}", "error")
            print_error(f"{file_name} file not found at {dependency_path}")
            raise BackendExceptions(error_message or f"{file_name} file not found")
        return dependency_path

    def _write_pyproject(
        self, build: Callable[[Optional[str]], str], fresh_content: str
    ) -> None:
        """
        Write the project's ``pyproject.toml`` without discarding its content.

        ``build`` receives the current file text (None when there is no file)
        and returns the text to write, merging the manager's own tables into
        it; templates ship a complete pyproject whose ``requires-python``,
        ``[tool.*]`` tables and ``[tool.fastapi-fastkit]`` marker must survive.
        An existing file keeps its line endings; a leading UTF-8 BOM is
        dropped (``tomllib`` rejects it).

        - Existing file is not valid TOML: it cannot be merged into, so it is
          kept as ``pyproject.toml.bak`` and ``fresh_content`` (the manager's
          standalone skeleton) is written, with a warning naming the backup.
        - Existing file is valid but ``build`` cannot update it safely: the
          file is left untouched and :class:`BackendExceptions` is raised.

        :param build: Produces the new text from the existing one
        :param fresh_content: Standalone pyproject used when there is nothing
            valid to merge into
        :raises BackendExceptions: if a valid file cannot be updated safely
        :raises OSError: if the file cannot be read or written
        :raises UnicodeDecodeError: if the existing file is not UTF-8
        """
        pyproject_path = self.get_dependency_file_path()

        existing: Optional[str] = None
        newline = UNTRANSLATED
        if pyproject_path.exists():
            existing, newline = read_text_preserving_newlines(pyproject_path)
            existing = existing.removeprefix("\ufeff")

        if existing is not None and existing.strip():
            try:
                parse_toml(existing)
            except PyprojectMergeError as e:
                backup = self._backup_path(pyproject_path)
                shutil.copy2(pyproject_path, backup)
                debug_log(
                    f"Replacing invalid pyproject.toml (backup: {backup}): {e}",
                    "warning",
                )
                print_warning(
                    f"Existing pyproject.toml is not valid TOML ({e}). "
                    f"It was kept as {backup.name} and replaced with a "
                    "generated one."
                )
                write_text_preserving_newlines(pyproject_path, fresh_content, newline)
                return

        try:
            content = build(existing)
        except PyprojectMergeError as e:
            debug_log(f"Leaving pyproject.toml unchanged: {e}", "error")
            raise BackendExceptions(
                f"Could not update {pyproject_path} safely: {e}. "
                "The file was left unchanged; add the dependencies manually."
            ) from e

        if existing is None:
            write_generated_text(pyproject_path, content)
        else:
            write_text_preserving_newlines(pyproject_path, content, newline)

    @staticmethod
    def _backup_path(path: Path) -> Path:
        """First of ``<name>.bak``, ``<name>.bak.1``, ... that does not exist."""
        candidate = path.with_name(f"{path.name}.bak")
        counter = 1
        while candidate.exists():
            candidate = path.with_name(f"{path.name}.bak.{counter}")
            counter += 1
        return candidate

    def get_dependency_file_path(self) -> Path:
        """
        Get the full path to the dependency file.

        :return: Path to the dependency file
        """
        return self.project_dir / self.get_dependency_file_name()

    def __str__(self) -> str:
        return f"{self.__class__.__name__}({self.project_dir})"

    def __repr__(self) -> str:
        return self.__str__()
