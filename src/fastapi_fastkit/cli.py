# --------------------------------------------------------------------------
# The Module defines main and core CLI operations for FastAPI-fastkit.
#
# Commands here handle argument parsing, prompting and reporting only. The
# generation pipeline itself lives in ``backend.scaffolder``.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import atexit
import importlib.util
import os
import re
import subprocess
import sys
from typing import Any, List, Optional, Union

import click
from click import Command, Context
from rich import print
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel

from fastapi_fastkit.backend.doctor import DoctorOptions, run_doctor
from fastapi_fastkit.backend.interactive.selectors import display_feature_catalog
from fastapi_fastkit.backend.main import (
    add_new_route,
    find_template_core_modules,
    is_within_directory,
    valid_app_module,
)
from fastapi_fastkit.backend.project_builder import app_module_from_main_path
from fastapi_fastkit.backend.route_generators import (
    SingleFileProjectError,
    plan_new_route,
    resolve_route_names,
)
from fastapi_fastkit.backend.scaffolder import cleanup_failed_project
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.commands.common import (
    TEMPLATE_DISPLAY_ORDER,
    available_templates,
)
from fastapi_fastkit.commands.init import init
from fastapi_fastkit.commands.startdemo import startdemo
from fastapi_fastkit.core import settings as core_settings
from fastapi_fastkit.core.exceptions import BackendExceptions, CLIExceptions
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.utils.logging import debug_log, get_logger, setup_logging
from fastapi_fastkit.utils.main import console as utils_console
from fastapi_fastkit.utils.main import (
    create_info_table,
    is_fastkit_project,
    print_error,
    print_info,
    print_success,
    print_warning,
    read_fastkit_metadata,
    read_project_name,
)
from fastapi_fastkit.utils.platform import configure_stdio, rmtree_force, venv_python

from . import __version__

console = utils_console

# Kept as a module-level alias: the rollback helper moved to the scaffolder
# alongside the pipeline it protects, but callers (and tests) still reach for
# it here.
_cleanup_failed_project = cleanup_failed_project

# Re-exported: the template list moved to ``commands.common`` with the
# project creation commands, and callers (and tests) still import it here.
__all__ = [
    "TEMPLATE_DISPLAY_ORDER",
    "available_templates",
    "fastkit_cli",
]


def _stderr_console() -> Console:
    """A Rich console writing to stderr (looked up at print time)."""
    return Console(stderr=True)


def _log_to_stderr() -> None:
    """Send fastkit's console log records to stderr.

    Log lines are diagnostics; stdout is kept for command output, which for
    ``doctor --format json`` must be the JSON document alone, also with
    ``--debug``.
    """
    for handler in get_logger().handlers:
        if isinstance(handler, RichHandler):
            handler.console = _stderr_console()


#: The password part of ``scheme://user:password@host`` in an argument.
_URL_CREDENTIALS = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://[^\s/@:]*:)[^\s/@]*@")


def redacted_argv(argv: List[str]) -> List[str]:
    """The command line with URL passwords replaced by ``***`` (for logs)."""
    return [_URL_CREDENTIALS.sub(r"\1***@", argument) for argument in argv]


class _FastkitGroup(click.Group):
    """Root command group that makes the console safe before any output.

    ``main`` runs for every entry point (``fastkit``, ``python -m
    fastapi_fastkit``) before Click prints help, version or usage errors,
    which the group callback would be too late for.
    """

    def main(self, *args: Any, **kwargs: Any) -> Any:
        configure_stdio()
        return super().main(*args, **kwargs)


_START_HERE_EPILOG = """\b
Start here:
  fastkit init                 create a project (guided)
  cd <project>
  fastkit runserver            run it at http://127.0.0.1:8000
  fastkit addroute users       add a route
  fastkit doctor               check it for known problems
"""


