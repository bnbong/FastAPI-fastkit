# --------------------------------------------------------------------------
# Helpers shared by the ``fastkit init`` tests.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from pathlib import Path
from typing import Dict, List, Sequence

from click.testing import CliRunner, Result

from fastapi_fastkit.cli import fastkit_cli

#: Files whose content differs between two generations of the same project.
VOLATILE_FILES = frozenset({".env"})


def run_init(
    workspace: Path, args: Sequence[str], answers: Sequence[str] = ()
) -> Result:
    """Run ``fastkit init`` in ``workspace``; ``answers`` are typed lines."""
    previous = os.getcwd()
    os.chdir(workspace)
    try:
        text = "".join(f"{answer}\n" for answer in answers) if answers else None
        return CliRunner().invoke(fastkit_cli, ["init", *args], input=text)
    finally:
        os.chdir(previous)


#: Every Unicode box-drawing character. Rich draws rounded and heavy boxes
#: on most terminals and square ones on a legacy Windows console (where the
#: CI runs), so helpers must not depend on one box style.
BOX_DRAWING = frozenset(chr(code) for code in range(0x2500, 0x2580))


def flat(output: str) -> str:
    """Output with Rich panel and table borders and line breaks removed."""
    output = "".join(" " if char in BOX_DRAWING else char for char in output)
    return " ".join(output.split())


def tree(root: Path) -> Dict[str, bytes]:
    """Relative path -> content of every generated file (volatile ones empty)."""
    files: Dict[str, bytes] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        relative = path.relative_to(root).as_posix()
        files[relative] = b"" if path.name in VOLATILE_FILES else path.read_bytes()
    return files


def summary_rows(output: str) -> List[str]:
    """The setting names of the "Project summary" table, in order.

    Works for every box style: rows are the lines that start with a
    vertical border, the header row (``Setting | Value``) is the one before
    the first horizontal rule.
    """
    section = output.split("Project summary", 1)[1]
    rows: List[str] = []
    for line in section.splitlines():
        first = line[:1]
        if first not in BOX_DRAWING:
            continue
        if first in "└┗╰":
            break
        if first in "├┡╞┣":
            rows = []  # what came before was the header
            continue
        if first in "│┃":
            setting = line[1:].replace("┃", "│").split("│")[0].strip()
            if setting:
                rows.append(setting)
    return rows
