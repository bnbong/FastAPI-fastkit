# --------------------------------------------------------------------------
# Route generators for fastkit addroute.
#
# Both layouts plan every file in memory (see ``route_plan``) before
# anything is written: route modules, the shared ``core/pagination.py``, a
# test module, the API router registration and the ``main.py`` wiring.
# --------------------------------------------------------------------------
import ast
import keyword
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple, Union

from fastapi_fastkit.backend import main as backend
from fastapi_fastkit.backend.project_builder.preset_layout import PresetLayoutStrategist
from fastapi_fastkit.backend.route_format import (
    LINE_LENGTH,
    NaturalKey,
    natural_key,
    sort_imports,
    wrap_import,
    wrap_imports,
)
from fastapi_fastkit.backend.route_plan import RoutePlan
from fastapi_fastkit.backend.route_wiring import (
    plan_router_registration,
    print_plan_notes,
    router_alias,
)
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import settings
from fastapi_fastkit.utils.output import print_warning
from fastapi_fastkit.utils.project_meta import read_fastkit_metadata
from fastapi_fastkit.utils.textio import read_text_preserving_newlines

ROUTE_LAYOUTS = ("classic-layer", "domain")

_CLASSIC_PRESETS = ("classic-layered", "minimal", "single-module")


# ------------------------------------------------------------
# Layout resolution
# ------------------------------------------------------------


def _has_domains_package(project_dir: str) -> bool:
    package_dir = backend.resolve_project_layout(project_dir)["package_dir"]
    return os.path.isdir(os.path.join(package_dir, "domains"))


def resolve_route_layout(project_dir: str, layout: Optional[str] = None) -> str:
    """
    Resolve the route layout for a project.

    Order: the explicit option; the project metadata (the ``domain-starter``
    preset or template means domain, the other known presets mean classic);
    then the project itself: a ``domains/`` package next to ``main.py``
    means domain (``fastapi-sqlmodel``, ``fastapi-auth-jwt`` and projects
    without metadata); everything else gets the classic layout.
    """
    if layout is not None:
        if layout not in ROUTE_LAYOUTS:
            raise BackendExceptions(f"Unknown route layout: {layout!r}")
        return layout

    metadata = read_fastkit_metadata(project_dir)
    preset = metadata.get("preset")
    if preset == "domain-starter":
        return "domain"
    if preset in _CLASSIC_PRESETS:
        return "classic-layer"
    if not preset:
        domain_template = PresetLayoutStrategist("domain-starter").base_template
        if metadata.get("template") == domain_template:
            return "domain"
    if _has_domains_package(project_dir):
        return "domain"
    if preset:
        print_warning(f"Unknown preset {preset!r}; using classic-layer route layout.")
    return "classic-layer"


# ------------------------------------------------------------
# Names
# ------------------------------------------------------------

#: Words whose singular and plural are the same.
_UNCOUNTABLE = frozenset(
    {
        "data",
        "equipment",
        "feedback",
        "fish",
        "info",
        "information",
        "media",
        "metadata",
        "money",
        "news",
        "series",
        "sheep",
        "species",
        "software",
    }
)

#: Irregular plurals (lower case).
_IRREGULAR = {
    "analyses": "analysis",
    "children": "child",
    "criteria": "criterion",
    "feet": "foot",
    "geese": "goose",
    "halves": "half",
    "indices": "index",
    "knives": "knife",
    "leaves": "leaf",
    "lives": "life",
    "matrices": "matrix",
    "men": "man",
    "mice": "mouse",
    "people": "person",
    "phenomena": "phenomenon",
    "shelves": "shelf",
    "teeth": "tooth",
    "vertices": "vertex",
    "wives": "wife",
    "women": "woman",
}

_ENTITY_PATTERN = re.compile(r"[A-Z][A-Za-z0-9]*")

#: Route names are module names, URL segments and identifier parts at once.
_ROUTE_NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]*")


def singularize(word: str) -> str:
    """
    Best-effort English singular of one lower- or camel-case word.

    Unknown shapes are returned unchanged, which is always a valid name.
    """
    lower = word.lower()
    if lower in _UNCOUNTABLE:
        return word
    if lower in _IRREGULAR:
        singular = _IRREGULAR[lower]
        return word[0] + singular[1:] if word[:1].isupper() else singular
    for suffix in ("sses", "shes", "ches", "xes", "zzes"):
        if lower.endswith(suffix):
            return word[:-2]
    if lower.endswith("ies") and len(lower) > 4:
        return word[:-3] + "y"
    if lower.endswith("s") and not lower.endswith(("ss", "us", "is")):
        return word[:-1] if len(word) > 1 else word
    return word


def _pascal(part: str) -> str:
    return part[:1].upper() + part[1:]


def derive_entity_name(route_name: str) -> str:
    """
    Singular PascalCase class name for a route: ``orders`` -> ``Order``,
    ``health_checks`` -> ``HealthCheck``, ``news`` -> ``News``.

    The result always matches ``[A-Z][A-Za-z0-9]*`` and is never a keyword.
    """
    parts = [part for part in route_name.split("_") if part]
    if parts:
        parts[-1] = singularize(parts[-1])
    name = "".join(_pascal(part) for part in parts)
    if not name:
        return "Entity"
    if not name[0].isalpha():
        name = f"Entity{name}"
    if keyword.iskeyword(name):
        name = f"{name}Entity"
    return name


