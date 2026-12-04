# --------------------------------------------------------------------------
# The Module defines backend operations for FastAPI-fastkit CLI.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import io
import json
import os
import re
import secrets
import sys
import tokenize
import tomllib
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

from fastapi_fastkit.backend.package_managers import PackageManagerFactory
from fastapi_fastkit.backend.package_managers.pdm_manager import (
    prepare_template_pyproject as prepare_pdm_pyproject,
)
from fastapi_fastkit.backend.package_managers.poetry_manager import (
    prepare_template_pyproject as prepare_poetry_pyproject,
)
from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    replace_project_dependencies,
)
from fastapi_fastkit.backend.package_managers.requirements import (
    write_requirements_files,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    app_module_from_main_path,
)
from fastapi_fastkit.backend.route_format import NaturalKey, natural_key
from fastapi_fastkit.backend.route_plan import RoutePlan
from fastapi_fastkit.backend.route_wiring import (
    TYPING_MODULES,
    live_branches,
    reachable_nodes,
    router_alias,
    static_truth,
    typing_names,
)
from fastapi_fastkit.backend.transducer import copy_and_convert_template
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import settings
from fastapi_fastkit.utils.config_file import format_toml_value
from fastapi_fastkit.utils.logging import debug_log, get_logger
from fastapi_fastkit.utils.output import (
    handle_exception,
    print_info,
    print_success,
    print_warning,
)
from fastapi_fastkit.utils.project_meta import (
    FASTKIT_DESCRIPTION_MARKER,
    FASTKIT_TOOL_SECTION,
    read_fastkit_metadata,
)
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_generated_text,
    write_text_preserving_newlines,
)

# Explicit insertion points templates may declare so ``addroute`` never has
# to guess where generated code belongs. See the route anchor contract in
# the project docs.
IMPORT_ANCHOR = "# fastkit:imports"
ROUTES_ANCHOR = "# fastkit:routes"

logger = get_logger(__name__)


# ------------------------------------------------------------
# Template Discovery Functions
# ------------------------------------------------------------


def _project_file(project_dir: str, *relative: str) -> str:
    """
    Join ``project_dir`` with ``/``-separated template-relative paths.

    ``settings.TEMPLATE_PATHS`` spells paths POSIX-style (``src/main.py``);
    splitting them keeps the result on the native separator, so Windows gets
    ``...\\src\\main.py`` instead of a mixed ``...\\src/main.py``.
    """
    parts = [part for rel in relative for part in rel.split("/") if part]
    return os.path.join(project_dir, *parts)


def find_template_core_modules(project_dir: str) -> Dict[str, str]:
    """
    Find core module files in the template project structure.
    Returns a dictionary with paths to main.py, setup.py, pyproject.toml and config files.

    :param project_dir: Path to the project directory
    :return: Dictionary with paths to core modules
    """
    core_modules = {"main": "", "setup": "", "pyproject": "", "config": ""}
    template_paths = settings.TEMPLATE_PATHS

    # Find main.py
    for main_path in template_paths["main"]:
        full_path = _project_file(project_dir, main_path)
        if os.path.exists(full_path):
            core_modules["main"] = full_path
            break

    # Find setup.py
    for setup_path in template_paths["setup"]:
        full_path = _project_file(project_dir, setup_path)
        if os.path.exists(full_path):
            core_modules["setup"] = full_path
            break

    # Find pyproject.toml
    for pyproject_path in template_paths["pyproject"]:
        full_path = _project_file(project_dir, pyproject_path)
        if os.path.exists(full_path):
            core_modules["pyproject"] = full_path
            break

    # Find config file
    config_info = template_paths["config"]
    if isinstance(config_info, dict):
        for config_path in config_info["paths"]:
            for config_file in config_info["files"]:
                full_path = _project_file(project_dir, config_path, config_file)
                if os.path.exists(full_path):
                    core_modules["config"] = full_path
                    break
            if core_modules["config"]:
                break

    return core_modules


def read_template_stack(template_path: str) -> List[str]:
    """
    Read a template's runtime dependencies.

    ``pyproject.toml-tpl`` is read first (``[project].dependencies``), then
    ``requirements.txt-tpl`` (comments, option lines and development tools
    left out), then ``setup.py-tpl``. See
    :func:`fastapi_fastkit.generation.dependencies.template_dependencies`,
    which also returns the development dependencies.

    :param template_path: Path to the template directory
    :return: List of PEP 508 requirement strings
    """
    # Imported lazily: the generation package imports this module.
    from fastapi_fastkit.generation.dependencies import template_dependencies

    return list(template_dependencies(template_path).runtime)


def _parse_setup_dependencies(content: str) -> List[str]:
    """
    Parse dependencies from setup.py content.

    :param content: setup.py file content
    :return: List of dependencies
    """
    # First try to find install_requires with list[str] type annotation (new format)
    list_match = re.search(
        r"install_requires:\s*list\[str\]\s*=\s*\[(.*?)\]",
        content,
        re.DOTALL,
    )
    if list_match:
        deps_str = list_match.group(1)
        # Split by lines and commas, clean up quotes
        deps = []
        for line in deps_str.split("\n"):
            line = line.strip()
            if line and not line.startswith("#"):
                # Remove quotes and trailing commas
                line = line.strip(" \",'")
                if line:
                    deps.append(line)
        return [dep for dep in deps if dep]  # Remove empty strings

    # Fallback to original install_requires parsing
    match = re.search(r"install_requires\s*=\s*\[(.*?)\]", content, re.DOTALL)
    if match:
        deps_str = match.group(1).replace("\n", "").replace(" ", "")
        deps = [
            dep.strip().strip("'").strip('"')
            for dep in deps_str.split(",")
            if dep.strip() and not dep.isspace()
        ]
        return [dep for dep in deps if dep]  # Remove empty strings

    return []


def _parse_pyproject_dependencies(pyproject_path: str) -> List[str]:
    """
    Parse dependencies from a ``pyproject.toml-tpl`` file.

    Returns the list of PEP 508 requirement strings from
    ``[project].dependencies``. Returns an empty list on parse errors so
    callers can fall through to the next metadata source.
    """
    try:
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        debug_log(f"Error reading pyproject.toml template: {e}", "error")
        return []

    project = data.get("project", {})
    raw_deps = project.get("dependencies", []) or []
    if not isinstance(raw_deps, list):
        return []
    return [dep.strip() for dep in raw_deps if isinstance(dep, str) and dep.strip()]


# ------------------------------------------------------------
# Project Setup Functions
# ------------------------------------------------------------


# Placeholder tokens a template may declare anywhere in its files. Every one
# of them is substituted project-wide during generation, so a template author
# can use them in a README, a .env, a conftest.py - not just in the handful of
# "core" modules the injector used to know about.
PROJECT_PLACEHOLDERS = (
    "<project_name>",
    "<author>",
    "<author_email>",
    "<description>",
)

# Suffixes that are safe to rewrite as UTF-8 text. Anything else (images,
# fonts, compiled artifacts) is skipped without being read. Extension-less
# files (Dockerfile, Makefile, .env, .gitignore) are read too - they are the
# ones templates most often put placeholders in.
_TEXT_FILE_SUFFIXES = frozenset(
    {
        "",
        ".cfg",
        ".conf",
        ".env",
        ".example",
        ".html",
        ".in",
        ".ini",
        ".j2",
        ".json",
        ".mako",
        ".md",
        ".po",
        ".py",
        ".rst",
        ".sh",
        ".sql",
        ".toml",
        ".txt",
        ".yaml",
        ".yml",
    }
)

# Directories never worth walking: virtualenvs and caches are not part of the
# template output, and rewriting them would be both slow and wrong.
_SKIPPED_SCAN_DIRS = frozenset(
    {
        ".git",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".venv",
        "__pycache__",
        "venv",
    }
)

# Guard against rewriting an accidentally huge file (a checked-in fixture,
# a lockfile dump). 2 MiB is far above any real template source file.
_MAX_SUBSTITUTION_FILE_BYTES = 2 * 1024 * 1024


#: File suffixes whose placeholder values must be escaped as TOML basic
#: string bodies, and those needing Python/JSON string escaping. A raw
#: substitution of a value containing a quote or a backslash would otherwise
#: produce a pyproject.toml or a config.py that no longer parses.
_TOML_SUFFIXES = frozenset({".toml"})
_PY_STRING_SUFFIXES = frozenset({".py", ".json"})


def escape_placeholder_value(value: str, file_path: str) -> str:
    """
    Escape a metadata value for safe substitution inside ``file_path``.

    Placeholder tokens sit *inside* a quoted literal in the template
    (``name = "<project_name>"``), so what is needed is the escaped *body*
    of a string, not a fully quoted literal.

    :param value: Raw metadata value entered by the user
    :param file_path: Destination file the value is substituted into
    :return: The value escaped for that file type (unchanged for plain text)
    """
    suffix = os.path.splitext(file_path)[1].lower()
    if suffix in _TOML_SUFFIXES:
        return format_toml_value(value)[1:-1]
    if suffix in _PY_STRING_SUFFIXES:
        return json.dumps(value, ensure_ascii=False)[1:-1]
    return value


def _escaped_replacements(
    replacements: Dict[str, str], file_path: str
) -> Dict[str, str]:
    """Escape every replacement value for the target file's syntax."""
    return {
        placeholder: escape_placeholder_value(value, file_path)
        for placeholder, value in replacements.items()
    }


