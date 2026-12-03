"""Router registration helpers."""

import ast
import os
from pathlib import Path
from typing import Dict, Iterable, Iterator, Optional, Sequence, Tuple

from fastapi_fastkit.backend.route_format import wrap_call, wrap_import
from fastapi_fastkit.backend.route_plan import RoutePlan
from fastapi_fastkit.utils.output import print_info, print_warning
from fastapi_fastkit.utils.textio import read_text_preserving_newlines

#: Content of an API router module ``addroute`` has to create. The anchors
#: let the import land in its own isort section and the registration below
#: the router, so the new module is ruff-clean.
NEW_API_ROUTER = (
    "from fastapi import APIRouter\n"
    "\n"
    "# fastkit:imports\n"
    "\n"
    "api_router = APIRouter()\n"
    "# fastkit:routes\n"
)


def _parse_module(content: str) -> ast.Module:
    try:
        return ast.parse(content)
    except SyntaxError:
        statements: list[ast.stmt] = []
        for line in content.splitlines():
            try:
                statements.extend(ast.parse(line.strip()).body)
            except SyntaxError:
                continue
        return ast.Module(body=statements, type_ignores=[])


#: Modules whose ``TYPE_CHECKING`` is False at runtime.
TYPING_MODULES = frozenset({"typing", "typing_extensions"})


def typing_names(tree: ast.AST) -> frozenset[str]:
    """The names ``typing`` / ``typing_extensions`` are bound to in a module:
    the module names themselves plus aliases (``import typing as t``)."""
    names = set(TYPING_MODULES)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(
                item.asname
                for item in node.names
                if item.name in TYPING_MODULES and item.asname
            )
    return frozenset(names)


def static_truth(
    test: ast.expr, typing_aliases: frozenset[str] = TYPING_MODULES
) -> Optional[bool]:
    """The value an ``if`` test always has, or None when it depends on runtime.

    ``False`` / ``0`` / ``None`` and ``TYPE_CHECKING`` (the bare name, or the
    attribute of ``typing`` / ``typing_extensions`` under one of
    ``typing_aliases``) are always false at runtime; ``True`` and other
    non-zero number constants are always true. ``config.TYPE_CHECKING`` is
    an ordinary runtime value.
    """
    if isinstance(test, ast.Constant) and (
        test.value is None or isinstance(test.value, (bool, int))
    ):
        return bool(test.value)
    if isinstance(test, ast.Name) and test.id == "TYPE_CHECKING":
        return False
    if (
        isinstance(test, ast.Attribute)
        and test.attr == "TYPE_CHECKING"
        and isinstance(test.value, ast.Name)
        and test.value.id in typing_aliases
    ):
        return False
    return None


def live_branches(
    node: ast.If, typing_aliases: frozenset[str] = TYPING_MODULES
) -> list[ast.stmt]:
    """The statements of an ``if`` that can run: dead branches are dropped."""
    truth = static_truth(node.test, typing_aliases)
    if truth is True:
        return list(node.body)
    if truth is False:
        return list(node.orelse)
    return list(node.body) + list(node.orelse)


def reachable_nodes(
    node: ast.AST, typing_aliases: Optional[frozenset[str]] = None
) -> Iterator[ast.AST]:
    """Like :func:`ast.walk`, without the branches that never run.

    Function bodies are kept: whether a function (an app factory, say) is
    called cannot be decided statically.

    :param typing_aliases: See :func:`typing_names`; computed from ``node``
        when omitted
    """
    aliases = typing_names(node) if typing_aliases is None else typing_aliases
    yield node
    children: Iterable[ast.AST]
    if isinstance(node, ast.If):
        children = [node.test, *live_branches(node, aliases)]
    else:
        children = ast.iter_child_nodes(node)
    for child in children:
        yield from reachable_nodes(child, aliases)


def _router_argument(call: ast.Call) -> ast.expr | None:
    if call.args:
        return call.args[0]
    return next((item.value for item in call.keywords if item.arg == "router"), None)


