# --------------------------------------------------------------------------
# Defaults the CLI fills in for ``fastkit init`` from the machine it runs
# on: the git identity and the package manager.
#
# This is the only module that reads ``git config`` or probes for uv when a
# project is created. The generation layer never imports it, so the browser
# generator and tests get plain values instead.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import subprocess
from typing import Tuple

from fastapi_fastkit.backend.interactive.validators import validate_email_format
from fastapi_fastkit.backend.package_managers.uv_manager import UvManager
from fastapi_fastkit.utils.platform import resolve_command

#: Seconds a ``git config`` lookup may take before it counts as missing.
GIT_TIMEOUT = 5


def _git_config(key: str) -> str:
    """The value of ``git config --get <key>``, or "" when there is none."""
    try:
        completed = subprocess.run(
            resolve_command(["git", "config", "--get", key]),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=GIT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        # FileNotFoundError (no git) is an OSError.
        return ""
    if completed.returncode != 0:
        return ""
    return (completed.stdout or "").strip()


def git_identity() -> Tuple[str, str]:
    """
    The author name and email from git.

    :return: ``(user.name, user.email)`` from ``git config --get``; "" for
        each missing part. An email fastkit would reject is dropped ("").
    """
    name = _git_config("user.name")
    email = _git_config("user.email")
    if email and not validate_email_format(email):
        email = ""
    return name, email


def default_package_manager() -> Tuple[str, str]:
    """
    The package manager to use when none was chosen.

    :return: ``("uv", "")`` when uv is installed, else
        ``("pip", "uv is not installed")``; the second item explains a
        fallback.
    """
    if UvManager(os.getcwd()).is_available():
        return "uv", ""
    return "pip", "uv is not installed"