def _apply_escaped_replacements(
    content: str, replacements: Dict[str, str], file_path: str
) -> str:
    """Substitute ``replacements`` into ``content``, escaping per file type."""
    for placeholder, value in _escaped_replacements(replacements, file_path).items():
        content = content.replace(placeholder, value)
    return content


def _is_substitutable_file(file_path: str) -> bool:
    """Return True when a file should be scanned for placeholder tokens.

    :param file_path: Absolute path to the candidate file
    :return: True for reasonably sized text files
    """
    if os.path.islink(file_path):
        return False
    if os.path.splitext(file_path)[1].lower() not in _TEXT_FILE_SUFFIXES:
        return False
    try:
        return os.path.getsize(file_path) <= _MAX_SUBSTITUTION_FILE_BYTES
    except OSError:
        return False


def _iter_project_text_files(project_dir: str) -> List[str]:
    """List every text file in a generated project, skipping caches and venvs.

    :param project_dir: Path to the generated project
    :return: Absolute paths of candidate text files
    """
    candidates: List[str] = []
    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in _SKIPPED_SCAN_DIRS]
        for file_name in files:
            file_path = os.path.join(root, file_name)
            if _is_substitutable_file(file_path):
                candidates.append(file_path)
    return candidates


def _substitution_targets(
    project_dir: str, files: Optional[Iterable[str]] = None
) -> List[str]:
    """Resolve which files a rewriting pass may touch.

    ``files`` is the list of paths the template deployment actually wrote.
    Scoping to it is what keeps an in-place deployment (``project_dir`` is
    the user's own workspace) from rewriting unrelated files that happened
    to be sitting there. Only when a caller supplies nothing do we fall back
    to walking the whole project.
    """
    if files is None:
        return _iter_project_text_files(project_dir)
    return [path for path in dict.fromkeys(files) if _is_substitutable_file(path)]


def replace_placeholders_in_project(
    project_dir: str,
    replacements: Dict[str, str],
    files: Optional[Iterable[str]] = None,
) -> List[str]:
    """
    Substitute placeholder tokens across every text file of a project.

    Files that cannot be decoded as UTF-8 are left untouched rather than
    corrupted, and a file is only rewritten when it actually changed.

    :param project_dir: Path to the generated project
    :param replacements: Mapping of placeholder token to replacement value
    :param files: Absolute paths written by the template deployment. When
        given, only these files are considered; otherwise the whole project
        tree is walked.
    :return: Project-relative paths of the files that were rewritten
    """
    rewritten: List[str] = []

    for file_path in _substitution_targets(project_dir, files):
        try:
            content, newline = read_text_preserving_newlines(file_path)
        except (OSError, UnicodeDecodeError) as e:
            debug_log(f"Skipping {file_path} during substitution: {e}", "debug")
            continue

        updated = _apply_escaped_replacements(content, replacements, file_path)

        if updated == content:
            continue

        try:
            write_text_preserving_newlines(file_path, updated, newline)
        except OSError as e:
            debug_log(f"Failed to write substituted file {file_path}: {e}", "error")
            raise BackendExceptions(f"Failed to substitute placeholders: {e}")

        rewritten.append(os.path.relpath(file_path, project_dir))

    return rewritten


def find_unsubstituted_placeholders(
    project_dir: str, files: Optional[Iterable[str]] = None
) -> Dict[str, List[str]]:
    """
    Report placeholder tokens that survived project generation.

    A surviving token means the template declares a variable the generator
    does not know how to fill - a bug in the template, and a broken file in
    the user's brand new project. Callers surface it instead of failing hard
    so the project is still usable.

    :param project_dir: Path to the generated project
    :param files: Absolute paths written by the template deployment; when
        given the scan is limited to them
    :return: Mapping of project-relative file path to the tokens found in it
    """
    residue: Dict[str, List[str]] = {}

    for file_path in _substitution_targets(project_dir, files):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
        except (OSError, UnicodeDecodeError):
            continue

        hits = [token for token in PROJECT_PLACEHOLDERS if token in content]
        if hits:
            residue[os.path.relpath(file_path, project_dir)] = hits

    return residue


def inject_project_metadata(
    target_dir: str,
    project_name: str,
    author: str,
    author_email: str,
    description: str,
    files: Optional[Iterable[str]] = None,
) -> None:
    """
    Inject project metadata into template files after template conversion.

    The core metadata files (setup.py, pyproject.toml, the settings module and
    main.py) are handled first because they need more than a text replacement -
    pyproject also gets the ``[tool.fastapi-fastkit]`` marker block. Every
    remaining text file in the project is then swept for the same placeholder
    tokens, so README.md, .env, tests/conftest.py and friends are covered too.

    ``files`` scopes that sweep to the paths the template deployment wrote.
    An in-place deployment targets the user's own workspace, and walking the
    whole tree there would rewrite unrelated files.
    """
    try:
        core_modules = find_template_core_modules(target_dir)
        _process_setup_file(
            core_modules.get("setup", ""),
            project_name,
            author,
            author_email,
            description,
        )
        _process_pyproject_file(
            core_modules.get("pyproject", ""),
            project_name,
            author,
            author_email,
            description,
        )
        _process_config_file(core_modules.get("config", ""), project_name)
        _process_main_file(core_modules.get("main", ""), project_name)

        replacements = dict(
            zip(
                PROJECT_PLACEHOLDERS,
                (project_name, author, author_email, description),
            )
        )
        rewritten = replace_placeholders_in_project(target_dir, replacements, files)
        if rewritten:
            debug_log(
                f"Substituted placeholders in {len(rewritten)} additional files",
                "info",
            )

        residue = find_unsubstituted_placeholders(target_dir, files)
        if residue:
            for relative_path, tokens in sorted(residue.items()):
                print_warning(
                    f"{relative_path}: {', '.join(tokens)}",
                    title="Unsubstituted placeholder",
                )

        print_success("Project metadata injected successfully")

    except BackendExceptions:
        raise
    except Exception as e:
        debug_log(f"Failed to inject project metadata: {e}", "error")
        handle_exception(e, "Failed to inject project metadata")
        raise BackendExceptions("Failed to inject project metadata")


#: The shareable environment file templates ship (``.env.example-tpl``), and
#: the local, git-ignored file generated from it.
ENV_EXAMPLE_FILE = ".env.example"
ENV_FILE = ".env"

#: Printed whenever generation leaves an existing ``.env`` as it is.
ENV_KEPT_MESSAGE = f"Keeping the existing {ENV_FILE}; it was not regenerated."

# A non-commented ``SECRET_KEY=`` assignment, optionally ``export``-prefixed.
_SECRET_KEY_LINE = re.compile(r"^([ \t]*(?:export[ \t]+)?SECRET_KEY[ \t]*=).*$", re.M)


def render_local_env(
    example_content: str, secret_factory: Optional[Callable[[], str]] = None
) -> str:
    """
    Build the content of a local ``.env`` from a ``.env.example``.

    Line endings are normalised to ``\\n`` and the value of every
    ``SECRET_KEY=`` line is replaced with a fresh random key, so no two
    generated projects share a signing key and the example value never
    reaches a running app. Everything else is kept verbatim.

    :param example_content: Text of the project's ``.env.example``
    :param secret_factory: Returns one key per call; defaults to
        ``secrets.token_urlsafe(32)``. Tests inject a seeded factory.
    :return: Text for the project's ``.env``
    """
    new_secret = secret_factory or (lambda: secrets.token_urlsafe(32))
    content = example_content.replace("\r\n", "\n").replace("\r", "\n")
    return _SECRET_KEY_LINE.sub(lambda match: match.group(1) + new_secret(), content)


def create_local_env_file(
    project_dir: str, secret_factory: Optional[Callable[[], str]] = None
) -> Optional[str]:
    """
    Create the project's local ``.env`` from its ``.env.example``.

    Templates ship only ``.env.example`` (the shareable, committed file); the
    ``.env`` an app actually reads is generated here with a unique
    ``SECRET_KEY`` and is ignored by the template's ``.gitignore``. An
    existing ``.env`` - an in-place deployment into a directory the user
    already works in - is never overwritten. The generated key is never
    printed.

    :param project_dir: Path to the generated project
    :param secret_factory: Passed to :func:`render_local_env`
    :return: Absolute path of the ``.env`` that was written, or None when the
        project has no ``.env.example`` or already has a ``.env``
    :raises BackendExceptions: If the file cannot be read or written
    """
    example_path = os.path.join(project_dir, ENV_EXAMPLE_FILE)
    env_path = os.path.join(project_dir, ENV_FILE)

    if not os.path.isfile(example_path):
        return None
    if os.path.lexists(env_path):
        print_info(ENV_KEPT_MESSAGE)
        return None

    try:
        with open(example_path, "r", encoding="utf-8", newline="") as f:
            example_content = f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise BackendExceptions(f"Failed to read {ENV_EXAMPLE_FILE}: {e}") from e

    content = render_local_env(example_content, secret_factory)

    try:
        # "x" refuses to clobber a .env that appeared since the check above.
        with open(env_path, "x", encoding="utf-8", newline="\n") as f:
            f.write(content)
    except FileExistsError:
        print_info(ENV_KEPT_MESSAGE)
        return None
    except OSError as e:
        raise BackendExceptions(f"Failed to create {ENV_FILE}: {e}") from e

    if _SECRET_KEY_LINE.search(content):
        print_success(
            f"Created {ENV_FILE} from {ENV_EXAMPLE_FILE} with a unique SECRET_KEY "
            f"(git-ignored; share {ENV_EXAMPLE_FILE} instead)"
        )
    else:
        print_success(f"Created {ENV_FILE} from {ENV_EXAMPLE_FILE}")
    return env_path


