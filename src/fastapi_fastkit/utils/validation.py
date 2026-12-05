# --------------------------------------------------------------------------
# Input validation shared by the CLI, config files and the generation path
#
# Provides validation functions for:
# - Package names
# - Project names
# - Email addresses
# - Feature compatibility checking
#
# Standard library and the catalog only (no click/rich), so the generation
# path and the browser build can import it.
# ``fastapi_fastkit.backend.interactive.validators`` re-exports these names.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import keyword
import re
from typing import Any, Dict, List, Literal, Optional, Tuple

from fastapi_fastkit.catalog import evaluate, selection_from_config

#: Email pattern used by every email check (``utils.main.REGEX`` is an alias).
EMAIL_REGEX = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b"

#: Why a project name is rejected (see :func:`project_name_problem`).
ProjectNameProblem = Literal["empty", "characters", "digit", "keyword"]


def validate_package_name(package: str) -> bool:
    """
    Validate package name format.

    Checks if the package name follows basic PyPI package naming conventions.
    Does not validate existence on PyPI (that will be added in v1.2.1+).

    Args:
        package: Package name to validate

    Returns:
        True if format is valid, False otherwise
    """
    if not package or not isinstance(package, str):
        return False

    # Remove version specifiers (``~=`` included) and extras for validation
    package_name = re.split(r"[<>=!~\[]", package)[0].strip()

    # Basic package name pattern: letters, numbers, hyphens, underscores, dots
    # Must start with letter or number
    pattern = r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$"

    return bool(re.match(pattern, package_name))


def project_name_problem(name: str) -> Optional[ProjectNameProblem]:
    """
    Classify why a project name is rejected.

    The checks run in this order and the first failing one is returned:
    ``"empty"`` (empty string), ``"characters"`` (anything other than
    letters, digits, ``_`` and ``-``; letters as ``str.isalnum`` sees them),
    ``"digit"`` (starts with a digit), ``"keyword"`` (a Python keyword).

    Args:
        name: Project name to check

    Returns:
        The problem code, or None when the name is valid
    """
    if not name:
        return "empty"
    if not name.replace("_", "").replace("-", "").isalnum():
        return "characters"
    if name[0].isdigit():
        return "digit"
    if keyword.iskeyword(name):
        return "keyword"
    return None


def validate_project_name(name: str) -> Tuple[bool, Optional[str]]:
    """
    Validate project name.

    Args:
        name: Project name to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    problem = project_name_problem(name)
    if problem is None:
        return True, None
    if problem == "empty":
        return False, "Project name cannot be empty"
    if problem == "characters":
        return (
            False,
            "Project name must contain only letters, numbers, hyphens, and underscores",
        )
    if problem == "digit":
        return False, "Project name cannot start with a number"
    return False, f"Project name '{name}' is a Python keyword"


def validate_email_format(email: str) -> bool:
    """
    Validate email address format using :data:`EMAIL_REGEX`.

    Args:
        email: Email address to validate

    Returns:
        True if format is valid, False otherwise
    """
    if not email:
        return False

    return bool(re.match(EMAIL_REGEX, email))


def validate_feature_compatibility(
    config: Dict[str, Any],
) -> Tuple[bool, Optional[str]]:
    """
    Check compatibility between selected features.

    Validates that selected features don't have conflicting requirements.
    Selections that cannot be generated together (FastAPI-Users without a
    SQL database) make the configuration incompatible; the message says why.
    Both the errors and the informational notes (Redis shared by caching and
    the task queue) are the catalog's rules.

    Args:
        config: Project configuration dictionary

    Returns:
        Tuple of (is_compatible, warning_or_error_message)
    """
    outcome = evaluate(selection_from_config(config))
    if outcome.errors:
        return False, " | ".join(outcome.errors)
    if outcome.notes:
        return True, " | ".join(outcome.notes)
    return True, None


def sanitize_custom_packages(packages: List[str]) -> List[str]:
    """
    Clean and deduplicate custom package list.

    Args:
        packages: List of package names (possibly with duplicates or empty strings)

    Returns:
        Cleaned list of unique package names
    """
    if not packages:
        return []

    # Remove empty strings and strip whitespace
    cleaned = [pkg.strip() for pkg in packages if pkg and pkg.strip()]

    # Remove duplicates while preserving order
    seen = set()
    unique_packages = []
    for pkg in cleaned:
        pkg_lower = pkg.lower()
        if pkg_lower not in seen:
            seen.add(pkg_lower)
            unique_packages.append(pkg)

    # Validate each package name
    valid_packages = [pkg for pkg in unique_packages if validate_package_name(pkg)]

    return valid_packages


__all__ = [
    "EMAIL_REGEX",
    "ProjectNameProblem",
    "project_name_problem",
    "sanitize_custom_packages",
    "validate_email_format",
    "validate_feature_compatibility",
    "validate_package_name",
    "validate_project_name",
]
