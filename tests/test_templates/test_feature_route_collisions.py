# --------------------------------------------------------------------------
# Route-collision regression test for generated feature routers.
#
# Every preset is generated with all route-registering features selected
# (no virtualenv, no install). The generated sources are then read with
# ``ast`` only, nothing is imported: routers, their prefixes, the route
# decorators and the ``include_router`` chain starting at the entrypoint
# ``app`` are resolved statically, and the test asserts that no two mounted
# routes claim the same method and path (or overlap through a path
# parameter), and that no generated feature router claims a route the base
# template serves. This guards against feature fragments shadowing an API
# the base template already ships, such as the pagination demo on
# ``GET /api/v1/items`` that used to be mounted in front of the
# domain-starter items domain. It also pins the v2.0.0 layout: feature
# routers carry only their resource prefix and are mounted under the
# preset's ``API_V1_PREFIX``; probes, ``/metrics`` and ``/ws`` stay at the
# root.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import json
import os
import re
import tomllib
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pytest
from click.testing import CliRunner

from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)
from fastapi_fastkit.cli import fastkit_cli

_ROUTE_METHODS = {
    "get": "GET",
    "post": "POST",
    "put": "PUT",
    "patch": "PATCH",
    "delete": "DELETE",
    "head": "HEAD",
    "options": "OPTIONS",
    "websocket": "WS",
}

#: Presets whose base template ships an items collection.
_SHIPS_ITEMS = {"classic-layered", "domain-starter"}

#: ``(module, attribute)`` naming one router (or the ``FastAPI`` app).
RouterRef = Tuple[str, str]


def _route_config(preset: str, auth: str) -> Dict[str, object]:
    """Every selectable feature that registers a router or route."""
    return {
        "project_name": "routeapp",
        "author": "bnbong",
        "author_email": "bbbong9@gmail.com",
        "description": "route collision check",
        "package_manager": "pip",
        "preset": preset,
        "database": {"type": "PostgreSQL"},
        "authentication": {"type": auth},
        "async_tasks": {"type": "Celery"},
        "caching": {"type": "Redis"},
        "monitoring": "Prometheus",
        "logging": {"type": "structured"},
        "testing": "Advanced",
        "migrations": {"type": "Alembic"},
        "tooling": ["ruff"],
        "utilities": ["CORS", "Rate-Limiting", "WebSocket", "Pagination"],
    }


def _generate(config: Dict[str, object], workspace: Path) -> Path:
    config_path = workspace / "fastkit.config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    previous = os.getcwd()
    os.chdir(workspace)
    try:
        result = CliRunner().invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )
    finally:
        os.chdir(previous)
    project = workspace / str(config["project_name"])
    assert result.exit_code == 0, result.output
    assert project.is_dir(), result.output
    return project


class _Module:
    """What one generated module contributes to the route graph."""

    def __init__(self, name: str, tree: ast.Module) -> None:
        self.name = name
        self.tree = tree
        #: local name -> (source module, imported attribute)
        self.imports: Dict[str, Tuple[str, str]] = {}
        #: local router name -> prefix expression (``None`` for the app)
        self.routers: Dict[str, Optional[ast.expr]] = {}
        self.routes: Dict[str, List[Tuple[str, str]]] = {}
        #: (parent router name, child expression, prefix expression)
        self.includes: List[Tuple[str, ast.expr, Optional[ast.expr]]] = []


def _call_name(node: ast.expr) -> Optional[str]:
    if isinstance(node, ast.Call):
        func = node.func
        if isinstance(func, ast.Name):
            return func.id
        if isinstance(func, ast.Attribute):
            return func.attr
    return None


def _keyword(call: ast.Call, name: str) -> Optional[ast.expr]:
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return None


def _load_modules(project: Path) -> Dict[str, _Module]:
    modules: Dict[str, _Module] = {}
    for source in sorted((project / "src").rglob("*.py")):
        relative = source.relative_to(project).with_suffix("")
        parts = list(relative.parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        name = ".".join(parts)
        tree = ast.parse(source.read_text(encoding="utf-8"), str(source))
        modules[name] = _scan_module(name, tree)
    return modules


def _scan_module(name: str, tree: ast.Module) -> _Module:
    module = _Module(name, tree)
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                module.imports[alias.asname or alias.name] = (node.module, alias.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                callee = _call_name(node.value)
                if callee == "APIRouter":
                    assert isinstance(node.value, ast.Call)
                    module.routers[target.id] = _keyword(node.value, "prefix")
                elif callee == "FastAPI":
                    module.routers[target.id] = None
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in node.decorator_list:
                if not (
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and isinstance(decorator.func.value, ast.Name)
                    and decorator.func.attr in _ROUTE_METHODS
                ):
                    continue
                path = decorator.args[0] if decorator.args else None
                assert isinstance(path, ast.Constant), ast.dump(decorator)
                module.routes.setdefault(decorator.func.value.id, []).append(
                    (_ROUTE_METHODS[decorator.func.attr], str(path.value))
                )

    # ``include_router`` / Prometheus ``expose`` may sit inside ``if`` blocks
    # or the lifespan function, so walk the whole tree for those calls.
    for call in ast.walk(tree):
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)):
            continue
        if call.func.attr == "include_router" and isinstance(call.func.value, ast.Name):
            module.includes.append(
                (call.func.value.id, call.args[0], _keyword(call, "prefix"))
            )
        elif call.func.attr == "expose" and call.args:
            app = call.args[0]
            assert isinstance(app, ast.Name)
            module.routes.setdefault(app.id, []).append(("GET", "/metrics"))
    return module


