# --------------------------------------------------------------------------
# The Module defines main and core CLI operations for FastAPI-fastkit.
#
# Commands here handle argument parsing, prompting and reporting only. The
# generation pipeline itself lives in ``backend.scaffolder``.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import atexit
import difflib
import importlib.util
import os
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple, Union, cast

import click
from click import Command, Context
from rich import print
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel

from fastapi_fastkit.backend.doctor import DoctorOptions, run_doctor
from fastapi_fastkit.backend.interactive import InteractiveConfigBuilder
from fastapi_fastkit.backend.interactive.selectors import display_feature_catalog
from fastapi_fastkit.backend.interactive.validators import validate_project_name
from fastapi_fastkit.backend.main import (
    add_new_route,
    ask_create_project_folder,
    find_template_core_modules,
    get_deployment_success_message,
    is_within_directory,
    read_template_stack,
    valid_app_module,
)
from fastapi_fastkit.backend.project_builder import (
    PresetLayoutStrategist,
    app_module_from_main_path,
)
from fastapi_fastkit.backend.project_builder.config_schema import (
    ConfigSchemaError,
    normalize_project_config,
)
from fastapi_fastkit.backend.route_generators import (
    SingleFileProjectError,
    plan_new_route,
    resolve_route_names,
)
from fastapi_fastkit.backend.scaffolder import (
    ProjectScaffolder,
    ScaffoldCancelled,
    ScaffoldOptions,
    cleanup_failed_project,
)
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.exceptions import BackendExceptions, CLIExceptions
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation.spec import is_template_name
from fastapi_fastkit.utils.config_file import (
    ConfigFileError,
    load_project_config,
    save_project_config,
    validate_project_config,
)
from fastapi_fastkit.utils.logging import get_logger, setup_logging
from fastapi_fastkit.utils.main import console as utils_console
from fastapi_fastkit.utils.main import (
    create_info_table,
    is_fastkit_project,
    print_error,
    print_info,
    print_success,
    print_warning,
    read_fastkit_metadata,
    validate_email,
)
from fastapi_fastkit.utils.platform import (
    configure_stdio,
    rmtree_force,
    stdin_is_interactive,
    venv_python,
)

from . import __version__

console = utils_console

# Kept as a module-level alias: the rollback helper moved to the scaffolder
# alongside the pipeline it protects, but callers (and tests) still reach for
# it here.
_cleanup_failed_project = cleanup_failed_project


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
@click.option("--debug/--no-debug", default=False)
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

    # Setup logging and get debug capture if debug mode is enabled
    debug_capture = setup_logging(settings=settings)
    _log_to_stderr()
    ctx.obj["debug_capture"] = debug_capture

    # If debug mode is enabled, start capturing output
    if debug_capture:
        debug_capture.__enter__()
        # Log CLI invocation
        logger = get_logger()
        logger.info(f"CLI invoked with debug mode: {' '.join(sys.argv)}")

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


#: ``list-templates`` order: from the simplest project to the most involved,
#: then the example projects (the catalog's template order). Templates
#: missing from this list follow it, sorted by name, so the order never
#: depends on the filesystem.
TEMPLATE_DISPLAY_ORDER: Tuple[str, ...] = tuple(
    template.id for template in load_catalog().templates
)


def available_templates(template_root: str) -> List[str]:
    """
    Names of the templates under ``template_root``, in display order.

    :param template_root: The bundled template directory
    :return: Template names, ordered by :data:`TEMPLATE_DISPLAY_ORDER`
        with unknown templates appended alphabetically; empty when the
        directory does not exist
    """
    if not os.path.isdir(template_root):
        return []
    names = [
        name
        for name in os.listdir(template_root)
        if is_template_name(template_root, name)
    ]
    rank = {name: index for index, name in enumerate(TEMPLATE_DISPLAY_ORDER)}
    return sorted(names, key=lambda name: (rank.get(name, len(rank)), name))


def _unknown_template_message(template: str, templates: List[str]) -> str:
    """The error for a template name that is not bundled with fastkit."""
    message = f"Template '{template}' does not exist."
    # Compare without the shared "fastapi-" prefix, which would make every
    # template look close; it also lets "hello" find "fastapi-hello".
    by_stem = {name.removeprefix("fastapi-"): name for name in templates}
    close = difflib.get_close_matches(
        template.removeprefix("fastapi-"), list(by_stem), n=3, cutoff=0.6
    )
    if close:
        names = ", ".join(f"'{by_stem[stem]}'" for stem in close)
        message += f" Did you mean {names}?"
    return message + " Run 'fastkit list-templates' to see the available templates."