@click.group(cls=_FastkitGroup, epilog=_START_HERE_EPILOG)
@click.option(
    "--debug/--no-debug",
    default=False,
    help=(
        "Show every internal step and diagnostic, and keep a copy of the "
        "session in fastkit's log file. Put it before the command: fastkit "
        "--debug init."
    ),
)
@click.version_option(__version__, prog_name="fastapi-fastkit")
@click.pass_context
def fastkit_cli(ctx: Context, debug: bool) -> Union["Command", None]:
    """
    Create FastAPI projects from templates, then run, extend and check them.
    """
    # Already done by ``_FastkitGroup.main``; repeated for callers that
    # invoke the callback some other way. Idempotent.
    configure_stdio()
    settings = FastkitConfig()
    ctx.ensure_object(dict)

    if debug:
        # stderr: stdout may carry a machine-readable document
        # (``doctor --format json``).
        print_warning("running at debugging mode!!", console=_stderr_console())
        settings.set_debug_mode()

    ctx.obj["settings"] = settings
    # Code that has no context reads the module-level settings (debug_log,
    # the package managers): give it this run's mode, also when it is off, so
    # one run never inherits another's.
    core_settings.settings.set_debug_mode(settings.DEBUG_MODE)

    # Setup logging and get debug capture if debug mode is enabled
    debug_capture = setup_logging(settings=settings)
    _log_to_stderr()
    ctx.obj["debug_capture"] = debug_capture

    # If debug mode is enabled, start capturing output
    if debug_capture:
        debug_capture.__enter__()
        # Log CLI invocation
        logger = get_logger()
        logger.info(f"CLI invoked with debug mode: {' '.join(redacted_argv(sys.argv))}")

        # Register cleanup function for when the CLI exits
        def cleanup_debug_capture() -> None:
            try:
                debug_capture.__exit__(None, None, None)
                logger.info("FastAPI-fastkit CLI session ended")
            except Exception:
                pass  # Fail silently during cleanup

        atexit.register(cleanup_debug_capture)

    return None


@fastkit_cli.command()
@click.pass_context
def echo(ctx: Context) -> None:
    """
    About FastAPI-fastkit
    """
    fastkit_info = f"""
    ⚡️ FastAPI fastkit - fastest [bold]FastAPI[/bold] initializer. ⚡️

    Deploy FastAPI app foundation instantly at your local!

    ---

    - Project Maintainer : [link=mailto:bbbong9@gmail.com]bnbong(JunHyeok Lee)[/link]
    - Current Version : {__version__}
    - Github : [link]https://github.com/bnbong/FastAPI-fastkit[/link]
    """
    settings = ctx.obj["settings"]
    description_panel = Panel(fastkit_info, title="About FastAPI-fastkit")
    click.echo(print(description_panel))

    if settings.DEBUG_MODE:
        debug_output = f"FASTKIT_PROJECT_ROOT: {settings.FASTKIT_PROJECT_ROOT}\nUSER_WORKSPACE: {settings.USER_WORKSPACE}"

        click.echo(debug_output)


@fastkit_cli.command()
@click.pass_context
def list_templates(ctx: Context) -> None:
    """
    Display the list of available templates.
    """
    settings = ctx.obj["settings"]
    template_dir = settings.FASTKIT_TEMPLATE_ROOT

    if not os.path.exists(template_dir):
        print_error("Template directory not found.")
        return

    templates = available_templates(template_dir)

    if not templates:
        print_warning("No available templates.")
        return

    catalog_descriptions = {
        template.id: template.description for template in load_catalog().templates
    }
    template_data = {}
    for template in templates:
        if template in catalog_descriptions:
            template_data[template] = catalog_descriptions[template]
            continue

        # A directory the catalog does not know: its README heading.
        template_path = os.path.join(template_dir, template)
        readme_path = os.path.join(template_path, "README.md-tpl")

        description = "No description"
        if os.path.exists(readme_path):
            with open(readme_path, "r", encoding="utf-8", errors="replace") as f:
                first_line = f.readline().strip()
                if first_line.startswith("# "):
                    description = first_line[2:]

        template_data[template] = description

    table = create_info_table("Available Templates", template_data)
    console.print(table)