def _string_constants(modules: Dict[str, _Module]) -> Dict[str, str]:
    """``NAME = "..."`` / ``NAME: str = "..."`` anywhere (settings classes)."""
    constants: Dict[str, str] = {}
    for module in modules.values():
        for node in ast.walk(module.tree):
            target: Optional[ast.expr] = None
            value: Optional[ast.expr] = None
            if isinstance(node, ast.AnnAssign):
                target, value = node.target, node.value
            elif isinstance(node, ast.Assign) and len(node.targets) == 1:
                target, value = node.targets[0], node.value
            if (
                isinstance(target, ast.Name)
                and isinstance(value, ast.Constant)
                and isinstance(value.value, str)
                and target.id.isupper()
            ):
                constants[target.id] = value.value
    return constants


def _prefix(expr: Optional[ast.expr], constants: Dict[str, str]) -> str:
    if expr is None:
        return ""
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value
    name = expr.attr if isinstance(expr, ast.Attribute) else getattr(expr, "id", "")
    assert name in constants, f"cannot resolve prefix {ast.dump(expr)}"
    return constants[name]


def _resolve_name(
    modules: Dict[str, _Module], module_name: str, local: str
) -> Optional[RouterRef]:
    """Follow ``local`` in ``module_name`` to the module defining it."""
    seen: Set[RouterRef] = set()
    while (module_name, local) not in seen:
        seen.add((module_name, local))
        module = modules.get(module_name)
        if module is None:
            return None
        if local in module.routers:
            return (module_name, local)
        if local not in module.imports:
            return None
        module_name, local = module.imports[local]
    return None


def _resolve_child(
    modules: Dict[str, _Module], module: _Module, expr: ast.expr
) -> RouterRef:
    if isinstance(expr, ast.Name):
        ref = _resolve_name(modules, module.name, expr.id)
    elif isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
        # ``health.router`` where ``health`` is an imported submodule.
        source, attr = module.imports[expr.value.id]
        ref = _resolve_name(modules, f"{source}.{attr}", expr.attr)
    else:
        ref = None
    assert ref is not None, f"{module.name}: cannot resolve {ast.dump(expr)}"
    return ref


def _mounted_routes(project: Path) -> List[Tuple[str, str, str]]:
    """``(method, full path, defining router)`` for everything ``app`` mounts."""
    pyproject = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))
    app_module, app_attr = pyproject["tool"]["fastapi-fastkit"]["app_module"].split(
        ":", 1
    )
    modules = _load_modules(project)
    constants = _string_constants(modules)

    collected: List[Tuple[str, str, str]] = []

    def visit(ref: RouterRef, prefix: str, depth: int) -> None:
        assert depth < 10, f"include_router cycle at {ref}"
        module = modules[ref[0]]
        full_prefix = prefix + _prefix(module.routers[ref[1]], constants)
        for method, path in module.routes.get(ref[1], []):
            collected.append((method, full_prefix + path, f"{ref[0]}:{ref[1]}"))
        for parent, child, include_prefix in module.includes:
            if parent != ref[1]:
                continue
            child_ref = _resolve_child(modules, module, child)
            visit(
                child_ref, full_prefix + _prefix(include_prefix, constants), depth + 1
            )

    visit((app_module, app_attr), "", 0)
    return collected


_PARAM = re.compile(r"^\{[^}]+\}$")


def _overlaps(left: str, right: str) -> bool:
    """True when one path can match a request meant for the other."""
    left_parts = left.rstrip("/").split("/")
    right_parts = right.rstrip("/").split("/")
    if len(left_parts) != len(right_parts):
        return False
    return all(
        a == b or _PARAM.match(a) or _PARAM.match(b)
        for a, b in zip(left_parts, right_parts)
    )


def _more_specific(first: str, later: str) -> bool:
    """``first`` has a literal wherever ``later`` differs (``/me`` vs ``/{id}``).

    FastAPI tries routes in the order they were added, so a literal route
    added before a parametrised one is answered first and the parametrised
    route still serves every other value: the documented ``/users/me``
    pattern, not a collision.
    """
    first_parts = first.rstrip("/").split("/")
    later_parts = later.rstrip("/").split("/")
    return first != later and all(
        a == b or (not _PARAM.match(a) and _PARAM.match(b))
        for a, b in zip(first_parts, later_parts)
    )


