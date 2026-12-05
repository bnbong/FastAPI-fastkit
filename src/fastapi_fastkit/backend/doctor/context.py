# --------------------------------------------------------------------------
# Read-only view of the project ``fastkit doctor`` examines.
#
# Checks reach the project only through ``ProjectContext``: file reads go
# through ``utils.textio`` (UTF-8, line endings reported, never translated),
# the file tree is walked once per run, parsed Python modules and
# ``pyproject.toml`` are cached, and git is run hardened: a scrubbed
# environment so a user's ``GIT_DIR`` or pager settings do not change the
# answer, and repository configuration that could run a command
# (``core.fsmonitor``, lazy fetches of a partial clone) switched off, so
# examining an untrusted checkout never executes anything from it.
#
# A missing file, a non-git directory or a missing ``git`` are normal
# results. A file that exists but cannot be read or parsed is recorded:
# the runner turns a check that needed it into an error instead of letting
# it pass silently.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import contextlib
import os
import re
import shutil
import subprocess
import tomllib
from typing import (
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    Optional,
    Sequence,
    Set,
    Tuple,
)

from fastapi_fastkit.utils.main import FASTKIT_TOOL_SECTION, is_fastkit_project
from fastapi_fastkit.utils.textio import read_text_preserving_newlines

from .pyast import dotted_name, is_env_read

#: Directories never walked: VCS data, virtualenvs, caches, build output.
EXCLUDED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        ".tox",
        ".nox",
        "node_modules",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "build",
        "dist",
        "site-packages",
        ".eggs",
        "htmlcov",
    }
)

#: Environment variables that would point git at another repository.
_GIT_REDIRECT_VARIABLES = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE",
    "GIT_COMMON_DIR",
)

#: ``-c`` options passed to every git invocation. ``core.fsmonitor`` is a
#: command git runs on index reads (``ls-files``); ``protocol.allow=never``
#: stops a partial clone from fetching missing objects (which would run
#: ``core.sshCommand`` and friends) while attributes are read.
GIT_HARDENING_OPTIONS: Tuple[str, ...] = (
    "-c",
    "core.quotepath=off",
    "-c",
    "core.fsmonitor=false",
    "-c",
    "core.untrackedCache=false",
    "-c",
    "protocol.allow=never",
)

#: A dotted module path as recorded in ``app_module`` (``src.main``).
_DOTTED_MODULE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class DoctorError(Exception):
    """``fastkit doctor`` cannot examine the given path (exit status 2)."""


class GitUnavailable(Exception):
    """git cannot answer for this project (not installed, not a repository)."""


def is_test_path(relative_path: str) -> bool:
    """Whether a project-relative path belongs to the test suite."""
    parts = relative_path.split("/")
    name = parts[-1]
    if name == "conftest.py" or name.startswith("test_") or name.endswith("_test.py"):
        return True
    return any(part in ("tests", "test") for part in parts[:-1])


def strip_bom(text: str) -> str:
    """``text`` without a leading UTF-8 byte order mark."""
    return text[1:] if text.startswith("﻿") else text


def valid_app_module(value: str) -> bool:
    """Whether ``value`` is ``package.module`` or ``package.module:attr``."""
    module, sep, attribute = value.strip().partition(":")
    if not _DOTTED_MODULE.match(module):
        return False
    return not sep or bool(_IDENTIFIER.match(attribute))


def is_env_file_name(name: str) -> bool:
    """``.env`` or ``.env.<anything>``, the committed examples included."""
    return name == ".env" or name.startswith(".env.")