def _validate_template_name(ctx: Context, param: Any, value: str) -> str:
    """Refuse an unknown template before any other option is prompted for.

    Runs as an eager callback, so a typo is reported before the project
    name, author and the rest are asked.
    """
    if ctx.resilient_parsing:
        return value
    settings = (ctx.obj or {}).get("settings") or FastkitConfig()
    templates = available_templates(settings.FASTKIT_TEMPLATE_ROOT)
    if value not in templates:
        print_error(_unknown_template_message(value, templates))
        ctx.exit(1)
    return value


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


def _select_package_manager(settings: Any) -> str:
    """Prompt for a package manager, showing the catalog first."""
    console.print("\n[bold]Available Package Managers:[/bold]")
    package_manager_table = create_info_table(
        "Package Managers",
        {
            f"{manager.upper()}": config["description"]
            for manager, config in settings.PACKAGE_MANAGER_CONFIG.items()
        },
    )
    console.print(package_manager_table)
    console.print("\n")

    return cast(
        str,
        click.prompt(
            "Select package manager",
            type=click.Choice(settings.SUPPORTED_PACKAGE_MANAGERS),
            default=settings.DEFAULT_PACKAGE_MANAGER,
            show_choices=True,
            show_default=True,
        ),
    )


def _scaffold(
    ctx: Context,
    options: ScaffoldOptions,
    error_context: str,
    exit_on_failure: bool = False,
) -> Optional[str]:
    """
    Run the scaffolder and report the outcome.

    :param ctx: Click context (for settings / debug mode)
    :param options: Scaffold options to execute
    :param error_context: Command name used in the debug log message
    :param exit_on_failure: Exit with status 1 when generation fails, so
        scripted callers can tell a failed run from a successful one. A user
        declining the in-place overwrite prompt is a cancel, not a failure,
        and keeps exit status 0.
    :return: The generated project directory, or None when generation failed,
        was cancelled or was only previewed.
    """
    settings = ctx.obj["settings"]
    scaffolder = ProjectScaffolder(settings, options)

    try:
        result = scaffolder.run()
    except ScaffoldCancelled as e:
        print_error(str(e))
        return None
    except Exception as e:
        if settings.DEBUG_MODE:
            logger = get_logger()
            logger.exception(f"Error during project creation in {error_context}: {e}")
        print_error(f"Error during project creation: {str(e)}")
        if exit_on_failure:
            ctx.exit(1)
        return None

    if result.dry_run:
        return None

    print_success(
        get_deployment_success_message(
            options.template,
            options.project_name,
            settings.USER_WORKSPACE,
            options.create_project_folder,
        )
    )
    return result.project_dir


