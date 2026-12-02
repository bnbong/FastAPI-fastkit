# --------------------------------------------------------------------------
# requirements.txt / requirements-dev.txt rendering.
#
# ``requirements.txt`` lists the runtime dependencies (the Docker image
# installs it) and ``requirements-dev.txt`` pulls those in with
# ``-r requirements.txt`` and adds the development tools (tests, linters).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path
from typing import List, Sequence, Union

from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.utils.logging import debug_log
from fastapi_fastkit.utils.textio import write_generated_text

#: Runtime dependencies, one requirement per line.
REQUIREMENTS_FILE = "requirements.txt"
#: ``-r requirements.txt`` plus the development dependencies.
REQUIREMENTS_DEV_FILE = "requirements-dev.txt"


def render_requirements(requirements: Sequence[str]) -> str:
    """One requirement per line, each line ending in a newline."""
    return "".join(f"{requirement}\n" for requirement in requirements)


def render_dev_requirements(dev: Sequence[str]) -> str:
    """``-r requirements.txt`` followed by the development requirements."""
    return f"-r {REQUIREMENTS_FILE}\n" + render_requirements(dev)


def write_requirements_files(
    project_dir: Union[str, Path],
    runtime: Sequence[str],
    dev: Sequence[str],
) -> List[str]:
    """
    Write ``requirements.txt`` and ``requirements-dev.txt`` into a project.

    ``requirements-dev.txt`` is always written, even when ``dev`` is empty
    (it then holds only the ``-r requirements.txt`` line), so development
    instructions can always point at it.

    :param project_dir: Project root
    :param runtime: Runtime requirements, written as given
    :param dev: Development requirements, written as given
    :return: The names of the files written, relative to ``project_dir``
    :raises BackendExceptions: if a file cannot be written
    """
    root = Path(project_dir)
    files = (
        (REQUIREMENTS_FILE, render_requirements(runtime)),
        (REQUIREMENTS_DEV_FILE, render_dev_requirements(dev)),
    )
    for name, content in files:
        try:
            write_generated_text(root / name, content)
        except (OSError, UnicodeEncodeError) as e:
            debug_log(f"Error generating {name}: {e}", "error")
            raise BackendExceptions(f"Failed to generate {name}: {str(e)}")
    debug_log(
        f"Generated {REQUIREMENTS_FILE} ({len(runtime)} entries) and "
        f"{REQUIREMENTS_DEV_FILE} ({len(dev)} entries) in {root}",
        "info",
    )
    return [name for name, _ in files]


__all__ = [
    "REQUIREMENTS_DEV_FILE",
    "REQUIREMENTS_FILE",
    "render_dev_requirements",
    "render_requirements",
    "write_requirements_files",
]