@fastkit_cli.command()
@click.pass_context
def list_features(ctx: Context) -> None:
    """
    Display the list of available features and packages in the catalog.

    Shows all available features that can be selected during interactive
    project creation, along with their associated packages.
    """
    settings = ctx.obj["settings"]

    display_feature_catalog(settings.PACKAGE_CATALOG, settings.FEATURE_DESCRIPTIONS)


@fastkit_cli.command()
@click.argument("route_name")
@click.argument("project_dir", default=".")
@click.option(
    "--layout",
    type=click.Choice(["classic-layer", "domain"]),
    default=None,
    help=(
        "Route layout. Defaults to domain for domain-starter projects and "
        "projects with a domains/ package, otherwise classic-layer."
    ),
)
@click.option(
    "--entity",
    default=None,
    help=(
        "Singular PascalCase class name for the resource (e.g. Order). "
        "Derived from ROUTE_NAME when omitted."
    ),
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="List the files that would be created or modified; write nothing.",
)
@click.option(
    "--diff",
    "show_diff",
    is_flag=True,
    default=False,
    help=(
        "Like --dry-run, and also print a unified diff of each modified file "
        "and the content of each new file."
    ),
)
@click.pass_context
def addroute(
    ctx: Context,
    route_name: str,
    project_dir: str,
    layout: Optional[str],
    entity: Optional[str],
    dry_run: bool,
    show_diff: bool,
) -> None:
    """
    Add a new route to the FastAPI project.

    ROUTE_NAME is lower-case ASCII (letters, digits, underscores, starting
    with a letter); it names the modules and the URL segment. A route whose
    files already exist, or one named like an existing module of the
    project, is refused.

    \b
    Examples:
        fastkit addroute orders .            # Add 'orders' to the current directory
        fastkit addroute orders my_project   # Add 'orders' to 'my_project' in workspace
        fastkit addroute orders . --diff     # Preview the change without writing

    Exits with status 1 when it refuses to run (missing project directory,
    not a fastkit project, invalid route name or --entity, existing route)
    or planning or writing the route fails; a failed write is rolled back.
    Declining the confirmation prompt and a preview (--dry-run / --diff)
    exit with status 0.
    """
    settings = ctx.obj["settings"]
    preview = dry_run or show_diff

    # The route name and --entity are checked before anything else, with a
    # plain one-line error.
    try:
        resolve_route_names(route_name, entity)
    except BackendExceptions as e:
        print_error(str(e))
        ctx.exit(1)

    if project_dir == ".":
        actual_project_dir = os.getcwd()
        project_name = os.path.basename(actual_project_dir)
    else:
        user_local = settings.USER_WORKSPACE
        actual_project_dir = os.path.join(user_local, project_dir)
        project_name = project_dir

    # Check if project exists
    if not os.path.exists(actual_project_dir):
        if project_dir == ".":
            print_error("Current directory is not a valid project directory.")
        else:
            print_error(
                f"Project '{project_dir}' does not exist in '{settings.USER_WORKSPACE}'."
            )
        ctx.exit(1)

    # Verify it's a fastkit project
    if not is_fastkit_project(actual_project_dir):
        if project_dir == ".":
            print_error("Current directory is not a FastAPI-fastkit project.")
        else:
            print_error(f"'{project_dir}' is not a FastAPI-fastkit project.")
        ctx.exit(1)

    try:
        # Every file is computed before anything is written; the preview and
        # the real run render / apply the same plan.
        plan = plan_new_route(
            actual_project_dir, route_name, layout=layout, entity=entity
        )
    except SingleFileProjectError as e:
        # A refusal with directions, not a failure: no generic prefix.
        _addroute_failed(str(e), e, settings)
        ctx.exit(1)
    except (BackendExceptions, OSError, UnicodeDecodeError) as e:
        _addroute_failed(f"Error during route addition: {e}", e, settings)
        ctx.exit(1)

    try:
        table = create_info_table(
            "Adding New Route",
            {
                # The name the project records; its folder when it has none.
                "Project": read_project_name(actual_project_dir) or project_name,
                "Route Name": route_name,
                **plan.details,
                "Target Directory": actual_project_dir,
            },
        )
        console.print(table)
        plan.render(click.echo, show_diff=show_diff)

        if preview:
            print_info("Dry run: no files were written.")
            return

        if plan.is_empty:
            print_info(f"Route '{route_name}' is already in place; nothing to do.")
            return

        if project_dir == ".":
            confirm_message = (
                f"\nDo you want to add route '{route_name}' to the current project?"
            )
        else:
            confirm_message = f"\nDo you want to add route '{route_name}' to project '{project_name}'?"

        confirm = click.confirm(confirm_message, default=True)
        if not confirm:
            print_error("Operation cancelled!")
            return

        # Add the new route
        add_new_route(actual_project_dir, route_name, plan=plan)

        if project_dir == ".":
            print_success(
                f"Successfully added new route '{route_name}' to the current project!"
            )
        else:
            print_success(
                f"Successfully added new route '{route_name}' to project '{project_name}'!"
            )

    except click.exceptions.Abort:
        # click.confirm without a terminal (stdin closed) cannot ask; that is
        # not a success, and click reports "Aborted!" with status 1.
        raise
    except (BackendExceptions, OSError) as e:
        _addroute_failed(f"Error during route addition: {e}", e, settings)
        ctx.exit(1)
    except click.exceptions.Exit:
        raise
    except Exception as e:
        _addroute_failed(f"Error during route addition: {e}", e, settings)
        ctx.exit(1)


