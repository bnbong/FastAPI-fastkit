# --------------------------------------------------------------------------
# Doctor checks that read the project's Python code.
#
# All of them are advisory: they point at code a user may have changed
# since generation, so the remediation names the lines to write instead of
# rewriting the module.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import textwrap
from typing import List, Set, Tuple, Union

from .context import ProjectContext
from .known import MCP_DEMO_PASSWORDS
from .model import Check, CheckSkipped, Finding, Severity
from .pyast import call_name, dotted_name, has_kwargs_unpack, keyword, str_constant

FunctionNode = Union[ast.FunctionDef, ast.AsyncFunctionDef]


def _app_module_tree(ctx: ProjectContext) -> Tuple[str, ast.Module]:
    """The recorded app module and its AST.

    :raises CheckSkipped: when no app module is recorded, it does not
        exist or it cannot be parsed
    """
    if not ctx.app_module:
        raise CheckSkipped("no app_module is recorded in [tool.fastapi-fastkit]")
    relative = ctx.app_module_file()
    if relative is None:
        raise CheckSkipped(
            f"the app module {ctx.app_module} does not exist inside the project"
        )
    tree = ctx.parse_python(relative)
    if tree is None:
        raise CheckSkipped(f"{relative} could not be parsed")
    return relative, tree


# ----------------------------------------------------------------------
# 5. Recorded entry point missing
# ----------------------------------------------------------------------


class AppModuleMissingCheck(Check):
    id = "app-module-missing"
    title = "The recorded app entry point does not exist"
    passed = "The recorded app entry point exists"
    severity = Severity.MEDIUM
    remediation = (
        "Point `app_module` in [tool.fastapi-fastkit] (pyproject.toml) at the "
        "module that creates the FastAPI app, as `package.module:app`, or "
        "restore that module. `fastkit runserver` and `fastkit addroute` read "
        "it to find the application."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        if not ctx.has_metadata:
            raise CheckSkipped("the project has no [tool.fastapi-fastkit] metadata")
        if not ctx.app_module:
            raise CheckSkipped("no app_module is recorded in [tool.fastapi-fastkit]")
        if not ctx.app_module_is_valid or not ctx.app_module_candidates():
            return [
                self.finding(
                    f"app_module = {ctx.app_module} is not a dotted module path "
                    "inside the project (package.module:app).",
                    "pyproject.toml",
                )
            ]
        if ctx.app_module_file() is not None:
            return []
        candidates = ctx.app_module_candidates()
        return [
            self.finding(
                f"app_module = {ctx.app_module} but {' / '.join(candidates)} "
                "does not exist.",
                "pyproject.toml",
            )
        ]


# ----------------------------------------------------------------------
# 6. fastapi-mcp: unauthenticated MCP server and demo users
# ----------------------------------------------------------------------


def _is_mcp_project(ctx: ProjectContext) -> bool:
    if ctx.template == "fastapi-mcp":
        return True
    for _, tree in ctx.iter_python_trees():
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                "fastapi_mcp"
            ):
                return True
            if isinstance(node, ast.Import) and any(
                alias.name.startswith("fastapi_mcp") for alias in node.names
            ):
                return True
    return False


class McpAuthCheck(Check):
    id = "mcp-auth"
    title = "The MCP server is created without authentication"
    passed = "No MCP server is created without authentication"
    severity = Severity.HIGH
    remediation = (
        "Pass an auth dependency to FastApiMCP so every MCP request is "
        "authenticated (src/mcp_server/router.py in the fastapi-mcp template):\n"
        "    from fastapi import Depends\n"
        "    from fastapi_mcp import AuthConfig, FastApiMCP\n"
        "    from src.auth.dependencies import verify_mcp_access\n"
        "\n"
        "    mcp = FastApiMCP(\n"
        "        app,\n"
        "        auth_config=AuthConfig(dependencies=[Depends(verify_mcp_access)]),\n"
        "    )\n"
        "`verify_mcp_access` (src/auth/dependencies.py) accepts "
        "`Authorization: Bearer <MCP_API_KEY>` when MCP_API_KEY is set, compared "
        "with secrets.compare_digest, and a valid JWT access token otherwise. "
        "A newly generated fastapi-mcp project shows the full change."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        if not _is_mcp_project(ctx):
            raise CheckSkipped("not a fastapi-mcp project")
        findings: List[Finding] = []
        for relative, tree in ctx.iter_python_trees():
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and call_name(node) == "FastApiMCP"
                    and keyword(node, "auth_config") is None
                    and not has_kwargs_unpack(node)
                ):
                    findings.append(
                        self.finding(
                            f"{relative}:{node.lineno} creates FastApiMCP without "
                            "auth_config.",
                            relative,
                        )
                    )
        return findings


def _names_demo_flag(node: ast.AST) -> bool:
    """Whether a node refers to ``ENABLE_DEMO_USERS`` (name, attribute, import)."""
    if isinstance(node, ast.Name):
        return node.id == "ENABLE_DEMO_USERS"
    if isinstance(node, ast.Attribute):
        return node.attr == "ENABLE_DEMO_USERS"
    if isinstance(node, ast.alias):
        return (node.asname or node.name) == "ENABLE_DEMO_USERS"
    return False