@fastkit_cli.command(context_settings={"ignore_unknown_options": True})
@click.argument(
    "template",
    default="fastapi-default",
    is_eager=True,
    callback=_validate_template_name,
)
@click.option(
    "--project-name",
    prompt="Enter the project name",
    help="The name of the new FastAPI project.",
)
@click.option(
    "--author", prompt="Enter the author name", help="The name of the project author."
)
@click.option(
    "--author-email",
    prompt="Enter the author email",
    help="The email of the project author.",
    type=str,
    callback=validate_email,
)
@click.option(
    "--description",
    prompt="Enter the project description",
    help="The description of the new FastAPI project.",
)
@click.option(
    "--package-manager",
    help="Package manager to use for the project.",
    type=click.Choice(FastkitConfig.SUPPORTED_PACKAGE_MANAGERS),
    default=None,
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="Show the files and packages that would be created, without writing anything.",
)
@click.option(
    "--no-venv",
    is_flag=True,
    default=False,
    help="Skip virtual environment creation (implies no dependency installation).",
)
@click.option(
    "--no-install",
    is_flag=True,
    default=False,
    help="Skip dependency installation.",
)
@click.option(
    "--yes",
    "-y",
    "assume_yes",
    is_flag=True,
    default=False,
    help=(
        "Answer yes to the confirmations: create the project without asking "
        "and, when deploying in place, overwrite existing files. The "
        "project-folder question is still asked; without a terminal and with "
        "no answer piped in, the project goes into a new folder."
    ),
)
@click.pass_context
def startdemo(
    ctx: Context,
    template: str,
    project_name: str,
    author: str,
    author_email: str,
    description: str,
    package_manager: str,
    dry_run: bool,
    no_venv: bool,
    no_install: bool,
    assume_yes: bool,
) -> None:
    """
    Create a new FastAPI project from templates and inject metadata.

    Exits with status 1 when it refuses to run (unknown template, invalid
    project name, existing project directory, in-place overwrite without a
    terminal or --yes) or generation fails. Declining a confirmation prompt
    exits with status 0.

    \b
    Non-interactive use:
        fastkit startdemo fastapi-default --project-name demo --author me \\
            --author-email me@example.com --description demo \\
            --package-manager uv -y </dev/null
    """
    # TODO : add --template-name option to specify the template name
    settings = ctx.obj["settings"]

    template_dir = settings.FASTKIT_TEMPLATE_ROOT
    click.echo(f"Deploying FastAPI project using '{template}' template")
    # The template name was checked against the bundled templates before
    # any prompt (``_validate_template_name``).
    target_template = os.path.join(template_dir, template)

    if settings.DEBUG_MODE:
        logger = get_logger()
        logger.info(f"Template path: {target_template}")
        click.echo(f"Template path: {target_template}")

    # The name ends up inside pyproject.toml and Python source, and it names
    # the directory the project is written to, so reject anything unusable
    # before a single file is created.
    name_valid, name_error = validate_project_name(project_name)
    if not name_valid:
        print_error(f"Invalid project name: {name_error}")
        ctx.exit(1)

    # ``init`` refuses to overwrite an existing project; ``startdemo`` must do
    # the same, otherwise a failure mid-generation would roll back a directory
    # that was never ours to delete. ``--dry-run`` writes nothing, so it is
    # still allowed to preview against an existing directory.
    project_dir = os.path.join(settings.USER_WORKSPACE, project_name)
    if not dry_run and os.path.exists(project_dir):
        print_error(f"Error: Project '{project_name}' already exists.")
        ctx.exit(1)

    table = create_info_table(
        "Project Information",
        {
            "Project Name": project_name,
            "Author": author,
            "Author Email": author_email,
            "Description": description,
        },
    )

    console.print("\n")
    console.print(table)

    template_deps = read_template_stack(target_template)
    if template_deps:
        deps_table = create_info_table(
            "Template Dependencies",
            {f"Dependency {i + 1}": dep for i, dep in enumerate(template_deps)},
        )
        console.print("\n")
        console.print(deps_table)

    # Package manager selection
    if not package_manager:
        package_manager = _select_package_manager(settings)

    if not assume_yes:
        confirm = click.confirm(
            "\nDo you want to proceed with project creation?", default=False
        )
        if not confirm:
            print_error("Project creation aborted!")
            return

    # Ask user whether to create a new project folder
    if dry_run:
        create_project_folder = True
    elif assume_yes and not stdin_is_interactive():
        # Use a piped answer when there is one; with none (stdin closed or
        # exhausted) take the default: a new folder, never an in-place
        # overwrite.
        try:
            create_project_folder = ask_create_project_folder(project_name)
        except click.exceptions.Abort:
            create_project_folder = True
    else:
        create_project_folder = ask_create_project_folder(project_name)

    _scaffold(
        ctx,
        ScaffoldOptions(
            project_name=project_name,
            author=author,
            author_email=author_email,
            description=description,
            package_manager=package_manager,
            template=template,
            create_project_folder=create_project_folder,
            dry_run=dry_run,
            with_venv=not no_venv,
            with_install=not (no_install or no_venv),
            assume_yes=assume_yes,
        ),
        error_context="startdemo",
        # Declining the in-place overwrite prompt raises ScaffoldCancelled,
        # which ``_scaffold`` reports with exit status 0.
        exit_on_failure=True,
    )