def _addroute_failed(message: str, error: BaseException, settings: Any) -> None:
    """Print one plain error line; the traceback only goes to the debug log."""
    if getattr(settings, "DEBUG_MODE", False):
        get_logger().debug("addroute failed", exc_info=error)
    print_error(message)


@fastkit_cli.command()
@click.argument("project_name")
@click.pass_context
def deleteproject(ctx: Context, project_name: str) -> None:
    """
    Delete a FastAPI project.

    Exits with status 1 when the project does not exist, is not a
    FastAPI-fastkit project or cannot be deleted. Declining the
    confirmation exits with status 0.
    """
    settings = ctx.obj["settings"]
    user_local = settings.USER_WORKSPACE
    project_dir = os.path.join(user_local, project_name)

    if not os.path.exists(project_dir):
        print_error(f"Project '{project_name}' does not exist in '{user_local}'.")
        ctx.exit(1)

    if not is_fastkit_project(project_dir):
        print_error(f"'{project_name}' is not a FastAPI-fastkit project.")
        ctx.exit(1)

    confirm = click.confirm(
        f"\nDo you want to delete project '{project_name}' at '{project_dir}'?",
        default=False,
    )
    if not confirm:
        print_error("Project deletion cancelled!")
        return

    try:
        # Read-only entries (git marks .git/objects that way) stop a plain
        # rmtree on Windows.
        rmtree_force(project_dir)
        print_success(f"Project '{project_name}' has been deleted successfully!")

    except Exception as e:
        # No traceback on the console: the message says what went wrong.
        if getattr(settings, "DEBUG_MODE", False):
            get_logger().debug("deleteproject failed", exc_info=e)
        print_error(f"Error during project deletion: {e}")
        ctx.exit(1)