def _process_setup_file(
    setup_py: str, project_name: str, author: str, author_email: str, description: str
) -> None:
    """
    Process setup.py file and inject metadata.

    :param setup_py: Path to setup.py file
    :param project_name: Project name
    :param author: Author name
    :param author_email: Author email
    :param description: Project description
    """
    if not setup_py or not os.path.exists(setup_py):
        return

    try:
        content, newline = read_text_preserving_newlines(setup_py)

        # Replace placeholders
        replacements = {
            "<project_name>": project_name,
            "<author>": author,
            "<author_email>": author_email,
            "<description>": description,
        }

        content = _apply_escaped_replacements(content, replacements, setup_py)

        write_text_preserving_newlines(setup_py, content, newline)

        debug_log("Injected metadata into setup.py", "info")
        print_info("Injected metadata into setup.py")

    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error processing setup.py: {e}", "error")
        raise BackendExceptions(f"Failed to process setup.py: {e}")


def _process_main_file(main_py: str, project_name: str) -> None:
    """
    Replace project name placeholders in the template main.py file.

    Some templates (e.g. fastapi-single-module) inline the project name directly
    in main.py rather than reading it from a settings module, so the placeholder
    must be substituted here as well.

    :param main_py: Path to main.py file
    :param project_name: Project name
    """
    if not main_py or not os.path.exists(main_py):
        return

    try:
        content, newline = read_text_preserving_newlines(main_py)

        if "<project_name>" not in content:
            return

        content = content.replace(
            "<project_name>", escape_placeholder_value(project_name, main_py)
        )

        write_text_preserving_newlines(main_py, content, newline)

        debug_log("Injected project name into main.py", "info")
        print_info("Injected project name into main.py")

    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error processing main.py: {e}", "error")
        raise BackendExceptions(f"Failed to process main.py: {e}")


def _process_config_file(config_py: str, project_name: str) -> None:
    """
    Process config file and inject project name.

    :param config_py: Path to config file
    :param project_name: Project name
    """
    if not config_py or not os.path.exists(config_py):
        return

    try:
        content, newline = read_text_preserving_newlines(config_py)

        # Replace project name placeholder
        content = content.replace(
            "<project_name>", escape_placeholder_value(project_name, config_py)
        )

        write_text_preserving_newlines(config_py, content, newline)

        debug_log("Injected project name into config file", "info")
        print_info("Injected project name into config file")

    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error processing config file: {e}", "error")
        raise BackendExceptions(f"Failed to process config file: {e}")


#: The ``authors`` array of a template ``pyproject.toml``: one inline table
#: holding the two placeholders and nothing else.
_TEMPLATE_AUTHORS_PATTERN = re.compile(
    r'^authors\s*=\s*\[\s*\{\s*name\s*=\s*"<author>"\s*,'
    r'\s*email\s*=\s*"<author_email>"\s*\}\s*,?\s*\]\s*?\n',
    re.MULTILINE,
)

_TEMPLATE_AUTHOR_ENTRY = re.compile(
    r'\{\s*name\s*=\s*"<author>"\s*,\s*email\s*=\s*"<author_email>"\s*\}'
)


def _drop_empty_author_fields(content: str, author: str, author_email: str) -> str:
    """
    Leave empty author fields out of a template's ``authors`` array.

    Build backends reject an author entry with an empty name and email
    (hatchling: "Author #1 ... must specify either `name` or `email`"), so
    an empty field is left out of the inline table and an entry with
    neither is removed together with its ``authors = [...]`` array. Runs
    before the placeholders are replaced; a file whose ``authors`` array is
    not the template's placeholder entry is returned unchanged.

    :param content: ``pyproject.toml`` text with the template placeholders
    :param author: Author name, may be empty
    :param author_email: Author email, may be empty
    :return: The text with the empty fields removed
    """
    has_name, has_email = bool(author.strip()), bool(author_email.strip())
    if has_name and has_email:
        return content
    if not has_name and not has_email:
        return _TEMPLATE_AUTHORS_PATTERN.sub("", content, count=1)
    entry = '{name = "<author>"}' if has_name else '{email = "<author_email>"}'
    return _TEMPLATE_AUTHOR_ENTRY.sub(entry, content, count=1)


def _process_pyproject_file(
    pyproject_toml: str,
    project_name: str,
    author: str,
    author_email: str,
    description: str,
) -> None:
    """
    Process pyproject.toml file and inject metadata.

    :param pyproject_toml: Path to pyproject.toml file
    :param project_name: Project name
    :param author: Author name
    :param author_email: Author email
    :param description: Project description
    """
    if not pyproject_toml or not os.path.exists(pyproject_toml):
        return

    try:
        content, newline = read_text_preserving_newlines(pyproject_toml)

        content = _drop_empty_author_fields(content, author, author_email)

        # Replace placeholders
        replacements = {
            "<project_name>": project_name,
            "<author>": author,
            "<author_email>": author_email,
            "<description>": description,
        }

        content = _apply_escaped_replacements(content, replacements, pyproject_toml)

        content = _ensure_pyproject_fastkit_markers(content)

        write_text_preserving_newlines(pyproject_toml, content, newline)

        debug_log("Injected metadata into pyproject.toml", "info")
        print_info("Injected metadata into pyproject.toml")

    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error processing pyproject.toml: {e}", "error")
        raise BackendExceptions(f"Failed to process pyproject.toml: {e}")


_DESCRIPTION_LINE_PATTERN = re.compile(
    r'^(?P<prefix>description\s*=\s*)"(?P<value>.*?)"(?P<suffix>\s*)$',
    re.MULTILINE,
)


# The ``[tool.fastapi-fastkit]`` table body cannot be matched with a regex: a
# ``features = [...]`` array contains ``[`` characters, so an "everything up to
# the next bracket" pattern stops in the middle of the table and leaves half of
# it behind. The extent of the table is found line by line instead, using the
# two patterns below (see ``_replace_fastkit_section``).
_FASTKIT_SECTION_HEADER_PATTERN = re.compile(
    r"^\[tool\." + re.escape(FASTKIT_TOOL_SECTION) + r"\]\s*(?:#.*)?$"
)

#: A TOML table / array-of-tables header line, used as the section terminator.
_TOML_TABLE_HEADER_PATTERN = re.compile(r"^\[\[?[^\[\]]+\]\]?\s*(?:#.*)?$")


def _replace_fastkit_section(content: str, block: str) -> str:
    """
    Replace an existing ``[tool.fastapi-fastkit]`` table with ``block``.

    The table runs from its header up to (but excluding) the next line that
    starts a new TOML table, so a multi-line ``features`` array inside it is
    replaced together with the rest of the table instead of being orphaned.

    :param content: Full pyproject.toml text
    :param block: Rendered replacement table, newline-terminated
    :return: Updated content (unchanged when no section is present)
    """
    lines = content.splitlines(keepends=True)

    start = next(
        (
            index
            for index, line in enumerate(lines)
            if _FASTKIT_SECTION_HEADER_PATTERN.match(line.strip())
        ),
        None,
    )
    if start is None:
        return content

    end = len(lines)
    for index in range(start + 1, len(lines)):
        if _TOML_TABLE_HEADER_PATTERN.match(lines[index].strip()):
            end = index
            break

    # Blank lines between this table and the next one belong to the file's
    # formatting, not to the table, so leave them in place.
    while end - 1 > start and not lines[end - 1].strip():
        end -= 1

    return "".join(lines[:start]) + block + "".join(lines[end:])


# Order the ``[tool.fastapi-fastkit]`` keys are emitted in. Stable ordering
# keeps generated pyproject diffs readable and matches the documented
# metadata contract.
_FASTKIT_METADATA_KEY_ORDER = (
    "managed",
    "version",
    "template",
    "preset",
    "package_manager",
    "app_module",
    "features",
)


def build_fastkit_metadata_block(metadata: Dict[str, Any]) -> str:
    """
    Render a ``[tool.fastapi-fastkit]`` TOML table from a metadata mapping.

    ``managed = true`` is always emitted so project detection keeps working
    even when a caller passes a partial mapping. Keys with a ``None`` value
    are omitted (that is how optional entries such as ``preset`` disappear
    for non-preset templates).

    :param metadata: Metadata mapping (see the project metadata contract)
    :return: TOML table text, newline-terminated
    """
    values: Dict[str, Any] = {"managed": True}
    values.update({k: v for k, v in metadata.items() if v is not None})

    ordered_keys = [k for k in _FASTKIT_METADATA_KEY_ORDER if k in values]
    ordered_keys += [k for k in values if k not in _FASTKIT_METADATA_KEY_ORDER]

    lines = [f"[tool.{FASTKIT_TOOL_SECTION}]"]
    lines += [f"{key} = {format_toml_value(values[key])}" for key in ordered_keys]
    return "\n".join(lines) + "\n"