def _load_config_file(path: str) -> Optional[Dict[str, Any]]:
    """
    Load and validate a project config file for non-interactive ``init``.

    :param path: Path to the config file
    :return: The configuration, or None when it could not be used (the reason
        is printed for the user).
    """
    try:
        config = load_project_config(path)
    except ConfigFileError as e:
        print_error(str(e))
        return None

    errors = validate_project_config(config)
    if errors:
        for error in errors:
            print_error(error)
        return None

    # Normalise once, here: every downstream consumer (dependency collector,
    # dynamic config generator, scaffolder metadata) must read the same
    # canonical selections, or they disagree about what the project contains.
    try:
        config = normalize_project_config(config)
    except ConfigSchemaError as e:
        print_error(f"Invalid project config '{path}': {e}")
        return None

    print_info(f"Loaded project configuration from '{path}'")
    return config


def _offer_config_save(config: Dict[str, Any], save_config: Optional[str]) -> None:
    """Persist an interactive session's answers when the user wants them kept."""
    path = save_config
    if not path:
        # Only ask when there is a human at the other end: scripted runs
        # (CI, piped input) opt in with --save-config instead.
        if not stdin_is_interactive():
            return
        if not click.confirm(
            "\nSave these selections to a config file for later reuse?", default=False
        ):
            return
        path = click.prompt(
            "Config file path (.json / .toml / .yaml)",
            type=str,
            default="fastkit.config.json",
        )

    try:
        save_project_config(config, path)
    except ConfigFileError as e:
        print_warning(f"Could not save config file: {e}")
        return

    print_success(f"Saved project configuration to '{path}'")