def plan_router_registration(
    plan: RoutePlan,
    project_layout: Dict[str, str],
    import_line: str,
    statement: str,
) -> None:
    """Plan the import and registration of a router in the API router module.

    Both lines are inserted at module level in a form isort and black keep:
    on one line while they fit in 88 columns, wrapped (the import in
    isort's vertical hanging indent, the call with a magic trailing comma)
    when a long route name pushes them past it.
    """

    from fastapi_fastkit.backend.main import insert_import_line, insert_statement_line

    import_line = wrap_import(import_line)
    statement = wrap_call(statement)

    api_dir = Path(project_layout["api_dir"])
    init = api_dir / "__init__.py"
    if not plan.exists(str(init)):
        plan.write(str(init), "")
    target = str(project_layout["api_router_file"])
    content = plan.read(target) or ""
    if not content.strip():
        content = NEW_API_ROUTER
    registration = ast.parse(statement).body[0]
    existing = None
    if isinstance(registration, ast.Expr) and isinstance(registration.value, ast.Call):
        expected = registration.value
        expected_router = _router_argument(expected)
        existing = next(
            (
                node
                for node in reachable_nodes(_parse_module(content))
                if isinstance(node, ast.Call)
                and ast.dump(node.func) == ast.dump(expected.func)
                and (argument := _router_argument(node)) is not None
                and expected_router is not None
                and ast.dump(argument) == ast.dump(expected_router)
            ),
            None,
        )
        if existing is not None:
            current_options = {
                item.arg: ast.dump(item.value)
                for item in existing.keywords
                if item.arg != "router"
            }
            expected_options = {
                item.arg: ast.dump(item.value)
                for item in expected.keywords
                if item.arg != "router"
            }
            # Compare the extra positional arguments by structure: AST nodes
            # themselves compare by identity, so two equal calls would
            # always look different.
            if current_options != expected_options or [
                ast.dump(arg) for arg in existing.args[1:]
            ] != [ast.dump(arg) for arg in expected.args[1:]]:
                plan.note(
                    f"Keeping existing router registration in {plan.display(target)} "
                    "with its current prefix and options."
                )
    updated = insert_import_line(content, import_line)
    if existing is None:
        updated = insert_statement_line(updated, statement)
    plan.write(target, updated)


def print_plan_notes(plan: RoutePlan) -> None:
    """Print the notes a plan collected (kept files, kept registrations)."""
    for level, message in plan.notes:
        if level == "warning":
            print_warning(message)
        else:
            print_info(message)


def register_router(
    project_layout: Dict[str, str], import_line: str, statement: str
) -> None:
    """Register a router in the API router module (plan and apply)."""
    plan = RoutePlan()
    plan_router_registration(plan, project_layout, import_line, statement)
    print_plan_notes(plan)
    plan.apply()


def _bound_names(tree: ast.Module) -> set[str]:
    occupied: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            occupied.update(item.asname or item.name for item in node.names)
        elif isinstance(node, ast.Import):
            occupied.update(
                item.asname or item.name.split(".")[0] for item in node.names
            )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            occupied.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            occupied.update(
                target.id for target in targets if isinstance(target, ast.Name)
            )
    return occupied


def existing_router_import(
    content: str, modules: Sequence[Tuple[int, str]], name: str
) -> Optional[str]:
    """Return the import line already binding ``name`` from one of ``modules``.

    ``modules`` lists equivalent spellings as ``(level, module)`` pairs, e.g.
    ``(0, "src.api.routes")`` and ``(1, "routes")`` for ``from .routes``,
    so a project wired by an older fastkit keeps its relative import instead
    of getting a second binding of the same router.
    """
    for node in _parse_module(content).body:
        if not isinstance(node, ast.ImportFrom):
            continue
        if (node.level, node.module or "") not in modules:
            continue
        for imported in node.names:
            if imported.name == name:
                module = "." * node.level + (node.module or "")
                alias = f" as {imported.asname}" if imported.asname else ""
                return f"from {module} import {name}{alias}"
    return None


def router_alias(
    file: str,
    module: str,
    name: str,
    preferred: str,
    plan: Optional[RoutePlan] = None,
) -> str:
    """Reuse the router import alias or choose an unused name."""

    if plan is not None:
        content = plan.read(file)
    else:
        content = (
            read_text_preserving_newlines(file)[0] if os.path.isfile(file) else None
        )
    if content is None:
        return preferred
    tree = _parse_module(content)
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == module:
            for imported in node.names:
                if imported.name == name:
                    return imported.asname or name
    occupied = _bound_names(tree)
    alias = preferred
    counter = 2
    while alias in occupied:
        alias = f"{preferred}_{counter}"
        counter += 1
    return alias