@fastkit_cli.command()
@click.argument("path", default=".", type=click.Path(file_okay=False))
@click.option(
    "--fix",
    is_flag=True,
    default=False,
    help=(
        "Apply the safe fixes: show every change as a diff first, then ask "
        "once. Advisory problems are never changed automatically."
    ),
)
@click.option(
    "--dry-run",
    "--diff",
    "dry_run",
    is_flag=True,
    default=False,
    help="Show the changes --fix would make, without writing anything. Implies --fix.",
)
@click.option(
    "--yes",
    "-y",
    "assume_yes",
    is_flag=True,
    default=False,
    help="Apply --fix changes without asking (required without a terminal).",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    show_default=True,
    help="Output format. json prints only the JSON document on stdout.",
)
@click.option(
    "--force",
    is_flag=True,
    default=False,
    help=(
        "Check a project without [tool.fastapi-fastkit] metadata (generated "
        "before fastkit 1.4.0, or not by fastkit). Checks that need the "
        "metadata are skipped."
    ),
)
@click.pass_context
def doctor(
    ctx: Context,
    path: str,
    fix: bool,
    dry_run: bool,
    assume_yes: bool,
    output_format: str,
    force: bool,
) -> None:
    """
    Check a generated project for known problems and fix the safe ones.

    Looks for the problems newer fastkit versions fixed in their templates:
    a committed or unignored .env, example SECRET_KEYs, an unauthenticated
    MCP server, CORS "*" with credentials, CRLF shell scripts, plain
    sqlalchemy without greenlet, and more. Never prints secret values.

    PATH is the project directory (default: the current directory).

    Exit status: 0 no problem found (or all fixed), 1 problems remain,
    2 doctor could not run (not a fastkit project, unreadable project, a
    check failed, or --fix without --yes and without a terminal).

    \b
    --format json prints one JSON document (schema_version 1):
      schema_version, fastkit_version,
      project   {path, template, preset, generated_with, app_module,
                 has_metadata},
      summary   {problems, fixable, by_severity {high, medium, low},
                 checks {ok, problem, skipped, error}},
      checks    [{id, title, severity, status, fixable, note}],
      findings  [{check, severity, title, message, files, fixable,
                  remediation}],
      fix       null, or {dry_run, planned [{path, check, summary,
                 new_file, diff}], applied [path], failed [{path, reason}]},
      unreadable [{path, reason}]  (files that could not be read or
                 parsed; the checks that needed them have status error),
      exit_code
    When doctor cannot run: {schema_version, fastkit_version, error,
    exit_code}. With json, --fix needs --yes or --dry-run.
    """
    settings = ctx.obj["settings"]
    exit_code = run_doctor(
        DoctorOptions(
            path=path,
            fix=fix,
            dry_run=dry_run,
            assume_yes=assume_yes,
            output_format=output_format,
            force=force,
            template_root=settings.FASTKIT_TEMPLATE_ROOT,
        ),
        console=console,
    )
    ctx.exit(exit_code)


def _derive_app_module(project_dir: str, main_path: str) -> str:
    """Convert a discovered ``main.py`` path into a uvicorn ``module:attr``.

    Thin wrapper over the shared
    :func:`~fastapi_fastkit.backend.project_builder.app_module_from_main_path`
    so runserver, the preset profiles and Docker generation all derive the
    entrypoint the same way.
    """
    return app_module_from_main_path(project_dir, main_path)


def _resolve_runserver_app_module(project_dir: str) -> str:
    """
    Determine which ``module:attr`` uvicorn should serve.

    The project's recorded ``[tool.fastapi-fastkit].app_module`` wins: it is
    written at generation time and stays correct even for layouts the
    on-disk scan cannot rank. Discovery is the fallback for projects created
    before the metadata contract existed.

    The recorded value is untrusted (it comes from ``pyproject.toml``): it
    must be a dotted ``package.module[:attr]`` (so it can neither name a
    path nor smuggle extra uvicorn options) and, when its file exists, that
    file must resolve inside the project. A recorded module whose file does
    not exist falls back to discovery.

    :param project_dir: Path to the project directory
    :return: ``module:attr`` string, or an empty string when no entrypoint exists
    :raises CLIExceptions: The recorded ``app_module`` is invalid or points
        outside the project
    """
    metadata = read_fastkit_metadata(project_dir)
    recorded = metadata.get("app_module")
    if "app_module" in metadata and recorded != "":
        if not isinstance(recorded, str) or not valid_app_module(recorded):
            raise CLIExceptions(
                f"Invalid app_module {recorded!r} in [tool.fastapi-fastkit] of "
                "pyproject.toml: expected a dotted module path such as "
                "'src.main:app'."
            )
        recorded = recorded.strip()
        module = recorded.split(":", 1)[0]
        candidate = os.path.join(project_dir, *module.split(".")) + ".py"
        if os.path.isfile(candidate):
            if not is_within_directory(candidate, project_dir):
                raise CLIExceptions(
                    f"app_module {recorded!r} in [tool.fastapi-fastkit] resolves "
                    "outside the project directory."
                )
            return recorded

    main_path = find_template_core_modules(project_dir).get("main", "")
    if not main_path:
        return ""

    return _derive_app_module(project_dir, main_path)


