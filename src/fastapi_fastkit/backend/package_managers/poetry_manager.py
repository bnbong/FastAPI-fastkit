# --------------------------------------------------------------------------
# Poetry Package Manager Implementation
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union
from urllib.parse import unquote, urlsplit

from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import DEFAULT_POETRY_PYTHON, settings
from fastapi_fastkit.utils.logging import debug_log, get_logger
from fastapi_fastkit.utils.output import (
    handle_exception,
    print_success,
    print_warning,
)
from fastapi_fastkit.utils.platform import resolve_command
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_generated_text,
    write_text_preserving_newlines,
)

from .base import BasePackageManager
from .pyproject import (
    append_tool_table_to_file,
    declared_requires_python,
    merge_pyproject_tables,
    parse_toml,
    replace_dev_declarations,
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

#: Oldest Poetry that reads the PEP 621 ``[project]`` table (and
#: ``package-mode``) generated projects keep their dependencies in.
MIN_POETRY_VERSION = (2, 0)

_ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_VERSION_NUMBER = re.compile(r"(?<![\w.])v?(\d+)\.(\d+)(?:\.(\d+))?")


def parse_poetry_version(output: str) -> Optional[Tuple[int, int, int]]:
    """Read the version from ``poetry --version`` output.

    Handles ``Poetry (version 2.1.3)``, the older ``Poetry version 1.1.15``,
    pre-releases (``2.0.0b1``, ``1.8.0.dev0``), colour codes and extra
    lines such as warnings printed before the version. Lines naming both
    Poetry and a version are tried first, then lines naming Poetry, then
    lines naming a version, the last line first within each group (the
    version line comes after any warning); output that is a single line
    may be the bare number.

    :param output: Text the command printed
    :return: ``(major, minor, patch)``, or None when no version is found
    """
    text = _ANSI_ESCAPE.sub("", output or "")
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    latest_first = [line.lower() for line in reversed(lines)]
    candidates = [
        *[line for line in latest_first if "poetry" in line and "version" in line],
        *[line for line in latest_first if "poetry" in line],
        *[line for line in latest_first if "version" in line],
    ]
    if len(lines) == 1:
        candidates.append(latest_first[0])
    for line in candidates:
        match = _VERSION_NUMBER.search(line)
        if match:
            major, minor, patch = match.groups()
            return int(major), int(minor), int(patch or 0)
    return None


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


#: A PEP 508 direct reference: ``name[extras] @ url ; marker``.
_DIRECT_REFERENCE = re.compile(
    r"^\s*(?P<name>[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)\s*"
    r"(?:\[(?P<extras>[^\]]*)\]\s*)?@\s*(?P<url>\S+)\s*"
    r"(?:;\s*(?P<marker>\S(?:.*\S)?)\s*)?$"
)


def _direct_reference_source(url: str) -> List[str]:
    """Poetry's source keys for the URL of a direct reference."""
    if url.startswith("git+"):
        location, _, fragment = url[len("git+") :].partition("#")
        parts: List[str] = []
        head, at, rev = location.rpartition("@")
        if at and "/" not in rev and "://" in head:
            location = head
        else:
            rev = ""
        parts.append(f"git = {toml_string(location)}")
        if rev:
            parts.append(f"rev = {toml_string(rev)}")
        for item in fragment.split("&"):
            key, _, value = item.partition("=")
            if key == "subdirectory" and value:
                parts.append(f"subdirectory = {toml_string(value)}")
        return parts
    if url.startswith("file:"):
        path = unquote(urlsplit(url).path)
        if re.match(r"^/[A-Za-z]:", path):
            path = path[1:]  # file:///C:/x names C:/x
        return [f"path = {toml_string(path)}"]
    return [f"url = {toml_string(url)}"]


def _poetry_dependency_line(requirement: str) -> str:
    """Render one pip requirement as a Poetry dependency line ("" to skip)."""
    direct = _DIRECT_REFERENCE.match(requirement)
    if direct:
        parts = _direct_reference_source(direct.group("url"))
        extras = [
            extra.strip()
            for extra in (direct.group("extras") or "").split(",")
            if extra.strip()
        ]
        if extras:
            parts.append(f"extras = {toml_string_array(extras)}")
        if direct.group("marker"):
            parts.append(f"markers = {toml_string(direct.group('marker'))}")
        name = direct.group("name")
        key = name if re.fullmatch(r"[A-Za-z0-9_-]+", name) else toml_string(name)
        return f"{key} = {{{', '.join(parts)}}}\n"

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


def _poetry_authors(author: str, author_email: str) -> str:
    """
    Render the ``authors = [...]`` line of ``[tool.poetry]``.

    Poetry reads ``"Name <email>"`` and ``"Name"``; poetry-core refuses to
    build with an email on its own ("Invalid author string"), and an entry
    without a name or email is meaningless. Without a name the key is
    therefore left out, so no placeholder identity is ever written.

    :param author: Author name, may be empty
    :param author_email: Author email, may be empty
    :return: The ``authors`` key with a trailing newline, or ``""``
    """
    name, email = author.strip(), author_email.strip()
    if not name:
        return ""
    entry = f"{name} <{email}>" if email else name
    return f"authors = {toml_string_array([entry])}\n"


#: The ``authors`` key ``poetry init`` writes into ``[project]``.
_INIT_AUTHORS_PATTERN = re.compile(r"^authors\s*=\s*\[[^\]]*\]\s*?\n", re.MULTILINE)


def _poetry_tables(
    dependencies: List[str],
    dev_dependencies: List[str],
    python: str,
    project_name: str,
    description: str,
    author: str,
    author_email: str,
    package_mode: bool = True,
) -> str:
    """Render the tables Poetry owns: ``[tool.poetry*]`` and ``[build-system]``.

    Each requirement is parsed as PEP 508 so non-``==`` specifiers (``>=``,
    ``~=``, ...), extras and environment markers all round-trip to valid
    TOML.

    With ``package_mode`` False the project is not installable (no package
    directory, no build backend): ``package-mode = false`` tells Poetry to
    install only the dependencies, and there is neither ``packages`` nor
    ``[build-system]``.
    """
    deps_section = "".join(_poetry_dependency_line(dep) for dep in dependencies)
    dev_section = "".join(_poetry_dependency_line(dep) for dep in dev_dependencies)
    authors = _poetry_authors(author, author_email)
    packaging = (
        'packages = [{include = "src"}]\n' if package_mode else "package-mode = false\n"
    )
    build_system = (
        """
[build-system]
requires = ["poetry-core"]
build-backend = "poetry.core.masonry.api"
"""
        if package_mode
        else ""
    )
    return f"""[tool.poetry]
name = {toml_string(project_name)}
version = "0.1.0"
description = {toml_string(description)}
{authors}readme = "README.md"
license = "MIT"
{packaging}
[tool.poetry.dependencies]
python = {toml_string(python)}
{deps_section}
[tool.poetry.group.dev.dependencies]
{dev_section}{build_system}"""


def _is_installable(existing: Optional[str]) -> bool:
    """Whether a template's pyproject.toml describes an installable package.

    A template that ships a pyproject.toml without ``[build-system]``
    (``fastapi-hello``: one ``main.py``, no package directory) is not
    installable; uv and PDM treat such a project as dependencies only, and
    Poetry needs ``package-mode = false`` to do the same. Without an existing
    file fastkit writes a packaged project, as before.
    """
    if existing is None or not existing.strip():
        return True
    return "build-system" in parse_toml(existing)


def prepare_template_pyproject(project_dir: Union[str, Path]) -> bool:
    """Let Poetry install a template's dependencies without the project itself.

    Templates ship a PEP 621 pyproject.toml and are run from the project
    directory (``fastapi-hello`` has no package at all; the others build
    ``src`` with hatchling, which Poetry's own installer does not read).
    ``poetry install`` would try to install the project as a package and
    fail, so ``package-mode = false`` is added: Poetry then installs the
    dependencies and the dev group only, as pip does from requirements.txt.

    A pyproject.toml that already defines ``[tool.poetry]`` itself (written
    by :meth:`PoetryManager.generate_dependency_file`, or by the user) is
    left alone, as is a missing or invalid one. One with only sub-tables
    such as ``[tool.poetry.group.dev.dependencies]`` gets the
    ``[tool.poetry]`` table inserted before them. No tool is run.

    :param project_dir: Project root
    :return: Whether the file was changed
    :raises OSError: if the file cannot be read or written
    :raises UnicodeDecodeError: if the file is not UTF-8
    """
    return append_tool_table_to_file(
        Path(project_dir) / "pyproject.toml", "poetry", ["package-mode = false"]
    )


class PoetryManager(BasePackageManager):
    """Poetry package manager implementation."""

    def __init__(self, project_dir: str):
        super().__init__(project_dir)
        #: ``poetry --version`` output of the availability probe, kept so
        #: the version is asked once.
        self._version_output: Optional[str] = None

    def is_available(self) -> bool:
        """Check if Poetry is available on the system."""
        try:
            result = subprocess.run(
                resolve_command(["poetry", "--version"]),
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=settings.get_subprocess_timeout("check"),
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
            return False
        self._version_output = result.stdout if isinstance(result.stdout, str) else ""
        return True

    def check_supported(self) -> None:
        """Refuse a Poetry release older than :data:`MIN_POETRY_VERSION`.

        Poetry 1.x cannot read the ``[project]`` table and fails with
        errors such as ``'name'``. A version that cannot be read is not
        held against the user: a warning is printed and generation goes on.

        :raises BackendExceptions: if the installed Poetry is too old
        """
        if self._version_output is None and not self.is_available():
            return
        output = self._version_output or ""
        version = parse_poetry_version(output)
        if version is None:
            shown = " ".join(output.split())[:80] or "no output"
            debug_log(f"Could not read the Poetry version from {shown!r}", "warning")
            print_warning(
                f"Could not tell which Poetry version is installed ({shown}). "
                f"Generated projects need Poetry "
                f"{'.'.join(map(str, MIN_POETRY_VERSION))} or later; "
                "continuing anyway."
            )
            return
        if version[:2] >= MIN_POETRY_VERSION:
            return
        found = ".".join(map(str, version))
        required = ".".join(map(str, MIN_POETRY_VERSION))
        raise BackendExceptions(
            f"Poetry {found} is installed, but projects generated by "
            f"FastAPI-fastkit need Poetry {required} or later (they keep their "
            "dependencies in the standard [project] table, which older Poetry "
            "cannot read). Upgrade Poetry with 'poetry self update' (or "
            "'pipx upgrade poetry' if pipx installed it), or choose another "
            "package manager with --package-manager uv, pdm or pip. Nothing "
            "was created."
        )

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

        # Imported here: generation imports this module and must not load rich.
        from fastapi_fastkit.utils.main import console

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
            # No environment yet: create it with the interpreter fastkit runs
            # on (as the PDM manager does). ``poetry install`` would also
            # install the project, which is the next step's job.
            self._run_checked(
                ["poetry", "env", "use", sys.executable],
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
        *,
        dev_dependencies: Optional[Sequence[str]] = None,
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
        is filled from the template's ``[dependency-groups].dev``. A template
        pyproject.toml without ``[build-system]`` gets ``package-mode =
        false`` instead of ``packages`` and a Poetry build backend, so
        ``poetry install`` does not try to install a package that does not
        exist.

        With ``dev_dependencies`` the dev group is that list instead, written
        both as ``[tool.poetry.group.dev.dependencies]`` and as
        ``[dependency-groups].dev``: Poetry 2.0 and 2.1 read only the former,
        and Poetry 2.2 and later install only what the latter lists once the
        file has a ``[dependency-groups].dev`` (the Poetry table then merely
        adds details to it), so both must hold the whole list. An existing
        ``dev`` extra is set to the list too (:func:`replace_dev_declarations`).

        :param dependencies: List of dependency specifications
        :param project_name: Name of the project
        :param author: Author name
        :param author_email: Author email
        :param description: Project description
        :param dev_dependencies: Development dependencies; ``None`` takes the
            dev group from the template's ``[dependency-groups].dev``
        """
        pyproject_path = self.get_dependency_file_path()

        def render(existing: Optional[str]) -> str:
            text = render_tables(existing)
            if dev_dependencies is None:
                return text
            return replace_dev_declarations(text, dev_dependencies)

        def render_tables(existing: Optional[str]) -> str:
            python = DEFAULT_POETRY_PYTHON
            dev_group: List[str] = (
                [] if dev_dependencies is None else list(dev_dependencies)
            )
            if existing is not None and existing.strip():
                python = declared_requires_python(existing) or python
                if dev_dependencies is None:
                    dev_group = _dev_dependency_group(parse_toml(existing))
            tables = _poetry_tables(
                dependencies,
                dev_group,
                python,
                project_name or "fastapi-project",
                description or "A FastAPI project",
                author,
                author_email,
                package_mode=_is_installable(existing),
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
        # ``poetry init`` accepts "Name <email>" and "Name"; without --author
        # it writes its own placeholder ("Your Name <you@example.com>") or the
        # git identity, so without a name that entry is removed afterwards.
        name, email = author.strip(), author_email.strip()
        author_args = (
            ["--author", f"{name} <{email}>" if email else name] if name else []
        )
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
                        *author_args,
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
            if not name:
                self._drop_init_authors()

            debug_log(f"Initialized Poetry project: {project_name}", "info")

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            debug_log(f"Error initializing Poetry project: {e}", "error")
            raise BackendExceptions(f"Failed to initialize Poetry project: {str(e)}")
        except OSError as e:
            debug_log(f"System error initializing Poetry project: {e}", "error")
            raise BackendExceptions(f"Failed to initialize Poetry project: {str(e)}")

    def _drop_init_authors(self) -> None:
        """Remove the ``authors`` entry ``poetry init`` wrote without a name."""
        pyproject_path = self.get_dependency_file_path()
        if not pyproject_path.is_file():
            return
        content, newline = read_text_preserving_newlines(pyproject_path)
        stripped = _INIT_AUTHORS_PATTERN.sub("", content, count=1)
        if stripped != content:
            write_text_preserving_newlines(pyproject_path, stripped, newline)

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