class McpDemoUsersCheck(Check):
    id = "mcp-demo-users"
    title = "Hard-coded demo users are always enabled"
    passed = "No demo users with known passwords are enabled unconditionally"
    severity = Severity.HIGH
    remediation = (
        "Remove the hard-coded users, or create them only when the "
        "ENABLE_DEMO_USERS setting is true, as the current fastapi-mcp template "
        "does (src/api/routes/auth.py and src/core/config.py):\n"
        "    def get_users_db() -> dict[str, dict]:\n"
        "        if settings.ENABLE_DEMO_USERS:\n"
        "            return _demo_users()\n"
        "        return {}\n"
        "Declare `ENABLE_DEMO_USERS: bool = False` in the settings and refuse "
        "it unless ENVIRONMENT=development."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        if not _is_mcp_project(ctx):
            raise CheckSkipped("not a fastapi-mcp project")
        findings: List[Finding] = []
        for relative, tree in ctx.iter_python_trees():
            gated = False
            demo_lines: List[int] = []
            for node in ast.walk(tree):
                if _names_demo_flag(node):
                    gated = True
                elif str_constant(node) in MCP_DEMO_PASSWORDS:
                    demo_lines.append(getattr(node, "lineno", 0))
            if demo_lines and not gated:
                findings.append(
                    self.finding(
                        f"{relative}:{min(demo_lines)} defines demo accounts with "
                        "known passwords that are not gated by ENABLE_DEMO_USERS.",
                        relative,
                    )
                )
        return findings


# ----------------------------------------------------------------------
# 10. CORS: any origin together with credentials
# ----------------------------------------------------------------------

CORS_SNIPPET = """\
# BACKEND_CORS_ORIGINS: comma-separated browser origins, e.g.
# "http://localhost:3000,https://app.example.com". Unset means no CORS.
cors_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("BACKEND_CORS_ORIGINS", "").split(",")
    if origin.strip()
]
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials="*" not in cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )"""


def _allows_any_origin(node: ast.AST) -> bool:
    if str_constant(node) == "*":
        return True
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return any(str_constant(element) == "*" for element in node.elts)
    return False


class CorsCredentialsCheck(Check):
    id = "cors-credentials"
    title = 'CORS allows every origin ("*") with credentials'
    passed = 'No CORS setup allows every origin ("*") together with credentials'
    severity = Severity.HIGH
    remediation = (
        'Replace allow_origins=["*"] with your frontend origins, or set '
        "allow_credentials=False. With both, Starlette answers credentialed "
        "requests from any site with that site's origin. The current `fastkit "
        "init` setup reads the origins from BACKEND_CORS_ORIGINS (or use your "
        "settings module if the project has one):\n"
        + textwrap.indent(CORS_SNIPPET, "    ")
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        relative, tree = _app_module_tree(ctx)
        findings: List[Finding] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            origins = keyword(node, "allow_origins")
            credentials = keyword(node, "allow_credentials")
            if (
                origins is not None
                and credentials is not None
                and _allows_any_origin(origins.value)
                and isinstance(credentials.value, ast.Constant)
                and credentials.value.value is True
            ):
                findings.append(
                    self.finding(
                        f'{relative}:{node.lineno} combines allow_origins=["*"] '
                        "with allow_credentials=True.",
                        relative,
                    )
                )
        return findings


# ----------------------------------------------------------------------
# 11. Prometheus instrumentation inside the lifespan
# ----------------------------------------------------------------------


def _startup_functions(tree: ast.Module) -> List[FunctionNode]:
    """Functions that run once the app has started.

    The function passed as ``lifespan=``, any function decorated with
    ``asynccontextmanager`` or named ``lifespan``, and ``on_event("startup")``
    handlers.
    """
    lifespan_names: Set[str] = {"lifespan"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            lifespan = keyword(node, "lifespan")
            if lifespan is not None and isinstance(lifespan.value, ast.Name):
                lifespan_names.add(lifespan.value.id)

    functions: List[FunctionNode] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        decorators = [
            dotted_name(d.func if isinstance(d, ast.Call) else d)
            for d in node.decorator_list
        ]
        startup = any(
            isinstance(d, ast.Call)
            and dotted_name(d.func).endswith("on_event")
            and d.args
            and str_constant(d.args[0]) == "startup"
            for d in node.decorator_list
        )
        if (
            node.name in lifespan_names
            or any(name.endswith("asynccontextmanager") for name in decorators)
            or startup
        ):
            functions.append(node)
    return functions


class PrometheusLifespanCheck(Check):
    id = "prometheus-lifespan"
    title = "Prometheus instrumentation runs inside the lifespan"
    passed = "No Prometheus instrumentation runs inside the lifespan"
    severity = Severity.MEDIUM
    remediation = (
        "Move the instrumentation out of the lifespan function to module "
        "level, right after `app = FastAPI(...)`:\n"
        "    app = FastAPI(..., lifespan=lifespan)\n"
        "    Instrumentator().instrument(app).expose(app)\n"
        "It adds a middleware, and Starlette refuses to add middleware once the "
        "application has started, so the app crashes at startup."
    )

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        relative, tree = _app_module_tree(ctx)
        findings: List[Finding] = []
        for function in _startup_functions(tree):
            for node in ast.walk(function):
                if isinstance(node, ast.Call) and call_name(node) == "Instrumentator":
                    findings.append(
                        self.finding(
                            f"{relative}:{node.lineno} instruments the app inside "
                            f"{function.name}().",
                            relative,
                        )
                    )
                    break
        return findings


__all__ = [
    "AppModuleMissingCheck",
    "CorsCredentialsCheck",
    "McpAuthCheck",
    "McpDemoUsersCheck",
    "PrometheusLifespanCheck",
]