def _snake(name: str) -> str:
    """``HealthCheck`` -> ``health_check``; ``HTTPRequest`` -> ``http_request``."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name)
    return spaced.lower()


@dataclass(frozen=True)
class RouteNames:
    """Every name a generated route uses."""

    route: str
    entity: str

    @property
    def snake(self) -> str:
        return _snake(self.entity)

    @property
    def label(self) -> str:
        """Lower-case human name: ``health check``."""
        return self.snake.replace("_", " ")

    @property
    def title(self) -> str:
        """Capitalised human name for messages: ``Health check``."""
        return _pascal(self.label)

    @property
    def heading(self) -> str:
        """
        Title-cased human name for OpenAPI summaries: ``Health Check``, the
        casing FastAPI gives a summary it derives from a function name.
        """
        return self.label.title()

    @property
    def path(self) -> str:
        return f"/{self.route}"


def _is_keyword(name: str) -> bool:
    return keyword.iskeyword(name) or keyword.issoftkeyword(name)


def validate_route_name(route_name: str) -> None:
    """Validate the route name.

    The name becomes a module name, the URL segment (``/orders``) and part
    of every generated identifier, so it must be lower-case ASCII
    (``[a-z][a-z0-9_]*``: no leading underscore, so no dunder names either)
    and must not be a keyword or soft keyword.
    """
    if not _ROUTE_NAME_PATTERN.fullmatch(route_name):
        raise BackendExceptions(
            f"Route name {route_name!r} is not a valid Python identifier for a "
            "route: use lower-case ASCII letters, digits and underscores, "
            "starting with a letter (it becomes a module name and the URL "
            "segment)."
        )
    if _is_keyword(route_name):
        raise BackendExceptions(
            f"Route name {route_name!r} is a Python keyword and cannot be used "
            "as a Python identifier."
        )


def resolve_route_names(route_name: str, entity: Optional[str] = None) -> RouteNames:
    """Validate the route name and the optional ``--entity`` override.

    The entity class name (given or derived) must be ASCII PascalCase, and
    its snake_case form (used in identifiers such as ``order_id`` and in
    the item URL ``/{order_id}``) must be a plain lower-case identifier.
    """
    validate_route_name(route_name)
    if entity is not None and (
        not _ENTITY_PATTERN.fullmatch(entity) or _is_keyword(entity)
    ):
        raise BackendExceptions(
            f"Entity name {entity!r} must be a PascalCase class name "
            "(ASCII letters and digits, starting with an upper-case letter)"
        )
    names = RouteNames(route_name, entity or derive_entity_name(route_name))
    if not _ROUTE_NAME_PATTERN.fullmatch(names.snake) or _is_keyword(names.snake):
        source = (
            "Entity name" if entity else f"Entity name derived from {route_name!r},"
        )
        raise BackendExceptions(
            f"{source} {names.entity!r} gives the identifier {names.snake!r}, "
            "which cannot be used (a keyword or not a plain lower-case name); "
            "pass another class name with --entity."
        )
    return names


def _listdir_lower(directory: str) -> Dict[str, str]:
    """``{lower-cased name: name}`` of a directory's entries (empty if absent)."""
    try:
        return {entry.lower(): entry for entry in os.listdir(directory)}
    except OSError:
        return {}


def project_top_level_names(package_dir: str) -> Dict[str, str]:
    """Modules and packages directly inside the project package.

    ``{lower-cased module name: path}`` for every ``*.py`` file and every
    directory (regular or namespace package) of ``package_dir``, read from
    the project tree, so a route named like one of them (``main``,
    ``core``, ``api``, ``auth``, ``health``, ...) can be refused.
    """
    found: Dict[str, str] = {}
    for lowered, entry in _listdir_lower(package_dir).items():
        if entry.startswith((".", "_")):
            continue
        path = os.path.join(package_dir, entry)
        if os.path.isdir(path):
            found[lowered] = path
        elif lowered.endswith(".py"):
            found[lowered[:-3]] = path
    return found


def _existing_case_insensitive(path: str) -> Optional[str]:
    """The on-disk path matching ``path`` in any letter case, if one exists.

    Compared case-insensitively on every OS, so ``Orders.py`` blocks
    ``orders.py`` on Linux the same way as on macOS and Windows.
    """
    parent, name = os.path.split(path)
    if not parent or parent == path:
        return path if os.path.exists(path) else None
    if not os.path.isdir(parent):
        found_parent = _existing_case_insensitive(parent)
        if found_parent is None or not os.path.isdir(found_parent):
            return None
        parent = found_parent
    entry = _listdir_lower(parent).get(name.lower())
    return os.path.join(parent, entry) if entry is not None else None


def route_owned_paths(
    project_dir: str, project_layout: Dict[str, str], names: RouteNames, layout: str
) -> List[str]:
    """Files and directories that belong to one route only.

    Classic layout: ``api/routes/<route>.py``, ``crud/<route>.py`` and
    ``schemas/<route>.py``; domain layout: ``domains/<route>/``. Both: the
    test module ``tests/test_<route>.py``.
    """
    package_dir = project_layout["package_dir"]
    if layout == "domain":
        owned = [os.path.join(package_dir, "domains", names.route)]
    else:
        owned = [
            os.path.join(package_dir, *relative.split("/"), f"{names.route}.py")
            for relative in ("api/routes", "crud", "schemas")
        ]
    owned.append(os.path.join(project_dir, "tests", f"test_{names.route}.py"))
    return owned