def _configures(tree: ast.Module) -> bool:
    """Whether a module declares a ``BaseSettings`` class or reads the environment."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and any(
            dotted_name(base).endswith("BaseSettings") for base in node.bases
        ):
            return True
        if isinstance(node, ast.Call) and is_env_read(node):
            return True
        if isinstance(node, ast.Subscript) and dotted_name(node.value).endswith(
            "environ"
        ):
            return True
    return False


def is_within(path: str, root: str) -> bool:
    """Whether ``path`` resolves (symlinks followed) to a place inside ``root``."""
    real_path = os.path.realpath(path)
    real_root = os.path.realpath(root)
    try:
        return os.path.commonpath([real_path, real_root]) == real_root
    except ValueError:  # different drives on Windows
        return False


def git_environment() -> Dict[str, str]:
    """The environment every hardened git call runs with."""
    env = dict(os.environ)
    for name in _GIT_REDIRECT_VARIABLES:
        env.pop(name, None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_PAGER"] = "cat"
    env["PAGER"] = "cat"
    env["LC_ALL"] = "C"
    return env


def git_command(git: str, *args: str) -> List[str]:
    """argv of a hardened git call (no pager, no optional locks, see
    :data:`GIT_HARDENING_OPTIONS`)."""
    return [git, "--no-pager", "--no-optional-locks", *GIT_HARDENING_OPTIONS, *args]


class ProjectContext:
    """The project directory plus cached, read-only helpers for checks."""

    def __init__(
        self,
        root: str,
        metadata: Optional[Dict[str, Any]] = None,
        template_root: Optional[str] = None,
    ) -> None:
        """
        :param root: Project directory
        :param metadata: The ``[tool.fastapi-fastkit]`` table, or None when
            the project has none (``--force``)
        :param template_root: fastkit's template directory, used by fixes
            that copy a file the templates ship
        """
        self.root = os.path.abspath(root)
        self.metadata: Dict[str, Any] = dict(metadata or {})
        self.has_metadata = metadata is not None
        self.template_root = template_root
        self._ast_cache: Dict[str, Optional[ast.Module]] = {}
        self._pyproject: Optional[Tuple[Optional[str], Optional[Dict[str, Any]]]] = None
        self._git_root: Optional[str] = None
        self._git_checked = False
        self._all_files: Optional[List[str]] = None
        self._walk_errors: Dict[str, str] = {}
        #: Every file that exists but could not be read or parsed, with why.
        self.unreadable: Dict[str, str] = {}
        self._touched: Optional[Dict[str, str]] = None

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    @classmethod
    def load(
        cls, path: str, template_root: Optional[str] = None, force: bool = False
    ) -> "ProjectContext":
        """
        Open ``path`` as a fastkit project.

        :param path: Project directory
        :param template_root: fastkit's template directory
        :param force: Accept a project without ``[tool.fastapi-fastkit]``
            (generated before v1.4.0, or not by fastkit at all)
        :raises DoctorError: when the directory cannot be examined
        """
        root = os.path.abspath(path)
        if not os.path.isdir(root):
            raise DoctorError(f"'{path}' is not a directory.")

        pyproject_path = os.path.join(root, "pyproject.toml")
        metadata: Optional[Dict[str, Any]] = None
        if os.path.isfile(pyproject_path):
            try:
                text, _ = read_text_preserving_newlines(pyproject_path)
                data = tomllib.loads(strip_bom(text))
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
                if not force:
                    raise DoctorError(
                        f"Cannot read '{pyproject_path}': {e}. Fix the file, or "
                        "re-run with --force to check the rest of the project."
                    ) from e
                data = {}
            tool = data.get("tool")
            section = tool.get(FASTKIT_TOOL_SECTION) if isinstance(tool, dict) else None
            if isinstance(section, dict):
                metadata = section

        if metadata is None and not force:
            if is_fastkit_project(root):
                raise DoctorError(
                    f"'{path}' was generated by a fastkit version older than "
                    "1.4.0 and has no [tool.fastapi-fastkit] table in "
                    "pyproject.toml. Re-run with --force to check it anyway; "
                    "checks that need the recorded metadata are skipped."
                )
            raise DoctorError(
                f"'{path}' is not a FastAPI-fastkit project (no "
                "[tool.fastapi-fastkit] table in pyproject.toml). Re-run with "
                "--force to check it anyway."
            )

        return cls(root, metadata, template_root)

    # ------------------------------------------------------------------
    # Unreadable files
    # ------------------------------------------------------------------

    def record_unreadable(self, relative_path: str, reason: str) -> None:
        """Note that an existing project file could not be read or parsed.

        Recorded for the whole run (the report lists the files) and for the
        check currently running (the runner reports it as an error unless it
        found real problems).
        """
        self.unreadable.setdefault(relative_path, reason)
        if self._touched is not None:
            self._touched.setdefault(relative_path, self.unreadable[relative_path])

    @contextlib.contextmanager
    def tracking_unreadable(self) -> Iterator[Dict[str, str]]:
        """Collect the unreadable files touched inside the ``with`` block."""
        previous = self._touched
        touched: Dict[str, str] = {}
        self._touched = touched
        try:
            yield touched
        finally:
            self._touched = previous

    # ------------------------------------------------------------------
    # Files
    # ------------------------------------------------------------------

    def path(self, relative_path: str) -> str:
        """Absolute path of a ``/``-separated project-relative path."""
        return os.path.join(self.root, *relative_path.split("/"))

    def contains(self, relative_path: str) -> bool:
        """Whether a project-relative path resolves to a place inside the root."""
        return is_within(self.path(relative_path), self.root)

    def exists(self, relative_path: str) -> bool:
        return os.path.exists(self.path(relative_path))

    def is_file(self, relative_path: str) -> bool:
        return os.path.isfile(self.path(relative_path))

    def unsafe_write_reason(self, relative_path: str) -> Optional[str]:
        """Why ``doctor --fix`` must not write ``relative_path``, if it must not.

        A path is refused when it, or any directory between the project root
        and it, is a symbolic link (the fix would replace the link with a
        regular file, or write somewhere else), or when it resolves outside
        the project.
        """
        parts = [part for part in relative_path.split("/") if part]
        if (
            not parts
            or relative_path.startswith(("/", "\\"))
            or os.path.isabs(relative_path)
            or any(part in (".", "..") or "\\" in part or ":" in part for part in parts)
        ):
            return f"{relative_path} is not a plain path inside the project"
        current = self.root
        for index, part in enumerate(parts):
            current = os.path.join(current, part)
            if os.path.islink(current):
                shown = "/".join(parts[: index + 1])
                return f"{shown} is a symbolic link; edit its target by hand"
        if not is_within(self.path(relative_path), self.root):
            return f"{relative_path} resolves outside the project"
        return None

    def read_text(self, relative_path: str) -> Optional[Tuple[str, str]]:
        """
        Read a project file for checking or editing.

        :return: ``(text, newline)`` as returned by
            :func:`~fastapi_fastkit.utils.textio.read_text_preserving_newlines`,
            or None when the file does not exist, or is not readable UTF-8
            text (recorded as unreadable)
        """
        path = self.path(relative_path)
        if not os.path.isfile(path):
            return None
        try:
            return read_text_preserving_newlines(path)
        except UnicodeDecodeError as e:
            self.record_unreadable(relative_path, f"not UTF-8 text ({e.reason})")
        except OSError as e:
            self.record_unreadable(relative_path, f"cannot be read ({e.strerror or e})")
        return None

    def _walk(self) -> List[str]:
        """Every project file, walked once per context (cached)."""
        if self._all_files is None:
            found: List[str] = []

            def unreadable_directory(error: OSError) -> None:
                where = os.path.relpath(error.filename or self.root, self.root)
                relative = "." if where == "." else where.replace(os.sep, "/")
                self._walk_errors[relative] = (
                    f"directory cannot be listed ({error.strerror or error})"
                )

            for directory, dirnames, filenames in os.walk(
                self.root, onerror=unreadable_directory
            ):
                dirnames[:] = sorted(
                    name
                    for name in dirnames
                    if name not in EXCLUDED_DIRS
                    and not os.path.isfile(os.path.join(directory, name, "pyvenv.cfg"))
                )
                relative_dir = os.path.relpath(directory, self.root)
                prefix = (
                    "" if relative_dir == "." else relative_dir.replace(os.sep, "/")
                )
                for name in filenames:
                    found.append(f"{prefix}/{name}" if prefix else name)
            self._all_files = sorted(found)
        return self._all_files

    def walk_files(self, predicate: Callable[[str], bool]) -> List[str]:
        """Project-relative paths of every file whose path matches ``predicate``.

        Virtualenvs (any directory holding ``pyvenv.cfg``), VCS data and
        caches are not walked. The tree is walked once per context; the
        result is sorted. Directories that cannot be listed are recorded as
        unreadable for every check that walks the tree.
        """
        files = self._walk()
        for relative, reason in self._walk_errors.items():
            self.record_unreadable(relative, reason)
        return [relative for relative in files if predicate(relative)]

    def python_files(self, include_tests: bool = False) -> List[str]:
        """Project-relative paths of the project's ``.py`` files."""
        return self.walk_files(
            lambda rel: rel.endswith(".py") and (include_tests or not is_test_path(rel))
        )

    def parse_python(self, relative_path: str) -> Optional[ast.Module]:
        """Parse a project module (cached).

        A UTF-8 byte order mark is ignored. Returns None when the module is
        missing; an existing module that cannot be read or parsed also
        returns None and is recorded as unreadable, every time it is asked
        for, so each check that needed it learns about it.
        """
        if relative_path in self._ast_cache:
            tree = self._ast_cache[relative_path]
            if tree is None and relative_path in self.unreadable:
                self.record_unreadable(relative_path, self.unreadable[relative_path])
            return tree
        read = self.read_text(relative_path)
        tree = None
        if read is not None:
            try:
                tree = ast.parse(strip_bom(read[0]), filename=relative_path)
            except SyntaxError as e:
                where = f" (line {e.lineno})" if e.lineno else ""
                self.record_unreadable(
                    relative_path, f"cannot be parsed: {e.msg}{where}"
                )
            except ValueError as e:  # NUL bytes
                self.record_unreadable(relative_path, f"cannot be parsed: {e}")
        self._ast_cache[relative_path] = tree
        return tree

    def iter_python_trees(
        self, include_tests: bool = False
    ) -> Iterator[Tuple[str, ast.Module]]:
        """``(relative path, module AST)`` for every parseable project module.

        Modules that cannot be parsed are recorded as unreadable.
        """
        for relative in self.python_files(include_tests=include_tests):
            tree = self.parse_python(relative)
            if tree is not None:
                yield relative, tree

    # ------------------------------------------------------------------
    # pyproject.toml and metadata
    # ------------------------------------------------------------------

    def pyproject(self) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """``(text, parsed)`` of ``pyproject.toml``.

        ``text`` is None when the file is missing or unreadable; ``parsed``
        is None when it is missing or not valid TOML (recorded as
        unreadable). A UTF-8 byte order mark is ignored.
        """
        if self._pyproject is None:
            read = self.read_text("pyproject.toml")
            if read is None:
                self._pyproject = (None, None)
            else:
                try:
                    self._pyproject = (read[0], tomllib.loads(strip_bom(read[0])))
                except tomllib.TOMLDecodeError as e:
                    self._pyproject = (read[0], None)
                    self.record_unreadable("pyproject.toml", f"not valid TOML ({e})")
        elif self._pyproject[1] is None and "pyproject.toml" in self.unreadable:
            self.record_unreadable("pyproject.toml", self.unreadable["pyproject.toml"])
        return self._pyproject

    @property
    def template(self) -> Optional[str]:
        value = self.metadata.get("template")
        return value if isinstance(value, str) and value else None

    @property
    def app_module(self) -> Optional[str]:
        value = self.metadata.get("app_module")
        return value if isinstance(value, str) and value.strip() else None

    @property
    def app_module_is_valid(self) -> bool:
        """Whether the recorded ``app_module`` is a dotted ``module[:attr]``."""
        return self.app_module is not None and valid_app_module(self.app_module)

    def app_module_candidates(self) -> List[str]:
        """Files the recorded ``app_module`` may live in (module or package).

        Empty when no app module is recorded, or when the recorded value is
        not a dotted module name or would point outside the project.
        """
        if not self.app_module or not valid_app_module(self.app_module):
            return []
        module = self.app_module.split(":", 1)[0].strip()
        base = module.replace(".", "/")
        return [
            candidate
            for candidate in (f"{base}.py", f"{base}/__init__.py")
            if self.contains(candidate)
        ]

    def app_module_file(self) -> Optional[str]:
        """Project-relative path of the recorded app module, if it exists."""
        for candidate in self.app_module_candidates():
            if self.is_file(candidate):
                return candidate
        return None

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def has_configuration(self) -> bool:
        """Whether the project has somewhere to configure a secret.

        True when the project root holds an env file (``.env``,
        ``.env.example``, ...), or a module declares a pydantic
        ``BaseSettings`` class or reads the process environment. A project
        with none of them (``fastapi-hello``) has no settings and no secret,
        so the checks about those are skipped instead of reporting a pass
        about something that does not exist.
        """
        if self.walk_files(lambda rel: "/" not in rel and is_env_file_name(rel)):
            return True
        return any(
            _configures(tree) for _, tree in self.iter_python_trees(include_tests=False)
        )

    # ------------------------------------------------------------------
    # git
    # ------------------------------------------------------------------

    def _run_git(
        self, *args: str, stdin: Optional[bytes] = None
    ) -> "subprocess.CompletedProcess[bytes]":
        """Run a hardened, read-only git command in the project directory.

        Output is bytes; callers decode it (paths arrive NUL-separated).
        """
        git = shutil.which("git")
        if git is None:
            raise GitUnavailable("git is not installed")
        try:
            return subprocess.run(
                git_command(git, *args),
                cwd=self.root,
                input=stdin if stdin is not None else b"",
                capture_output=True,
                env=git_environment(),
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as e:
            raise GitUnavailable(f"git could not be run: {e}") from e

    @staticmethod
    def _decode(data: Any) -> str:
        if isinstance(data, bytes):
            return data.decode("utf-8", errors="replace")
        return str(data or "")

    def _git_error(
        self, command: str, result: "subprocess.CompletedProcess[bytes]"
    ) -> GitUnavailable:
        return GitUnavailable(
            f"git {command} failed: "
            + (self._decode(result.stderr).strip() or "unknown error")
        )

    def git_root(self) -> str:
        """Top level of the git work tree holding the project.

        :raises GitUnavailable: when git is missing or the project is not
            inside a work tree
        """
        if not self._git_checked:
            result = self._run_git("rev-parse", "--show-toplevel")
            self._git_checked = True
            output = self._decode(result.stdout).strip()
            if result.returncode == 0 and output:
                self._git_root = output
        if self._git_root is None:
            raise GitUnavailable("the project is not inside a git repository")
        return self._git_root

    def git_tracked(self, *pathspecs: str) -> List[str]:
        """Project-relative paths in the git index matching ``pathspecs``.

        Pathspecs are relative to the project directory. Paths are read
        NUL-separated, so unusual file names survive intact.

        :raises GitUnavailable: when git cannot answer
        """
        self.git_root()
        result = self._run_git("ls-files", "-z", "--", *pathspecs)
        if result.returncode != 0:
            raise self._git_error("ls-files", result)
        return sorted(item for item in self._decode(result.stdout).split("\0") if item)

    def git_index_text(self, path: str) -> Optional[str]:
        """The text of a project-relative file as the git index holds it.

        :return: The content (newlines as stored), or None when the file is
            not in the index or is not UTF-8
        :raises GitUnavailable: when git cannot run here
        """
        self.git_root()
        result = self._run_git("show", f":./{path}")
        if result.returncode != 0 or not isinstance(result.stdout, bytes):
            return None
        try:
            return result.stdout.decode("utf-8")
        except UnicodeDecodeError:
            return None

    def git_ignored(self, paths: Sequence[str]) -> Set[str]:
        """Which project-relative ``paths`` the repository's ignore rules match.

        Every ``.gitignore`` from the work tree root down counts (a monorepo's
        root rules included), plus ``.git/info/exclude`` and
        ``core.excludesFile``. Whether a file is tracked does not matter.

        :raises GitUnavailable: when git cannot answer
        """
        self.git_root()
        if not paths:
            return set()
        data = b"".join(path.encode("utf-8") + b"\0" for path in paths)
        result = self._run_git(
            "check-ignore", "-z", "--stdin", "--no-index", stdin=data
        )
        if result.returncode not in (0, 1):
            raise self._git_error("check-ignore", result)
        return {item for item in self._decode(result.stdout).split("\0") if item}

    def git_attributes(
        self, paths: Sequence[str], *attributes: str
    ) -> Dict[str, Dict[str, str]]:
        """``{path: {attribute: value}}`` from the repository's attributes.

        Values are git's: ``set``, ``unset``, ``unspecified`` or the value
        (``lf``). Every ``.gitattributes`` from the work tree root down
        counts.

        :raises GitUnavailable: when git cannot answer
        """
        self.git_root()
        found: Dict[str, Dict[str, str]] = {path: {} for path in paths}
        if not paths or not attributes:
            return found
        data = b"".join(path.encode("utf-8") + b"\0" for path in paths)
        result = self._run_git("check-attr", "-z", "--stdin", *attributes, stdin=data)
        if result.returncode != 0:
            raise self._git_error("check-attr", result)
        fields = self._decode(result.stdout).split("\0")
        for index in range(0, len(fields) - 2, 3):
            path, attribute, value = fields[index : index + 3]
            found.setdefault(path, {})[attribute] = value
        return found


__all__ = [
    "DoctorError",
    "EXCLUDED_DIRS",
    "GIT_HARDENING_OPTIONS",
    "GitUnavailable",
    "ProjectContext",
    "git_command",
    "git_environment",
    "is_env_file_name",
    "is_test_path",
    "is_within",
    "strip_bom",
    "valid_app_module",
]