def _ensure_pyproject_fastkit_markers(
    content: str, metadata: Optional[Dict[str, Any]] = None
) -> str:
    """Idempotently ensure pyproject content carries FastAPI-fastkit markers.

    Adds the canonical description marker if the ``description`` field does
    not already include it (case-insensitive check), and writes the
    ``[tool.fastapi-fastkit]`` section. Without ``metadata`` the section is
    only created when missing (``managed = true``); with ``metadata`` any
    existing section is replaced so re-running generation refreshes the
    recorded template / preset / app module rather than duplicating it.
    """
    marker = FASTKIT_DESCRIPTION_MARKER
    match = _DESCRIPTION_LINE_PATTERN.search(content)
    if match and marker.lower() not in match.group("value").lower():
        existing = match.group("value")
        new_value = f"{marker} {existing}".strip() if existing else marker
        content = (
            content[: match.start()]
            + f'{match.group("prefix")}"{new_value}"{match.group("suffix")}'
            + content[match.end() :]
        )

    tool_header = f"[tool.{FASTKIT_TOOL_SECTION}]"
    has_section = tool_header in content

    if metadata is None:
        if not has_section:
            if not content.endswith("\n"):
                content += "\n"
            content += f"\n{tool_header}\nmanaged = true\n"
        return content

    block = build_fastkit_metadata_block(metadata)

    if has_section:
        return _replace_fastkit_section(content, block)

    if not content.endswith("\n"):
        content += "\n"
    return content + "\n" + block


def write_fastkit_metadata(project_dir: str, metadata: Dict[str, Any]) -> None:
    """
    Write the ``[tool.fastapi-fastkit]`` block into a project's pyproject.toml.

    Called at the very end of scaffolding: package managers regenerate
    ``pyproject.toml`` while resolving dependencies, so the metadata block
    has to be (re)stamped after that step rather than during the initial
    placeholder substitution.

    :param project_dir: Path to the generated project directory
    :param metadata: Metadata mapping (see the project metadata contract)
    """
    pyproject_path = find_template_core_modules(project_dir).get("pyproject", "")
    if not pyproject_path:
        pyproject_path = os.path.join(project_dir, "pyproject.toml")

    if not os.path.exists(pyproject_path):
        debug_log("No pyproject.toml found; skipping fastkit metadata write", "warning")
        return

    try:
        content, newline = read_text_preserving_newlines(pyproject_path)

        content = _ensure_pyproject_fastkit_markers(content, metadata)

        write_text_preserving_newlines(pyproject_path, content, newline)

        debug_log("Wrote FastAPI-fastkit metadata into pyproject.toml", "info")

    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error writing fastkit metadata: {e}", "error")
        print_warning(f"Could not write fastkit metadata: {e}")


def _update_pyproject_dependencies(
    pyproject_path: str, dependencies: List[str]
) -> bool:
    """
    Replace ``[project].dependencies`` in a pyproject.toml file.

    See :func:`replace_project_dependencies` for how the array is located.
    Nothing is written unless the result passes its semantic check (valid
    TOML, nothing but ``dependencies`` changed). A leading UTF-8 BOM is
    dropped.

    :param pyproject_path: Path to the project's pyproject.toml
    :param dependencies: Dependency specifications to write
    :return: True when the file was rewritten, False when no array was found
        or it could not be replaced safely (the file is then left unchanged)
    """
    try:
        content, newline = read_text_preserving_newlines(pyproject_path)
    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error reading pyproject.toml dependencies: {e}", "error")
        return False

    try:
        new_content = replace_project_dependencies(
            content.removeprefix("\ufeff"), dependencies
        )
    except PyprojectMergeError as e:
        debug_log(f"Leaving pyproject.toml unchanged: {e}", "warning")
        print_warning(
            f"Could not update dependencies in {pyproject_path} safely ({e}); "
            "the file was left unchanged."
        )
        return False
    if new_content is None:
        return False

    try:
        write_text_preserving_newlines(pyproject_path, new_content, newline)
    except OSError as e:
        debug_log(f"Error writing pyproject.toml dependencies: {e}", "error")
        return False

    return True


def update_setup_py_dependencies(project_dir: str, dependencies: List[str]) -> None:
    """
    Update the project's declared dependencies with the selected packages.

    ``pyproject.toml``'s ``[project].dependencies`` is the primary target —
    every current template ships one, and it is what every supported package
    manager installs from. ``setup.py`` is still updated when a template
    happens to ship one, purely as a legacy path.

    The function name is kept for backwards compatibility with existing
    callers and tests.

    :param project_dir: Path to the project directory
    :param dependencies: List of dependency specifications
    """
    updated_any = False

    pyproject_path = find_template_core_modules(project_dir).get("pyproject", "")
    if pyproject_path and os.path.exists(pyproject_path):
        if _update_pyproject_dependencies(pyproject_path, dependencies):
            updated_any = True
            print_info(f"Updated pyproject.toml with {len(dependencies)} dependencies")
        else:
            debug_log(
                "Could not find [project].dependencies in pyproject.toml", "warning"
            )

    setup_py_path = os.path.join(project_dir, "setup.py")
    if not os.path.exists(setup_py_path):
        if not updated_any:
            debug_log(
                "No pyproject.toml/setup.py dependency table found, skipping update",
                "info",
            )
        return

    try:
        content, newline = read_text_preserving_newlines(setup_py_path)

        # Build the new install_requires list
        deps_str = ",\n    ".join(f'"{dep}"' for dep in dependencies)

        # Try to replace existing install_requires first (with type annotation)
        pattern = r"install_requires:\s*list\[str\]\s*=\s*\[(.*?)\]"
        if re.search(pattern, content, re.DOTALL):
            content = re.sub(
                pattern,
                f"install_requires: list[str] = [\n    {deps_str},\n]",
                content,
                flags=re.DOTALL,
            )
            debug_log(
                "Updated install_requires with type annotation in setup.py", "info"
            )
        else:
            # Fallback: try without type annotation
            pattern_old = r"install_requires\s*=\s*\[(.*?)\]"
            if re.search(pattern_old, content, re.DOTALL):
                content = re.sub(
                    pattern_old,
                    f"install_requires = [\n    {deps_str},\n]",
                    content,
                    flags=re.DOTALL,
                )
                debug_log("Updated install_requires in setup.py", "info")
            else:
                debug_log("Could not find install_requires in setup.py", "warning")
                return

        # Write updated content
        write_text_preserving_newlines(setup_py_path, content, newline)

        print_info(f"Updated setup.py with {len(dependencies)} dependencies")

    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error updating setup.py dependencies: {e}", "error")
        print_warning(f"Could not update setup.py: {e}")


def create_venv_with_manager(project_dir: str, manager_type: str = "pip") -> str:
    """
    Create a virtual environment using the specified package manager.

    :param project_dir: Path to the project directory
    :param manager_type: Type of package manager to use
    :return: Path to the virtual environment
    :raises: BackendExceptions if virtual environment creation fails
    """
    try:
        package_manager = PackageManagerFactory.create_manager(
            manager_type, project_dir, auto_detect=True
        )
        return package_manager.create_virtual_environment()
    except Exception as e:
        debug_log(
            f"Error creating virtual environment with {manager_type}: {e}", "error"
        )
        raise BackendExceptions(f"Failed to create virtual environment: {str(e)}")


def check_package_manager_supported(project_dir: str, manager_type: str) -> None:
    """
    Stop before generation when the requested package manager cannot be used.

    Only an installed tool is checked (Poetry older than 2.0 is refused). A
    missing one is not an error here: the later steps fall back to another
    installed manager, as they always have.

    :param project_dir: Path the project will be created in
    :param manager_type: Package manager the project is generated for
    :raises BackendExceptions: if the installed tool is too old
    """
    try:
        package_manager = PackageManagerFactory.create_manager(
            manager_type, project_dir
        )
    except BackendExceptions as e:
        debug_log(f"Not checking {manager_type}: {e}", "debug")
        return
    package_manager.check_supported()


def create_venv(project_dir: str) -> str:
    """
    Create a Python virtual environment in the project directory.

    This is a backward compatibility wrapper that uses pip by default.

    :param project_dir: Path to the project directory
    :return: Path to the virtual environment
    """
    return create_venv_with_manager(project_dir, "pip")


def install_dependencies_with_manager(
    project_dir: str, venv_path: str, manager_type: str = "pip"
) -> None:
    """
    Install dependencies using the specified package manager.

    :param project_dir: Path to the project directory
    :param venv_path: Path to the virtual environment
    :param manager_type: Type of package manager to use
    :return: None
    :raises: BackendExceptions if dependency installation fails
    """
    try:
        package_manager = PackageManagerFactory.create_manager(
            manager_type, project_dir, auto_detect=True
        )
        package_manager.install_dependencies(venv_path)
    except Exception as e:
        debug_log(f"Error installing dependencies with {manager_type}: {e}", "error")
        raise BackendExceptions(f"Failed to install dependencies: {str(e)}")


def install_dependencies(project_dir: str, venv_path: str) -> None:
    """
    Install dependencies in the virtual environment.

    This is a backward compatibility wrapper that uses pip by default.

    :param project_dir: Path to the project directory
    :param venv_path: Path to the virtual environment
    :return: None
    """
    install_dependencies_with_manager(project_dir, venv_path, "pip")