def _check_route_name_is_free(
    project_dir: str, project_layout: Dict[str, str], names: RouteNames
) -> None:
    """Refuse a route named like a module or package of the project package."""
    taken = project_top_level_names(project_layout["package_dir"])
    clash = taken.get(names.route.lower())
    if clash is not None:
        shown = os.path.relpath(clash, project_dir).replace(os.sep, "/")
        raise BackendExceptions(
            f"Route name {names.route!r} collides with {shown}, an existing "
            "module or package of the project; choose another route name."
        )


# ------------------------------------------------------------
# Templates
# ------------------------------------------------------------


def _modules_dir() -> Path:
    return Path(settings.FASTKIT_TEMPLATE_ROOT) / "modules"


def _render(
    template: Path,
    replacements: Dict[str, str],
    edits: Sequence[Tuple[str, str]] = (),
) -> str:
    """Read a module template (any line endings) and fill its placeholders.

    ``edits`` are ``(old, new)`` replacements of template text applied
    first; each ``old`` must occur in the template exactly once.
    """
    if not template.is_file():
        raise BackendExceptions(
            f"Missing route template: {template.parent.name}/{template.name}"
        )
    content, _ = read_text_preserving_newlines(template)
    content = content.replace("\r\n", "\n")
    for old, new in edits:
        if content.count(old) != 1:
            raise BackendExceptions(
                f"Route template {template.parent.name}/{template.name} does "
                f"not contain the expected text {old.splitlines()[0]!r} once."
            )
        content = content.replace(old, new)
    for placeholder, value in replacements.items():
        content = content.replace(placeholder, value)
    return content


def _render_route_module(
    template: Path,
    replacements: Dict[str, str],
    edits: Sequence[Tuple[str, str]] = (),
) -> str:
    """Render a route template with its imports in isort form.

    Module names built from the route name (``src.schemas.<route>``) can
    sort before or after the template's other imports, and make an import
    too long for one line, so each import block is re-sorted and long
    imports are wrapped once the names are substituted.
    """
    return sort_imports(wrap_imports(_render(template, replacements, edits)))


#: Template text of the classic route modules that defines the repository
#: dependency in the route module, and what replaces it when the alias is
#: added to the project's ``api/deps.py`` instead (next to the example
#: ``items`` dependency).
_SHARED_DEPS_EDITS: Tuple[Tuple[str, str], ...] = (
    ("from typing import Annotated\n\n", ""),
    (
        "from fastapi import APIRouter, Depends, HTTPException,",
        "from fastapi import APIRouter, HTTPException,",
    ),
    (
        "from <package_root>.crud.<new_route> import (\n"
        "    <entity_class>Repository,\n"
        "    get_<entity_snake>_repository,\n"
        ")\n",
        "from <package_root>.api.deps import <entity_class>RepositoryDep\n",
    ),
    (
        "<entity_class>RepositoryDep = Annotated[\n"
        "    <entity_class>Repository,\n"
        "    Depends(get_<entity_snake>_repository),\n"
        "]\n\n",
        "",
    ),
)


#: Statements whose bodies run at module level (their bindings are global).
_BLOCK_STATEMENTS = (ast.If, ast.Try, ast.TryStar, ast.With, ast.For, ast.While)


def _module_level_statements(body: Sequence[ast.stmt]) -> List[ast.stmt]:
    """Every statement that runs at module level, nested blocks included
    (``if`` / ``try`` / ``with`` / ``for`` / ``while``, not functions or
    classes)."""
    found: List[ast.stmt] = []
    for node in body:
        found.append(node)
        if isinstance(node, _BLOCK_STATEMENTS):
            for field in ("body", "orelse", "finalbody"):
                found.extend(_module_level_statements(getattr(node, field, [])))
            for handler in getattr(node, "handlers", []):
                found.extend(_module_level_statements(handler.body))
    return found


def _target_names(target: ast.expr) -> Set[str]:
    """Names an assignment target binds (tuples, lists and ``*rest`` too)."""
    return {
        node.id
        for node in ast.walk(target)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }


def _module_bindings(tree: ast.Module) -> Tuple[Set[str], Set[str]]:
    """
    ``(imported, other)``: names bound at module level by imports, and by
    anything else (assignments, ``for`` / ``with`` targets, definitions).
    """
    imported: Set[str] = set()
    other: Set[str] = set()
    for node in _module_level_statements(tree.body):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imported.update(
                alias.asname or alias.name.split(".")[0] for alias in node.names
            )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            other.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                other |= _target_names(target)
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.For)):
            other |= _target_names(node.target)
        elif isinstance(node, ast.With):
            for item in node.items:
                if item.optional_vars is not None:
                    other |= _target_names(item.optional_vars)
        if isinstance(node, (ast.Try, ast.TryStar)):
            other.update(h.name for h in node.handlers if h.name)
    for walked in ast.walk(tree):
        if isinstance(walked, ast.NamedExpr):
            other |= _target_names(walked.target)
    return imported, other


