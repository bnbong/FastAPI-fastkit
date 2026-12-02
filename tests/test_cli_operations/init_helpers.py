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


def flat(output: str) -> str:
    """Output with Rich panel and table borders and line breaks removed."""
    for border in "│╭╮╰╯─┃┏┓┗┛━┡┩╇╈┳┻┼┬┴":
        output = output.replace(border, " ")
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
    """The setting names of the "Project summary" table, in order."""
    section = output.split("Project summary", 1)[1]
    rows = []
    for line in section.splitlines():
        if line.startswith("└"):
            break
        if line.startswith("│"):
            setting = line.strip("│").split("│")[0].strip()
            if setting:
                rows.append(setting)
    return rows