def _collisions(routes: List[Tuple[str, str, str]]) -> List[str]:
    found = []
    for index, (method, path, owner) in enumerate(routes):
        for other_method, other_path, other_owner in routes[index + 1 :]:
            if _more_specific(path, other_path):
                continue
            if method == other_method and _overlaps(path, other_path):
                found.append(
                    f"{method} {path} ({owner}) vs {other_path} ({other_owner})"
                )
    return found


def _base_config(preset: str) -> Dict[str, object]:
    """The preset with nothing that registers a route of its own."""
    config = _route_config(preset, "JWT")
    config["authentication"] = {"type": "None"}
    config["utilities"] = []
    config["async_tasks"] = {"type": "None"}
    config["caching"] = {"type": "None"}
    config["monitoring"] = "None"
    return config


def _is_generated_feature(owner: str) -> bool:
    """Routers fastkit generates for a feature (not the template, not main)."""
    module = owner.split(":", 1)[0]
    return ".features." in module or module.endswith((".auth.router", ".main"))


@pytest.mark.parametrize("auth", ["JWT", "Session-based", "OAuth2"])
@pytest.mark.parametrize("preset", PresetLayoutStrategist.supported_presets())
def test_generated_routes_do_not_collide(
    preset: str, auth: str, tmp_path: Path
) -> None:
    # given
    project = _generate(_route_config(preset, auth), tmp_path)

    # when
    routes = _mounted_routes(project)

    # then: the resolver actually reached the generated feature routers,
    # business routes are versioned and infrastructure stays at the root
    pairs = {(method, path) for method, path, _ in routes}
    for expected in (
        ("POST", "/api/v1/tasks"),
        ("GET", "/api/v1/tasks/{task_id}"),
        ("GET", "/api/v1/cache/expensive"),
        ("GET", "/api/v1/connections"),
        ("WS", "/ws"),
        ("GET", "/health"),
        ("GET", "/ready"),
        ("GET", "/metrics"),
        ("GET", "/api/v1/users/me"),
        ("POST", "/api/v1/auth/logout" if auth != "JWT" else "/api/v1/auth/token"),
    ):
        assert expected in pairs, (expected, sorted(pairs))
    generated = [path for _, path, owner in routes if ".features." in owner]
    assert all(
        path.startswith("/api/v1/") or path in ("/ws", "/ready") for path in generated
    ), generated
    assert not any("pagination" in owner for _, _, owner in routes)
    if preset in _SHIPS_ITEMS:
        assert ("GET", "/api/v1/items") in pairs, sorted(pairs)

    # and no two mounted routes compete for the same request
    assert _collisions(routes) == []


@pytest.mark.parametrize("preset", PresetLayoutStrategist.supported_presets())
def test_no_generated_router_claims_a_base_template_route(
    preset: str, tmp_path: Path
) -> None:
    # given: the routes the preset serves without any route-adding feature
    (tmp_path / "base").mkdir()
    (tmp_path / "full").mkdir()
    base = _mounted_routes(_generate(_base_config(preset), tmp_path / "base"))
    assert base, "no base-template routes were collected"

    # when: every route-registering feature is selected
    full = _mounted_routes(
        _generate(_route_config(preset, "OAuth2"), tmp_path / "full")
    )
    generated = [route for route in full if _is_generated_feature(route[2])]
    assert generated, "no generated feature routes were collected"

    # then
    claimed = [
        f"{method} {path} ({owner}) vs base {base_path} ({base_owner})"
        for method, path, owner in generated
        for base_method, base_path, base_owner in base
        if method == base_method and owner != base_owner and _overlaps(path, base_path)
    ]
    assert claimed == []


@pytest.mark.parametrize("preset", PresetLayoutStrategist.supported_presets())
def test_pagination_selection_generates_no_router(preset: str, tmp_path: Path) -> None:
    # given: a saved config that still selects Pagination
    config = _route_config(preset, "JWT")
    config["utilities"] = ["Pagination"]
    config_path = tmp_path / "fastkit.config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    # when: a dry run and a real run with the same configuration
    previous = os.getcwd()
    os.chdir(tmp_path)
    try:
        dry = CliRunner().invoke(
            fastkit_cli,
            ["init", "--config", str(config_path), "--no-venv", "--dry-run"],
        )
        real = CliRunner().invoke(
            fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
        )
    finally:
        os.chdir(previous)
    project = tmp_path / str(config["project_name"])

    # then: it is accepted, explained once, and generates no demo router
    assert dry.exit_code == 0, dry.output
    assert real.exit_code == 0, real.output
    assert " ".join(real.output.split()).count("paginated by default") == 1
    main_text = (
        project / PresetLayoutStrategist(preset).profile.main_py_relpath
    ).read_text(encoding="utf-8")
    assert "pagination" not in main_text
    assert list(project.rglob("features/pagination.py")) == []
    assert "fastapi-pagination" not in (project / "pyproject.toml").read_text(
        encoding="utf-8"
    )
    # every preset has the shared Page model for list endpoints
    assert list(project.rglob("core/pagination.py"))
