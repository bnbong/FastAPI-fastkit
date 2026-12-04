# --------------------------------------------------------------------------
# The ``fastkit startdemo`` command: copy a bundled template as it is.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from typing import Any, Optional

import click
from click import Context

from fastapi_fastkit.backend.interactive.validators import (
    validate_email_format,
    validate_project_name,
)
from fastapi_fastkit.backend.main import ask_create_project_folder, read_template_stack
from fastapi_fastkit.backend.scaffolder import ScaffoldOptions, spec_name_clash
from fastapi_fastkit.commands import defaults
from fastapi_fastkit.commands.common import (
    console,
    scaffold,
    select_package_manager,
    validate_template_name,
)
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation.spec import GenerationSpec, ProjectInfo
from fastapi_fastkit.utils.logging import get_logger
from fastapi_fastkit.utils.main import create_info_table, print_error
from fastapi_fastkit.utils.platform import stdin_is_interactive

#: Shown for an empty author, email or description (as ``init`` does).
NOT_SET = "(not set)"


def _answer(
    value: Optional[str],
    question: str,
    default: str,
    assume_yes: bool,
    use_defaults: bool,
) -> str:
    """The option's value, else the default (``use_defaults``), else asked.

    With -y, a question that gets no answer (end of input) takes the default.
    """
    if value is not None:
        return value
    if use_defaults:
        return default
    try:
        return str(click.prompt(question))
    except click.exceptions.Abort:
        if not assume_yes:
            raise
        return default


def _answer_email(
    value: Optional[str], default: str, assume_yes: bool, use_defaults: bool
) -> str:
    """The author email: like :func:`_answer`, and checked when given or typed.

    A default from git is already checked (or empty: no email).
    """
    question = "Enter the author email"
    if value is None:
        if use_defaults:
            return default
        try:
            value = str(click.prompt(question))
        except click.exceptions.Abort:
            if not assume_yes:
                raise
            return default
    while not validate_email_format(value):
        print_error(f"Incorrect email address given: {value}")
        value = str(click.prompt(question))
    return value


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
    "--author",
    default=None,
    help="The name of the project author (with -y: git config user.name).",
)
@click.option(
    "--author-email",
    default=None,
    help="The email of the project author (with -y: git config user.email).",
    type=str,
)
@click.option(
    "--description",
    default=None,
    help="The description of the new FastAPI project (with -y: empty).",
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
        "Use the defaults instead of asking, as 'init -y' does: author and "
        "email from git config, an empty description, uv when installed (else "
        "pip), a new project folder; create the project without asking and, "
        "when deploying in place, overwrite existing files. Without a "
        "terminal, answers piped in are still read in the 1.x order; a "
        "question left without an answer takes its default."
    ),
)
@click.pass_context
def startdemo(
    ctx: Context,
    template: str,
    project_name: str,
    author: Optional[str],
    author_email: Optional[str],
    description: Optional[str],
    package_manager: Optional[str],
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
    # -y in a terminal takes every default, like ``init -y``. Without a
    # terminal the questions are still read from stdin in the 1.x order
    # (scripts pipe the answers), and with -y an unanswered one (end of
    # input) takes its default.
    use_defaults = assume_yes and stdin_is_interactive()
    git_name, git_email = (
        defaults.git_identity()
        if assume_yes and (author is None or author_email is None)
        else ("", "")
    )
    author = _answer(
        author, "Enter the author name", git_name, assume_yes, use_defaults
    )
    author_email = _answer_email(author_email, git_email, assume_yes, use_defaults)
    description = _answer(
        description, "Enter the project description", "", assume_yes, use_defaults
    )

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

    clash = spec_name_clash(
        GenerationSpec(project=ProjectInfo(name=project_name), template=template),
        template_dir,
    )
    if clash:
        print_error(clash)
        ctx.exit(1)

    table = create_info_table(
        "Project Information",
        {
            "Project Name": project_name,
            "Author": author or NOT_SET,
            "Author Email": author_email or NOT_SET,
            "Description": description or NOT_SET,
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
        if use_defaults:
            package_manager = defaults.default_package_manager()[0]
        else:
            try:
                package_manager = select_package_manager(settings)
            except click.exceptions.Abort:
                if not assume_yes:
                    raise
                package_manager = defaults.default_package_manager()[0]

    if not assume_yes:
        confirm = click.confirm(
            "\nDo you want to proceed with project creation?", default=False
        )
        if not confirm:
            print_error("Project creation aborted!")
            return

    # Ask user whether to create a new project folder
    if dry_run or use_defaults:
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