def prepare_dependency_file_for_manager(project_dir: str, manager_type: str) -> None:
    """
    Adapt a template's own pyproject.toml to the package manager.

    Poetry gets ``package-mode = false`` so ``poetry install`` installs the
    dependencies without trying to install the project as a package; PDM
    gets ``distribution = false`` when the template declares no build
    backend (``fastapi-hello``). pip and uv need nothing. The result does
    not depend on which tools are installed.

    :param project_dir: Path to the project directory
    :param manager_type: Package manager the project is generated for
    :raises BackendExceptions: if the file cannot be read or written
    """
    preparers = {
        "poetry": (prepare_poetry_pyproject, "Poetry", "package-mode = false"),
        "pdm": (prepare_pdm_pyproject, "PDM", "distribution = false"),
    }
    preparer = preparers.get(manager_type.lower())
    if preparer is None:
        return
    prepare, name, setting = preparer
    try:
        if prepare(project_dir):
            print_info(f"Set {setting} in pyproject.toml for {name}")
    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error preparing pyproject.toml for {name}: {e}", "error")
        raise BackendExceptions(f"Failed to prepare pyproject.toml for {name}: {e}")


def generate_dependency_file_with_manager(
    project_dir: str,
    dependencies: List[str],
    manager_type: str = "pip",
    project_name: str = "",
    author: str = "",
    author_email: str = "",
    description: str = "",
    *,
    dev_dependencies: Optional[Sequence[str]] = None,
) -> None:
    """
    Generate a dependency file for the specified package manager.

    The file is rendered for ``manager_type`` whether or not that tool is
    installed: rendering never probes the system, so the output does not
    depend on the machine it runs on.

    :param project_dir: Path to the project directory
    :param dependencies: Runtime dependency specifications
    :param manager_type: Type of package manager to use
    :param project_name: Name of the project
    :param author: Author name
    :param author_email: Author email
    :param description: Project description
    :param dev_dependencies: Development dependencies. ``None`` leaves the
        development declarations as they are and writes a single
        ``requirements.txt`` for pip compatibility; a list is written to the
        manager's dev group and to ``requirements-dev.txt``.
    :return: None
    :raises: BackendExceptions if dependency file generation fails
    """
    try:
        package_manager = PackageManagerFactory.create_manager(
            manager_type, project_dir, probe=False
        )
        package_manager.generate_dependency_file(
            dependencies,
            project_name,
            author,
            author_email,
            description,
            dev_dependencies=dev_dependencies,
        )

        # Also generate requirements.txt (and requirements-dev.txt) for pip
        # compatibility.
        if package_manager.get_dependency_file_name() == "requirements.txt":
            return
        try:
            if dev_dependencies is None:
                write_generated_text(
                    os.path.join(project_dir, "requirements.txt"),
                    "".join(f"{dep}\n" for dep in dependencies),
                )
            else:
                write_requirements_files(
                    project_dir, dependencies, list(dev_dependencies)
                )
            debug_log("Generated requirements.txt for pip compatibility", "info")
        except (OSError, UnicodeEncodeError) as e:
            debug_log(f"Warning: Could not generate requirements.txt: {e}", "warning")

    except Exception as e:
        debug_log(f"Error generating dependency file with {manager_type}: {e}", "error")
        raise BackendExceptions(f"Failed to generate dependency file: {str(e)}")


# ------------------------------------------------------------
# Add Route Functions
# ------------------------------------------------------------


#: A dotted module path, optionally with ``:attribute`` (``src.main:app``).
_APP_MODULE_PATTERN = re.compile(
    r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*(?::[A-Za-z_][A-Za-z0-9_]*)?"
)


def valid_app_module(value: str) -> bool:
    """Whether ``value`` is ``package.module`` or ``package.module:attr``."""
    return bool(_APP_MODULE_PATTERN.fullmatch(value.strip()))


def is_within_directory(path: str, directory: str) -> bool:
    """Whether ``path`` resolves (symlinks followed) to a place inside ``directory``."""
    real_path = os.path.realpath(path)
    real_dir = os.path.realpath(directory)
    try:
        return os.path.commonpath([real_path, real_dir]) == real_dir
    except ValueError:  # different drives on Windows
        return False


def recorded_app_module_path(project_dir: str, recorded: Any) -> str:
    """
    The entry point file a recorded ``app_module`` names, if it is usable.

    The value comes from ``pyproject.toml`` and is therefore untrusted: it
    must be a dotted module name (``src.main:app``), and the file it names
    must exist and resolve inside ``project_dir``. Anything else (a leading
    dot, ``..``, an absolute path, a symlink out of the project) is ignored
    with a warning.

    :return: The path, or an empty string
    """
    if not isinstance(recorded, str) or not recorded.strip():
        return ""
    if not valid_app_module(recorded):
        _warn_ignored_app_module(
            recorded, "it is not a dotted module path such as 'src.main:app'"
        )
        return ""
    module = recorded.strip().split(":", 1)[0]
    candidate = os.path.join(project_dir, *module.split(".")) + ".py"
    if not os.path.isfile(candidate):
        return ""
    if not is_within_directory(candidate, project_dir):
        _warn_ignored_app_module(recorded, "it resolves outside the project directory")
        return ""
    return candidate


_warned_app_modules: set[str] = set()


def _warn_ignored_app_module(recorded: str, reason: str) -> None:
    """Warn once per value: layout resolution runs several times per command."""
    if recorded in _warned_app_modules:
        return
    _warned_app_modules.add(recorded)
    print_warning(
        f"Ignoring app_module = {recorded!r} in [tool.fastapi-fastkit]: {reason}."
    )


def resolve_project_layout(project_dir: str) -> Dict[str, str]:
    """
    Resolve where a generated project keeps its entrypoint and API router.

    Replaces the old ``src/main.py`` assumption. Resolution order:

    1. ``[tool.fastapi-fastkit].app_module`` in ``pyproject.toml`` — written
       at generation time, so it is authoritative for every fastkit project.
    2. On-disk discovery via :func:`find_template_core_modules`.
    3. A ``src/`` fallback so hand-made projects behave as they used to.

    :param project_dir: Path to the project directory
    :return: Mapping with ``main``, ``app_module``, ``package_dir``,
        ``package_module``, ``api_dir``, ``api_router_file`` and
        ``api_router_module`` entries (``main`` is empty when no entrypoint
        could be found).
    """
    metadata = read_fastkit_metadata(project_dir)

    main_path = recorded_app_module_path(project_dir, metadata.get("app_module"))

    if not main_path:
        main_path = find_template_core_modules(project_dir).get("main", "")
    if main_path and not is_within_directory(main_path, project_dir):
        main_path = ""

    if main_path:
        package_dir = os.path.dirname(main_path)
        app_module = app_module_from_main_path(project_dir, main_path)
    else:
        # Nothing discovered — keep the historical ``src/`` assumption so the
        # caller still gets a usable structure to create files in.
        package_dir = os.path.join(project_dir, "src")
        app_module = "src.main:app"

    package_module = _dotted_module(project_dir, package_dir)
    api_dir = os.path.join(package_dir, "api")
    api_router_file = _find_api_router_file(api_dir)
    stem = os.path.splitext(os.path.basename(api_router_file))[0]
    api_router_module = (
        f"{package_module}.api"
        if stem == "__init__"
        else f"{package_module}.api.{stem}"
    )

    return {
        "main": main_path,
        "app_module": app_module,
        "package_dir": package_dir,
        "package_module": package_module,
        "api_dir": api_dir,
        "api_router_file": api_router_file,
        "api_router_module": api_router_module,
    }


def _dotted_module(project_dir: str, path: str) -> str:
    """
    Convert a path inside the project into a dotted module prefix.

    Both separators are normalised so a Windows path (``src\\app``) maps to
    ``src.app`` on every OS. ``os.path.relpath`` raises ``ValueError`` on
    Windows when the two paths sit on different drives; such a path is not
    inside the project, so the historical ``src`` package is assumed.
    """
    try:
        relative = os.path.relpath(path, project_dir)
    except ValueError:
        debug_log(
            f"{path} is not on the same drive as {project_dir}; assuming 'src'",
            "warning",
        )
        return "src"
    normalized = relative.replace("\\", "/").strip("/")
    if normalized in (".", ""):
        return ""
    return ".".join(part for part in normalized.split("/") if part and part != ".")


# Router module filenames templates use, in precedence order. ``api.py`` is
# the classic-layered name, ``router.py`` the domain-starter one.
_API_ROUTER_FILENAMES = ("api.py", "router.py", "__init__.py")


def _find_api_router_file(api_dir: str) -> str:
    """
    Pick the file inside ``api/`` that declares ``api_router``.

    Falls back to ``api.py`` (the file ``addroute`` creates from the module
    template) when the package has no router file yet.
    """
    for filename in _API_ROUTER_FILENAMES:
        candidate = os.path.join(api_dir, filename)
        if not os.path.exists(candidate):
            continue
        try:
            with open(candidate, "r", encoding="utf-8") as f:
                content = f.read()
        except (OSError, UnicodeDecodeError):
            continue
        if "api_router" in content:
            return candidate

    return os.path.join(api_dir, "api.py")