@fastkit_cli.command(context_settings={"ignore_unknown_options": True})
@click.option(
    "--interactive",
    is_flag=True,
    default=False,
    help=(
        "Enable interactive mode for guided project setup. Walks through an "
        "architecture preset (minimal / single-module / classic-layered / "
        "domain-starter, default: domain-starter), then feature selection."
    ),
)
@click.option(
    "--config",
    "config_path",
    default=None,
    type=click.Path(),
    help=(
        "Create the project non-interactively from a saved configuration file "
        "(.json / .toml, and .yaml when PyYAML is installed)."
    ),
)
@click.option(
    "--save-config",
    default=None,
    type=click.Path(),
    help="With --interactive, write the answered configuration to this path.",
)
@click.option(
    "--project-name",
    default=None,
    help="The name of the new FastAPI project.",
)
@click.option("--author", default=None, help="The name of the project author.")
@click.option(
    "--author-email",
    default=None,
    help="The email of the project author.",
    type=str,
)
@click.option(
    "--description",
    default=None,
    help="The description of the new FastAPI project.",
)
@click.option(
    "--package-manager",
    help="Package manager to use for the project.",
    type=click.Choice(FastkitConfig.SUPPORTED_PACKAGE_MANAGERS),
    default=None,
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="Show the files and packages that would be created, without writing anything.",
)
@click.option(
    "--no-venv",
    is_flag=True,
    default=False,
    help="Skip virtual environment creation (implies no dependency installation).",
)
@click.option(
    "--no-install",
    is_flag=True,
    default=False,
    help="Skip dependency installation.",
)
@click.option(
    "--yes",
    "-y",
    "assume_yes",
    is_flag=True,
    default=False,
    help=(
        "Do not ask for confirmation before overwriting existing files when "
        "deploying the project in place. Has no effect with --config, which "
        "always creates a new project folder and never prompts."
    ),
)
@click.pass_context
def init(
    ctx: Context,
    interactive: bool,
    config_path: Optional[str],
    save_config: Optional[str],
    project_name: str,
    author: str,
    author_email: str,
    description: str,
    package_manager: str,
    dry_run: bool,
    no_venv: bool,
    no_install: bool,
    assume_yes: bool,
) -> None:
    """
    Start a FastAPI project setup.

    Use --interactive for guided setup. Interactive mode prompts for an
    architecture preset (``minimal`` / ``single-module`` / ``classic-layered``
    / ``domain-starter`` — default: ``domain-starter``) and then walks
    through feature selection (database, auth, testing, deployment, ...).

    Use --config <path> to replay a saved configuration without any prompts,
    and --save-config <path> to record an interactive session as one. With
    --config the project is always created in a new folder named after the
    project, and any failure (unusable config, existing project directory,
    generation error) exits with a non-zero status.

    Without either, creates an empty project with predefined stacks.

    This command will automatically create a new FastAPI project directory
    and a python virtual environment. Dependencies will be automatically
    installed based on the selected features or stack.
    """
    settings = ctx.obj["settings"]

    config: Optional[Dict[str, Any]] = None

    if config_path:
        config = _load_config_file(config_path)
        if config is None:
            ctx.exit(1)
    elif interactive:
        print_info("Starting interactive project setup...")

        builder = InteractiveConfigBuilder(settings)
        interactive_config = builder.run_interactive_flow()

        # User cancelled
        if not interactive_config:
            return

        config = interactive_config
        _offer_config_save(config, save_config)

    if config is not None:
        _init_from_config(
            ctx,
            config,
            package_manager=package_manager,
            dry_run=dry_run,
            no_venv=no_venv,
            no_install=no_install,
            assume_yes=assume_yes,
            # A config file is meant to be replayed unattended (CI, scripts),
            # so it must never stop at a question; only the guided session
            # asks where to put the project.
            ask_project_folder=not config_path,
        )
        return

    # Non-interactive mode (original behavior)
    # Require parameters if not interactive
    if not project_name:
        project_name = click.prompt("Enter the project name", type=str)
    if not author:
        author = click.prompt("Enter the author name", type=str)
    if not author_email:
        while True:
            author_email = click.prompt("Enter the author email", type=str)
            # Simple validation
            if "@" in author_email and "." in author_email:
                break
            print_error("Invalid email format. Please try again.")
    if not description:
        description = click.prompt("Enter the project description", type=str)

    name_valid, name_error = validate_project_name(project_name)
    if not name_valid:
        print_error(f"Invalid project name: {name_error}")
        ctx.exit(1)

    project_dir = os.path.join(settings.USER_WORKSPACE, project_name)

    if os.path.exists(project_dir):
        print_error(f"Error: Project '{project_name}' already exists.")
        ctx.exit(1)

    # Display project information
    project_info_table = create_info_table(
        "Project Information",
        {
            "Project Name": project_name,
            "Author": author,
            "Author Email": author_email,
            "Description": description,
        },
    )
    console.print("\n")
    console.print(project_info_table)

    # Display available stacks
    console.print("\n[bold]Available Stacks and Dependencies:[/bold]")

    for stack_name, deps in settings.PROJECT_STACKS.items():
        table = create_info_table(
            f"{stack_name.upper()} Stack",
            {f"Dependency {i + 1}": dep for i, dep in enumerate(deps)},
        )
        console.print(table)
        console.print("\n")

    stack = click.prompt(
        "Select stack",
        type=click.Choice(list(settings.PROJECT_STACKS.keys())),
        show_choices=True,
    )

    # Package manager selection
    if not package_manager:
        package_manager = _select_package_manager(settings)

    template = "fastapi-empty"
    template_dir = settings.FASTKIT_TEMPLATE_ROOT
    target_template = os.path.join(template_dir, template)

    if not os.path.exists(target_template):
        print_error(f"Template '{template}' does not exist in '{template_dir}'.")
        raise CLIExceptions(
            f"Template '{template}' does not exist in '{template_dir}'."
        )

    confirm = click.confirm(
        "\nDo you want to proceed with project creation?", default=False
    )
    if not confirm:
        print_error("Project creation aborted!")
        return

    # Ask user whether to create a new project folder
    create_project_folder = True if dry_run else ask_create_project_folder(project_name)

    dependencies = list(settings.PROJECT_STACKS[stack])
    deps_table = create_info_table(
        f"Creating Project: {project_name}", {"Component": "Collected"}
    )
    for dep in dependencies:
        deps_table.add_row(dep, "✓")
    console.print(deps_table)

    created_dir = _scaffold(
        ctx,
        ScaffoldOptions(
            project_name=project_name,
            author=author,
            author_email=author_email,
            description=description,
            package_manager=package_manager,
            template=template,
            dependencies=dependencies,
            create_project_folder=create_project_folder,
            dry_run=dry_run,
            with_venv=not no_venv,
            with_install=not (no_install or no_venv),
            assume_yes=assume_yes,
        ),
        error_context="init",
        # Declining the in-place overwrite prompt raises ScaffoldCancelled,
        # which ``_scaffold`` reports with exit status 0.
        exit_on_failure=True,
    )

    if created_dir:
        print_info(
            "To start your project, run 'fastkit runserver' at newly created FastAPI project directory"
        )