def _venv_setup_commands(project_dir: str) -> List[str]:
    """Commands that create ``.venv`` and install a project's dependencies.

    Follows the package manager recorded in ``[tool.fastapi-fastkit]``; a
    project without a recorded (or known) manager gets the pip commands.
    """
    manager = read_fastkit_metadata(project_dir).get("package_manager")
    if manager == "uv":
        return ["uv sync"]
    if manager == "pdm":
        # A user setting venv.in_project = false would put the environment
        # in PDM's central directory, and runserver looks for .venv.
        return ["pdm config --local venv.in_project true", "pdm install"]
    if manager == "poetry":
        # Poetry keeps environments outside the project unless told not to,
        # and runserver looks for .venv in the project.
        return ["poetry config virtualenvs.in-project true --local", "poetry install"]
    return [
        "python -m venv .venv",
        f"{venv_python('.venv')} -m pip install -r requirements.txt",
    ]


def _current_python_has_uvicorn() -> bool:
    """Whether uvicorn can be imported by the Python that runs fastkit."""
    return importlib.util.find_spec("uvicorn") is not None


def _uvicorn_missing_message(project_dir: str) -> str:
    """The error when the current Python has no uvicorn to fall back on."""
    commands = "\n".join(
        f"  {command}" for command in _venv_setup_commands(project_dir)
    )
    return (
        "uvicorn is not installed for the Python that runs fastkit, so the "
        "server cannot start without the project's virtual environment. "
        "Create it and install the project's dependencies (uvicorn among "
        f"them) from the project directory with:\n{commands}\n"
        "then run 'fastkit runserver' again."
    )


def _missing_venv_message(project_dir: str) -> str:
    """The error for a fastkit project that has no virtual environment."""
    commands = "\n".join(
        f"  {command}" for command in _venv_setup_commands(project_dir)
    )
    return (
        "This FastAPI-fastkit project has no virtual environment (.venv), "
        "for example because it was created with --no-venv. Create it and "
        "install the dependencies from the project directory with:\n"
        f"{commands}\n"
        "then run 'fastkit runserver' again."
    )


