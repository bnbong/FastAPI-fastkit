# --------------------------------------------------------------------------
# Import ordering and wrapping for the code ``fastkit addroute`` writes.
#
# The route templates are black-formatted for ordinary names. Two things
# depend on the names substituted into them and are handled here, in the
# form isort (black profile) and black give them: the order of imports (a
# module named after the route may sort before or after its neighbours) and
# the length of import lines, including the import and registration lines
# inserted into the API router module.
#
# Other lines are not reformatted: a long route or entity name gives valid,
# working code, but some of its lines may be longer than black leaves them.
# tests/test_backends/test_route_generated_format.py states the name lengths
# whose output is in black's format.
# --------------------------------------------------------------------------
import ast
import re
from typing import List, Tuple, Union

LINE_LENGTH = 88

#: A natural sort key: text and numbers alternate, starting with text.
NaturalKey = Tuple[Union[str, int], ...]


def natural_key(text: str) -> NaturalKey:
    """isort's natural, case-insensitive sort key (``item2`` < ``item10``)."""
    return tuple(
        int(part) if part.isdigit() else part
        for part in re.split(r"(\d+)", text.lower())
    )


def _import_key(node: ast.stmt) -> Tuple[int, int, NaturalKey]:
    """``from __future__`` first (Python requires it), then ``import x``
    before ``from x import y``, then by module name."""
    if isinstance(node, ast.Import):
        return 1, 0, natural_key(node.names[0].name)
    assert isinstance(node, ast.ImportFrom)
    future = node.level == 0 and node.module == "__future__"
    return 0 if future else 1, 1, natural_key("." * node.level + (node.module or ""))


def wrap_import(statement: str, line_length: int = LINE_LENGTH) -> str:
    """isort's vertical hanging indent for a ``from`` import that is too long.

    ``from a import b as c`` longer than the limit becomes::

        from a import (
            b as c,
        )

    Shorter imports, already wrapped ones, ``import x`` statements and
    imports with comments are returned unchanged.
    """
    if len(statement) <= line_length or "\n" in statement or "#" in statement:
        return statement
    match = re.fullmatch(r"(from\s+\S+\s+import)\s+([^()]+)", statement.strip())
    if match is None:
        return statement
    names = [name.strip() for name in match.group(2).split(",") if name.strip()]
    body = "".join(f"    {name},\n" for name in names)
    return f"{match.group(1)} (\n{body})"


def wrap_call(statement: str, line_length: int = LINE_LENGTH) -> str:
    """A one-argument call statement exploded with a magic trailing comma.

    ``api_router.include_router(orders_router)`` is returned as it is while
    it fits; past the limit it becomes::

        api_router.include_router(
            orders_router,
        )

    which black keeps at any length. Anything else is returned unchanged.
    """
    if len(statement) <= line_length or "\n" in statement:
        return statement
    match = re.fullmatch(r"([\w.]+)\(([\w.]+)\)", statement.strip())
    if match is None:
        return statement
    return f"{match.group(1)}(\n    {match.group(2)},\n)"


def wrap_imports(content: str, line_length: int = LINE_LENGTH) -> str:
    """Apply :func:`wrap_import` to every too-long top-level import line."""
    return "\n".join(
        wrap_import(line, line_length) if line.startswith("from ") else line
        for line in content.split("\n")
    )


def sort_imports(content: str) -> str:
    """Sort each run of adjacent top-level imports the way isort orders them.

    A run ends at a blank line, a comment line or any other statement, so
    the sections the template separates stay apart. A module that does not
    parse is returned unchanged.
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return content
    lines = content.split("\n")
    runs: List[List[ast.stmt]] = []
    for node in tree.body:
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            runs.append([])
            continue
        if runs and runs[-1] and (runs[-1][-1].end_lineno or 0) + 1 == node.lineno:
            runs[-1].append(node)
        else:
            runs.append([node])
    for run in reversed([run for run in runs if len(run) > 1]):
        start = run[0].lineno - 1
        stop = run[-1].end_lineno or run[-1].lineno
        chunks = [
            lines[node.lineno - 1 : node.end_lineno or node.lineno]
            for node in sorted(run, key=_import_key)
        ]
        lines[start:stop] = [row for chunk in chunks for row in chunk]
    return "\n".join(lines)


__all__ = [
    "LINE_LENGTH",
    "NaturalKey",
    "natural_key",
    "sort_imports",
    "wrap_imports",
    "wrap_call",
    "wrap_import",
]