def _init_from_config(
    ctx: Context,
    config: Dict[str, Any],
    package_manager: Optional[str],
    dry_run: bool,
    no_venv: bool,
    no_install: bool,
    assume_yes: bool = False,
    ask_project_folder: bool = True,
) -> None:
    """
    Create a project from an interactive / file-provided configuration.

    Failures (unusable configuration, existing project directory, generation
    error) exit with status 1.

    :param ctx: Click context
    :param config: Configuration dict (interactive builder shape)
    :param package_manager: CLI override for the config's package manager
    :param dry_run: Preview only
    :param no_venv: Skip virtualenv creation
    :param no_install: Skip dependency installation
    :param assume_yes: Skip the in-place overwrite confirmation
    :param ask_project_folder: Ask whether to create a project folder or
        deploy in place. When False (``--config``) nothing is asked and the
        project always goes into a new folder named after it.
    """
    settings = ctx.obj["settings"]

    project_name = cast(str, config.get("project_name", ""))
    if not project_name:
        print_error("Project configuration is missing 'project_name'.")
        ctx.exit(1)
    author = cast(str, config.get("author", ""))
    author_email = cast(str, config.get("author_email", ""))
    description = cast(str, config.get("description", ""))
    resolved_manager = cast(
        str,
        package_manager
        or config.get("package_manager", settings.DEFAULT_PACKAGE_MANAGER),
    )

    dependencies = config.get("all_dependencies")
    if not dependencies:
        # A hand-written config file may only list the feature selections;
        # let the interactive builder derive the package set from them so
        # both entry points resolve dependencies identically.
        builder = InteractiveConfigBuilder(settings)
        try:
            config = builder.build_config_from_mapping(config)
        except ConfigSchemaError as e:
            print_error(f"Invalid project config: {e}")
            ctx.exit(1)
        dependencies = config.get("all_dependencies", [])

    project_dir = os.path.join(settings.USER_WORKSPACE, project_name)
    if not dry_run and os.path.exists(project_dir):
        print_error(f"Error: Project '{project_name}' already exists.")
        ctx.exit(1)

    # Pick the base template from the architecture preset. Configs without a
    # preset fall back to ``minimal`` (= fastapi-empty), preserving pre-#45
    # behaviour.
    preset_id = config.get("architecture_preset")
    strategist = PresetLayoutStrategist(preset_id)
    template = strategist.base_template

    if dry_run or not ask_project_folder:
        create_project_folder = True
    else:
        create_project_folder = ask_create_project_folder(project_name)

    created_dir = _scaffold(
        ctx,
        ScaffoldOptions(
            project_name=project_name,
            author=author,
            author_email=author_email,
            description=description,
            package_manager=resolved_manager,
            template=template,
            preset_id=strategist.preset_id,
            dependencies=cast(List[str], dependencies),
            config=config,
            create_project_folder=create_project_folder,
            dry_run=dry_run,
            with_venv=not no_venv,
            with_install=not (no_install or no_venv),
            assume_yes=assume_yes,
        ),
        error_context="init",
        # Declining the in-place overwrite prompt (interactive only) raises
        # ScaffoldCancelled, which ``_scaffold`` reports with exit status 0.
        exit_on_failure=True,
    )

    if created_dir:
        print_info(
            "To start your project, run 'fastkit runserver' at newly created FastAPI project directory"
        )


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
                "Project": project_name,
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
        logger = get_logger()
        logger.exception(f"Error during project deletion: {e}")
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

        # Run the server with the configured environment
        subprocess.run(command, check=True, env=env)
    except subprocess.CalledProcessError as e:
        logger = get_logger()
        logger.exception(f"Failed to start FastAPI server: {e}")
        print_error(f"Failed to start FastAPI server.\n{e}")
    except FileNotFoundError as e:
        logger = get_logger()
        logger.exception(f"FileNotFoundError when starting server: {e}")
        if interpreter:
            print_error(
                "Failed to run Python from the virtual environment. Make sure uvicorn is installed in the project's virtual environment."
            )
        else:
            print_error(
                "Failed to run the current Python to start uvicorn. Create the "
                "project's virtual environment and run 'fastkit runserver' again."
            )