@fastkit_cli.command()
@click.option(
    "--host",
    default="127.0.0.1",
    show_default=True,
    help="Host to bind the server",
)
@click.option(
    "--port",
    default=8000,
    show_default=True,
    help="Port to bind the server",
)
@click.option(
    "--reload/--no-reload",
    default=True,
    show_default=True,
    help="Enable/disable auto-reload on code changes",
)
@click.option(
    "--workers",
    default=1,
    show_default=True,
    help="Number of worker processes",
)
@click.pass_context
def runserver(
    ctx: Context,
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: bool = True,
    workers: int = 1,
) -> None:
    """
    Run the FastAPI server for the current project.

    In a FastAPI-fastkit project without a virtual environment (.venv), it
    prints the commands that create one and exits with status 1 unless you
    choose to continue with the current Python (the one running fastkit,
    which then needs uvicorn installed; without it runserver exits with
    status 1).
    """
    settings = ctx.obj["settings"]
    project_dir = settings.USER_WORKSPACE

    # Check for virtual environment
    interpreter: Optional[str]
    venv_path = os.path.join(project_dir, ".venv")
    if not os.path.exists(venv_path) or not os.path.isdir(venv_path):
        if is_fastkit_project(project_dir):
            # A fastkit project generated with --no-venv (or whose .venv was
            # removed): say how to create it rather than doubt the project.
            print_error(_missing_venv_message(project_dir))
            confirm = click.confirm(
                "Do you want to continue with the current Python instead?",
                default=False,
            )
            if not confirm:
                ctx.exit(1)
        else:
            print_error(
                "Virtual environment not found, and this directory is not a "
                "FastAPI-fastkit project. Run 'fastkit runserver' from the root "
                "of a project created with fastkit."
            )
            confirm = click.confirm(
                "Do you want to continue with the current Python?", default=False
            )
            if not confirm:
                return
        interpreter = None
    else:
        interpreter = venv_python(venv_path)

        if not os.path.exists(interpreter):
            print_error(
                f"Python interpreter not found in virtual environment: {interpreter}"
            )
            confirm = click.confirm(
                "Do you want to continue with the current Python?", default=False
            )
            if not confirm:
                return
            interpreter = None

    try:
        app_module = _resolve_runserver_app_module(project_dir)
    except CLIExceptions as error:
        print_error(str(error))
        ctx.exit(1)
    if not app_module:
        print_error(f"Could not find 'main.py' in '{project_dir}'.")
        return

    if interpreter:
        print_info(f"Using Python from virtual environment: {interpreter}")
    else:
        # "The current Python" is the interpreter running fastkit, not
        # whatever uvicorn comes first on PATH (under pipx that would be an
        # unrelated environment, or nothing).
        if not _current_python_has_uvicorn():
            print_error(_uvicorn_missing_message(project_dir))
            ctx.exit(1)
        print_info("Using the Python that runs fastkit.")
    command = [
        interpreter or sys.executable,
        "-m",
        "uvicorn",
        app_module,
        "--host",
        host,
        "--port",
        str(port),
        "--workers",
        str(workers),
    ]

    if reload:
        command.append("--reload")

    try:
        print_success(f"Starting FastAPI server at {host}:{port}...")

        # Set up environment variables for the subprocess
        env = os.environ.copy()
        if interpreter:
            # Put the project root on the import path (as the generated
            # Dockerfiles do with /app), ahead of anything already set.
            existing = env.get("PYTHONPATH")
            env["PYTHONPATH"] = (
                os.pathsep.join([project_dir, existing]) if existing else project_dir
            )

        # Run the server with the configured environment. Its own output
        # (uvicorn's error, e.g. "address already in use") is on the terminal.
        returncode = subprocess.run(command, env=env, check=False).returncode
    except subprocess.CalledProcessError as e:
        returncode = e.returncode
    except FileNotFoundError as e:
        # Never log the traceback: its frames hold ``env``, the whole
        # environment (tokens included).
        debug_log(f"FileNotFoundError when starting server: {e}", "error")
        if interpreter:
            print_error(
                "Failed to run Python from the virtual environment. Make sure uvicorn is installed in the project's virtual environment."
            )
        else:
            print_error(
                "Failed to run the current Python to start uvicorn. Create the "
                "project's virtual environment and run 'fastkit runserver' again."
            )
        ctx.exit(1)
    except OSError as e:
        # PermissionError (an interpreter that is not executable) and the
        # like: one line, no traceback (its frames hold ``env``).
        debug_log(f"OSError when starting server: {e}", "error")
        print_error(f"Could not start the server with {command[0]}: {e.strerror or e}")
        ctx.exit(1)

    if returncode != 0:
        debug_log(f"The server process exited with status {returncode}", "error")
        print_error(
            f"The FastAPI server stopped with exit status {returncode}; its "
            "messages above say why."
        )
        ctx.exit(_exit_status(returncode))


def _exit_status(returncode: int) -> int:
    """The exit status that reports a failed child process.

    A positive status is passed on; a child killed by a signal (a negative
    status on POSIX) gives 128 + the signal number, as a shell reports it.
    """
    if returncode > 0:
        return returncode
    return 128 + (-returncode) if returncode < 0 else 1


fastkit_cli.add_command(init)
fastkit_cli.add_command(startdemo)