def insert_import_line(content: str, import_line: str) -> str:
    """
    Insert an import statement using the ``# fastkit:imports`` anchor.

    Templates declare the anchor to say exactly where generated imports
    belong. When the anchor sits in the module's top-level import block the
    import is placed where isort / ruff's ``I`` rule expects it (see
    :func:`_insert_import_sorted`): below the anchor whenever that keeps the
    block sorted, otherwise in its own section higher up (a third-party
    ``from fastapi_pagination import ...`` joins ``from fastapi import ...``).
    Without an anchor the insertion point is computed from the module's
    AST (right after the last top-level import), which is precise where the
    previous line-prefix scan was merely approximate.

    :param content: Source of the module being edited
    :param import_line: Import statement to add
    :return: Updated source (unchanged if the import is already present)
    """
    if _import_already_present(content, import_line):
        return content

    placed = _insert_import_sorted(content, import_line)
    if placed is not None:
        return placed

    lines = content.split("\n")
    future_end = _future_imports_end(content)
    anchors = _anchor_line_numbers(content, IMPORT_ANCHOR)
    if anchors and anchors[0] <= future_end:
        # Nothing may precede a ``from __future__`` import: an anchor above
        # one cannot be honoured, the import goes right below the last one.
        lines.insert(future_end, import_line)
        return "\n".join(lines)

    anchored = _insert_after_anchor(content, IMPORT_ANCHOR, import_line)
    if anchored is not None:
        return anchored

    insert_at = _last_import_line(content)
    lines.insert(insert_at, import_line)
    return "\n".join(lines)


