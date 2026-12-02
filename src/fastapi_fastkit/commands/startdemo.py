# --------------------------------------------------------------------------
# The ``fastkit startdemo`` command: copy a bundled template as it is.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from typing import Any

import click
from click import Context

from fastapi_fastkit.backend.interactive.validators import validate_project_name
from fastapi_fastkit.backend.main import ask_create_project_folder, read_template_stack
from fastapi_fastkit.backend.scaffolder import ScaffoldOptions
from fastapi_fastkit.commands.common import (
    console,
    scaffold,
    select_package_manager,
    validate_template_name,
)
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.utils.logging import get_logger
from fastapi_fastkit.utils.main import create_info_table, print_error, validate_email
from fastapi_fastkit.utils.platform import stdin_is_interactive


def _startdemo_template(ctx: Context, param: Any, value: str) -> str:
    """Check the template, then point to ``init --template`` on stderr.

    Eager, so both happen before the option prompts. An unknown template
    exits with the usual error and no pointer; ``--help`` prints neither.
    """
    template = validate_template_name(ctx, param, value)
    if ctx.resilient_parsing:
        return value
    click.echo(
        f"Note: 'fastkit startdemo' is now 'fastkit init --template {template}'. "
        "startdemo keeps working.",
        err=True,
    )
    return str(template)


@click.command(context_settings={"ignore_unknown_options": True})
@click.argument(
    "template",
    default="fastapi-default",
    is_eager=True,
    callback=_startdemo_template,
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
    Alias of 'fastkit init --template', kept for scripts written for fastkit 1.x.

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
    # any prompt (``validate_template_name``).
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
        print_error(f"Project '{project_name}' already exists.")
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
        package_manager = select_package_manager(settings)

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

    scaffold(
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
        # which ``scaffold`` reports with exit status 0.
        exit_on_failure=True,
    )