def _import_key(node: ast.stmt) -> Tuple[int, int, NaturalKey]:
    """isort's order: ``import x`` before ``from x import y``, then by module
    (as :func:`fastapi_fastkit.backend.route_format.sort_imports` sorts)."""
    if isinstance(node, ast.Import):
        return 1, 0, natural_key(node.names[0].name)
    assert isinstance(node, ast.ImportFrom)
    future = node.level == 0 and node.module == "__future__"
    return 0 if future else 1, 1, natural_key("." * node.level + (node.module or ""))


def _import_insertion_line(tree: ast.Module, statement: str) -> int:
    """
    Where a new top-level import goes: inside the last block of adjacent
    top-level imports, before the first import that isort would put after
    it, else after the block. Existing imports never move.

    :return: 0-based index of the line the statement is inserted before
    """
    imports = [
        node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    block = [imports[-1]]
    for node in reversed(imports[:-1]):
        if (node.end_lineno or node.lineno) + 1 != block[0].lineno:
            break
        block.insert(0, node)
    key = _import_key(ast.parse(statement).body[0])
    for node in block:
        if _import_key(node) > key:
            return node.lineno - 1
    return block[-1].end_lineno or block[-1].lineno


def _with_repository_dependency(
    content: str, names: RouteNames, package_module: str
) -> Optional[str]:
    """
    ``api/deps.py`` with the route's repository dependency alias added.

    The layered template keeps its example ``ItemStoreDep`` there, so a
    generated route declares ``repository: <Entity>RepositoryDep`` the same
    way. The crud import goes into the module's last import block, before
    the first import that sorts after it (existing imports are not
    reordered), and the alias is appended on one line when it fits, else
    exploded with a magic trailing comma (black keeps both).

    :return: The new module text, or None when the module cannot take the
        alias: it does not parse, has no top-level import, does not import
        ``Annotated`` and ``Depends`` (or rebinds them), or already binds
        one of the names anywhere at module level
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return None
    entity, snake = names.entity, names.snake
    repository, getter = f"{entity}Repository", f"get_{snake}_repository"
    alias = f"{entity}RepositoryDep"
    imported, other = _module_bindings(tree)
    needed = {"Annotated", "Depends"}
    if not needed <= imported or needed & other:
        return None
    if {repository, getter, alias} & (imported | other):
        return None
    if not any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in tree.body):
        return None
    statement = wrap_import(
        f"from {package_module}.crud.{names.route} import {repository}, {getter}"
    )
    lines = content.split("\n")
    at = _import_insertion_line(tree, statement)
    lines[at:at] = statement.split("\n")
    single = f"{alias} = Annotated[{repository}, Depends({getter})]"
    definition = (
        single
        if len(single) <= LINE_LENGTH
        else f"{alias} = Annotated[\n    {repository},\n    Depends({getter}),\n]"
    )
    body = "\n".join(lines).rstrip("\n")
    return f"{body}\n\n\n{definition}\n"


def _module(package: str, *parts: str) -> str:
    return ".".join(part for part in (package, *parts) if part)


def _replacements(
    names: RouteNames, package_module: str, extra: Dict[str, str]
) -> Dict[str, str]:
    values = {
        "<package_root>": package_module,
        "<pagination_module>": _module(package_module, "core", "pagination"),
        "<responses_module>": _module(package_module, "core", "responses"),
        "<new_route>": names.route,
        "<entity_class>": names.entity,
        "<entity_snake>": names.snake,
        "<entity_label>": names.label,
        "<entity_title>": names.title,
        "<entity_heading>": names.heading,
        # Where the generated tests find the payload / error text in a body.
        "<data_key>": "",
        "<error_key>": '["detail"]',
    }
    values.update(extra)
    return values


#: Project modules every generated route imports, created when a project
#: generated by an older fastkit lacks them. The templates ship the same
#: files (``core/pagination.py``, ``core/responses.py``).
SHARED_CORE_MODULES = {
    "pagination.py": "the Page envelope and limit/offset parameters",
    "responses.py": "the error_responses() OpenAPI helper",
}


def shared_core_source(filename: str) -> str:
    """Canonical content of a shared ``core/`` module (``pagination.py``)."""
    return _render(_modules_dir() / "core" / f"{filename}-tpl", {})


def _plan_package_init(plan: RoutePlan, directory: str) -> None:
    """Plan ``__init__.py`` for a package directory ``addroute`` creates."""
    if not os.path.isdir(directory):
        plan.write(os.path.join(directory, "__init__.py"), "")


#: Modules (and the top-level function or class each must define) of a
#: project that wraps every JSON response in an envelope
#: (``fastapi-custom-response``): routes added to it return the same envelope
#: and document the enveloped errors.
_ENVELOPE_MODULES = {
    "<responses_module>": ("helper/exceptions.py", "error_responses"),
    "<success_module>": ("helper/responses.py", "success_response"),
    "<envelope_module>": ("schemas/base.py", "ResponseSchema"),
}


def _defines_top_level(path: str, name: str) -> bool:
    """Whether the module at ``path`` defines function or class ``name``.

    Read from the syntax tree, so both ``class ResponseSchema(BaseModel,
    Generic[T])`` (1.x projects) and ``class ResponseSchema[T](EnvelopeBase)``
    count, and a name that only appears in a comment or string does not.
    """
    try:
        content, _ = read_text_preserving_newlines(path)
        tree = ast.parse(content)
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return False
    return any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and node.name == name
        for node in tree.body
    )


def _envelope_replacements(package_dir: str, package_module: str) -> Dict[str, str]:
    """Placeholders for an envelope project, empty for any other project."""
    replacements: Dict[str, str] = {}
    for placeholder, (relative, name) in _ENVELOPE_MODULES.items():
        path = os.path.join(package_dir, *relative.split("/"))
        if not _defines_top_level(path, name):
            return {}
        replacements[placeholder] = _module(
            package_module, *relative.removesuffix(".py").split("/")
        )
    # The generated tests read the payload and the error text from it.
    replacements["<data_key>"] = '["message"]'
    replacements["<error_key>"] = '["message"]'
    return replacements


def _plan_shared_core(
    plan: RoutePlan, package_dir: str, skip: Sequence[str] = ()
) -> None:
    core = os.path.join(package_dir, "core")
    for filename, purpose in SHARED_CORE_MODULES.items():
        target = os.path.join(core, filename)
        if filename in skip or plan.exists(target):
            continue
        content = shared_core_source(filename)
        _plan_package_init(plan, core)
        plan.write(target, content)
        plan.note(f"Added {plan.display(target)}: {purpose} the routes use.")


def _plan_tests(
    plan: RoutePlan,
    project_dir: str,
    project_layout: Dict[str, str],
    names: RouteNames,
    store_module: str,
    extra: Optional[Dict[str, str]] = None,
) -> None:
    """Plan ``tests/test_<route>.py`` when the project has a ``tests`` folder."""
    tests_dir = os.path.join(project_dir, "tests")
    if not os.path.isdir(tests_dir):
        return
    recorded = read_fastkit_metadata(project_dir).get("app_module")
    app_module = (
        recorded.strip()
        if isinstance(recorded, str) and backend.valid_app_module(recorded)
        else project_layout.get("app_module") or "src.main:app"
    )
    module, _, attribute = app_module.partition(":")
    attribute = attribute or "app"
    app_import = f"from {module} import {attribute}"
    if attribute != "app":
        app_import += " as app"
    imports = sorted(
        [app_import, f"from {store_module} import reset_store"],
        key=lambda line: natural_key(line.split()[1]),
    )
    content = _render_route_module(
        _modules_dir() / "tests" / "test_new_route.py-tpl",
        _replacements(
            names,
            project_layout["package_module"],
            {**(extra or {}), "<first_party_imports>": "\n".join(imports)},
        ),
    )
    plan.create(os.path.join(tests_dir, f"test_{names.route}.py"), content)


def _plan_main(
    plan: RoutePlan, project_layout: Dict[str, str], names: RouteNames
) -> None:
    backend._update_main_app(
        project_layout["package_dir"],
        names.route,
        router_module=project_layout["api_router_module"],
        main_py_path=project_layout["main"],
        plan=plan,
    )


# ------------------------------------------------------------
# Generators
# ------------------------------------------------------------


class _RouteGenerator(ABC):
    """Shared plan-then-apply entry point."""

    layout = ""

    @abstractmethod
    def plan(
        self,
        plan: RoutePlan,
        project_dir: str,
        names: RouteNames,
        project_layout: Dict[str, str],
    ) -> None:
        """Record every file the route needs in ``plan``."""

    def add_new_route(
        self,
        project_dir: str,
        route_name: str,
        project_layout: Dict[str, str],
        entity: Optional[str] = None,
    ) -> RoutePlan:
        """Plan the route and write it."""
        plan = RoutePlan(project_dir)
        self.plan(
            plan, project_dir, resolve_route_names(route_name, entity), project_layout
        )
        print_plan_notes(plan)
        plan.apply()
        return plan


class ClassicLayeredRouteGenerator(_RouteGenerator):
    """Generate ``api/routes``, ``crud`` and ``schemas`` modules."""

    layout = "classic-layer"

    def plan(
        self,
        plan: RoutePlan,
        project_dir: str,
        names: RouteNames,
        project_layout: Dict[str, str],
    ) -> None:
        package_dir = project_layout["package_dir"]
        if not os.path.isdir(package_dir):
            raise BackendExceptions(f"Source directory not found at {package_dir}")
        package_module = project_layout["package_module"]
        modules = _modules_dir()
        envelope = _envelope_replacements(package_dir, package_module)
        replacements = _replacements(names, package_module, envelope)
        templates = {
            "api/routes": (
                "new_route_envelope.py-tpl" if envelope else "new_route.py-tpl"
            ),
            "crud": "new_route.py-tpl",
            "schemas": "new_route.py-tpl",
        }
        deps_path = os.path.join(package_dir, "api", "deps.py")
        deps = plan.read(deps_path)
        route_path = os.path.join(package_dir, "api", "routes", f"{names.route}.py")
        # A route that is already there (the shipped ``items``, or one added
        # before) keeps its module as it is: no alias is added for it.
        new_deps = (
            _with_repository_dependency(deps, names, package_module)
            if deps is not None and not plan.exists(route_path)
            else None
        )
        contents = {
            relative: _render_route_module(
                modules / relative / template,
                replacements,
                (
                    _SHARED_DEPS_EDITS
                    if new_deps is not None and relative == "api/routes"
                    else ()
                ),
            )
            for relative, template in templates.items()
        }
        if new_deps is not None:
            plan.write(deps_path, new_deps)

        for relative in ("api", "api/routes", "crud", "schemas"):
            _plan_package_init(plan, os.path.join(package_dir, *relative.split("/")))
        sql_items = classic_sql_items(project_dir, package_dir)
        alembic = _has_alembic(project_dir)
        items_crud = items_model = ""
        if sql_items is not None:
            items_crud, items_model = (plan.display(path) for path in sql_items)
        for relative, content in contents.items():
            if sql_items is not None and relative == "crud":
                content = _with_classic_sql_items_pointer(
                    content, items_crud, items_model, alembic
                )
            target = os.path.join(
                package_dir, *relative.split("/"), f"{names.route}.py"
            )
            plan.create(target, content)
        if sql_items is not None:
            crud = os.path.join(package_dir, "crud", f"{names.route}.py")
            table = (
                "; an Alembic revision in alembic/versions/ creates its table"
                if alembic
                else ""
            )
            plan.note(
                f"{names.route} keeps its records in memory ({plan.display(crud)}); "
                f"{items_crud} shows the SQL-backed version, with its model in "
                f"{items_model}{table}."
            )

        # An envelope project documents errors with its own error_responses().
        _plan_shared_core(plan, package_dir, skip=["responses.py"] if envelope else [])
        _plan_tests(
            plan,
            project_dir,
            project_layout,
            names,
            _module(package_module, "crud", names.route),
            envelope,
        )
        backend._update_api_router(
            project_layout["api_router_file"],
            names.route,
            package_module=package_module,
            plan=plan,
        )
        _plan_main(plan, project_layout, names)


#: Metadata features of the SQL databases the example items API can use.
_SQL_DATABASE_FEATURES = frozenset(
    f"database:{name}" for name in ("PostgreSQL", "MySQL", "SQLite")
)

#: Line of the domain repository's header after which the pointer to the
#: SQL-backed items goes.
_MEMORY_HEADER_LINE = "# Data is stored in memory"


def _defines_sql_items(project_dir: str, models: str) -> bool:
    """Whether the project's metadata names a SQL database and ``models``
    (the module of the example ``Item``) defines a table."""
    features = read_fastkit_metadata(project_dir).get("features")
    if not isinstance(features, list) or not _SQL_DATABASE_FEATURES & set(features):
        return False
    try:
        content, _ = read_text_preserving_newlines(models)
    except (OSError, UnicodeDecodeError):
        return False
    return "__tablename__" in content


def sql_items_dir(project_dir: str, package_dir: str) -> Optional[str]:
    """The SQL-backed example items domain of a project, when it has one.

    True for projects generated with a SQL database at the domain level:
    their metadata names the database and ``domains/items/models.py``
    defines a table.

    :return: Absolute directory of the items domain, else None
    """
    items = os.path.join(package_dir, "domains", "items")
    if _defines_sql_items(project_dir, os.path.join(items, "models.py")):
        return items
    return None


def classic_sql_items(project_dir: str, package_dir: str) -> Optional[Tuple[str, str]]:
    """The SQL-backed example items of a layered project, when it has them.

    True for projects generated with a SQL database at the layered level:
    their metadata names the database and ``models/items.py`` defines a
    table.

    :return: Absolute paths of ``crud/items.py`` and ``models/items.py``,
        else None
    """
    models = os.path.join(package_dir, "models", "items.py")
    if _defines_sql_items(project_dir, models):
        return os.path.join(package_dir, "crud", "items.py"), models
    return None


def _has_alembic(project_dir: str) -> bool:
    """Whether the project creates its tables with Alembic revisions."""
    return os.path.isdir(os.path.join(project_dir, "alembic", "versions"))


def _with_sql_items_pointer(content: str, items: str, alembic: bool) -> str:
    """Add a pointer to the SQL-backed items to a repository's header."""
    pointer = [f"# {items}/ shows the SQL-backed version (model, repository, service"]
    if alembic:
        pointer += [
            "# and router); an Alembic revision in alembic/versions/ creates",
            "# its table.",
        ]
    else:
        pointer.append("# and router).")
    lines = content.split("\n")
    for index, line in enumerate(lines):
        if line.startswith(_MEMORY_HEADER_LINE):
            lines[index + 1 : index + 1] = pointer
            break
    return "\n".join(lines)


#: Line of the classic CRUD module's header after which the pointer to the
#: SQL-backed items goes.
_CLASSIC_MEMORY_HEADER_LINE = "# when the resource needs persistence"


def _with_classic_sql_items_pointer(
    content: str, crud: str, model: str, alembic: bool
) -> str:
    """Add a pointer to the SQL-backed items to a CRUD module's header."""
    pointer = [f"# {crud} shows the SQL-backed version, with its model in"]
    if alembic:
        pointer.append(
            f"# {model}; an Alembic revision in alembic/versions/ creates its table."
        )
    else:
        pointer.append(f"# {model}.")
    lines = content.split("\n")
    for index, line in enumerate(lines):
        if line.startswith(_CLASSIC_MEMORY_HEADER_LINE):
            lines[index + 1 : index + 1] = pointer
            break
    return "\n".join(lines)


_DOMAIN_FILES = (
    "__init__.py",
    "models.py",
    "schemas.py",
    "repository.py",
    "service.py",
    "router.py",
)


class DomainRouteGenerator(_RouteGenerator):
    """Generate a ``domains/<route>`` module."""

    layout = "domain"

    def plan(
        self,
        plan: RoutePlan,
        project_dir: str,
        names: RouteNames,
        project_layout: Dict[str, str],
    ) -> None:
        package = project_layout["package_dir"]
        if not os.path.isdir(package):
            raise BackendExceptions(f"Source directory not found at {package}")
        templates = _modules_dir() / "domain"
        for filename in _DOMAIN_FILES:
            if not (templates / f"{filename}-tpl").is_file():
                raise BackendExceptions(f"Missing domain template: {filename}-tpl")

        package_module = project_layout["package_module"]
        domain_module = _module(package_module, "domains", names.route)
        replacements = _replacements(
            names, package_module, {"<domain_module>": domain_module}
        )
        domains_dir = os.path.join(package, "domains")
        domains_init = os.path.join(domains_dir, "__init__.py")
        if not plan.exists(domains_init):
            plan.write(domains_init, "")
        domain_dir = os.path.join(domains_dir, names.route)
        sql_items = sql_items_dir(project_dir, package)
        alembic = _has_alembic(project_dir)
        for filename in _DOMAIN_FILES:
            content = _render_route_module(templates / f"{filename}-tpl", replacements)
            if sql_items is not None and filename == "repository.py":
                content = _with_sql_items_pointer(
                    content, plan.display(sql_items), alembic
                )
            plan.create(os.path.join(domain_dir, filename), content)
        if sql_items is not None:
            repository = os.path.join(domain_dir, "repository.py")
            table = (
                "; an Alembic revision in alembic/versions/ creates its table"
                if alembic
                else ""
            )
            plan.note(
                f"{names.route} keeps its records in memory "
                f"({plan.display(repository)}); {plan.display(sql_items)}/ shows "
                f"the SQL-backed version (model, repository, service and router)"
                f"{table}."
            )

        _plan_shared_core(plan, package)
        _plan_tests(
            plan,
            project_dir,
            project_layout,
            names,
            _module(domain_module, "service"),
        )
        alias = router_alias(
            project_layout["api_router_file"],
            domain_module,
            "router",
            f"{names.route}_router",
            plan=plan,
        )
        suffix = f" as {alias}" if alias != "router" else ""
        plan_router_registration(
            plan,
            project_layout,
            f"from {domain_module} import router{suffix}",
            f"api_router.include_router({alias}.router)",
        )
        _plan_main(plan, project_layout, names)


def get_route_generator(
    route_layout: str,
) -> Union[ClassicLayeredRouteGenerator, DomainRouteGenerator]:
    """Return the generator for the selected layout."""
    if route_layout == "classic-layer":
        return ClassicLayeredRouteGenerator()
    if route_layout == "domain":
        return DomainRouteGenerator()
    raise BackendExceptions(f"Unknown route layout: {route_layout!r}")


#: Packages that make a project with a root-level ``main.py`` a layered one,
#: even before they hold any module.
_ROUTE_PACKAGES = ("api", "domains")

#: Root directories that never hold the application itself.
_NON_APPLICATION_DIRS = frozenset(
    {
        "build",
        "dist",
        "doc",
        "docs",
        "env",
        "htmlcov",
        "node_modules",
        "scripts",
        "site",
        "test",
        "tests",
        "venv",
    }
)


def _is_skipped_dir(path: str, name: str) -> bool:
    """Hidden, cache, metadata, tooling or virtualenv directories."""
    return (
        name.startswith((".", "__"))
        or name.endswith(".egg-info")
        or name in _NON_APPLICATION_DIRS
        or os.path.isfile(os.path.join(path, "pyvenv.cfg"))
    )


def _holds_python_code(directory: str) -> bool:
    """Whether a directory (or one below it) contains a ``.py`` module."""
    for root, dirs, files in os.walk(directory):
        if any(name.endswith(".py") for name in files):
            return True
        dirs[:] = [name for name in dirs if not _is_skipped_dir(root, name)]
    return False


def _application_packages(project_dir: str) -> List[str]:
    """Importable packages with code at the project root, besides tooling.

    A directory counts when its name is a valid module name and it holds a
    ``.py`` file somewhere below it (with or without ``__init__.py``).
    Tests, docs, build output, virtualenvs and hidden directories do not.
    """
    try:
        entries = sorted(os.listdir(project_dir))
    except OSError:
        return []
    return [
        name
        for name in entries
        if name.isidentifier()
        and not keyword.iskeyword(name)
        and os.path.isdir(os.path.join(project_dir, name))
        and not _is_skipped_dir(os.path.join(project_dir, name), name)
        and _holds_python_code(os.path.join(project_dir, name))
    ]


def is_single_file_project(project_dir: str, project_layout: Dict[str, str]) -> bool:
    """Whether the whole application lives in one module at the project root.

    ``fastapi-hello`` is such a project: ``main.py`` sits next to
    ``pyproject.toml`` and there is no package to add route modules to. A
    root-level ``main.py`` with any application package beside it
    (``api/``, ``domains/``, ``routers/``, ``app/``, ...) is a modular
    project and still gets routes; tests, docs, virtualenvs, hidden and
    build directories are not application packages.
    """
    if not project_layout.get("main"):
        return False
    package_dir = project_layout["package_dir"]
    if os.path.realpath(package_dir) != os.path.realpath(project_dir):
        return False
    if any(os.path.isdir(os.path.join(package_dir, name)) for name in _ROUTE_PACKAGES):
        return False
    return not _application_packages(package_dir)


class SingleFileProjectError(BackendExceptions):
    """``addroute`` refused a single-file project.

    The message is a complete sentence for the user, printed on its own
    rather than after a generic error prefix.
    """


def _refuse_single_file_project(
    project_dir: str, project_layout: Dict[str, str]
) -> None:
    """Refuse ``addroute`` for a single-file project, saying what to do instead.

    Generating ``api/``, ``crud/``, ``schemas/`` and ``core/`` packages next
    to a one-file starter would bury the file a newcomer is learning from.
    """
    if not is_single_file_project(project_dir, project_layout):
        return
    main_file = os.path.basename(project_layout["main"])
    raise SingleFileProjectError(
        f"This project keeps its whole application in {main_file}, so there is "
        f"no package to add route modules to. Add the endpoint to {main_file} "
        "by hand, next to the existing ones (copy one endpoint and its test), "
        "or create a project at a later level with `fastkit init --level "
        "layered` (`fastkit list-templates` lists the templates)."
    )


def plan_new_route(
    project_dir: str,
    route_name: str,
    layout: Optional[str] = None,
    entity: Optional[str] = None,
) -> RoutePlan:
    """
    Compute every file ``addroute`` would create or modify, writing nothing.

    :param project_dir: Project root
    :param route_name: Route module name (``orders``)
    :param layout: Explicit layout, or None to resolve it from the project
    :param entity: Explicit entity class name, or None to derive it
    :return: The plan, with ``details`` holding the resolved names
    """
    names = resolve_route_names(route_name, entity)
    project_layout = backend.resolve_project_layout(project_dir)
    _refuse_single_file_project(project_dir, project_layout)
    route_layout = resolve_route_layout(project_dir, layout)
    _check_route_name_is_free(project_dir, project_layout, names)
    plan = RoutePlan(project_dir)
    plan.details.update(route_details(names, route_layout))
    get_route_generator(route_layout).plan(plan, project_dir, names, project_layout)
    _check_existing_route(plan, project_dir, project_layout, names, route_layout)
    _check_generated_modules(plan, names)
    return plan


def _check_existing_route(
    plan: RoutePlan,
    project_dir: str,
    project_layout: Dict[str, str],
    names: RouteNames,
    route_layout: str,
) -> None:
    """Refuse to wire a route whose own files already exist.

    A re-run that changes nothing (every file and registration already in
    place) is fine; anything else would register a router over files the
    user owns, or ship a route without its tests.
    """
    if plan.is_empty:
        return
    existing = [
        found
        for path in route_owned_paths(project_dir, project_layout, names, route_layout)
        if (found := _existing_case_insensitive(path)) is not None
    ]
    if existing:
        shown = ", ".join(plan.display(path) for path in existing)
        raise BackendExceptions(
            f"Route {names.route!r} already exists or clashes with existing "
            f"files: {shown}. Nothing was written; choose another route name "
            "or remove those files first."
        )


def _top_level_bindings(tree: ast.Module) -> List[str]:
    bound: List[str] = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            bound.extend(
                alias.asname or alias.name.split(".")[0] for alias in node.names
            )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.append(node.name)
    return bound


def _check_generated_modules(plan: RoutePlan, names: RouteNames) -> None:
    """Refuse names that break the generated modules.

    Every new module must parse and must not bind one name twice at module
    level (an ``--entity`` such as ``Page`` or ``Request`` would shadow an
    import), and the route name must not equal a module the generated code
    imports (``typing``, ``threading``, ``fastapi``, ...): a module named
    like that shadows the real one whenever its directory is on
    ``sys.path``.
    """
    imported: Set[str] = set()
    for planned in plan.created:
        if not planned.path.endswith(".py") or not planned.content.strip():
            continue
        try:
            tree = ast.parse(planned.content)
        except SyntaxError as e:
            raise BackendExceptions(
                f"The generated {plan.display(planned.path)} is not valid Python "
                f"({e.msg}); choose another route or entity name."
            ) from e
        seen: Set[str] = set()
        for name in _top_level_bindings(tree):
            if name in seen:
                raise BackendExceptions(
                    f"The name {name!r} would be defined twice in the generated "
                    f"{plan.display(planned.path)}; choose another --entity or "
                    "route name."
                )
            seen.add(name)
        for node in tree.body:
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imported.add(node.module.split(".")[0])
    if names.route in imported:
        raise BackendExceptions(
            f"Route name {names.route!r} would shadow the {names.route!r} module "
            "the generated code imports; choose another route name."
        )


def route_details(names: RouteNames, route_layout: str) -> Dict[str, str]:
    """Rows describing the resolved route for the confirmation table."""
    return {
        "Layout": route_layout,
        "Path": names.path,
        "Entity": names.entity,
        "Schemas": ", ".join(
            f"{names.entity}{suffix}" for suffix in ("Create", "Update", "Read")
        ),
    }


__all__: List[str] = [
    "ClassicLayeredRouteGenerator",
    "DomainRouteGenerator",
    "ROUTE_LAYOUTS",
    "RouteNames",
    "derive_entity_name",
    "get_route_generator",
    "is_single_file_project",
    "project_top_level_names",
    "route_owned_paths",
    "SHARED_CORE_MODULES",
    "SingleFileProjectError",
    "shared_core_source",
    "plan_new_route",
    "resolve_route_layout",
    "resolve_route_names",
    "route_details",
    "singularize",
    "validate_route_name",
]
