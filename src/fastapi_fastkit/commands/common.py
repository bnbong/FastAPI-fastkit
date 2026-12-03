# --------------------------------------------------------------------------
# Helpers shared by the project creation commands: the bundled template
# list, template name validation, package manager selection, running the
# scaffolder and loading a config file.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import difflib
import os
from typing import Any, Dict, List, Mapping, Optional, Tuple, cast

import click
from click import Context

from fastapi_fastkit.backend.interactive.next_steps import render_next_steps
from fastapi_fastkit.backend.main import get_deployment_success_message
from fastapi_fastkit.backend.project_builder.config_schema import (
    ConfigSchemaError,
    normalize_project_config,
)
from fastapi_fastkit.backend.scaffolder import (
    ProjectScaffolder,
    ScaffoldCancelled,
    ScaffoldOptions,
    ScaffoldResult,
)
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation.guide import next_steps
from fastapi_fastkit.generation.pipeline import README_FILE
from fastapi_fastkit.generation.spec import (
    is_choice_config,
    is_template_name,
    without_unset_choice_keys,
)
from fastapi_fastkit.utils.config_file import (
    ConfigFileError,
    load_project_config,
    validate_project_config,
)
from fastapi_fastkit.utils.logging import get_logger
from fastapi_fastkit.utils.main import console as utils_console
from fastapi_fastkit.utils.main import (
    create_info_table,
    print_error,
    print_info,
    print_success,
)

console = utils_console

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


def unknown_template_message(template: str, templates: List[str]) -> str:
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


def validate_template_name(
    ctx: Context, param: Any, value: Optional[str]
) -> Optional[str]:
    """Refuse an unknown template before any other option is prompted for.

    Runs as an eager callback, so a typo is reported before the project
    name, author and the rest are asked. ``None`` (an optional template
    option that was not given) passes through.
    """
    if ctx.resilient_parsing or value is None:
        return value
    settings = (ctx.obj or {}).get("settings") or FastkitConfig()
    templates = available_templates(settings.FASTKIT_TEMPLATE_ROOT)
    if value not in templates:
        print_error(unknown_template_message(value, templates))
        ctx.exit(1)
    return value


def select_package_manager(settings: Any) -> str:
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


def scaffold(
    ctx: Context,
    options: ScaffoldOptions,
    error_context: str,
    exit_on_failure: bool = False,
    report: bool = True,
) -> Optional[ScaffoldResult]:
    """
    Run the scaffolder and report the outcome.

    :param ctx: Click context (for settings / debug mode)
    :param options: Scaffold options to execute
    :param error_context: Command name used in the debug log message
    :param exit_on_failure: Exit with status 1 when generation fails, so
        scripted callers can tell a failed run from a successful one. A user
        declining the in-place overwrite prompt is a cancel, not a failure,
        and keeps exit status 0.
    :param report: Print the success message and the next steps; a caller
        that reports the result itself passes False.
    :return: The scaffold result, or None when generation failed, was
        cancelled or was only previewed.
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
        print_error(f"Project creation failed: {e}")
        if exit_on_failure:
            ctx.exit(1)
        return None

    if result.dry_run:
        return None

    if report:
        print_success(
            get_deployment_success_message(
                options.template,
                options.project_name,
                settings.USER_WORKSPACE,
                options.create_project_folder,
            )
        )
        report_next_steps(result)
    return result


def report_next_steps(result: ScaffoldResult) -> None:
    """
    Print the "Next steps" panel for a project a run created: true for that
    run (folder, virtualenv, ``.env``) and the current OS.

    :param result: A real run's result; a preview has nothing to report
    """
    if result.generation is None or result.environment is None:
        return
    environment = result.environment
    render_next_steps(
        next_steps(result.generation.facts, environment),
        windows=environment.windows,
        readme=README_FILE in result.generation.files,
    )


def load_config_file(
    path: str, overrides: Optional[Mapping[str, Optional[str]]] = None
) -> Optional[Dict[str, Any]]:
    """
    Load and validate a project config file for ``init --config``.

    :param path: Path to the config file
    :param overrides: Values that replace the file's (``None`` values are
        ignored), applied before validation so an override can supply a
        missing ``project_name`` and is held to the same checks
    :return: The configuration (a 1.x config normalised, a 2.0 config with a
        ``level`` or ``template`` key as written), or None when it could not
        be used (the reason is printed for the user).
    """
    try:
        config = load_project_config(path)
    except ConfigFileError as e:
        print_error(str(e))
        return None

    for key, value in (overrides or {}).items():
        if value is not None:
            config[key] = value
    # ``level: null`` / ``template: ""`` mean "not set".
    config = without_unset_choice_keys(config)

    # A 2.0 config's feature combinations are judged on the selection its
    # level generates (``production`` bundles PostgreSQL), which
    # ``choice_from_config`` builds later; the raw file would count an
    # omitted bundled axis as unset.
    errors = validate_project_config(
        config, check_combinations=not is_choice_config(config)
    )
    if errors:
        for error in errors:
            print_error(f"Invalid project config '{path}': {error}")
        return None

    if is_choice_config(config):
        # A 2.0 config is validated and normalised by ``choice_from_config``,
        # which needs to see which axes the file sets: normalising here
        # would fill in every axis.
        print_info(f"Loaded project configuration from '{path}'")
        return config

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