def _future_imports_end(content: str) -> int:
    """1-based last line of the module's ``from __future__`` imports, else 0."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return 0
    end = 0
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            end = node.end_lineno or node.lineno
    return end


def _module_level_imports(
    body: List[ast.stmt], typing_aliases: frozenset[str] = TYPING_MODULES
) -> Iterable[ast.stmt]:
    """
    Imports binding module-level names at runtime (also inside ``if`` /
    ``try``). Branches that never run (``if TYPE_CHECKING:``, ``if False:``,
    the ``else`` of ``if True:``) are left out; see
    :func:`~fastapi_fastkit.backend.route_wiring.static_truth`.
    """
    for node in body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        elif isinstance(node, ast.If):
            yield from _module_level_imports(
                live_branches(node, typing_aliases), typing_aliases
            )
        elif isinstance(node, (ast.Try, ast.With)):
            for field in ("body", "orelse", "finalbody"):
                yield from _module_level_imports(
                    getattr(node, field, []), typing_aliases
                )
            for handler in getattr(node, "handlers", []):
                yield from _module_level_imports(handler.body, typing_aliases)


def _import_bindings(nodes: Iterable[ast.stmt]) -> set[tuple[Any, ...]]:
    """One key per imported name: what is imported, from where, bound as what."""
    bindings: set[tuple[Any, ...]] = set()
    for node in nodes:
        if isinstance(node, ast.Import):
            bindings.update(("import", a.name, a.asname) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            bindings.update(
                ("from", node.level, node.module, a.name, a.asname) for a in node.names
            )
    return bindings


def _import_already_present(content: str, import_line: str) -> bool:
    """
    Whether every name ``import_line`` imports is already imported.

    Compared as whole logical imports, never as substrings: an existing
    ``from .routes import users`` does not satisfy ``from .routes import
    user``. Modules that do not parse fall back to comparing whole stripped
    lines.
    """
    try:
        new_nodes = ast.parse(import_line.strip()).body
        tree = ast.parse(content)
    except SyntaxError:
        new_nodes, tree = [], None
    wanted = _import_bindings(new_nodes)
    if tree is not None and wanted:
        return wanted <= _import_bindings(
            _module_level_imports(tree.body, typing_names(tree))
        )
    target = import_line.strip()
    return any(line.strip() == target for line in content.splitlines())


#: Top-level packages generated projects import as first party. Matches the
#: ``known-first-party`` the generated ruff configuration declares.
_FIRST_PARTY_ROOTS = frozenset({"src"})

# isort section order (ruff's default ``section-order``).
_SECTION_FUTURE, _SECTION_STDLIB, _SECTION_THIRD_PARTY = 0, 1, 2
_SECTION_FIRST_PARTY, _SECTION_LOCAL = 3, 4


def _import_sort_key(node: ast.stmt) -> Optional[tuple[int, int, NaturalKey]]:
    """isort / ruff sort key of a top-level import: (section, kind, module).

    Within a section ruff's defaults put ``import x`` before ``from x import
    y`` and compare module names case-insensitively, numbers by value
    (``orders9`` before ``orders10``).
    """
    if isinstance(node, ast.Import):
        module, level, kind = node.names[0].name, 0, 0
    elif isinstance(node, ast.ImportFrom):
        module, level, kind = node.module or "", node.level, 1
    else:
        return None

    root = module.split(".", 1)[0]
    if level:
        section = _SECTION_LOCAL
    elif module == "__future__":
        section = _SECTION_FUTURE
    elif root in _FIRST_PARTY_ROOTS:
        section = _SECTION_FIRST_PARTY
    elif root in sys.stdlib_module_names:
        section = _SECTION_STDLIB
    else:
        section = _SECTION_THIRD_PARTY
    return section, kind, natural_key(module)


def _insert_import_sorted(content: str, import_line: str) -> Optional[str]:
    """
    Insert a single-line import into the anchored top-level import block,
    keeping the block sorted the way ruff's ``I`` rule (isort) expects.

    ``# fastkit:imports`` sits inside the template's import block, so ruff
    sorts what comes after it together with what comes before it (the anchor
    comment travels with the import right below it). Appending every import
    under the anchor in wiring order therefore produced I001 findings. The
    import goes below the anchor, sorted among the imports already there,
    whenever it sorts after every import above the anchor (the usual case
    for generated first-party routers); otherwise it joins its own isort
    section above, at its sorted position, opening the section with a blank
    line when it is new. Existing lines are never moved.

    :param content: Module source
    :param import_line: The import statement to add (one line)
    :return: Updated source, or None when the module has no parsable
        top-level import block holding the anchor (callers fall back)
    """
    try:
        new_nodes = ast.parse(import_line.strip()).body
        tree = ast.parse(content)
    except SyntaxError:
        return None
    if len(new_nodes) != 1:
        return None
    new_key = _import_sort_key(new_nodes[0])
    if new_key is None:
        return None

    block: List[ast.stmt] = []
    block_end = 0
    for node in tree.body:
        if _import_sort_key(node) is not None:
            block.append(node)
            continue
        if block:
            block_end = node.lineno
            break
        if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
            return None
    if not block:
        return None
    if not block_end:
        block_end = len(content.split("\n")) + 1

    anchor_line = next(
        (
            number
            for number in _anchor_line_numbers(content, IMPORT_ANCHOR)
            if block[0].lineno < number < block_end
        ),
        None,
    )
    if anchor_line is None:
        return None

    lines = content.split("\n")
    indent = ""
    keyed = [(node, _import_sort_key(node)) for node in block]
    above = [(node, key) for node, key in keyed if node.lineno < anchor_line]
    below = [(node, key) for node, key in keyed if node.lineno > anchor_line]

    def attached_start(node: ast.stmt, floor: int = 0) -> int:
        """0-based first line of ``node`` including comments glued above it.

        ``floor`` is the first line the comments may extend to (the line
        right below the anchor for imports below it: the anchor comment
        itself never belongs to the import that follows it).
        """
        start = node.lineno - 1
        while start > floor and lines[start - 1].strip().startswith("#"):
            start -= 1
        return start

    if all(key is not None and key < new_key for _, key in above):
        greater = [(node, key) for node, key in below if key and key > new_key]
        smaller = [(node, key) for node, key in below if key and key < new_key]
        section = new_key[0]
        if greater and greater[0][1] and greater[0][1][0] == section:
            # Joins the section of the next import, right above it (and above
            # any comment attached to it).
            lines.insert(attached_start(greater[0][0], anchor_line), import_line)
            return "\n".join(lines)
        if smaller and smaller[-1][1] and smaller[-1][1][0] == section:
            # Joins the section of the previous import, right below it.
            last = smaller[-1][0]
            lines.insert(last.end_lineno or last.lineno, import_line)
            return "\n".join(lines)
        if greater:
            # A new section between two others (or opening the block below
            # the anchor): separated from the next section by a blank line,
            # from the previous one by the blank line already there.
            at = attached_start(greater[0][0], anchor_line)
            new_lines = [import_line, ""]
            if smaller and at > 0 and lines[at - 1].strip():
                new_lines.insert(0, "")
            lines[at:at] = new_lines
            return "\n".join(lines)
        if smaller:
            last = smaller[-1][0]
            at = last.end_lineno or last.lineno
            lines[at:at] = ["", import_line]
            return "\n".join(lines)
        anchor_text = lines[anchor_line - 1]
        indent = anchor_text[: len(anchor_text) - len(anchor_text.lstrip())]
        lines.insert(anchor_line, f"{indent}{import_line}")
        return "\n".join(lines)

    same = [(node, key) for node, key in keyed if key and key[0] == new_key[0]]
    if same:
        greater_same = [node for node, key in same if key > new_key]
        if greater_same:
            at = attached_start(greater_same[0])
            lines.insert(at, import_line)
        else:
            last = same[-1][0]
            lines.insert(last.end_lineno or last.lineno, import_line)
        return "\n".join(lines)

    earlier = [node for node, key in keyed if key and key[0] < new_key[0]]
    if earlier:
        at = earlier[-1].end_lineno or earlier[-1].lineno
        lines[at:at] = ["", import_line]
    else:
        at = block[0].lineno - 1
        lines[at:at] = [import_line, ""]
    return "\n".join(lines)


def insert_statement_line(
    content: str, statement: str, anchor: str = ROUTES_ANCHOR
) -> str:
    """
    Insert a statement at the ``# fastkit:routes`` anchor, else append it.

    Whether the statement is already present is decided from the code, not
    the text: a commented-out copy (``# api_router.include_router(x)``) or
    one inside a string does not count.

    :param content: Source of the module being edited
    :param statement: Statement to add
    :param anchor: Anchor comment to look for
    :return: Updated source (unchanged if the statement is already present)
    """
    if statement_present(content, statement):
        return content

    anchored = _insert_after_anchor(content, anchor, statement)
    if anchored is not None:
        return anchored

    if content and not content.endswith("\n"):
        content += "\n"
    return f"{content}{statement}\n"


def code_without_comments(content: str) -> str:
    """``content`` with every comment removed (strings are kept).

    Uses the tokenizer; a source it cannot tokenize falls back to dropping
    the lines that are only a comment.
    """
    try:
        tokens = [
            token
            for token in tokenize.generate_tokens(io.StringIO(content).readline)
            if token.type != tokenize.COMMENT
        ]
        return tokenize.untokenize(tokens)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return "\n".join(
            line for line in content.split("\n") if not line.lstrip().startswith("#")
        )


def statement_present(content: str, statement: str) -> bool:
    """Whether ``statement`` is real code in ``content`` (not a comment).

    Compared as AST when both parse (formatting differences do not
    matter); otherwise as text with the comments removed.
    """
    try:
        wanted_nodes = ast.parse(statement.strip()).body
        tree = ast.parse(content)
    except SyntaxError:
        return statement.strip() in code_without_comments(content)
    if not wanted_nodes:
        return True
    wanted = [ast.dump(node) for node in wanted_nodes]
    wanted_types = [type(node) for node in wanted_nodes]
    # A copy in a branch that never runs (``if TYPE_CHECKING:``) does not
    # count; one inside a function does (an app factory), and so does one in
    # any block of a ``try`` / ``for`` / ``while`` (``else``, ``finally``,
    # ``except``).
    aliases = typing_names(tree)
    for node in reachable_nodes(tree, aliases):
        if isinstance(node, ast.If):
            truth = static_truth(node.test, aliases)
            blocks = [node.body] if truth is not False else []
            if truth is not True:
                blocks.append(node.orelse)
        else:
            blocks = [
                block
                for block in (
                    getattr(node, field, None)
                    for field in ("body", "orelse", "finalbody")
                )
                if isinstance(block, list)
            ]
        for block in blocks:
            statements = [child for child in block if isinstance(child, ast.stmt)]
            for start in range(len(statements) - len(wanted) + 1):
                window = statements[start : start + len(wanted)]
                # Node types first: dumping every statement (a whole Settings
                # class) is what made this slow.
                if [type(node) for node in window] != wanted_types:
                    continue
                if [ast.dump(node) for node in window] == wanted:
                    return True
    return False


def _anchor_line_numbers(content: str, anchor: str) -> List[int]:
    """Return the 1-based line numbers carrying ``anchor`` as a real comment.

    Tokenising is what separates an anchor from a string that merely *looks*
    like one: a docstring or a ``"# fastkit:routes"`` literal must not be
    treated as an insertion point, because inserting a router registration
    inside a string silently produces a module that no longer registers it.
    Unparsable sources fall back to a plain scan so a template with a syntax
    error still behaves as it did before.
    """
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(content).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return [
            index
            for index, line in enumerate(content.split("\n"), start=1)
            if line.strip().startswith(anchor)
        ]

    return [
        token.start[0]
        for token in tokens
        if token.type == tokenize.COMMENT and token.string.strip().startswith(anchor)
    ]


def _insert_after_anchor(content: str, anchor: str, line: str) -> Optional[str]:
    """Insert ``line`` right below ``anchor``, preserving the anchor's indent.

    When a module declares the same anchor more than once the first one wins
    and the duplicates are reported: silently picking one of several
    insertion points makes generated code land somewhere the template author
    did not intend.

    Returns None when the anchor isn't present so callers can fall back.
    """
    anchor_lines = _anchor_line_numbers(content, anchor)
    if not anchor_lines:
        return None

    if len(anchor_lines) > 1:
        print_warning(
            f"Found {len(anchor_lines)} '{anchor}' anchors "
            f"(lines {', '.join(str(n) for n in anchor_lines)}); "
            "inserting at the first one.",
            title="Duplicate anchor",
        )

    lines = content.split("\n")
    index = anchor_lines[0] - 1
    existing = lines[index]
    indent = existing[: len(existing) - len(existing.lstrip())]
    lines.insert(index + 1, f"{indent}{line}")
    return "\n".join(lines)


def _last_import_line(content: str) -> int:
    """
    Return the 0-based line index just after the last top-level import.

    Uses ``ast`` so multi-line ``from x import (a, b)`` statements and
    imports appearing inside strings or functions are handled correctly.

    A module with no imports at all still has places an import may not go:
    a new import inserted at line 0 would land above the module docstring
    (demoting it to a plain expression) or above a ``from __future__``
    statement (which must stay first). So the fallback point is just after
    the docstring and any ``__future__`` imports.
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return 0

    last_line = 0
    prelude_line = 0
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            prelude_line = max(prelude_line, node.end_lineno or node.lineno)
            last_line = max(last_line, node.end_lineno or node.lineno)
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            last_line = max(last_line, node.end_lineno or node.lineno)

    if last_line:
        return last_line

    docstring_node = tree.body[0] if tree.body else None
    if (
        isinstance(docstring_node, ast.Expr)
        and isinstance(docstring_node.value, ast.Constant)
        and isinstance(docstring_node.value.value, str)
    ):
        prelude_line = max(
            prelude_line, docstring_node.end_lineno or docstring_node.lineno
        )

    return prelude_line


def _update_api_router(
    api_router_file: str,
    route_name: str,
    package_module: str = "",
    plan: Optional[RoutePlan] = None,
) -> None:
    """
    Register a classic-layout route module in the API router file.

    Each route module is imported on its own line, ``from
    src.api.routes.orders import router as orders_router``, so the import
    block stays isort-sorted however many routes are added (separate
    ``from src.api.routes import a`` / ``import b`` lines would have to be
    merged). A router module that already imports the route module itself
    (the templates' ``from src.api.routes import items``, or the relative
    ``from .routes import items`` older fastkit versions wrote) keeps that
    import and its registration. The route's ``APIRouter`` carries its own
    prefix and tags, so the registration takes none. Insertion points come
    from the ``# fastkit:imports`` / ``# fastkit:routes`` anchors when the
    module declares them, and from the module's AST otherwise.

    :param api_router_file: Path to API router file
    :param route_name: Name of the route
    :param package_module: Dotted package holding ``api`` (``src``,
        ``src.app``); empty for imports relative to the router module
    :param plan: Plan to record the change in; applied here when omitted
    """
    from fastapi_fastkit.backend.route_wiring import (
        existing_router_import,
        plan_router_registration,
        print_plan_notes,
    )

    target_plan = plan if plan is not None else RoutePlan()
    routes_package = f"{package_module}.api.routes" if package_module else ""
    spellings = [(1, "routes")] + ([(0, routes_package)] if routes_package else [])
    module_import = existing_router_import(
        target_plan.read(api_router_file) or "", spellings, route_name
    )
    if module_import is not None:
        bound = module_import.rsplit(" ", 1)[-1]
        route_import, registered = module_import, f"{bound}.router"
    else:
        module = (
            f"{routes_package}.{route_name}"
            if routes_package
            else f"routes.{route_name}"
        )
        alias = router_alias(
            api_router_file, module, "router", f"{route_name}_router", target_plan
        )
        prefix = "" if routes_package else "."
        suffix = f" as {alias}" if alias != "router" else ""
        route_import = f"from {prefix}{module} import router{suffix}"
        registered = alias
    plan_router_registration(
        target_plan,
        {
            "api_dir": os.path.dirname(api_router_file),
            "api_router_file": api_router_file,
        },
        route_import,
        f"api_router.include_router({registered})",
    )
    if plan is None:
        print_plan_notes(target_plan)
        target_plan.apply()
    debug_log(f"Planned API router registration for {route_name}", "info")


def _package_of_router_module(router_module: str) -> str:
    """``src.app`` for ``src.app.api.router``; ``""`` for ``api.api``."""
    parts = router_module.split(".")
    if len(parts) >= 2 and parts[-2] == "api":
        return ".".join(parts[:-2])
    return ".".join(parts[:-1])


def _update_main_app(
    src_dir: str,
    route_name: str,
    router_module: str = "",
    main_py_path: str = "",
    plan: Optional[RoutePlan] = None,
) -> None:
    """
    Update the main application file to include the API router.

    When the project's settings define ``API_V1_PREFIX`` the router is
    mounted under it, as the templates mount their own routers.

    :param src_dir: Package directory holding ``main.py`` (``src`` or
        ``src/app`` depending on the template layout)
    :param route_name: Name of the route to add
    :param router_module: Dotted module exposing ``api_router``. Derived from
        ``src_dir`` when omitted, preserving the classic ``src.api.api``.
    :param main_py_path: Explicit entrypoint path; defaults to
        ``<src_dir>/main.py``.
    :param plan: Plan to record the change in; applied here when omitted
    """
    from fastapi_fastkit.backend.route_wiring import print_plan_notes

    if not main_py_path:
        main_py_path = os.path.join(src_dir, "main.py")
    if not router_module:
        router_module = f"{os.path.basename(src_dir)}.api.api"

    target_plan = plan if plan is not None else RoutePlan()
    try:
        main_content = target_plan.read(main_py_path)
        if main_content is None:
            target_plan.note(
                "main.py not found. Please manually add the API router.", "warning"
            )
        else:
            _plan_main_app(
                target_plan, src_dir, main_py_path, main_content, router_module
            )
    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Error updating main.py: {e}", "error")
        target_plan.note(f"Failed to update main.py: {e}", "warning")

    if plan is None:
        print_plan_notes(target_plan)
        target_plan.apply()
    debug_log(f"Planned main.py update for {route_name}", "info")


_PREFIXED_INCLUDE = "app.include_router(api_router, prefix=settings.API_V1_PREFIX)"


def _binds_settings(content: str) -> bool:
    """Whether a module binds ``settings`` at the top level."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return False
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if any((a.asname or a.name) == "settings" for a in node.names):
                return True
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "settings" for t in targets):
                return True
    return False


def _versioned_include(
    plan: RoutePlan,
    src_dir: str,
    main_py_path: str,
    main_content: str,
    router_module: str,
) -> tuple[str, str]:
    """
    Choose how ``main.py`` mounts the API router.

    Business routers go under ``settings.API_V1_PREFIX`` whenever the
    project's settings define it: settings living in ``main.py`` itself
    (``fastapi-single-module``) or in ``core/config.py`` (imported when
    ``main.py`` does not bind ``settings`` yet). Projects generated before
    the setting existed get the router at the root, and the plan says so.

    :return: ``(main_content, include statement)``
    """
    if "API_V1_PREFIX" in main_content and _binds_settings(main_content):
        return main_content, _PREFIXED_INCLUDE
    config = plan.read(os.path.join(src_dir, "core", "config.py")) or ""
    if "API_V1_PREFIX" in config:
        if not _binds_settings(main_content):
            package = _package_of_router_module(router_module)
            config_module = f"{package}.core.config" if package else "core.config"
            main_content = insert_import_line(
                main_content, f"from {config_module} import settings"
            )
        return main_content, _PREFIXED_INCLUDE
    plan.note(
        f"{plan.display(main_py_path)} mounts api_router at the root: the "
        "project's settings define no API_V1_PREFIX. Add one and pass "
        "prefix=settings.API_V1_PREFIX to app.include_router(api_router) to "
        "version the API."
    )
    return main_content, "app.include_router(api_router)"


def _includes_api_router(content: str) -> bool:
    """Whether ``app.include_router(api_router, ...)`` runs in ``content``.

    A call in a branch that never runs (``if TYPE_CHECKING:``) does not
    count; see :func:`~fastapi_fastkit.backend.route_wiring.reachable_nodes`.
    A module that does not parse falls back to a text search without
    comments.
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return "app.include_router(api_router" in code_without_comments(content)
    for node in reachable_nodes(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "include_router"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "app"
        ):
            continue
        router = node.args[0] if node.args else None
        if router is None:
            router = next(
                (item.value for item in node.keywords if item.arg == "router"), None
            )
        if isinstance(router, ast.Name) and router.id == "api_router":
            return True
    return False


def _plan_main_app(
    plan: RoutePlan,
    src_dir: str,
    main_py_path: str,
    main_content: str,
    router_module: str,
) -> None:
    router_import = f"from {router_module} import api_router"
    code = code_without_comments(main_content)

    if _import_already_present(main_content, router_import) and _includes_api_router(
        main_content
    ):
        # Router already fully configured, nothing to do
        return

    if "app = FastAPI" not in code:
        plan.note(
            "FastAPI app instance not found in main.py. Please manually add router.",
            "warning",
        )
        return

    main_content = insert_import_line(main_content, router_import)

    if not _includes_api_router(main_content):
        main_content, include = _versioned_include(
            plan, src_dir, main_py_path, main_content, router_module
        )
        main_content = insert_statement_line(main_content, include)

    plan.write(main_py_path, main_content)


def add_new_route(
    project_dir: str,
    route_name: str,
    layout: Optional[str] = None,
    entity: Optional[str] = None,
    plan: Optional[RoutePlan] = None,
) -> RoutePlan:
    """
    Add a new API route to an existing FastAPI project.

    The target locations come from :func:`resolve_project_layout`, so the
    command works for both the classic ``src/main.py`` layout and the
    domain-starter's ``src/app/main.py``. Every file is computed first
    (:func:`~fastapi_fastkit.backend.route_generators.plan_new_route`) and
    written only once the whole plan is known.

    :param project_dir: Path to the project directory
    :param route_name: Name of the new route to add
    :param layout: Explicit route layout, or None to resolve it from the
        project
    :param entity: Explicit entity class name, or None to derive it
    :param plan: A plan already computed by ``plan_new_route`` and shown to
        the user (the CLI renders it before asking); computed here, and its
        notes printed, when omitted
    :return: The applied plan
    :raises BackendExceptions: If route addition fails
    """
    try:
        # Import here to avoid a circular import with route_generators.
        from fastapi_fastkit.backend.route_generators import plan_new_route
        from fastapi_fastkit.backend.route_wiring import print_plan_notes

        if plan is None:
            plan = plan_new_route(project_dir, route_name, layout=layout, entity=entity)
            print_plan_notes(plan)
        plan.apply()

        # The caller (the CLI) reports the success once.
        debug_log(f"Successfully added new route: {route_name}", "info")
        return plan

    except OSError as e:
        # Reported once, as a plain message, by the caller (the CLI); the
        # plan has already rolled back what it wrote.
        debug_log(f"File system error while adding route {route_name}: {e}", "error")
        raise BackendExceptions(f"Failed to add new route: {e}") from e
    except BackendExceptions:
        # Re-raise our own exceptions
        raise
    except Exception as e:
        debug_log(f"Unexpected error while adding route {route_name}: {e}", "error")
        handle_exception(e, f"Error adding new route: {str(e)}")
        raise BackendExceptions(f"Failed to add new route: {str(e)}")


# ------------------------------------------------------------
# Create Project Folder Functions
# ------------------------------------------------------------


def ask_create_project_folder(project_name: str) -> bool:
    """
    Ask user whether to create a new project folder.

    :param project_name: Name of the project
    :return: True if user wants to create a folder, False otherwise
    """
    # Imported here: generation imports this module and must not load click.
    import click

    return click.confirm(
        f"\nCreate a new project folder named '{project_name}'?\n"
        f"Yes: Templates will be placed in './{project_name}/'\n"
        f"No: Templates will be placed in current directory",
        default=True,
    )


def deployment_message(user_local: str, project_name: str, create_folder: bool) -> str:
    """
    The line printed before a template is deployed.

    :param user_local: User's workspace directory
    :param project_name: Name of the project
    :param create_folder: Whether the project goes into a new folder
    :return: Message text
    """
    if create_folder:
        return (
            f"FastAPI template project will deploy at '{user_local}' "
            f"in folder '{project_name}'"
        )
    return f"FastAPI template project will deploy directly at '{user_local}'"


def deploy_template_files(
    target_template: str, user_local: str, project_name: str, create_folder: bool
) -> tuple[str, str, List[str]]:
    """
    Deploy template based on folder creation option.

    :param target_template: Path to template directory
    :param user_local: User's workspace directory
    :param project_name: Name of the project
    :param create_folder: Whether to create a new folder
    :return: Tuple of (project_dir, deployment_message, copied file paths). The
        file list lets callers keep later rewriting passes scoped to what this
        deployment actually wrote.
    """
    message = deployment_message(user_local, project_name, create_folder)
    if create_folder:
        project_dir = os.path.join(user_local, project_name)
        copied = copy_and_convert_template(target_template, user_local, project_name)
    else:
        project_dir = user_local
        copied = copy_and_convert_template(target_template, user_local, "")

    import click

    click.echo(message)
    return project_dir, message, copied


def deploy_template_with_folder_option(
    target_template: str, user_local: str, project_name: str, create_folder: bool
) -> tuple[str, str]:
    """
    Deploy template based on folder creation option.

    Thin wrapper over :func:`deploy_template_files` kept for callers that do
    not need the list of copied files.

    :param target_template: Path to template directory
    :param user_local: User's workspace directory
    :param project_name: Name of the project
    :param create_folder: Whether to create a new folder
    :return: Tuple of (project_dir, deployment_message)
    """
    project_dir, deployment_message, _ = deploy_template_files(
        target_template, user_local, project_name, create_folder
    )
    return project_dir, deployment_message


def get_deployment_success_message(
    template: str, project_name: str, user_local: str, create_folder: bool
) -> str:
    """
    Get appropriate success message based on deployment option.

    :param template: Template name used
    :param project_name: Name of the project
    :param user_local: User's workspace directory
    :param create_folder: Whether folder was created
    :return: Success message string
    """
    if create_folder:
        project_dir = os.path.join(user_local, project_name)
        return f"FastAPI project '{project_name}' from '{template}' has been created and saved to {project_dir}!"
    else:
        return f"FastAPI project '{project_name}' from '{template}' has been deployed directly to {user_local}!"
