# --------------------------------------------------------------------------
# Detection and metadata of fastkit-generated projects.
#
# Standard library only (no click/rich), so the generation path and the
# browser build can import it. ``fastapi_fastkit.utils.main`` re-exports
# these names for the code that imported them from there.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import tomllib
from typing import Any, Dict

from fastapi_fastkit.utils.logging import debug_log
from fastapi_fastkit.utils.textio import read_text_preserving_newlines

# Canonical identity markers used to distinguish FastAPI-fastkit-managed
# projects from unrelated FastAPI projects in the user workspace. Kept as
# module-level constants so templates, metadata injection, and detection
# logic all reference the same strings.
FASTKIT_DESCRIPTION_MARKER = "[FastAPI-fastkit templated]"
FASTKIT_TOOL_SECTION = "fastapi-fastkit"  # the [tool.<this>] table key


def is_fastkit_project(project_dir: str) -> bool:
    """
    Check if the project was created/managed by FastAPI-fastkit.

    Detection precedence (any single match is sufficient):

    1. ``pyproject.toml`` with ``[tool.fastapi-fastkit].managed = true``
       (machine-readable marker; set by ``fastkit`` during project generation).
    2. ``pyproject.toml`` ``[project].description`` contains the
       ``[FastAPI-fastkit templated]`` marker (case-insensitive).
    3. ``setup.py`` contains ``fastapi-fastkit`` (case-insensitive) — preserves
       the legacy detection path for projects generated before the pyproject
       marker existed.

    :param project_dir: Path to the project directory
    :return: True if the project was created with fastkit, False otherwise
    """
    if _pyproject_marks_fastkit(os.path.join(project_dir, "pyproject.toml")):
        return True

    setup_py = os.path.join(project_dir, "setup.py")
    if os.path.exists(setup_py):
        try:
            content, _newline = read_text_preserving_newlines(setup_py)
            if FASTKIT_TOOL_SECTION in content.lower():
                return True
        except (OSError, UnicodeDecodeError):
            pass

    return False


def _pyproject_marks_fastkit(pyproject_path: str) -> bool:
    """Return True if ``pyproject.toml`` carries a FastAPI-fastkit marker.

    Tries structured TOML parsing first (authoritative), falling back to a
    plain-text scan if the file is malformed so detection still works on
    hand-edited or partially written pyproject files.
    """
    if not os.path.exists(pyproject_path):
        return False

    try:
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return _pyproject_text_marks_fastkit(pyproject_path)

    tool_section = data.get("tool", {}).get(FASTKIT_TOOL_SECTION, {})
    if isinstance(tool_section, dict) and tool_section.get("managed") is True:
        return True

    description = data.get("project", {}).get("description", "")
    if (
        isinstance(description, str)
        and FASTKIT_DESCRIPTION_MARKER.lower() in description.lower()
    ):
        return True

    return False


def _pyproject_text_marks_fastkit(pyproject_path: str) -> bool:
    """Fallback plain-text scan for malformed pyproject files."""
    try:
        text, _newline = read_text_preserving_newlines(pyproject_path)
    except (OSError, UnicodeDecodeError):
        return False

    content = text.lower()
    if f"[tool.{FASTKIT_TOOL_SECTION}]" in content:
        return True
    if FASTKIT_DESCRIPTION_MARKER.lower() in content:
        return True
    return False


def read_fastkit_metadata(project_dir: str) -> Dict[str, Any]:
    """Read the ``[tool.fastapi-fastkit]`` block of a generated project.

    The block is the shared contract between generation (``init`` /
    ``startdemo``) and the commands that operate on an existing project
    (``runserver``, ``addroute``): it records the template, preset,
    package manager, selected features and — most importantly — the
    ``app_module`` entrypoint, so those commands no longer have to
    re-derive the layout heuristically.

    :param project_dir: Path to the generated project directory
    :return: The metadata mapping, or an empty dict when the project has no
        readable ``pyproject.toml`` / no fastkit block.
    """
    pyproject_path = os.path.join(project_dir, "pyproject.toml")
    if not os.path.exists(pyproject_path):
        return {}

    try:
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        debug_log(
            f"Could not read fastkit metadata from {pyproject_path}: {e}", "warning"
        )
        return {}

    tool_section = data.get("tool", {})
    if not isinstance(tool_section, dict):
        return {}

    metadata = tool_section.get(FASTKIT_TOOL_SECTION, {})
    if not isinstance(metadata, dict):
        return {}

    return dict(metadata)


def read_project_name(project_dir: str) -> str:
    """The ``[project].name`` a project's ``pyproject.toml`` records.

    :param project_dir: Path to the project directory
    :return: The name, or "" when there is no readable ``pyproject.toml``
        or it records no name
    """
    pyproject_path = os.path.join(project_dir, "pyproject.toml")
    try:
        with open(pyproject_path, "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return ""
    project = data.get("project")
    if not isinstance(project, dict):
        return ""
    name = project.get("name")
    return name.strip() if isinstance(name, str) else ""


__all__ = [
    "FASTKIT_DESCRIPTION_MARKER",
    "FASTKIT_TOOL_SECTION",
    "is_fastkit_project",
    "read_fastkit_metadata",
    "read_project_name",
]
