# --------------------------------------------------------------------------
# Dynamic configuration file generation based on user selections
#
# Turns one interactive-``init`` configuration mapping into the complete set
# of files a project needs for the features the user picked: ``main.py``,
# the settings the features read, database / auth modules, background
# workers and their routes, cache, WebSocket and readiness routers, rate
# limiting, logging and tracing setup, Alembic migrations, developer tooling
# and the Docker files.
#
# Every artifact is rendered from a Jinja2 fragment stored in
# ``src/fastapi_fastkit/fragments``. See ``fragments/README.md`` for the
# directory layout and the recipe for adding a new feature.
#
# ``generate_all_files()`` is the single entry point: it resolves every
# artifact for the configuration and writes it to disk. ``planned_files()``
# answers the same question without writing anything (``--dry-run``).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from jinja2 import Environment, PackageLoader

from fastapi_fastkit.backend.doctor.known import KNOWN_EXAMPLE_SECRETS
from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    parse_toml,
    split_toml_tables,
)
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import (
    NONE_CHOICE,
    AsyncTaskChoice,
    AuthChoice,
    CachingChoice,
    DatabaseChoice,
    FeatureAxis,
    LoggingChoice,
    MigrationsChoice,
    MonitoringChoice,
    TestingChoice,
    ToolingChoice,
    UtilityChoice,
)
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_generated_text,
    write_text_preserving_newlines,
)

#: Dotted SQLAlchemy URLs per relational database choice.
SQLALCHEMY_URLS: Dict[str, str] = {
    DatabaseChoice.POSTGRESQL: "postgresql+asyncpg://user:password@localhost/dbname",
    DatabaseChoice.MYSQL: "mysql+aiomysql://user:password@localhost/dbname",
    DatabaseChoice.SQLITE: "sqlite+aiosqlite:///./app.db",
}

#: Databases handled by the SQLAlchemy fragment (and by Alembic).
SQL_DATABASES: Tuple[str, ...] = tuple(SQLALCHEMY_URLS)

#: docker-compose service name per database choice.
COMPOSE_DB_SERVICES: Dict[str, str] = {
    DatabaseChoice.POSTGRESQL: "postgres",
    DatabaseChoice.MYSQL: "mysql",
    DatabaseChoice.MONGODB: "mongodb",
    DatabaseChoice.REDIS: "redis",
}

#: Connection settings of the app and worker containers per compose
#: database service (the host is the service name, not localhost).
_COMPOSE_DB_ENVIRONMENT: Dict[str, str] = {
    "postgres": (
        "DATABASE_URL=${DATABASE_URL:-postgresql+asyncpg://"
        "${POSTGRES_USER:-user}:${POSTGRES_PASSWORD:-password}"
        "@postgres:5432/${POSTGRES_DB:-dbname}}"
    ),
    "mysql": (
        "DATABASE_URL=${DATABASE_URL:-mysql+aiomysql://"
        "${MYSQL_USER:-user}:${MYSQL_PASSWORD:-password}"
        "@mysql:3306/${MYSQL_DATABASE:-dbname}}"
    ),
    "mongodb": "MONGODB_URL=${MONGODB_URL:-mongodb://mongodb:27017}",
}

#: docker-compose named volume per database service.
_COMPOSE_DB_VOLUMES: Dict[str, str] = {
    "postgres": "postgres_data",
    "mysql": "mysql_data",
    "mongodb": "mongo_data",
}

#: Default entrypoint when the caller does not describe the project layout.
DEFAULT_MAIN_RELPATH = "src/main.py"
DEFAULT_DB_CONFIG_RELPATH = "src/config/database.py"
#: Package the authentication modules are generated in.
DEFAULT_AUTH_PACKAGE_RELPATH = "src/auth"
DEFAULT_SETTINGS_RELPATH = "src/core/config.py"

#: Comment that marks where generated settings fields go in a template's
#: ``Settings`` class. Optional: without it they follow the last field.
SETTINGS_ANCHOR = "# fastkit:settings"

#: Default Redis URL shared by the cache, the Redis database and the brokers.
_REDIS_URL = "redis://localhost:6379/0"

#: Files written with the executable bit set.
_EXECUTABLE_ARTIFACTS = frozenset({"scripts/migrate.sh"})

#: The shareable environment file the generated project documents its
#: variables in. The local ``.env`` is derived from it afterwards.
ENV_EXAMPLE_RELPATH = ".env.example"

#: Auth choices whose module signs tokens or cookies with ``SECRET_KEY``.
_SIGNING_AUTH_CHOICES = frozenset(
    {AuthChoice.JWT, AuthChoice.OAUTH2, AuthChoice.SESSION, AuthChoice.FASTAPI_USERS}
)

#: Auth choices whose users live in the generated user store.
_USER_STORE_AUTH_CHOICES = frozenset({AuthChoice.JWT, AuthChoice.SESSION})

#: Auth choices that keep their state in the signed session cookie.
_SESSION_AUTH_CHOICES = frozenset({AuthChoice.OAUTH2, AuthChoice.SESSION})

#: SECRET_KEY values published in fastkit templates, fragments and docs: the
#: set ``fastkit doctor`` flags and the templates' ``KNOWN_EXAMPLE_SECRET_KEYS``
#: hold. Anyone can sign with them, so staging and production refuse them.
#: Every generated guard (the settings module fragment and the validator
#: injected into template settings) is rendered from this one tuple.
PUBLIC_EXAMPLE_SECRET_KEYS: Tuple[str, ...] = tuple(sorted(KNOWN_EXAMPLE_SECRETS))

#: Shortest SECRET_KEY staging and production accept: HMAC-SHA256 (HS256)
#: wants a key of at least 32 bytes (the templates' ``MIN_SECRET_KEY_BYTES``).
MIN_SECRET_KEY_BYTES = 32

#: Name of the guard added to the settings class with auth. It applies to
#: every environment except development; the name is kept from v1.5.
AUTH_GUARD_METHOD = "_check_auth_settings_for_production"

#: Line length of the generated code (black / ruff default).
_LINE_LENGTH = 88


def _env_example_declares(content: str, variable: str) -> bool:
    """Whether ``.env.example`` already mentions ``variable``, even commented out."""
    pattern = rf"^[ \t]*#?[ \t]*(?:export[ \t]+)?{re.escape(variable)}[ \t]*="
    return re.search(pattern, content, re.M) is not None


def _name_sort_key(name: str) -> Tuple[int, str]:
    """isort / ruff ``order-by-type``: CONSTANTS, then Classes, then the rest."""
    if name.isupper() and len(name) > 1:
        return (0, name)
    if name[:1].isupper():
        return (1, name)
    return (2, name)


def _format_from_import(module: str, names: Sequence[str]) -> str:
    """One ``from module import names`` statement, wrapped the way black does."""
    ordered = sorted(dict.fromkeys(names), key=_name_sort_key)
    line = f"from {module} import {', '.join(ordered)}"
    if len(line) <= _LINE_LENGTH:
        return line
    body = "".join(f"    {name},\n" for name in ordered)
    return f"from {module} import (\n{body})"


def format_imports(lines: Sequence[str]) -> str:
    """Sort single-line ``from x import a, b`` statements of one isort section.

    Fragments build their first-party imports from layout-dependent module
    paths (``src.auth`` or ``src.app.domains.auth``), so their order is only
    known at render time. Statements for the same module are merged and long
    ones are wrapped, so the block passes ``ruff check`` (I001) and
    ``ruff format --check`` as generated.

    Args:
        lines: ``from <module> import <names>`` statements

    Returns:
        The sorted block, without a trailing newline
    """
    modules: Dict[str, List[str]] = {}
    for line in lines:
        module, _, names = line.strip()[len("from ") :].partition(" import ")
        modules.setdefault(module, []).extend(
            name.strip() for name in names.split(",") if name.strip()
        )
    statements: List[str] = []
    for module in sorted(modules):
        # ``name as alias`` stays a statement of its own (isort / ruff do not
        # combine aliased imports), after the plain names of the module.
        plain = [name for name in modules[module] if " as " not in name]
        aliased = sorted(
            dict.fromkeys(name for name in modules[module] if " as " in name),
            key=lambda name: _name_sort_key(name.split(" as ", 1)[0]),
        )
        if plain:
            statements.append(_format_from_import(module, plain))
        statements.extend(f"from {module} import {name}" for name in aliased)
    return "\n".join(statements)


@lru_cache(maxsize=1)
def get_environment() -> Environment:
    """
    Build (once) the Jinja2 environment backed by the ``fragments`` package.

    Returns:
        Configured Jinja2 environment
    """
    environment = Environment(
        loader=PackageLoader("fastapi_fastkit", "fragments"),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    environment.globals["format_imports"] = format_imports
    return environment


def _dotted(relpath: str) -> str:
    """Convert a project-relative module path into its dotted import path."""
    normalized = relpath.replace("\\", "/").strip("/")
    if normalized.endswith(".py"):
        normalized = normalized[: -len(".py")]
    return normalized.replace("/", ".")


def _import_group(line: str, first_party_root: str) -> int:
    """Bucket an import line the way isort's ``profile=black`` would.

    ``0`` standard library, ``1`` third party, ``2`` first party. Used to
    emit an already-sorted import block so the generated ``main.py`` passes
    ``isort``/``ruff check`` straight out of the generator.
    """
    stripped = line.strip()
    if stripped.startswith("from "):
        module = stripped.split(" ", 2)[1]
    elif stripped.startswith("import "):
        module = stripped.split(" ", 1)[1].split(" as ")[0]
    else:  # comment lines ride along with the third-party block
        return 1

    root = module.split(".", 1)[0]
    if root == first_party_root:
        return 2
    if root in sys.stdlib_module_names:
        return 0
    return 1


def _slugify(name: str) -> str:
    """Reduce a project name to a lowercase, hyphenated identifier."""
    slug = "".join(char if char.isalnum() else "-" for char in name.lower())
    slug = "-".join(part for part in slug.split("-") if part)
    return slug or "app"


@dataclass
class MainSections:
    """The fragments composing one generated ``main.py``."""

    #: Fragments contributing import statements (sorted before rendering).
    import_fragments: list[str] = field(default_factory=list)
    #: 4-space-indented statements run by the lifespan before ``yield``.
    startup_fragments: list[str] = field(default_factory=list)
    #: 4-space-indented statements run by the lifespan after ``yield``.
    shutdown_fragments: list[str] = field(default_factory=list)
    #: Top-level statements placed right after ``app = FastAPI(...)``.
    setup_fragments: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SettingField:
    """One configuration value a generated feature reads from ``settings``."""

    name: str
    #: Python annotation (builtin types only, so no import is needed).
    annotation: str
    #: Python source of the default value.
    default: str
    #: ``.env.example`` comment lines (without ``# ``) describing the value.
    doc: Tuple[str, ...] = ()
    #: ``from x import y`` / ``import x`` lines the annotation or default
    #: needs; added to the module when the field is injected.
    imports: Tuple[str, ...] = ()

    @property
    def env_value(self) -> str:
        """The default as it is written in a ``.env`` file."""
        if self.default.startswith('"'):  # a string (``str`` or a ``Literal``)
            return str(json.loads(self.default))
        return self.default.lower()


@dataclass(frozen=True)
class SettingGroup:
    """Settings fields one feature adds, rendered under one comment."""

    title: str
    fields: Tuple[SettingField, ...]


def _str_field(name: str, value: str, *doc: str) -> SettingField:
    return SettingField(name, "str", json.dumps(value), tuple(doc))


def _settings_class(tree: ast.Module) -> Optional[ast.ClassDef]:
    """The project's settings class: ``Settings``, else any ``BaseSettings``."""
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    for node in classes:
        if node.name == "Settings":
            return node
    for node in classes:
        if any(ast.unparse(base).endswith("BaseSettings") for base in node.bases):
            return node
    return None


def _declared_fields(cls: ast.ClassDef) -> set[str]:
    """Names assigned at the top level of a class body."""
    names: set[str] = set()
    for node in cls.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return names


class SettingsInjectionError(BackendExceptions):
    """Adding generated code would have broken the project's settings module.

    Raised instead of writing a module that no longer parses or that lost a
    statement of the original, so generation stops (and is rolled back) with
    a clear message rather than leaving a project that cannot start.
    """


def _source_prefix(line: str, col_offset: int) -> str:
    """The text of ``line`` before an AST ``col_offset`` (a UTF-8 byte offset)."""
    return line.encode("utf-8")[:col_offset].decode("utf-8", errors="replace")


def _line_indent(line: str) -> str:
    """Leading whitespace of ``line``."""
    return line[: len(line) - len(line.lstrip(" \t"))]


def _indent_unit(lines: Sequence[str]) -> str:
    """One indentation level as the module writes it: a tab or four spaces."""
    for line in lines:
        if line.strip() and line[:1] in (" ", "\t"):
            return "\t" if line.startswith("\t") else "    "
    return "    "


def _body_indent(lines: Sequence[str], cls: ast.ClassDef) -> str:
    """Indentation of the members of ``cls`` (its own statements' prefix)."""
    for node in cls.body:
        prefix = _source_prefix(lines[node.lineno - 1], node.col_offset)
        if not prefix.strip():
            return prefix
    return _line_indent(lines[cls.lineno - 1]) + _indent_unit(lines)


def _first_line(node: ast.stmt) -> int:
    """First line of a statement, decorators included (1-based)."""
    decorators: List[ast.expr] = getattr(node, "decorator_list", None) or []
    return min([node.lineno] + [d.lineno for d in decorators])


def _settings_class_named(tree: ast.Module, name: str) -> Optional[ast.ClassDef]:
    return next(
        (n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name),
        None,
    )


def _with_body_on_own_lines(content: str) -> str:
    """Move a settings class body that shares the header line onto its own line.

    ``class Settings(BaseSettings): pass`` has no line to insert members
    after; ``class Settings(BaseSettings):\\n    pass`` does. The statements
    themselves are kept verbatim (only their line changes), so the AST is
    identical. Anything else is returned unchanged.
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return content
    cls = _settings_class(tree)
    if cls is None or not cls.body:
        return content
    first = cls.body[0]
    lines = content.split("\n")
    line = lines[first.lineno - 1]
    head = _source_prefix(line, first.col_offset)
    if not head.strip():
        return content
    body = line[len(head) :].strip()
    indent = _line_indent(lines[cls.lineno - 1]) + _indent_unit(lines)
    lines[first.lineno - 1 : first.lineno] = [head.rstrip(), indent + body]
    return "\n".join(lines)


def _import_keys(nodes: Sequence[ast.stmt]) -> set[Tuple[Any, ...]]:
    """One key per name bound by the top-level imports among ``nodes``."""
    keys: set[Tuple[Any, ...]] = set()
    for node in nodes:
        if isinstance(node, ast.Import):
            keys.update(("import", a.name, a.asname) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            keys.update(
                ("from", node.level, node.module, a.name, a.asname) for a in node.names
            )
    return keys


def _is_subsequence(needles: Sequence[str], haystack: Sequence[str]) -> bool:
    """Whether every item of ``needles`` occurs in ``haystack``, in order."""
    remaining = iter(haystack)
    return all(any(needle == item for item in remaining) for needle in needles)


def _verify_settings_injection(original: str, updated: str, class_name: str) -> str:
    """Return ``updated`` once it is proven to be ``original`` plus additions.

    The result must parse, still bind every name the original imported, keep
    every other top-level statement (in order) and keep the settings class's
    name, bases, keywords, decorators and every original member (in order).
    Added members, statements and imported names are allowed.

    Raises:
        SettingsInjectionError: the injection would have broken the module
    """
    if updated == original:
        return updated
    try:
        new_tree = ast.parse(updated)
    except SyntaxError as exc:
        raise SettingsInjectionError(
            "Adding the generated settings would leave the settings module "
            f"unparsable ({exc.msg}, line {exc.lineno}); nothing was written. "
            f"Add the fields to the '{class_name}' class by hand."
        ) from exc
    old_tree = ast.parse(original)

    def other_statements(tree: ast.Module) -> List[str]:
        return [
            ast.dump(node)
            for node in tree.body
            if not isinstance(node, (ast.Import, ast.ImportFrom))
            and not (isinstance(node, ast.ClassDef) and node.name == class_name)
        ]

    old_cls = _settings_class_named(old_tree, class_name)
    new_cls = _settings_class_named(new_tree, class_name)
    problems: List[str] = []
    if not _import_keys(old_tree.body) <= _import_keys(new_tree.body):
        problems.append("an import was lost")
    if not _is_subsequence(other_statements(old_tree), other_statements(new_tree)):
        problems.append("a top-level statement changed")
    if old_cls is None or new_cls is None:
        problems.append(f"the '{class_name}' class is gone")
    else:
        header = ("bases", "keywords", "decorator_list")
        if any(
            [ast.dump(n) for n in getattr(old_cls, part)]
            != [ast.dump(n) for n in getattr(new_cls, part)]
            for part in header
        ):
            problems.append(f"the '{class_name}' class header changed")
        if not _is_subsequence(
            [ast.dump(n) for n in old_cls.body], [ast.dump(n) for n in new_cls.body]
        ):
            problems.append(f"a member of '{class_name}' changed")
    if problems:
        raise SettingsInjectionError(
            "Adding the generated settings would change the existing settings "
            f"module ({'; '.join(problems)}); nothing was written. Add the "
            f"fields to the '{class_name}' class by hand."
        )
    return updated


def inject_settings_fields(content: str, groups: Sequence[SettingGroup]) -> str:
    """Add the fields of ``groups`` a module's settings class does not declare.

    Fields the class already declares are left alone, so a template's own
    value wins. The new fields go below a ``# fastkit:settings`` comment in
    the class when there is one, otherwise right after the class's last
    field (after its docstring, or above its first member, when it declares
    none). They are indented like the class's members (tabs or spaces).
    Content without a settings class (or that does not parse) is returned
    unchanged.

    Args:
        content: Source of the settings module (``\\n`` line endings)
        groups: Fields to make sure the class declares

    Returns:
        The updated source

    Raises:
        SettingsInjectionError: the result would not parse or would lose a
            statement of ``content``
    """
    original = content
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return content
    cls = _settings_class(tree)
    if cls is None:
        return content

    declared = _declared_fields(cls)
    pending = [
        SettingGroup(
            group.title,
            tuple(f for f in group.fields if f.name not in declared),
        )
        for group in groups
    ]
    pending = [group for group in pending if group.fields]
    if not pending:
        return content

    content = _with_body_on_own_lines(content)
    tree = ast.parse(content)
    cls = _settings_class(tree)
    assert cls is not None  # the same class as above, only reformatted
    lines = content.split("\n")
    indent = _body_indent(lines, cls)
    end = cls.end_lineno or cls.lineno

    anchor = next(
        (
            number
            for number in range(cls.lineno, end + 1)
            if lines[number - 1].strip() == SETTINGS_ANCHOR
        ),
        None,
    )
    block: List[str] = []
    if anchor is not None:
        indent = _line_indent(lines[anchor - 1])
        insert_at = anchor
    else:
        fields = [
            node for node in cls.body if isinstance(node, (ast.AnnAssign, ast.Assign))
        ]
        first = cls.body[0]
        if fields:
            insert_at = fields[-1].end_lineno or fields[-1].lineno
            block.append("")
        elif isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
            insert_at = first.end_lineno or first.lineno  # below the docstring
            block.append("")
        else:
            insert_at = _first_line(first) - 1

    for index, group in enumerate(pending):
        if index:
            block.append("")
        block.append(f"{indent}# {group.title}")
        block.extend(
            f"{indent}{f.name}: {f.annotation} = {f.default}" for f in group.fields
        )
    if insert_at < len(lines) and lines[insert_at].strip():
        block.append("")

    lines[insert_at:insert_at] = block
    updated = "\n".join(lines)
    for import_line in dict.fromkeys(
        line for group in pending for f in group.fields for line in f.imports
    ):
        updated = ensure_import(updated, import_line)
    return _verify_settings_injection(original, updated, cls.name)


def _module_binds(tree: ast.Module, name: str) -> bool:
    """Whether a top-level statement of ``tree`` binds ``name``."""
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".", 1)[0]
                if bound == name:
                    return True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == name:
                return True
        elif isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
                return True
    return False


def ensure_import(content: str, import_line: str) -> str:
    """Make ``content`` import what ``import_line`` imports, merged into place.

    A ``from x import y`` joins an existing top-level ``from x import ...``
    statement (rewritten sorted, and wrapped when too long) so the module
    stays clean for isort / ruff; otherwise the line is inserted into the
    import block. Names the module already binds are left alone.

    Args:
        content: Module source (``\\n`` line endings)
        import_line: One ``from x import y`` or ``import x`` statement

    Returns:
        The updated source (unchanged when nothing was missing or the module
        does not parse)
    """
    try:
        tree = ast.parse(content)
        (new_node,) = ast.parse(import_line).body
    except (SyntaxError, ValueError):
        return content
    if not isinstance(new_node, (ast.Import, ast.ImportFrom)):
        return content
    missing = [
        alias
        for alias in new_node.names
        if not _module_binds(tree, alias.asname or alias.name.split(".", 1)[0])
    ]
    if not missing:
        return content

    if isinstance(new_node, ast.ImportFrom) and new_node.level == 0:
        for node in tree.body:
            if (
                isinstance(node, ast.ImportFrom)
                and node.module == new_node.module
                and node.level == 0
                and not any(alias.asname for alias in node.names)
                and not any(alias.asname for alias in missing)
            ):
                names = [alias.name for alias in node.names]
                names += [alias.name for alias in missing]
                lines = content.split("\n")
                start, end = node.lineno - 1, node.end_lineno or node.lineno
                lines[start:end] = _format_from_import(str(node.module), names).split(
                    "\n"
                )
                return "\n".join(lines)

    sorted_into_block = _insert_import_by_section(content, tree, new_node, import_line)
    if sorted_into_block is not None:
        return sorted_into_block

    # Imported lazily: ``backend.main`` imports this package.
    from fastapi_fastkit.backend.main import insert_import_line

    return insert_import_line(content, import_line)


def _isort_position(node: ast.stmt) -> Tuple[int, int, str, str]:
    """``(section, kind, module)`` sort key of an import, as isort orders them.

    Sections: ``__future__``, standard library, third party, then relative
    imports; within a section every ``import x`` precedes every ``from x
    import y`` (isort / ruff ``force-sort-within-sections = false``), each
    ordered by module name, case-insensitively first.
    """
    if isinstance(node, ast.ImportFrom):
        module = ("." * node.level) + (node.module or "")
        kind = 1
    else:
        assert isinstance(node, ast.Import)
        module = node.names[0].name
        kind = 0
    root = module.split(".", 1)[0]
    if root == "__future__":
        section = 0
    elif module.startswith("."):
        section = 3
    elif root in sys.stdlib_module_names:
        section = 1
    else:
        section = 2
    return (section, kind, module.lower(), module)


def _insert_import_by_section(
    content: str, tree: ast.Module, new_node: ast.stmt, import_line: str
) -> Optional[str]:
    """Insert ``import_line`` into the leading import block at its isort place.

    None when the module has no leading import block (the caller then falls
    back to the generic insertion).
    """
    block: List[ast.stmt] = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            block.append(node)
        elif not block and isinstance(node, ast.Expr):
            continue  # module docstring
        else:
            break
    if not block:
        return None
    new_key = _isort_position(new_node)
    lines = content.split("\n")
    same_section = [n for n in block if _isort_position(n)[0] == new_key[0]]
    if same_section:
        after = next((n for n in same_section if _isort_position(n) > new_key), None)
        if after is not None:
            lines.insert(after.lineno - 1, import_line)
        else:
            last = same_section[-1]
            lines.insert(last.end_lineno or last.lineno, import_line)
        return "\n".join(lines)
    later = next((n for n in block if _isort_position(n)[0] > new_key[0]), None)
    if later is not None:
        lines[later.lineno - 1 : later.lineno - 1] = [import_line, ""]
    else:
        last = block[-1]
        end = last.end_lineno or last.lineno
        lines[end:end] = ["", import_line]
    return "\n".join(lines)


def inject_settings_validator(
    content: str, method_name: str, method_lines: Sequence[str]
) -> str:
    """Append a method to the module's settings class unless it has one.

    The method is re-indented to the class's own indentation (tabs or
    spaces), and ``from pydantic import model_validator`` is merged into the
    imports at its sorted place.

    Args:
        content: Source of the settings module (``\\n`` line endings)
        method_name: Name of the method (used to detect it is already there)
        method_lines: The method, decorators included, indented by four
            spaces; ``{settings_class}`` is replaced with the class name

    Returns:
        The updated source (unchanged when the class already defines the
        method, or there is no settings class)

    Raises:
        SettingsInjectionError: the result would not parse or would lose a
            statement of ``content``
    """
    original = content
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return content
    cls = _settings_class(tree)
    if cls is None:
        return content
    if any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == method_name
        for node in cls.body
    ):
        return content

    content = _with_body_on_own_lines(content)
    tree = ast.parse(content)
    cls = _settings_class(tree)
    assert cls is not None  # the same class as above, only reformatted
    lines = content.split("\n")
    member_indent = _body_indent(lines, cls)
    unit = member_indent[len(_line_indent(lines[cls.lineno - 1])) :] or "    "
    base = min(
        (len(line) - len(line.lstrip(" ")) for line in method_lines if line.strip()),
        default=0,
    )

    def reindent(line: str) -> str:
        stripped = line.lstrip(" ")
        levels = (len(line) - len(stripped) - base) // 4
        return member_indent + unit * max(levels, 0) + stripped

    end = cls.end_lineno or cls.lineno
    block = [""] + [
        reindent(line.replace("{settings_class}", cls.name)) if line else ""
        for line in method_lines
    ]
    lines[end:end] = block
    updated = "\n".join(lines)
    updated = ensure_import(updated, "from pydantic import model_validator")
    return _verify_settings_injection(original, updated, cls.name)


def has_secret_key_guard(content: str) -> bool:
    """Whether the settings class already guards ``SECRET_KEY`` outside development.

    A guard counts when a validator of the class exempts only
    ``ENVIRONMENT == "development"`` and otherwise refuses a key that was not
    set explicitly (``model_fields_set``) and a short one (``len(...)``): the
    rule every fastkit template follows. A weaker template guard (one that
    only checks the example values, or only applies to production) does not
    count, so the generated guard is added next to it and the stricter rule
    applies.
    """
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return False
    cls = _settings_class(tree)
    if cls is None:
        return False
    for node in cls.body:
        if (
            not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            or node.name == AUTH_GUARD_METHOD
            or not any(
                "validator" in ast.unparse(decorator)
                for decorator in node.decorator_list
            )
        ):
            continue
        source = ast.unparse(node)
        if all(
            needle in source
            for needle in (
                "SECRET_KEY",
                "self.ENVIRONMENT == 'development'",
                "model_fields_set",
                "len(",
            )
        ):
            return True
    return False


def auth_guard_lines(*, demo_users: bool, secret_key: bool = True) -> List[str]:
    """Source of the guard added to the settings class with auth.

    The guard applies to every environment except development (staging and
    production). With ``secret_key`` it refuses a missing ``SECRET_KEY`` (the
    per-process random default would sign with a key no other process
    knows, and a container that forgot the variable would silently run with
    it), every public example value and a key shorter than
    :data:`MIN_SECRET_KEY_BYTES`; that check is left out when the template's
    own validator already enforces the rule (:func:`has_secret_key_guard`).
    With ``demo_users`` it also refuses ``ENABLE_DEMO_USERS``.

    Args:
        demo_users: Whether the settings declare ``ENABLE_DEMO_USERS``
        secret_key: Whether the guard checks ``SECRET_KEY``

    Returns:
        Method lines indented for a class body
    """
    hint = [
        '                "Generate one with "',
        "                '`python -c \"import secrets; print(secrets.token_urlsafe(32))\"` '",
        '                "and set it in the environment or .env."',
    ]
    refused = []
    if secret_key:
        refused.append("a missing, public or short SECRET_KEY")
    if demo_users:
        refused.append("demo users")
    lines = [
        '    @model_validator(mode="after")',
        f'    def {AUTH_GUARD_METHOD}(self) -> "{{settings_class}}":',
        f'        """Staging and production refuse {" and ".join(refused)}."""',
        '        if self.ENVIRONMENT == "development":',
        "            return self",
        '        env = f"ENVIRONMENT={self.ENVIRONMENT}"',
    ]
    if secret_key:
        lines += [
            '        if "SECRET_KEY" not in self.model_fields_set:',
            "            raise ValueError(",
            '                f"SECRET_KEY must be set explicitly when {env}. "',
            *hint,
            "            )",
            "        public_examples = {",
            *(f'            "{value}",' for value in PUBLIC_EXAMPLE_SECRET_KEYS),
            "        }",
            "        if self.SECRET_KEY.strip() in public_examples:",
            "            raise ValueError(",
            '                "SECRET_KEY is a public example value, which must not be used "',
            '                f"when {env}. "',
            *hint,
            "            )",
            f"        if len(self.SECRET_KEY.encode()) < {MIN_SECRET_KEY_BYTES}:",
            "            raise ValueError(",
            f'                "SECRET_KEY must be at least {MIN_SECRET_KEY_BYTES} bytes when "',
            '                f"{env}. "',
            *hint,
            "            )",
        ]
    if demo_users:
        lines += [
            "        if self.ENABLE_DEMO_USERS:",
            "            raise ValueError(",
            '                f"ENABLE_DEMO_USERS must be false when {env}: "',
            '                "the demo account\'s password is public."',
            "            )",
        ]
    lines.append("        return self")
    return lines


def _declares_tool_table(pyproject_text: str, tool: str) -> bool:
    """Whether pyproject text already configures ``[tool.<tool>]``.

    Parsed as TOML so a mention in a comment or string does not count and a
    second table of the same name (invalid TOML) is never appended. Text that
    does not parse falls back to a header-line search.
    """
    try:
        tools = parse_toml(pyproject_text).get("tool", {})
        return isinstance(tools, dict) and tool in tools
    except PyprojectMergeError:
        return any(
            name == f"tool.{tool}" or (name or "").startswith(f"tool.{tool}.")
            for name, _ in split_toml_tables(pyproject_text)
        )


class DynamicConfigGenerator:
    """
    Generates configuration files based on project config.

    This class turns the interactive selections into concrete files. It knows
    *what* to generate and *where* (project-relative) each artifact belongs;
    the caller supplies the layout paths so the same generator serves every
    architecture preset.
    """

    def __init__(
        self,
        config: Dict[str, Any],
        project_dir: str,
        *,
        app_module: str = "src.main:app",
        main_py_relpath: str = DEFAULT_MAIN_RELPATH,
        db_config_relpath: str = DEFAULT_DB_CONFIG_RELPATH,
        auth_package_relpath: str = DEFAULT_AUTH_PACKAGE_RELPATH,
        settings_relpath: str = DEFAULT_SETTINGS_RELPATH,
        shipped_paths: Sequence[str] = (),
        provide_pagination: bool = False,
    ) -> None:
        """
        Initialize config generator.

        Args:
            config: Project configuration dictionary
            project_dir: Path to the project directory
            app_module: ``module:attr`` uvicorn entrypoint of the layout
            main_py_relpath: Project-relative path of the application entrypoint
            db_config_relpath: Project-relative path of the database module
            auth_package_relpath: Project-relative directory of the generated
                authentication package (``src/auth``)
            settings_relpath: Project-relative path of the project's settings
                module (exports ``settings``). Generated features read their
                configuration from it; the fields they need are added to the
                template's ``Settings`` class, or the module is generated
                when the template ships none.
            shipped_paths: Paths a preserved template ``main.py`` already
                serves (``"/ready"``); the matching generated router is then
                not created. Ignored when ``main.py`` is regenerated.
            provide_pagination: Whether the shared ``core/pagination.py`` and
                ``core/responses.py`` are written when the template does not
                ship them (presets whose base template has no list endpoint
                of its own).
        """
        self.config = config
        self.project_dir = Path(project_dir)
        self.app_module = app_module
        self.main_py_relpath = main_py_relpath
        self.db_config_relpath = db_config_relpath
        self.auth_package_relpath = auth_package_relpath.replace("\\", "/").strip("/")
        self.settings_relpath = settings_relpath
        self.shipped_paths = frozenset(shipped_paths)
        self.provide_pagination = provide_pagination

    # ----------------------------------------------------------------- #
    # Layout helpers
    # ----------------------------------------------------------------- #
    @property
    def package_dir(self) -> str:
        """Project-relative directory holding the application package."""
        parent = self.main_py_relpath.replace("\\", "/").rsplit("/", 1)[0]
        return parent if parent and parent != self.main_py_relpath else "src"

    @property
    def pkg(self) -> str:
        """Dotted import path of the application package (``src``, ``src.app``)."""
        return self.package_dir.replace("/", ".")

    @property
    def db_module(self) -> str:
        """Dotted import path of the generated database module."""
        return _dotted(self.db_config_relpath)

    @property
    def auth_module(self) -> str:
        """Dotted import path of the generated authentication package."""
        return _dotted(self.auth_package_relpath)

    @property
    def main_module(self) -> str:
        """Dotted import path of the application entrypoint."""
        return _dotted(self.main_py_relpath)

    @property
    def settings_module(self) -> str:
        """Dotted import path of the project's settings module."""
        return _dotted(self.settings_relpath)

    # ----------------------------------------------------------------- #
    # Rendering helpers
    # ----------------------------------------------------------------- #
    @staticmethod
    def _render(template_name: str, **context: Any) -> str:
        """
        Render a fragment template.

        Args:
            template_name: Path of the fragment relative to ``fragments/``
            context: Template variables

        Returns:
            Rendered content
        """
        return get_environment().get_template(template_name).render(**context)

    def _render_module(self, template_name: str, **context: Any) -> str:
        """Render a fragment with the layout context every module needs."""
        return self._render(
            template_name,
            pkg=self.pkg,
            package_dir=self.package_dir,
            db_module=self.db_module,
            auth_module=self.auth_module,
            settings_module=self.settings_module,
            main_module=self.main_module,
            app_module=self.app_module,
            auth_kind=self._auth_kind,
            backend=self._user_store_backend,
            id_type="str" if self._user_store_backend == "mongo" else "int",
            create_tables=self._creates_user_table_on_startup,
            rate_limit=self._uses_rate_limiting,
            project_name=self.config.get("project_name", "FastAPI App"),
            project_slug=_slugify(str(self.config.get("project_name", "app"))),
            **context,
        )

    @staticmethod
    def _build_header(title: str) -> list[str]:
        """
        Build a standard FastAPI-fastkit header comment.

        Args:
            title: Title of the file

        Returns:
            List of header lines
        """
        return DynamicConfigGenerator._render("header.j2", title=title).splitlines()

    @staticmethod
    def _join_lines(lines: list[str]) -> str:
        """
        Join lines with newline and ensure proper ending.

        Args:
            lines: List of code lines

        Returns:
            Joined string with newlines
        """
        return "\n".join(lines) + "\n"

    @staticmethod
    def _build_code_block(indent: str, *lines: str) -> list[str]:
        """
        Build a code block with consistent indentation.

        Args:
            indent: Indentation string (e.g., "    " for 4 spaces)
            lines: Lines of code to indent

        Returns:
            List of indented lines
        """
        return [f"{indent}{line}" if line else "" for line in lines]

    # ----------------------------------------------------------------- #
    # Config lookups
    # ----------------------------------------------------------------- #
    def _choice(self, axis: str) -> str:
        """Single-select choice for ``axis``, ``"None"`` when unset."""
        value = self.config.get(axis) or NONE_CHOICE
        return str(value)

    def _choices(self, axis: str) -> List[str]:
        """Multi-select choices for ``axis``, excluding the ``None`` sentinel."""
        raw = self.config.get(axis) or []
        if isinstance(raw, str):
            raw = [raw]
        return [str(item) for item in raw if str(item) != NONE_CHOICE]

    @property
    def _database_type(self) -> str:
        """Selected database type, ``"None"`` when unset."""
        database = self.config.get(FeatureAxis.DATABASE) or {}
        if isinstance(database, str):
            return database or NONE_CHOICE
        db_type = database.get("type", NONE_CHOICE)
        return str(db_type) if db_type else NONE_CHOICE

    @property
    def _auth_type(self) -> str:
        """Generated authentication type, ``"None"`` when unset.

        FastAPI-Users is only generated on a SQL database; config validation
        rejects it with any other database before generation starts.
        """
        auth_type = self._choice(FeatureAxis.AUTHENTICATION)
        if auth_type == AuthChoice.FASTAPI_USERS and not self._uses_sql_database:
            return NONE_CHOICE
        return auth_type

    @property
    def _auth_kind(self) -> str:
        """Short name of the auth option the fragments branch on."""
        kinds: Dict[str, str] = {
            AuthChoice.JWT: "jwt",
            AuthChoice.SESSION: "session",
            AuthChoice.OAUTH2: "oauth2",
            AuthChoice.FASTAPI_USERS: "fastapi_users",
        }
        return kinds.get(self._auth_type, "")

    @property
    def _user_store_backend(self) -> str:
        """Where accounts live: ``sql``, ``mongo`` or ``memory``."""
        if self._uses_sql_database:
            return "sql"
        if self._database_type == DatabaseChoice.MONGODB:
            return "mongo"
        return "memory"

    @property
    def _has_users_table(self) -> bool:
        """Whether a ``users`` table is generated (SQL user store)."""
        return self._uses_sql_database and (
            self._auth_type in _USER_STORE_AUTH_CHOICES
            or self._auth_type == AuthChoice.FASTAPI_USERS
        )

    @property
    def _uses_alembic(self) -> bool:
        return (
            self._choice(FeatureAxis.MIGRATIONS) == MigrationsChoice.ALEMBIC
            and self._uses_sql_database
        )

    @property
    def _creates_user_table_on_startup(self) -> bool:
        """Without Alembic the auth router creates its table on startup."""
        return self._has_users_table and not self._uses_alembic

    @property
    def _uses_rate_limiting(self) -> bool:
        return UtilityChoice.RATE_LIMITING in self._choices(FeatureAxis.UTILITIES)

    @property
    def _uses_sql_database(self) -> bool:
        """Whether the selection is a relational database Alembic can migrate."""
        return self._database_type in SQL_DATABASES

    @property
    def _uses_ruff(self) -> bool:
        """Whether ruff replaces black + isort in the generated tooling."""
        return ToolingChoice.RUFF in self._choices(FeatureAxis.TOOLING)

    @property
    def _needs_black_config(self) -> bool:
        """Whether black runs from pre-commit and needs a pyproject target.

        The pre-commit hook no longer passes ``--target-version``; black reads
        it from ``pyproject.toml`` instead. Template pyprojects ship their own
        ``[tool.black]`` (kept when a package manager updates the file), and
        :meth:`apply_black_configuration` only adds one when it is missing.
        """
        return not self._uses_ruff and ToolingChoice.PRE_COMMIT in self._choices(
            FeatureAxis.TOOLING
        )

    @property
    def _needs_redis_service(self) -> bool:
        """Whether docker-compose must ship a Redis service."""
        return (
            self._choice(FeatureAxis.CACHING) == CachingChoice.REDIS
            or self._choice(FeatureAxis.ASYNC_TASKS) != NONE_CHOICE
            or self._database_type == DatabaseChoice.REDIS
        )

    @property
    def _uses_redis_cache(self) -> bool:
        return self._choice(FeatureAxis.CACHING) == CachingChoice.REDIS

    @property
    def _uses_loguru(self) -> bool:
        return self._choice(FeatureAxis.MONITORING) == MonitoringChoice.LOGURU

    @property
    def _uses_structured_logging(self) -> bool:
        return self._choice(FeatureAxis.LOGGING) == LoggingChoice.STRUCTURED

    def _readiness_checks(self) -> List[str]:
        """Names of the checks ``GET /ready`` runs for this selection."""
        checks: List[str] = []
        db_type = self._database_type
        if db_type in SQL_DATABASES:
            checks.append("check_database")
        elif db_type == DatabaseChoice.MONGODB:
            checks.append("check_mongodb")
        elif db_type == DatabaseChoice.REDIS:
            checks.append("check_redis")
        if self._uses_redis_cache:
            checks.append("check_cache")
        return checks

    @property
    def generates_readiness(self) -> bool:
        """Whether ``GET /ready`` is generated.

        Generated when a database or cache is selected, unless the preserved
        template ``main.py`` already serves ``/ready`` itself.
        """
        return bool(self._readiness_checks()) and "/ready" not in self.shipped_paths

    def _worker_command(self) -> Optional[List[str]]:
        """docker-compose ``command`` for the background worker, if any."""
        tasks = self._choice(FeatureAxis.ASYNC_TASKS)
        if tasks == AsyncTaskChoice.CELERY:
            return [
                "celery",
                "-A",
                f"{self.pkg}.worker.celery_app",
                "worker",
                "--loglevel=info",
            ]
        if tasks == AsyncTaskChoice.DRAMATIQ:
            return ["dramatiq", f"{self.pkg}.worker"]
        return None

    def _main_fragments(self) -> MainSections:
        """
        Resolve the fragments composing ``main.py`` for this configuration.

        Setup statements keep a deliberate order: logging first, then auth,
        rate limiting and instrumentation, then the routers, and CORS last so
        its middleware wraps every other one (``add_middleware`` puts the
        latest addition outermost).

        Returns:
            The fragment paths for each section of the generated module
        """
        imports: List[str] = []
        startup: List[str] = []
        shutdown: List[str] = []
        setup: List[str] = []

        def use(name: str, *sections: str) -> None:
            """Register ``main/imports/<name>.j2`` and ``main/<section>/<name>.j2``."""
            imports.append(f"main/imports/{name}.j2")
            targets = {"startup": startup, "shutdown": shutdown, "setup": setup}
            for section in sections:
                targets[section].append(f"main/{section}/{name}.j2")

        db_type = self._database_type
        if db_type in SQL_DATABASES:
            use("sqlalchemy", "shutdown")
        elif db_type == DatabaseChoice.MONGODB:
            use("mongodb", "startup", "shutdown")
        elif db_type == DatabaseChoice.REDIS:
            use("redis_db", "shutdown")

        if self._uses_structured_logging:
            use("structured_logging", "setup")
        if self._uses_loguru:
            use("loguru", "setup")

        auth_type = self._auth_type
        if auth_type in _SESSION_AUTH_CHOICES:
            use("session_middleware", "setup")

        utilities = self._choices(FeatureAxis.UTILITIES)
        if UtilityChoice.RATE_LIMITING in utilities:
            use("rate_limiting", "setup")

        monitoring_type = self._choice(FeatureAxis.MONITORING)
        if monitoring_type == MonitoringChoice.PROMETHEUS:
            # Module level, never in the lifespan: instrumenting adds
            # middleware, which Starlette refuses once the app has started.
            use("prometheus", "setup")
        elif monitoring_type == MonitoringChoice.OPENTELEMETRY:
            use("opentelemetry", "setup")

        if self._choice(FeatureAxis.ASYNC_TASKS) != NONE_CHOICE:
            use("async_tasks", "setup")
        if self._uses_redis_cache:
            use("caching", "setup")
        if UtilityChoice.WEBSOCKET in utilities:
            use("websocket", "setup")
        if self.generates_readiness:
            use("readiness", "setup")
        if auth_type != NONE_CHOICE:
            use("auth", "setup")

        # Always, like every template's main.py: the middleware is only added
        # when BACKEND_CORS_ORIGINS lists an origin, so without one nothing
        # changes. The CORS utility additionally documents the variable.
        use("cors", "setup")

        return MainSections(
            import_fragments=imports,
            startup_fragments=startup,
            shutdown_fragments=shutdown,
            setup_fragments=setup,
        )

    def _build_import_groups(self, import_fragments: List[str]) -> List[List[str]]:
        """
        Render the import fragments into isort-ordered import blocks.

        Fragments are written independently of each other, so concatenating
        them verbatim produced a jumbled import block that ``isort`` (and the
        generated project's own ``make lint``) immediately rejected. Sorting
        here keeps every fragment free to declare exactly what it needs.

        Args:
            import_fragments: Fragment paths contributing import statements

        Returns:
            Standard-library / third-party / first-party blocks, in order
        """
        lines: List[str] = [
            "from collections.abc import AsyncIterator",
            "from contextlib import asynccontextmanager",
            "from fastapi import FastAPI",
            f"from {self.settings_module} import settings",
        ]

        for fragment in import_fragments:
            rendered = self._render_module(fragment)
            lines.extend(line for line in rendered.splitlines() if line.strip())

        first_party_root = self.pkg.split(".", 1)[0]
        groups: List[List[str]] = [[], [], []]
        for line in dict.fromkeys(lines):  # dedupe, preserving first sighting
            groups[_import_group(line, first_party_root)].append(line)

        for group in groups:
            group.sort(key=lambda line: (not line.startswith("import "), line))

        return [group for group in groups if group]

    # ----------------------------------------------------------------- #
    # Settings
    # ----------------------------------------------------------------- #
    def settings_groups(self) -> List[SettingGroup]:
        """
        The settings fields the selected features read, grouped per feature.

        Returns:
            Groups in the order they are added to the settings class
        """
        groups: List[SettingGroup] = []
        slug = _slugify(str(self.config.get("project_name", "app")))

        db_type = self._database_type
        if db_type in SQL_DATABASES:
            groups.append(
                SettingGroup(
                    "Database",
                    (
                        _str_field(
                            "DATABASE_URL",
                            SQLALCHEMY_URLS[db_type],
                            "Async SQLAlchemy URL of the database.",
                        ),
                        SettingField(
                            "DB_ECHO",
                            "bool",
                            "False",
                            (
                                "Log every SQL statement (development only).",
                                "Parameter values are never logged: the engine hides",
                                "them from logs and error messages.",
                            ),
                        ),
                    ),
                )
            )
        elif db_type == DatabaseChoice.MONGODB:
            groups.append(
                SettingGroup(
                    "MongoDB",
                    (
                        _str_field(
                            "MONGODB_URL",
                            "mongodb://localhost:27017",
                            "MongoDB connection string.",
                        ),
                        _str_field(
                            "MONGODB_DB_NAME",
                            slug.replace("-", "_"),
                            "Database the app reads and writes.",
                        ),
                        SettingField(
                            "MONGODB_TIMEOUT_MS",
                            "int",
                            "5000",
                            ("How long an operation waits for a reachable server.",),
                        ),
                    ),
                )
            )

        if db_type == DatabaseChoice.REDIS or self._uses_redis_cache:
            groups.append(
                SettingGroup(
                    "Redis",
                    (_str_field("REDIS_URL", _REDIS_URL, "Redis server URL."),),
                )
            )

        tasks = self._choice(FeatureAxis.ASYNC_TASKS)
        if tasks == AsyncTaskChoice.CELERY:
            groups.append(
                SettingGroup(
                    "Celery",
                    (
                        _str_field(
                            "CELERY_BROKER_URL", _REDIS_URL, "Celery message broker."
                        ),
                        _str_field(
                            "CELERY_RESULT_BACKEND",
                            "",
                            "Where Celery stores task results (empty: the broker).",
                        ),
                    ),
                )
            )
        elif tasks == AsyncTaskChoice.DRAMATIQ:
            groups.append(
                SettingGroup(
                    "Dramatiq",
                    (
                        _str_field(
                            "DRAMATIQ_BROKER_URL",
                            _REDIS_URL,
                            "Dramatiq broker and result backend.",
                        ),
                    ),
                )
            )

        if self._uses_structured_logging or self._uses_loguru:
            groups.append(
                SettingGroup(
                    "Logging",
                    (
                        _str_field(
                            "LOG_LEVEL",
                            "INFO",
                            "DEBUG, INFO, WARNING, ERROR or CRITICAL.",
                        ),
                    ),
                )
            )

        if self._choice(FeatureAxis.MONITORING) == MonitoringChoice.OPENTELEMETRY:
            groups.append(
                SettingGroup(
                    "OpenTelemetry",
                    (
                        _str_field(
                            "OTEL_SERVICE_NAME",
                            slug,
                            "Service name attached to every span.",
                        ),
                        _str_field(
                            "OTEL_EXPORTER_OTLP_ENDPOINT",
                            "http://localhost:4318",
                            "OTLP/HTTP collector; spans go to <endpoint>/v1/traces.",
                        ),
                        _str_field(
                            "OTEL_TRACES_EXPORTER",
                            "otlp",
                            "otlp, or none to record spans without exporting them.",
                        ),
                    ),
                )
            )

        auth_group = self._auth_settings_group()
        if auth_group is not None:
            groups.append(auth_group)

        if UtilityChoice.RATE_LIMITING in self._choices(FeatureAxis.UTILITIES):
            groups.append(
                SettingGroup(
                    "Rate limiting",
                    (
                        _str_field(
                            "RATE_LIMIT_DEFAULT",
                            "100/minute",
                            "Requests each client may make, e.g. 100/minute, 10/second.",
                        ),
                        _str_field(
                            "RATE_LIMIT_STORAGE_URI",
                            "async+memory://",
                            "Counter storage: async+memory:// (per process) or",
                            "async+redis://localhost:6379/0 (shared, needs limits[async-redis]).",
                        ),
                    ),
                )
            )

        return groups

    def _auth_settings_group(self) -> Optional[SettingGroup]:
        """Settings the selected authentication option reads."""
        auth_type = self._auth_type
        fields: List[SettingField] = []
        if auth_type == AuthChoice.JWT:
            fields.append(
                SettingField(
                    "JWT_ALGORITHM",
                    'Literal["HS256", "HS384", "HS512"]',
                    '"HS256"',
                    ("Algorithm signing the tokens: HS256, HS384 or HS512.",),
                    imports=("from typing import Literal",),
                )
            )
        if auth_type in (AuthChoice.JWT, AuthChoice.FASTAPI_USERS):
            fields.append(
                SettingField(
                    "ACCESS_TOKEN_EXPIRE_MINUTES",
                    "int",
                    "30",
                    ("Lifetime of an access token, in minutes.",),
                )
            )
        if auth_type in _SESSION_AUTH_CHOICES:
            fields += [
                SettingField(
                    "SESSION_MAX_AGE",
                    "int",
                    "1209600",
                    (
                        "Idle timeout of the session cookie, in seconds (14 days);",
                        "every response renews it.",
                    ),
                ),
                SettingField(
                    "SESSION_ABSOLUTE_MAX_AGE",
                    "int",
                    "2592000",
                    (
                        "Absolute session lifetime, in seconds (30 days): after it",
                        "the user signs in again, however active the session was.",
                    ),
                ),
                SettingField(
                    "SESSION_HTTPS_ONLY",
                    "bool",
                    "False",
                    (
                        "Send the session cookie over HTTPS only (always on unless",
                        "ENVIRONMENT is development).",
                    ),
                ),
            ]
        if auth_type == AuthChoice.SESSION:
            fields.append(
                SettingField(
                    "ENABLE_DEMO_USERS",
                    "bool",
                    "False",
                    (
                        "Accept the demo account demo@example.com / demo-password.",
                        "Refused unless ENVIRONMENT is development.",
                    ),
                )
            )
        if auth_type == AuthChoice.OAUTH2:
            fields += [
                _str_field(name, "", "OAuth2 provider credentials.")
                for name in (
                    "GOOGLE_CLIENT_ID",
                    "GOOGLE_CLIENT_SECRET",
                    "GITHUB_CLIENT_ID",
                    "GITHUB_CLIENT_SECRET",
                )
            ]
            fields.append(
                _str_field(
                    "OAUTH_REDIRECT_BASE_URL",
                    "",
                    "Public base URL of this API, e.g. https://api.example.com (with",
                    "any path prefix your proxy adds). The provider redirects back to",
                    "<base>/api/v1/auth/callback/<provider>. Required unless ENVIRONMENT",
                    "is development, where the request URL is used instead.",
                )
            )
        if (
            auth_type in (AuthChoice.JWT, AuthChoice.SESSION, AuthChoice.FASTAPI_USERS)
            and self._uses_rate_limiting
        ):
            fields.append(
                _str_field(
                    "RATE_LIMIT_AUTH",
                    "5/minute",
                    "Login and registration attempts each client may make per",
                    "endpoint, e.g. 5/minute.",
                )
            )
        if not fields:
            return None
        return SettingGroup("Authentication", tuple(fields))

    def _base_settings_groups(self) -> List[SettingGroup]:
        """Fields every generated feature may rely on, added when missing."""
        groups = [
            SettingGroup(
                "API",
                (
                    _str_field(
                        "PROJECT_NAME", str(self.config.get("project_name", "app"))
                    ),
                    _str_field("API_V1_PREFIX", "/api/v1"),
                ),
            )
        ]
        if self._auth_type in _SIGNING_AUTH_CHOICES:
            groups.append(
                SettingGroup(
                    "Signing",
                    (
                        SettingField(
                            "ENVIRONMENT",
                            'Literal["development", "staging", "production"]',
                            '"development"',
                            imports=("from typing import Literal",),
                        ),
                        SettingField(
                            "SECRET_KEY",
                            "str",
                            "secrets.token_urlsafe(32)",
                            imports=("import secrets",),
                        ),
                    ),
                )
            )
        return groups

    def _apply_auth_guard(self, content: str) -> str:
        """Add the staging/production guard to the settings class when auth signs.

        A settings class whose own validator already enforces the
        ``SECRET_KEY`` rule (every current fastkit template, and the
        generated settings module) gets no second copy of it: only the
        demo-user check of the Session option is added then.
        """
        if self._auth_type not in _SIGNING_AUTH_CHOICES:
            return content
        demo_users = self._auth_type == AuthChoice.SESSION
        secret_key = not has_secret_key_guard(content)
        if not (demo_users or secret_key):
            return content
        return inject_settings_validator(
            content,
            AUTH_GUARD_METHOD,
            auth_guard_lines(demo_users=demo_users, secret_key=secret_key),
        )

    def generate_settings_module(self) -> str:
        """Render a complete settings module (for templates that ship none)."""
        return self._apply_auth_guard(
            self._render_module(
                "core/config.py.j2",
                title="Application settings",
                settings_groups=self.settings_groups(),
                example_secret_keys=sorted(PUBLIC_EXAMPLE_SECRET_KEYS),
                min_secret_key_bytes=MIN_SECRET_KEY_BYTES,
            )
        )

    def apply_settings_module(self) -> List[str]:
        """
        Make the project's settings module declare every field features read.

        A template-shipped module gets the missing fields added to its
        ``Settings`` class (fields it already declares are kept); without
        one, a complete module is generated.

        Returns:
            Project-relative paths written (the settings module, plus the
            package ``__init__.py`` when it had to be created)
        """
        path = self.project_dir / self.settings_relpath
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            written = self._ensure_package(path.parent)
            write_generated_text(path, self.generate_settings_module())
            return written + [self.settings_relpath]

        injected = self._injected_settings(path)
        if injected is None:
            return []
        write_text_preserving_newlines(path, *injected)
        return [self.settings_relpath]

    def _injected_settings(self, path: Path) -> Optional[Tuple[str, str]]:
        """``(content, newline)`` of ``path`` with the missing fields added.

        None when the module already declares every field.
        """
        content, newline = read_text_preserving_newlines(path)
        updated = inject_settings_fields(
            content, self._base_settings_groups() + self.settings_groups()
        )
        updated = self._apply_auth_guard(updated)
        return None if updated == content else (updated, newline)

    def _missing_core_modules(self) -> List[str]:
        """Shared ``core/`` modules (``pagination.py``) the project lacks."""
        # Imported lazily: route_generators imports this package.
        from fastapi_fastkit.backend.route_generators import SHARED_CORE_MODULES

        if self.provide_pagination:
            wanted = list(SHARED_CORE_MODULES)
        elif self._auth_type != NONE_CHOICE:
            # The auth routers document their errors with error_responses().
            wanted = ["responses.py"]
        else:
            return []
        core = self.project_dir / self.package_dir / "core"
        return [name for name in wanted if not (core / name).exists()]

    def apply_pagination_module(self) -> List[str]:
        """
        Write the shared ``core/`` modules (``pagination.py``, ``responses.py``)
        and a pagination test when the base template lacks them.

        The content is the canonical one ``fastkit addroute`` also writes, so
        list endpoints added later import the same ``Page`` model.

        Returns:
            Project-relative paths that were written
        """
        missing = self._missing_core_modules()
        if not missing:
            return []
        from fastapi_fastkit.backend.route_generators import shared_core_source

        core = self.project_dir / self.package_dir / "core"
        core.mkdir(parents=True, exist_ok=True)
        written = self._ensure_package(core)
        for name in missing:
            write_generated_text(core / name, shared_core_source(name))
            written.append(f"{self.package_dir}/core/{name}")

        test_path = self.project_dir / "tests" / "test_pagination.py"
        if (
            "pagination.py" in missing
            and self._choice(FeatureAxis.TESTING) != NONE_CHOICE
            and not test_path.exists()
        ):
            test_path.parent.mkdir(parents=True, exist_ok=True)
            write_generated_text(
                test_path,
                self._render_module(
                    "test/test_pagination.py.j2", title="Pagination tests"
                ),
            )
            written.append("tests/test_pagination.py")
        return written

    def _ensure_package(self, directory: Path) -> List[str]:
        """Create ``__init__.py`` in a package directory that has none."""
        init = directory / "__init__.py"
        if init.exists():
            return []
        write_generated_text(init, "")
        return [init.relative_to(self.project_dir).as_posix()]

    # ----------------------------------------------------------------- #
    # Public generators
    # ----------------------------------------------------------------- #
    def build_artifacts(self, include_main: bool = True) -> Dict[str, str]:
        """
        Resolve every file this configuration produces.

        Args:
            include_main: Whether the dynamic ``main.py`` overlay is part of
                the output. Presets that preserve their template-shipped
                entrypoint pass ``False``.

        Returns:
            Mapping of project-relative path to file content
        """
        artifacts: Dict[str, str] = {}

        if include_main:
            artifacts[self.main_py_relpath] = self.generate_main_py()

        db_config = self.generate_database_config()
        if db_config is not None:
            artifacts[self.db_config_relpath] = db_config

        artifacts.update(self.generate_auth_files())

        test_config = self.generate_test_config()
        if test_config is not None:
            artifacts["pytest.ini"] = test_config

        # The base template's own test_main.py asserts *its* root message and
        # health payload. Once the overlay replaces main.py those tests are
        # wrong, so the matching tests are regenerated with it.
        if include_main and self._choice(FeatureAxis.TESTING) != NONE_CHOICE:
            artifacts["tests/test_main.py"] = self._render_module(
                "test/test_main.py.j2", title="Application entry point tests"
            )

        artifacts.update(self.generate_feature_modules())
        artifacts.update(self.generate_feature_tests())
        artifacts.update(self.generate_test_isolation())
        artifacts.update(self.generate_migration_files())
        artifacts.update(self.generate_tooling_files())
        artifacts.update(self.generate_testing_files())

        return artifacts

    def planned_files(self, include_main: bool = True) -> List[str]:
        """
        List the project-relative files a run would create, writing nothing.

        Args:
            include_main: See :meth:`build_artifacts`

        Returns:
            Sorted list of project-relative paths
        """
        planned = set(self.build_artifacts(include_main=include_main))

        deployment = self.config.get("deployment") or []
        if "Docker" in deployment:
            planned.add("Dockerfile")
        if "docker-compose" in deployment:
            planned.add("docker-compose.yml")
        if self._needs_dockerignore():
            planned.add(".dockerignore")

        if self._uses_ruff:
            planned.add("pyproject.toml")
        if self._needs_black_config and (self.project_dir / "pyproject.toml").exists():
            planned.add("pyproject.toml")
        if self._isort_needs_alembic_hint():
            planned.add("pyproject.toml")
        if self._mypy_overrides():
            planned.add("pyproject.toml")
        if self.env_example_blocks(include_main=include_main):
            planned.add(ENV_EXAMPLE_RELPATH)
        if self._gitignore_additions():
            planned.add(".gitignore")

        settings_path = self.project_dir / self.settings_relpath
        if not settings_path.exists():
            planned.add(self.settings_relpath)
            planned.add(f"{self.settings_relpath.rsplit('/', 1)[0]}/__init__.py")
        elif self._injected_settings(settings_path) is not None:
            planned.add(self.settings_relpath)
        missing_core = self._missing_core_modules()
        for name in missing_core:
            planned.add(f"{self.package_dir}/core/{name}")
        if missing_core:
            planned.add(f"{self.package_dir}/core/__init__.py")
        if "pagination.py" in missing_core and (
            self._choice(FeatureAxis.TESTING) != NONE_CHOICE
        ):
            planned.add("tests/test_pagination.py")

        return sorted(planned)

    def generate_all_files(self, include_main: bool = True) -> List[str]:
        """
        Generate every file this configuration implies, on disk.

        This is the entry point the scaffolder calls once the base template
        has been deployed. Parent directories are created as needed and
        shell scripts are written executable.

        Args:
            include_main: See :meth:`build_artifacts`

        Returns:
            Sorted list of project-relative paths that were written
        """
        written: List[str] = []

        for relpath, content in self.build_artifacts(include_main=include_main).items():
            target = self.project_dir / relpath
            target.parent.mkdir(parents=True, exist_ok=True)
            write_generated_text(target, content)
            if relpath in _EXECUTABLE_ARTIFACTS:
                target.chmod(0o755)
            written.append(relpath)

        written.extend(self.apply_settings_module())
        written.extend(self.apply_pagination_module())
        written.extend(self.generate_docker_files(app_module=self.app_module))

        if self._uses_ruff:
            written.append(self.apply_ruff_configuration())
        elif self._needs_black_config:
            black_target = self.apply_black_configuration()
            if black_target:
                written.append(black_target)
        isort_target = self.apply_isort_configuration()
        if isort_target:
            written.append(isort_target)
        mypy_target = self.apply_mypy_configuration()
        if mypy_target:
            written.append(mypy_target)

        env_example = self.apply_env_example(include_main=include_main)
        if env_example:
            written.append(env_example)
        gitignore = self.apply_gitignore()
        if gitignore:
            written.append(gitignore)

        return sorted(set(written))

    def _gitignore_additions(self) -> List[str]:
        """Patterns the project's ``.gitignore`` lacks for generated files."""
        if self._database_type != DatabaseChoice.SQLITE:
            return []
        path = self.project_dir / ".gitignore"
        existing = ""
        if path.exists():
            existing, _ = read_text_preserving_newlines(path)
        present = {line.strip() for line in existing.splitlines()}
        return [pattern for pattern in ("*.db", "*.sqlite3") if pattern not in present]

    def apply_gitignore(self) -> Optional[str]:
        """
        Ignore local SQLite database files (``DATABASE_URL`` defaults to
        ``./app.db``) in the project's ``.gitignore``.

        Returns:
            ``".gitignore"`` when it was created or extended, else None
        """
        missing = self._gitignore_additions()
        if not missing:
            return None
        path = self.project_dir / ".gitignore"
        if path.exists():
            content, newline = read_text_preserving_newlines(path)
        else:
            content, newline = "", "\n"
        if content and not content.endswith("\n"):
            content += "\n"
        if content:
            content += "\n"
        content += "# Local SQLite databases (DATABASE_URL defaults to ./app.db).\n"
        content += "".join(f"{pattern}\n" for pattern in missing)
        write_text_preserving_newlines(path, content, newline)
        return ".gitignore"

    def env_example_blocks(
        self, include_main: bool = True
    ) -> List[Tuple[str, List[str]]]:
        """
        ``.env.example`` lines documenting the variables the selection reads.

        Each block documents one variable (the first element) in a few
        comment lines plus an assignment or a commented example. Values
        are placeholders only: ``SECRET_KEY`` is replaced with a unique key
        when the local ``.env`` is generated from this file.

        Every preset reads these through its settings module (which loads
        ``.env``), so the blocks do not depend on whether ``main.py`` is
        regenerated.

        Args:
            include_main: Accepted for symmetry with :meth:`build_artifacts`;
                the documented variables are the same either way

        Returns:
            ``(variable, lines)`` blocks, in the order they are appended
        """
        blocks: List[Tuple[str, List[str]]] = []

        auth_type = self._auth_type
        if auth_type in _SIGNING_AUTH_CHOICES:
            blocks.append(
                (
                    "SECRET_KEY",
                    [
                        "# Signs tokens and session cookies. fastkit writes a unique",
                        "# value to .env; never deploy this example value.",
                        "SECRET_KEY=changethis",
                    ],
                )
            )
            blocks.append(
                (
                    "ENVIRONMENT",
                    [
                        '# "staging" and "production" refuse to start without a real',
                        "# SECRET_KEY.",
                        "ENVIRONMENT=development",
                    ],
                )
            )
        if auth_type == AuthChoice.OAUTH2:
            blocks.append(
                (
                    "GOOGLE_CLIENT_ID",
                    [
                        "# OAuth2 provider credentials.",
                        "GOOGLE_CLIENT_ID=",
                        "GOOGLE_CLIENT_SECRET=",
                        "GITHUB_CLIENT_ID=",
                        "GITHUB_CLIENT_SECRET=",
                    ],
                )
            )

        if UtilityChoice.CORS in self._choices(FeatureAxis.UTILITIES):
            blocks.append(
                (
                    "BACKEND_CORS_ORIGINS",
                    [
                        "# Comma-separated browser origins allowed to call the API.",
                        '# Unset: no cross-origin access. "*": any origin, but then',
                        "# without credentials (no cookies or Authorization headers).",
                        "# BACKEND_CORS_ORIGINS=http://localhost:3000",
                    ],
                )
            )

        for group in self.settings_groups():
            for setting in group.fields:
                blocks.append(
                    (
                        setting.name,
                        [f"# {line}" for line in setting.doc]
                        + [f"# {setting.name}={setting.env_value}"],
                    )
                )

        return blocks

    def apply_env_example(self, include_main: bool = True) -> Optional[str]:
        """
        Append :meth:`env_example_blocks` to the project's ``.env.example``.

        A block is skipped when its variable is already mentioned (also as a
        comment), so the template's own entries win and re-running is a
        no-op. The file is created when the template ships none.

        Args:
            include_main: See :meth:`env_example_blocks`

        Returns:
            ``".env.example"`` when the file holds the entries, None when the
            selection documents no variable
        """
        blocks = self.env_example_blocks(include_main=include_main)
        if not blocks:
            return None

        path = self.project_dir / ENV_EXAMPLE_RELPATH
        if path.exists():
            existing, newline = read_text_preserving_newlines(path)
        else:
            existing, newline = "", "\n"

        content = existing
        for variable, block in blocks:
            if _env_example_declares(content, variable):
                continue
            if content and not content.endswith("\n"):
                content += "\n"
            if content:
                content += "\n"
            content += "\n".join(block) + "\n"

        if content != existing:
            write_text_preserving_newlines(path, content, newline)
        return ENV_EXAMPLE_RELPATH

    def generate_main_py(self) -> str:
        """
        Generate main.py with selected features.

        Returns:
            Content of main.py as string
        """
        sections = self._main_fragments()
        return self._render_module(
            "main.py.j2",
            title="FastAPI Application Main Entry Point",
            description=self.config.get("description", ""),
            version=self.config.get("version", "0.1.0"),
            import_groups=self._build_import_groups(sections.import_fragments),
            startup_fragments=sections.startup_fragments,
            shutdown_fragments=sections.shutdown_fragments,
            setup_fragments=sections.setup_fragments,
        )

    def generate_database_config(self) -> Optional[str]:
        """
        Generate database configuration.

        Returns:
            Content of database config file or None
        """
        db_type = self._database_type

        if db_type in SQL_DATABASES:
            return self._generate_sqlalchemy_config(db_type)
        if db_type == DatabaseChoice.MONGODB:
            return self._generate_mongodb_config()
        if db_type == DatabaseChoice.REDIS:
            return self._generate_redis_config()

        return None

    def _generate_sqlalchemy_config(self, db_type: str) -> str:
        """Generate SQLAlchemy database configuration."""
        return self._render_module(
            "db/sqlalchemy.py.j2",
            title="Database Configuration",
            db_type=db_type,
            database_url=SQLALCHEMY_URLS[db_type],
        )

    def _generate_mongodb_config(self) -> str:
        """Generate MongoDB configuration."""
        return self._render_module("db/mongodb.py.j2", title="MongoDB Configuration")

    def _generate_redis_config(self) -> str:
        """Generate the ``redis.asyncio`` client module."""
        return self._render_module("db/redis.py.j2", title="Redis Configuration")

    def generate_auth_files(self) -> Dict[str, str]:
        """
        Generate the authentication package for the selected option.

        JWT and Session-based share the account store (``models``,
        ``repository``, ``service``) whose implementation follows the
        selected database: SQLAlchemy, a MongoDB collection, or an in-memory
        store. OAuth2 keeps the provider profile in the session cookie;
        FastAPI-Users uses the library's SQLAlchemy backend.

        Returns:
            Mapping of project-relative path to file content (empty without
            an auth selection)
        """
        kind = self._auth_kind
        if not kind:
            return {}

        modules: Dict[str, str]
        if kind in ("jwt", "session"):
            modules = {
                "models.py": "auth/models.py.j2",
                "schemas.py": "auth/schemas.py.j2",
                "security.py": "auth/security.py.j2",
                "repository.py": "auth/repository.py.j2",
                "service.py": "auth/service.py.j2",
                "dependencies.py": "auth/dependencies.py.j2",
                "router.py": "auth/router.py.j2",
            }
        elif kind == "oauth2":
            modules = {"router.py": "auth/oauth2_router.py.j2"}
        else:
            modules = {
                name: f"auth/fastapi_users/{name}.j2"
                for name in ("models.py", "schemas.py", "users.py", "router.py")
            }
        if kind in ("session", "oauth2"):
            modules["middleware.py"] = "auth/middleware.py.j2"

        titles = {
            "jwt": "JWT authentication",
            "session": "Session authentication",
            "oauth2": "OAuth2 authentication",
            "fastapi_users": "FastAPI-Users authentication",
        }
        package = self.auth_package_relpath
        files = {
            f"{package}/__init__.py": self._render_module(
                "auth/package_init.py.j2", title=titles[kind]
            )
        }
        for name, fragment in modules.items():
            files[f"{package}/{name}"] = self._render_module(
                fragment, title=f"{titles[kind]}: {name.removesuffix('.py')}"
            )
        return files

    def generate_feature_modules(self) -> Dict[str, str]:
        """
        Generate the standalone modules the selected features import.

        These are the background worker, the task / cache / WebSocket /
        readiness routers, and the logging, tracing and rate-limiting setup:
        everything that lives outside ``main.py`` but is referenced from it
        (or from a preserved template ``main.py`` through its anchors).

        Returns:
            Mapping of project-relative path to file content
        """
        modules: Dict[str, str] = {}
        feature_dir = f"{self.package_dir}/features"
        features: Dict[str, str] = {}

        tasks_type = self._choice(FeatureAxis.ASYNC_TASKS)
        if tasks_type == AsyncTaskChoice.CELERY:
            modules[f"{self.package_dir}/worker.py"] = self._render_module(
                "tasks/celery_worker.py.j2", title="Celery Worker"
            )
            features["tasks.py"] = self._render_module(
                "features/tasks_celery.py.j2", title="Background Task Routes"
            )
        elif tasks_type == AsyncTaskChoice.DRAMATIQ:
            modules[f"{self.package_dir}/worker.py"] = self._render_module(
                "tasks/dramatiq_worker.py.j2", title="Dramatiq Worker"
            )
            features["tasks.py"] = self._render_module(
                "features/tasks_dramatiq.py.j2", title="Background Task Routes"
            )

        if self._uses_redis_cache:
            features["cache.py"] = self._render_module(
                "features/cache.py.j2", title="Cached Endpoints"
            )

        utilities = self._choices(FeatureAxis.UTILITIES)
        if UtilityChoice.WEBSOCKET in utilities:
            features["websocket.py"] = self._render_module(
                "features/websocket.py.j2", title="WebSocket Routes"
            )

        if self.generates_readiness:
            features["readiness.py"] = self._generate_readiness_module()

        for name, content in features.items():
            modules[f"{feature_dir}/{name}"] = content
        if features:
            modules[f"{feature_dir}/__init__.py"] = self._join_lines(
                self._build_header("Generated feature routers")
            )

        if UtilityChoice.RATE_LIMITING in utilities:
            modules[f"{self.package_dir}/rate_limiting.py"] = self._render_module(
                "middleware/rate_limiting.py.j2", title="Rate Limiting"
            )

        if self._uses_structured_logging:
            modules[f"{self.package_dir}/logging_config.py"] = self._render_module(
                "logging/structured.py.j2", title="Structured Logging Configuration"
            )
        if self._uses_loguru:
            modules[f"{self.package_dir}/loguru_config.py"] = self._render_module(
                "logging/loguru.py.j2",
                title="Loguru Logging Configuration",
                serialize=self._uses_structured_logging,
            )
        if self._choice(FeatureAxis.MONITORING) == MonitoringChoice.OPENTELEMETRY:
            modules[f"{self.package_dir}/telemetry.py"] = self._render_module(
                "monitoring/telemetry.py.j2", title="OpenTelemetry Tracing"
            )

        return modules

    def _generate_readiness_module(self) -> str:
        """Render ``features/readiness.py`` with one check per dependency."""
        checks = self._readiness_checks()
        third_party = ["from fastapi import APIRouter, Request, Response, status"]
        first_party: List[str] = []
        summary: List[str] = []
        if "check_database" in checks:
            third_party.append("from sqlalchemy import text")
            first_party.append(f"from {self.db_module} import engine")
            summary.append("``SELECT 1`` on the database")
        if "check_mongodb" in checks:
            summary.append("a MongoDB ``ping``")
        if "check_redis" in checks:
            first_party.append(f"from {self.db_module} import redis_client")
            summary.append("a Redis ``PING``")
        if "check_cache" in checks:
            third_party.append("from redis import asyncio as aioredis")
            first_party.append(f"from {self.settings_module} import settings")
            summary.append("a ``PING`` to the Redis cache")
        return self._render_module(
            "features/readiness.py.j2",
            title="Readiness Probe",
            check_names=checks,
            check_sql="check_database" in checks,
            check_mongo="check_mongodb" in checks,
            check_redis_db="check_redis" in checks,
            check_cache="check_cache" in checks,
            check_summary=", ".join(summary),
            third_party_imports=sorted(third_party),
            first_party_imports=sorted(first_party),
        )

    def generate_feature_tests(self) -> Dict[str, str]:
        """
        Generate the tests that pin the selected features' behaviour.

        They use the ``client`` fixture every base template's ``conftest.py``
        provides. Nothing is generated when testing is not selected.

        Returns:
            Mapping of project-relative path to file content
        """
        if self._choice(FeatureAxis.TESTING) == NONE_CHOICE:
            return {}

        tests: Dict[str, str] = {}
        utilities = self._choices(FeatureAxis.UTILITIES)
        if self.generates_readiness:
            tests["tests/test_readiness.py"] = self._render_module(
                "test/test_readiness.py.j2", title="Readiness probe tests"
            )
        if UtilityChoice.RATE_LIMITING in utilities:
            tests["tests/test_rate_limiting.py"] = self._render_module(
                "test/test_rate_limiting.py.j2", title="Rate limiting tests"
            )
        if UtilityChoice.WEBSOCKET in utilities:
            tests["tests/test_websocket.py"] = self._render_module(
                "test/test_websocket.py.j2", title="WebSocket tests"
            )
        if self._choice(FeatureAxis.ASYNC_TASKS) == AsyncTaskChoice.DRAMATIQ:
            tests["tests/test_tasks.py"] = self._render_module(
                "test/test_tasks_dramatiq.py.j2", title="Background task tests"
            )
        if self._auth_kind:
            tests["tests/test_auth.py"] = self._render_module(
                f"test/test_auth_{self._auth_kind}.py.j2", title="Authentication tests"
            )
        return tests

    def generate_test_isolation(self) -> Dict[str, str]:
        """
        Generate the root ``conftest.py`` that isolates test runs.

        pytest loads it before ``tests/conftest.py``, so its environment
        overrides are in place before the settings are read: the template's
        own tests and the generated ones run on an in-memory SQLite database
        (the auth router creates its table on startup), export no spans and
        count rate limits in memory, reset before every test.

        Returns:
            ``{"conftest.py": content}``, or nothing without testing or when
            no generated feature reaches outside the process during tests
        """
        if self._choice(FeatureAxis.TESTING) == NONE_CHOICE:
            return {}
        sql = self._uses_sql_database
        otel = self._choice(FeatureAxis.MONITORING) == MonitoringChoice.OPENTELEMETRY
        rate_limit = self._uses_rate_limiting
        if not (sql or otel or rate_limit):
            return {}
        return {
            "conftest.py": self._render_module(
                "test/conftest_root.py.j2",
                title="Test isolation",
                sql=sql,
                otel=otel,
            )
        }

    def generate_migration_files(self) -> Dict[str, str]:
        """
        Generate the Alembic migration environment.

        Only relational databases get one — Alembic has nothing to migrate on
        MongoDB or Redis, so the selection is silently ignored there.

        Returns:
            Mapping of project-relative path to file content
        """
        if self._choice(FeatureAxis.MIGRATIONS) != MigrationsChoice.ALEMBIC:
            return {}
        if not self._uses_sql_database:
            return {}

        # Derived from the project, not random: ``planned_files()`` and
        # ``generate_all_files()`` must agree on the filename, and
        # regenerating a project must not churn the revision id.
        revision_id = hashlib.sha256(
            f"{self.config.get('project_name', '')}:{self._database_type}".encode()
        ).hexdigest()[:12]
        return {
            "alembic.ini": self._render_module(
                "migrations/alembic_ini.j2",
                title="Alembic configuration",
                database_url=SQLALCHEMY_URLS[self._database_type],
            ),
            "alembic/env.py": self._render_module(
                "migrations/env.py.j2",
                title="Alembic environment",
                model_modules=self._model_modules(),
            ),
            "alembic/script.py.mako": self._render_module(
                "migrations/script.py.mako.j2"
            ),
            f"alembic/versions/{revision_id}_initial.py": self._render_module(
                "migrations/initial_revision.py.j2",
                revision_id=revision_id,
                users_table=self._auth_kind if self._has_users_table else "",
            ),
            "scripts/migrate.sh": self._render_module("migrations/migrate_sh.j2"),
        }

    def _model_modules(self) -> List[str]:
        """Generated modules defining ORM models (imported by Alembic)."""
        if self._has_users_table:
            return [f"{self.auth_module}.models"]
        return []

    def generate_tooling_files(self) -> Dict[str, str]:
        """
        Generate the developer-tooling files for the ``tooling`` selection.

        The ruff configuration is not returned here: it is merged into the
        project's ``pyproject.toml`` by :meth:`apply_ruff_configuration`
        rather than written as a standalone file.

        Returns:
            Mapping of project-relative path to file content
        """
        selected = self._choices(FeatureAxis.TOOLING)
        if not selected:
            return {}

        with_ruff = self._uses_ruff
        files: Dict[str, str] = {}

        if ToolingChoice.PRE_COMMIT in selected:
            files[".pre-commit-config.yaml"] = self._render_module(
                "tooling/pre_commit.j2", with_ruff=with_ruff
            )
        if ToolingChoice.GITHUB_ACTIONS in selected:
            files[".github/workflows/test.yml"] = self._render_module(
                "tooling/github_actions.j2", with_ruff=with_ruff
            )
        if ToolingChoice.DEVCONTAINER in selected:
            files[".devcontainer/devcontainer.json"] = self._render_module(
                "tooling/devcontainer.j2", with_ruff=with_ruff
            )
        if ToolingChoice.MAKEFILE in selected:
            files["Makefile"] = self._render_module(
                "tooling/makefile.j2", with_ruff=with_ruff
            )

        return files

    def generate_ruff_config(self) -> str:
        """
        Render the ``[tool.ruff]`` block appended to ``pyproject.toml``.

        Returns:
            TOML snippet configuring ruff's linter and formatter
        """
        return self._render_module("tooling/ruff_toml.j2")

    def apply_ruff_configuration(self) -> str:
        """
        Merge the ruff configuration into the project's ``pyproject.toml``.

        ruff replaces black + isort, so its settings belong next to the rest
        of the project metadata. When the layout has no ``pyproject.toml``
        (a ``pip`` / ``requirements.txt`` project), a standalone
        ``ruff.toml`` is written instead.

        Returns:
            Project-relative path of the file that received the configuration
        """
        snippet = self.generate_ruff_config()
        pyproject = self.project_dir / "pyproject.toml"

        if pyproject.exists():
            existing, newline = read_text_preserving_newlines(pyproject)
            if not _declares_tool_table(existing, "ruff"):
                if not existing.endswith("\n"):
                    existing += "\n"
                write_text_preserving_newlines(pyproject, existing + snippet, newline)
            return "pyproject.toml"

        # ``ruff.toml`` uses bare top-level keys, not ``[tool.ruff]`` tables.
        standalone = snippet.replace("[tool.ruff.", "[").replace("[tool.ruff]\n", "")
        ruff_toml = self.project_dir / "ruff.toml"
        write_generated_text(ruff_toml, standalone.lstrip("\n"))
        return "ruff.toml"

    def _isort_needs_alembic_hint(self) -> bool:
        """Whether the template's ``[tool.isort]`` must be told about alembic."""
        pyproject = self.project_dir / "pyproject.toml"
        if not (self.generate_migration_files() and pyproject.exists()):
            return False
        content, _ = read_text_preserving_newlines(pyproject)
        try:
            table = parse_toml(content).get("tool", {}).get("isort")
        except PyprojectMergeError:
            return False
        return isinstance(table, dict) and "known_third_party" not in table

    def apply_isort_configuration(self) -> Optional[str]:
        """
        Mark ``alembic`` as third party in the template's ``[tool.isort]``.

        The generated ``alembic/`` directory sits at the project root, so
        isort (which looks for first-party modules there) would sort
        ``from alembic import op`` with the project's own imports, while
        ruff, configured with ``known-first-party``, keeps it third party.
        Declaring it third party makes both agree. Templates without a
        ``[tool.isort]`` table, or that already list third-party modules,
        are left alone.

        Returns:
            ``"pyproject.toml"`` when it was updated, else None
        """
        if not self._isort_needs_alembic_hint():
            return None
        pyproject = self.project_dir / "pyproject.toml"
        content, newline = read_text_preserving_newlines(pyproject)
        updated = re.sub(
            r"^\[tool\.isort\][ \t]*$",
            '[tool.isort]\nknown_third_party = ["alembic"]',
            content,
            count=1,
            flags=re.M,
        )
        if updated == content:
            return None
        write_text_preserving_newlines(pyproject, updated, newline)
        return "pyproject.toml"

    def _mypy_overrides(self) -> Optional[str]:
        """``[[tool.mypy.overrides]]`` the template's mypy needs, if any.

        Celery and Authlib ship no type information, and the Celery task
        decorator and Dramatiq's broker classes are untyped, so a template
        that runs ``mypy --strict`` on the package would reject the
        generated worker and OAuth2 modules. None when the project has no
        ``[tool.mypy]`` table, already has the overrides, or none is needed.
        """
        untyped: List[str] = []
        tasks = self._choice(FeatureAxis.ASYNC_TASKS)
        if tasks == AsyncTaskChoice.CELERY:
            untyped += ["celery", "celery.*"]
        if self._auth_type == AuthChoice.OAUTH2:
            untyped.append("authlib.*")
        worker = f"{self.pkg}.worker" if tasks != NONE_CHOICE else ""
        if not (untyped or worker):
            return None
        pyproject = self.project_dir / "pyproject.toml"
        if not pyproject.exists():
            return None
        content, _ = read_text_preserving_newlines(pyproject)
        if not _declares_tool_table(content, "mypy"):
            return None
        try:
            overrides = parse_toml(content)["tool"]["mypy"].get("overrides", [])
        except (PyprojectMergeError, KeyError, AttributeError):
            return None
        configured: set[str] = set()
        for table in overrides:
            modules = table.get("module", []) if isinstance(table, dict) else []
            configured.update([modules] if isinstance(modules, str) else modules)
        if worker in configured or set(untyped) & configured:
            return None
        return self._render_module(
            "tooling/mypy_overrides_toml.j2",
            untyped_packages=untyped,
            worker_module=worker,
        )

    def apply_mypy_configuration(self) -> Optional[str]:
        """
        Append the mypy overrides of :meth:`_mypy_overrides` to the
        template's ``pyproject.toml``.

        Returns:
            ``"pyproject.toml"`` when it was updated, else None
        """
        snippet = self._mypy_overrides()
        if snippet is None:
            return None
        pyproject = self.project_dir / "pyproject.toml"
        content, newline = read_text_preserving_newlines(pyproject)
        if not content.endswith("\n"):
            content += "\n"
        write_text_preserving_newlines(pyproject, content + snippet, newline)
        return "pyproject.toml"

    def apply_black_configuration(self) -> Optional[str]:
        """
        Merge a ``[tool.black]`` table into the project's ``pyproject.toml``.

        black reads its target version from ``pyproject.toml``, so the
        pre-commit hook needs no ``--target-version`` argument and stays
        independent of the interpreter the hook shell happens to find. An
        existing ``[tool.black]`` table is left untouched. Without a
        ``pyproject.toml`` nothing is written: black then infers the target
        from the source, and only ``pyproject.toml`` is read for its config.

        Returns:
            ``"pyproject.toml"`` when the file holds black's configuration,
            None when the project has no ``pyproject.toml``
        """
        pyproject = self.project_dir / "pyproject.toml"
        if not pyproject.exists():
            return None

        existing, newline = read_text_preserving_newlines(pyproject)
        if not _declares_tool_table(existing, "black"):
            if not existing.endswith("\n"):
                existing += "\n"
            snippet = self._render_module("tooling/black_toml.j2")
            write_text_preserving_newlines(pyproject, existing + snippet, newline)
        return "pyproject.toml"

    def generate_testing_files(self) -> Dict[str, str]:
        """
        Generate the extra test scaffolding for the ``Advanced`` tier.

        Returns:
            Mapping of project-relative path to file content
        """
        if self._choice(FeatureAxis.TESTING) != TestingChoice.ADVANCED:
            return {}

        return {
            "tests/factories.py": self._render_module(
                "test/factories.py.j2", title="Test data factories"
            ),
            "tests/test_factories.py": self._render_module(
                "test/test_factories.py.j2", title="Factory smoke tests"
            ),
        }

    def generate_docker_files(self, app_module: str = "src.main:app") -> List[str]:
        """Generate Dockerfile and docker-compose.yml.

        The ``app_module`` is the ``module:attr`` string baked into the
        Dockerfile's ``CMD``. Architecture presets that put the FastAPI app
        at a non-default location (e.g. ``domain-starter`` ships
        ``src/app/main.py``) must pass the matching dotted path so the
        generated container actually starts.

        Returns:
            Project-relative paths that were written
        """
        deployment = self.config.get("deployment", [])
        written: List[str] = []

        if "Docker" in deployment:
            dockerfile_path = self.project_dir / "Dockerfile"
            write_generated_text(
                dockerfile_path, self._generate_dockerfile(app_module=app_module)
            )
            written.append("Dockerfile")

        if "docker-compose" in deployment:
            compose_path = self.project_dir / "docker-compose.yml"
            write_generated_text(compose_path, self._generate_docker_compose())
            written.append("docker-compose.yml")

        if self._needs_dockerignore():
            write_generated_text(
                self.project_dir / ".dockerignore",
                self._render("docker/dockerignore.j2"),
            )
            written.append(".dockerignore")

        return written

    def _needs_dockerignore(self) -> bool:
        """Whether a ``.dockerignore`` is written (an existing one is kept).

        The generated Dockerfile copies only the package and migrations, but
        the build context is still sent to Docker: the ``.dockerignore``
        keeps ``.env``, the virtualenv and caches out of it."""
        deployment = self.config.get("deployment") or []
        return (
            bool({"Docker", "docker-compose"} & set(deployment))
            and not (self.project_dir / ".dockerignore").exists()
        )

    def _dockerfile_copy_paths(self) -> List[str]:
        """``COPY`` arguments: the application package and the migrations."""
        root = self.package_dir.split("/", 1)[0]
        paths = [f"{root}/ {root}/"]
        if self._uses_alembic:
            paths += ["alembic.ini ./", "alembic/ alembic/"]
        return paths

    def _dockerfile_writable_dirs(self) -> List[Dict[str, str]]:
        """Directories the app user must be able to write to."""
        root = self.package_dir.split("/", 1)[0]
        dirs: List[Dict[str, str]] = []
        if (self.project_dir / root / "mocks").is_dir():
            dirs.append(
                {
                    "dir": f"/app/{root}/mocks",
                    "comment": f"The item store writes {root}/mocks: the app "
                    "user may write there.",
                }
            )
        if self._database_type == DatabaseChoice.SQLITE:
            dirs.append(
                {
                    "dir": "/app/data",
                    "comment": "The SQLite database lives in /app/data (mount a "
                    "volume there to keep it).",
                }
            )
        return dirs

    def _generate_dockerfile(self, app_module: str = "src.main:app") -> str:
        """Generate Dockerfile content with a layout-aware uvicorn target."""
        env_lines: List[str] = []
        if self._database_type == DatabaseChoice.SQLITE:
            env_lines.append("DATABASE_URL=sqlite+aiosqlite:////app/data/app.db")
        return self._render(
            "docker/dockerfile.j2",
            title="Dockerfile",
            cmd=["uvicorn", app_module, "--host", "0.0.0.0", "--port", "8000"],
            copy_paths=self._dockerfile_copy_paths(),
            writable_dirs=self._dockerfile_writable_dirs(),
            env_lines=env_lines,
        )

    def _generate_docker_compose(self) -> str:
        """Generate docker-compose.yml content."""
        db_service = COMPOSE_DB_SERVICES.get(self._database_type)
        redis_service = self._needs_redis_service

        # A Redis *database* selection and a Redis *cache/broker* selection
        # collapse onto the same compose service — never declare it twice.
        if db_service == "redis":
            db_service = None
            redis_service = True

        depends_on: List[str] = []
        volumes: List[str] = []
        if db_service:
            depends_on.append(db_service)
            volume = _COMPOSE_DB_VOLUMES.get(db_service)
            if volume:
                volumes.append(volume)
        if redis_service:
            depends_on.append("redis")
            volumes.append("redis_data")

        environment: List[str] = []
        if db_service in _COMPOSE_DB_ENVIRONMENT:
            environment.append(_COMPOSE_DB_ENVIRONMENT[db_service])
        if self._database_type == DatabaseChoice.REDIS or self._uses_redis_cache:
            environment.append("REDIS_URL=redis://redis:6379/0")
        tasks = self._choice(FeatureAxis.ASYNC_TASKS)
        if tasks == AsyncTaskChoice.CELERY:
            environment.append("CELERY_BROKER_URL=redis://redis:6379/0")
        elif tasks == AsyncTaskChoice.DRAMATIQ:
            environment.append("DRAMATIQ_BROKER_URL=redis://redis:6379/0")

        return self._render(
            "docker/docker_compose.j2",
            title="docker-compose.yml",
            db_service=db_service,
            redis_service=redis_service,
            worker_command=self._worker_command(),
            depends_on=depends_on,
            volumes=volumes,
            environment=environment,
        )

    def generate_test_config(self) -> Optional[str]:
        """
        Generate pytest configuration.

        Returns:
            Content of pytest.ini or None
        """
        testing_type = self._choice(FeatureAxis.TESTING)

        if testing_type == NONE_CHOICE:
            return None

        with_coverage = (
            TestingChoice.COVERAGE in testing_type
            or TestingChoice.ADVANCED in testing_type
        )
        return self._render(
            "test/pytest_ini.j2",
            title="pytest configuration",
            with_coverage=with_coverage,
        )


__all__ = [
    "COMPOSE_DB_SERVICES",
    "AUTH_GUARD_METHOD",
    "DEFAULT_AUTH_PACKAGE_RELPATH",
    "DEFAULT_DB_CONFIG_RELPATH",
    "DEFAULT_MAIN_RELPATH",
    "DynamicConfigGenerator",
    "PUBLIC_EXAMPLE_SECRET_KEYS",
    "SQLALCHEMY_URLS",
    "SQL_DATABASES",
    "MIN_SECRET_KEY_BYTES",
    "SettingsInjectionError",
    "ensure_import",
    "has_secret_key_guard",
    "format_imports",
    "get_environment",
    "inject_settings_fields",
    "inject_settings_validator",
]
