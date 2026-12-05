# --------------------------------------------------------------------------
# The ``fastkit init`` command: create a project from a level, a bundled
# template or a saved configuration.
#
# With a terminal on stdin (and without -y) it asks for whatever the flags
# left open; without one it never asks and uses the flags and defaults.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from dataclasses import dataclass, replace
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import click
from click import Context

from fastapi_fastkit.backend.interactive import guided
from fastapi_fastkit.backend.interactive.selectors import (
    MAX_ATTEMPTS,
    too_many_attempts,
)
from fastapi_fastkit.backend.interactive.summary import (
    ProjectSummary,
    render_project_summary,
)
from fastapi_fastkit.backend.interactive.validators import (
    validate_email_format,
    validate_project_name,
)
from fastapi_fastkit.backend.main import (
    get_deployment_success_message,
    read_template_stack,
)
from fastapi_fastkit.backend.project_builder.config_schema import ConfigSchemaError
from fastapi_fastkit.backend.scaffolder import (
    ScaffoldOptions,
    ScaffoldResult,
    name_clash_message,
    spec_name_clash,
)
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.commands import defaults
from fastapi_fastkit.commands.common import (
    load_config_file,
    report_next_steps,
    scaffold,
    validate_template_name,
)
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import choice_dependency_conflict
from fastapi_fastkit.generation.errors import ChoiceError, SpecError
from fastapi_fastkit.generation.levels import (
    ProjectChoice,
    choice_from_config,
    choice_spec,
    choice_to_config,
    database_choices,
    dropped_dependencies_warning,
    effective_selection,
    selection_notes,
    uses_template_mode,
)
from fastapi_fastkit.generation.spec import (
    FeatureValue,
    GenerationSpec,
    ProjectInfo,
    is_choice_config,
    spec_from_config,
)
from fastapi_fastkit.utils.config_file import ConfigFileError, save_project_config
from fastapi_fastkit.utils.main import (
    print_error,
    print_info,
    print_success,
    print_warning,
)
from fastapi_fastkit.utils.platform import stdin_is_interactive

_CATALOG = load_catalog()
_LEVEL_IDS = [level.id for level in _CATALOG.levels]
_DATABASE_IDS = list(_CATALOG.axis("database").choice_ids)
_DEFAULT_LEVEL = _CATALOG.defaults.level

#: Placeholder project name for checking flag choices before the name is known.
_CHECK_NAME = "project"

#: The first level after hello (the first with a preset).
_FIRST_PRESET_LEVEL = next(level.id for level in _CATALOG.levels if level.preset)

#: Printed instead of writing --save-config during a --dry-run.
SAVE_SKIPPED_MESSAGE = "--save-config is skipped with --dry-run."


def _needs_level_message(flags: Sequence[str]) -> str:
    """The refusal for level flags without --level and without a dialogue."""
    later = [level.id for level in load_catalog().levels if level.preset]
    verb = "needs" if len(flags) == 1 else "need"
    return (
        f"{_joined(flags)} {verb} a level after hello; pass --level "
        f"{', '.join(later[:-1])} or {later[-1]}."
    )


def _flag_error(
    flag_choice: Callable[[str], ProjectChoice],
    level_id: str,
    template_root: str,
    database_open: bool,
) -> Optional[str]:
    """
    Why the level flags cannot be used at ``level_id``, or None.

    :param flag_choice: Builds the flag choice for a level
    :param level_id: The level to check against
    :param template_root: Directory holding the templates
    :param database_open: The database question is still to come; an error
        that one of the level's databases avoids is then not an error yet
        (the answer is checked when it is given)
    """
    choice = flag_choice(level_id)
    try:
        choice_spec(choice, template_root=template_root)
        return None
    except ChoiceError as e:
        error = str(e)
    if database_open:
        for option in database_choices(level_id):
            try:
                choice_spec(
                    replace(choice, database=option), template_root=template_root
                )
            except ChoiceError:
                continue
            return None
    return error


def _ask_level_for_flags(
    flag_choice: Callable[[str], ProjectChoice],
    template_root: str,
    database_open: bool,
) -> str:
    """
    Ask the level when --database / --feature / --extra-package were given
    without --level: a level that cannot take them is refused with the
    usual message and asked again (bounded like every re-ask).
    """
    for _ in range(MAX_ATTEMPTS):
        level_id = guided.ask_level()
        error = _flag_error(flag_choice, level_id, template_root, database_open)
        if error is None:
            return level_id
        print_error(error)
    raise too_many_attempts()


def _ask_database_for_flags(
    settings: Any,
    flag_choice: Callable[[str], ProjectChoice],
    level_id: str,
) -> str:
    """
    Ask the level's database; an answer the level flags cannot be generated
    with (FastAPI-Users without a SQL database) is refused with the reason
    and asked again (bounded like every re-ask).
    """
    for _ in range(MAX_ATTEMPTS):
        database = guided.ask_database(settings, level_id)
        try:
            choice_spec(
                replace(flag_choice(level_id), database=database),
                template_root=settings.FASTKIT_TEMPLATE_ROOT,
            )
        except ChoiceError as e:
            print_error(str(e))
            continue
        return database
    raise too_many_attempts()


class _AnyCaseChoice(click.Choice[str]):
    """A choice matched case-insensitively that shows and reports the
    canonical spelling (``click.Choice(case_sensitive=False)`` lowercases
    the choices in the help and in its error message)."""

    def convert(self, value: Any, param: Any, ctx: Any) -> Any:
        if isinstance(value, str):
            for choice in self.choices:
                if isinstance(choice, str) and choice.lower() == value.lower():
                    value = choice
                    break
        return super().convert(value, param, ctx)


class FeatureFlagError(ValueError):
    """A ``--feature`` value that cannot be used; the message says why."""


def _feature_axis_ids() -> List[str]:
    """Axes ``--feature`` accepts: the feature axes except the database
    (``--database`` sets it) and ``deployment``."""
    axes = [axis.id for axis in load_catalog().feature_axes() if axis.id != "database"]
    return axes + ["deployment"]


def parse_feature_flags(raw: Sequence[str]) -> Dict[str, FeatureValue]:
    """
    Read ``--feature AXIS=VALUE`` flags into explicit feature answers.

    Values are matched case-insensitively and returned in the catalog's
    spelling. Multi axes take a comma-separated list (``None`` selects
    nothing); single axes exactly one value.

    :param raw: The flag values as given
    :return: ``{axis id: choice id, or a tuple of ids on multi axes}``
    :raises FeatureFlagError: For a malformed flag, an unknown axis or value,
        the database axis, a repeated axis or several values on a single axis
    """
    catalog = load_catalog()
    allowed = _feature_axis_ids()
    features: Dict[str, FeatureValue] = {}
    for item in raw:
        axis_id, separator, value_text = item.partition("=")
        axis_id = axis_id.strip()
        if not separator or not axis_id or not value_text.strip():
            raise FeatureFlagError(
                f"Invalid --feature '{item}': expected AXIS=VALUE, for example "
                "authentication=JWT."
            )
        if axis_id == "database":
            raise FeatureFlagError("Use --database to choose the database.")
        if axis_id not in allowed:
            raise FeatureFlagError(
                f"Unknown feature '{axis_id}' in --feature. Allowed: "
                f"{', '.join(allowed)}."
            )
        if axis_id in features:
            raise FeatureFlagError(f"--feature {axis_id} is given more than once.")

        axis = catalog.axis(axis_id)
        by_lower = {choice.lower(): choice for choice in axis.choice_ids}
        values = [part.strip() for part in value_text.split(",") if part.strip()]
        if not axis.multi and len(values) != 1:
            raise FeatureFlagError(f"--feature {axis_id} takes one value.")
        matched: List[str] = []
        for value in values:
            canonical = by_lower.get(value.lower())
            if canonical is None:
                raise FeatureFlagError(
                    f"Unknown '{axis_id}' option '{value}'. Allowed values: "
                    f"{', '.join(sorted(axis.choice_ids))}"
                )
            matched.append(canonical)
        if axis.multi:
            features[axis_id] = tuple(
                choice for choice in matched if choice != axis.options[-1].id
            )
        else:
            features[axis_id] = matched[0]
    return features


def _joined(flags: Sequence[str]) -> str:
    """``a``, ``a and b``, ``a, b and c``."""
    if len(flags) == 1:
        return flags[0]
    return f"{', '.join(flags[:-1])} and {flags[-1]}"


def _fail(ctx: Context, message: str) -> None:
    """Print one error panel and exit with status 1."""
    print_error(message)
    ctx.exit(1)


def _refuse_name_clash(
    ctx: Context,
    spec: GenerationSpec,
    template_root: str,
    choice: Optional[ProjectChoice] = None,
) -> None:
    """Stop before the summary when the project is named like a dependency.

    The rule is the generation API's, the one the web generator uses.
    """
    if choice is not None:
        requirement = choice_dependency_conflict(choice, template_root=template_root)
        if requirement is not None:
            _fail(ctx, name_clash_message(choice.project.name, requirement))
        return
    clash = spec_name_clash(spec, template_root)
    if clash:
        _fail(ctx, clash)


@dataclass
class _Identity:
    """Author, email and description, and whether git supplied a part."""

    author: str
    author_email: str
    description: str
    from_git: bool = False
    #: What git config holds ("" when not read or not set).
    git_name: str = ""
    git_email: str = ""


def _identity(
    author: Optional[str], author_email: Optional[str], description: Optional[str]
) -> _Identity:
    """Flags first; git config fills a missing author or email."""
    git_name, git_email = ("", "")
    if author is None or author_email is None:
        git_name, git_email = defaults.git_identity()
    name = author if author is not None else git_name
    email = author_email if author_email is not None else git_email
    from_git = (author is None and bool(git_name)) or (
        author_email is None and bool(git_email)
    )
    return _Identity(name, email, description or "", from_git, git_name, git_email)


def _package_manager(flag: Optional[str]) -> Tuple[str, str]:
    """The manager and the note explaining a fallback ("" for none)."""
    if flag:
        return flag, ""
    return defaults.default_package_manager()


def _location(workspace: str, project_name: str, new_folder: bool) -> str:
    """The absolute directory the project is written to."""
    target = os.path.join(workspace, project_name) if new_folder else workspace
    return os.path.abspath(target)


def _summary_for(
    choice: ProjectChoice,
    spec: GenerationSpec,
    identity: _Identity,
    package_manager_note: str,
    location: str,
    with_venv: bool,
    with_install: bool,
    template_root: str,
) -> ProjectSummary:
    """The summary of a level or template choice."""
    catalog = load_catalog()
    level = catalog.level(choice.level) if choice.level is not None else None
    template_mode = uses_template_mode(choice)
    features: Optional[Mapping[str, Any]] = None
    database: Optional[str] = None
    if level is not None and level.asks_database:
        selection = effective_selection(choice)
        database = str(selection.get("database"))
        if not template_mode:
            features = selection
    template_description: Optional[str] = None
    dependencies: Optional[List[str]] = None
    if choice.template is not None:
        try:
            template_description = catalog.template(choice.template).description
        except KeyError:
            template_description = None
        dependencies = read_template_stack(os.path.join(template_root, spec.template))
    return ProjectSummary(
        project_name=choice.project.name,
        template=spec.template,
        location=location,
        package_manager=choice.package_manager,
        with_venv=with_venv,
        with_install=with_install,
        level=level,
        template_description=template_description,
        database=database,
        features=features,
        extra_packages=tuple(choice.custom_packages),
        dependencies=dependencies,
        author=choice.project.author,
        author_email=choice.project.author_email,
        identity_from_git=identity.from_git,
        package_manager_note=package_manager_note,
        notes=selection_notes(choice),
    )


def _save_config(config: Dict[str, Any], path: str) -> None:
    """Write ``--save-config``; a failure warns and generation continues."""
    try:
        save_project_config(config, path)
    except ConfigFileError as e:
        print_warning(f"Could not save config file: {e}")
        return
    print_success(f"Saved project configuration to '{path}'")


def _report_created(
    choice: Optional[ProjectChoice],
    result: ScaffoldResult,
    *,
    project_name: str,
    workspace: str,
    new_folder: bool,
) -> None:
    """
    What ``init`` prints after a project was created: the success message
    and the next steps.

    :param choice: The level or template choice (None for a 1.x config)
    :param result: What the scaffolder produced
    :param project_name: The project's name
    :param workspace: The directory ``init`` ran in
    :param new_folder: Whether the project got a folder of its own
    """
    print_success(
        get_deployment_success_message(
            result.template, project_name, workspace, new_folder
        )
    )
    report_next_steps(result)


def _create(
    ctx: Context,
    spec: GenerationSpec,
    choice: Optional[ProjectChoice],
    *,
    new_folder: bool,
    dry_run: bool,
    no_venv: bool,
    no_install: bool,
    assume_yes: bool,
) -> None:
    """Generate ``spec`` and report the result."""
    settings = ctx.obj["settings"]
    options = ScaffoldOptions.from_spec(
        spec,
        create_project_folder=new_folder,
        dry_run=dry_run,
        with_venv=not no_venv,
        with_install=not (no_install or no_venv),
        assume_yes=assume_yes,
    )
    result = scaffold(
        ctx, options, error_context="init", exit_on_failure=True, report=False
    )
    if result is not None:
        _report_created(
            choice,
            result,
            project_name=spec.project.name,
            workspace=settings.USER_WORKSPACE,
            new_folder=new_folder,
        )


#: Printed when a question gets no answer (end of input, Ctrl+C).
NO_ANSWER_MESSAGE = (
    "A question got no answer (input ended or was interrupted); no project "
    "was created."
)


class _InitCommand(click.Command):
    """``init``: a question left unanswered is a refusal with a clear message.

    ``click.prompt`` / ``click.confirm`` raise ``click.Abort`` at the end of
    input and on Ctrl+C; click alone would print a bare "Aborted!".
    """

    def invoke(self, ctx: Context) -> Any:
        try:
            return super().invoke(ctx)
        except click.Abort:
            print_error(NO_ANSWER_MESSAGE)
            ctx.exit(1)


@click.command(cls=_InitCommand)
@click.option(
    "--project-name",
    "--name",
    "project_name",
    default=None,
    help=(
        "Project name, also the folder name. Asked when missing and a "
        "terminal is available."
    ),
)
@click.option(
    "--level",
    type=click.Choice(_LEVEL_IDS),
    default=None,
    help=(
        "Project level, from one main.py (hello) to a production layout "
        "(default: hello)."
    ),
)
@click.option(
    "--database",
    type=_AnyCaseChoice(_DATABASE_IDS),
    default=None,
    help=(
        "Database for the levels after hello (default: None; production: "
        "PostgreSQL)."
    ),
)
@click.option(
    "--feature",
    "features",
    multiple=True,
    metavar="AXIS=VALUE",
    help=(
        "Feature selection, repeatable: authentication=JWT, "
        "tooling=ruff,pre-commit. 'fastkit list-features' shows the values. "
        "Levels after hello only."
    ),
)
@click.option(
    "--extra-package",
    "extra_packages",
    multiple=True,
    help=(
        "Additional package for the dependencies, repeatable. Levels after "
        "hello only."
    ),
)
@click.option(
    "--template",
    default=None,
    is_eager=True,
    callback=validate_template_name,
    help=(
        "Copy a bundled template as it is instead of choosing a level (see "
        "'fastkit list-templates')."
    ),
)
@click.option(
    "--config",
    "config_path",
    default=None,
    type=click.Path(),
    help=(
        "Create the project from a saved configuration file (.json / .toml, "
        ".yaml with PyYAML), without prompts."
    ),
)
@click.option(
    "--save-config",
    default=None,
    type=click.Path(),
    help=(
        "Write this project's configuration to PATH for reuse with --config "
        "(skipped with --dry-run)."
    ),
)
@click.option(
    "--author", default=None, help="Author name (default: git config user.name)."
)
@click.option(
    "--author-email",
    default=None,
    help="Author email (default: git config user.email).",
)
@click.option("--description", default=None, help="Project description.")
@click.option(
    "--package-manager",
    type=click.Choice(FastkitConfig.SUPPORTED_PACKAGE_MANAGERS),
    default=None,
    help="Package manager (default: uv when installed, else pip).",
)
@click.option(
    "--in-place",
    is_flag=True,
    default=False,
    help="Write the project into the current directory instead of a new folder.",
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
        "Use the defaults for every question that has one and create the "
        "project without asking; with --in-place, also allow overwriting files."
    ),
)
@click.option(
    "--interactive",
    is_flag=True,
    default=False,
    hidden=True,
    help="Accepted for compatibility; the guided setup is the default.",
)
@click.pass_context
def init(
    ctx: Context,
    project_name: Optional[str],
    level: Optional[str],
    database: Optional[str],
    features: Tuple[str, ...],
    extra_packages: Tuple[str, ...],
    template: Optional[str],
    config_path: Optional[str],
    save_config: Optional[str],
    author: Optional[str],
    author_email: Optional[str],
    description: Optional[str],
    package_manager: Optional[str],
    in_place: bool,
    dry_run: bool,
    no_venv: bool,
    no_install: bool,
    assume_yes: bool,
    interactive: bool,
) -> None:
    """
    Create a FastAPI project.

    Asks for a project name and a level, then creates the project. Levels go
    from one main.py (hello) to a production layout (domain packages with
    PostgreSQL, Alembic, JWT, CI and Docker); production and the levels in
    between can be customised.

    \b
    --template copies a bundled template as it is (fastkit list-templates).
    --config replays a configuration saved with --save-config.

    Without a terminal nothing is asked: pass --project-name; everything
    else has a default. Exit status: 0 created, previewed or cancelled,
    1 refused or failed, 2 invalid options.

    \b
    Examples:
      fastkit init
      fastkit init --level production --project-name shop
      fastkit init --template fastapi-sqlmodel --project-name notes
      fastkit init --project-name api --level domain --database SQLite \\
          --feature authentication=JWT --no-venv -y
    """
    # ``--interactive`` is accepted and ignored: the guided setup is the
    # default.
    settings = ctx.obj["settings"]
    workspace = settings.USER_WORKSPACE

    level_flags = [
        flag
        for flag, given in (
            ("--database", database is not None),
            ("--feature", bool(features)),
            ("--extra-package", bool(extra_packages)),
        )
        if given
    ]
    if config_path:
        given = [
            flag
            for flag, value in (
                ("--level", level is not None),
                ("--template", template is not None),
            )
            if value
        ] + level_flags
        if given:
            _fail(
                ctx, f"--config already describes the project; remove {_joined(given)}."
            )
        _init_from_config(
            ctx,
            config_path,
            project_name=project_name,
            author=author,
            author_email=author_email,
            description=description,
            package_manager=package_manager,
            save_config=save_config,
            in_place=in_place,
            dry_run=dry_run,
            no_venv=no_venv,
            no_install=no_install,
            assume_yes=assume_yes,
        )
        return

    if template is not None and level is not None:
        _fail(ctx, "Use --template or --level, not both.")
    if template is not None and level_flags:
        verb = "applies" if len(level_flags) == 1 else "apply"
        _fail(
            ctx,
            f"--template copies the template as it is; {_joined(level_flags)} "
            f"{verb} to levels.",
        )
    if author_email and not validate_email_format(author_email):
        _fail(ctx, f"Invalid author email format: '{author_email}'")

    try:
        explicit_features = parse_feature_flags(features)
    except FeatureFlagError as e:
        _fail(ctx, str(e))

    def check(choice: ProjectChoice) -> GenerationSpec:
        try:
            return choice_spec(choice, template_root=settings.FASTKIT_TEMPLATE_ROOT)
        except ChoiceError as e:
            _fail(ctx, str(e))
            raise  # unreachable: _fail exits

    terminal = stdin_is_interactive()
    dialogue = terminal and not assume_yes

    def flag_choice(level_id: str) -> ProjectChoice:
        return ProjectChoice(
            project=ProjectInfo(name=_CHECK_NAME),
            level=level_id,
            database=database,
            features=explicit_features or None,
            custom_packages=tuple(extra_packages),
        )

    # Level flags that select something need a level after hello.
    needs_level = [
        flag
        for flag, given in (
            ("--database", database not in (None, "None")),
            ("--feature", bool(features)),
            ("--extra-package", bool(extra_packages)),
        )
        if given
    ]
    # The database is asked later in the dialogue unless --database gave it;
    # until then a rule error that some database answer avoids is not one.
    database_open = dialogue and database is None

    def check_flags(level_id: str) -> None:
        error = _flag_error(
            flag_choice, level_id, settings.FASTKIT_TEMPLATE_ROOT, database_open
        )
        if error is not None:
            _fail(ctx, error)

    # Refuse unusable level flags before anything is asked.
    if level is not None:
        check_flags(level)
    elif template is None and needs_level:
        if not dialogue:
            _fail(ctx, _needs_level_message(needs_level))
        # The level is asked below; check the flags against a later level
        # now (feature values, rule errors), the chosen level then.
        check_flags(_FIRST_PRESET_LEVEL)
    new_folder = not in_place

    def existing(name: str) -> Optional[str]:
        if in_place or dry_run:
            return None
        if os.path.exists(os.path.join(workspace, name)):
            return f"'{name}' already exists in {workspace}. Choose another name."
        return None

    if dialogue:
        guided.print_header()
    if project_name is None:
        if not terminal:
            _fail(
                ctx,
                "Missing --project-name: there is no terminal to ask for it. "
                "Pass --project-name NAME or --config FILE.",
            )
        project_name = guided.ask_project_name(existing)
    else:
        valid, reason = validate_project_name(project_name)
        if not valid:
            _fail(ctx, f"Invalid project name: {reason}")
        if existing(project_name):
            _fail(ctx, f"Project '{project_name}' already exists.")

    if template is None and level is None:
        if not dialogue:
            level = _DEFAULT_LEVEL
        elif needs_level:
            level = _ask_level_for_flags(
                flag_choice, settings.FASTKIT_TEMPLATE_ROOT, database_open
            )
        else:
            level = guided.ask_level()
    level_info = load_catalog().level(level) if level is not None else None
    if (
        dialogue
        and level_info is not None
        and level_info.asks_database
        and database is None
    ):
        database = _ask_database_for_flags(settings, flag_choice, level_info.id)

    identity = _identity(author, author_email, description)
    manager, manager_note = _package_manager(package_manager)
    choice = ProjectChoice(
        project=ProjectInfo(
            name=project_name,
            author=identity.author,
            author_email=identity.author_email,
            description=identity.description,
        ),
        level=level,
        template=template,
        database=database,
        features=explicit_features or None,
        package_manager=manager,
        custom_packages=tuple(extra_packages),
    )

    if dialogue and not (features or extra_packages):
        has_features = level_info is not None and level_info.preset is not None
        if guided.ask_customise(has_features):
            if has_features:
                choice = guided.customise_features(settings, choice)
            chosen_manager = guided.ask_package_manager(settings, manager)
            if chosen_manager != manager:
                manager, manager_note = chosen_manager, ""
            name_author, name_email, details = guided.ask_project_details(
                identity.author, identity.author_email
            )
            identity = _Identity(
                name_author,
                name_email,
                details,
                from_git=(
                    (author is None and bool(name_author))
                    and name_author == identity.git_name
                )
                or (
                    (author_email is None and bool(name_email))
                    and name_email == identity.git_email
                ),
                git_name=identity.git_name,
                git_email=identity.git_email,
            )
            if not in_place:
                # --in-place on the command line is an answer already.
                new_folder = guided.ask_new_folder(project_name)
            choice = replace(
                choice,
                project=replace(
                    choice.project,
                    author=identity.author,
                    author_email=identity.author_email,
                    description=identity.description,
                ),
                package_manager=manager,
            )

    spec = check(choice)
    _refuse_name_clash(ctx, spec, settings.FASTKIT_TEMPLATE_ROOT, choice)
    render_project_summary(
        _summary_for(
            choice,
            spec,
            identity,
            manager_note,
            _location(workspace, project_name, new_folder),
            with_venv=not no_venv,
            with_install=not (no_install or no_venv),
            template_root=settings.FASTKIT_TEMPLATE_ROOT,
        )
    )

    if dialogue and not dry_run and not guided.confirm_creation():
        print_error("Project creation aborted!")
        return

    if save_config and dry_run:
        print_info(SAVE_SKIPPED_MESSAGE)
    elif save_config:
        _save_config(choice_to_config(choice), save_config)

    _create(
        ctx,
        spec,
        choice,
        new_folder=new_folder,
        dry_run=dry_run,
        no_venv=no_venv,
        no_install=no_install,
        assume_yes=assume_yes,
    )


def _init_from_config(
    ctx: Context,
    config_path: str,
    *,
    project_name: Optional[str],
    author: Optional[str],
    author_email: Optional[str],
    description: Optional[str],
    package_manager: Optional[str],
    save_config: Optional[str],
    in_place: bool,
    dry_run: bool,
    no_venv: bool,
    no_install: bool,
    assume_yes: bool,
) -> None:
    """
    ``init --config``: create the project a saved configuration describes.

    Never asks. ``--project-name``, ``--author``, ``--author-email``,
    ``--description`` and ``--package-manager`` override the file; a file
    without a package manager gets the CLI default. A 2.0 file (``level`` or
    ``template`` key) is built like the level / template choice, a 1.x file
    through ``spec_from_config``.
    """
    settings = ctx.obj["settings"]
    workspace = settings.USER_WORKSPACE

    loaded = load_config_file(
        config_path,
        overrides={
            "project_name": project_name,
            "author": author,
            "author_email": author_email,
            "description": description,
        },
    )
    if loaded is None:
        ctx.exit(1)
    assert loaded is not None
    config: Dict[str, Any] = dict(loaded)

    manager_note = ""
    if package_manager:
        manager: str = package_manager
    elif config.get("package_manager"):
        manager = str(config["package_manager"])
    else:
        manager, manager_note = defaults.default_package_manager()
    config["package_manager"] = manager

    warning = dropped_dependencies_warning(config)
    if warning:
        print_warning(warning)

    choice: Optional[ProjectChoice] = None
    try:
        if is_choice_config(config):
            choice = choice_from_config(config, package_manager=manager)
            spec = choice_spec(choice, template_root=settings.FASTKIT_TEMPLATE_ROOT)
        else:
            spec = spec_from_config(config, package_manager=manager)
    except (SpecError, ConfigSchemaError) as e:
        _fail(ctx, f"Invalid project config '{config_path}': {e}")

    name = spec.project.name
    valid, reason = validate_project_name(name)
    if not valid:
        _fail(ctx, f"Invalid project name: {reason}")
    _refuse_name_clash(ctx, spec, settings.FASTKIT_TEMPLATE_ROOT, choice)
    new_folder = not in_place
    if new_folder and not dry_run and os.path.exists(os.path.join(workspace, name)):
        _fail(ctx, f"Project '{name}' already exists.")

    identity = _Identity(
        spec.project.author, spec.project.author_email, spec.project.description
    )
    location = _location(workspace, name, new_folder)
    if choice is not None:
        summary = _summary_for(
            choice,
            spec,
            identity,
            manager_note,
            location,
            with_venv=not no_venv,
            with_install=not (no_install or no_venv),
            template_root=settings.FASTKIT_TEMPLATE_ROOT,
        )
    else:
        selection = dict(spec.features) if spec.features is not None else None
        summary = ProjectSummary(
            project_name=name,
            template=spec.template,
            location=location,
            package_manager=spec.package_manager,
            with_venv=not no_venv,
            with_install=not (no_install or no_venv),
            database=(
                str(selection.get("database") or "None")
                if selection is not None
                else None
            ),
            features=selection,
            extra_packages=tuple(spec.custom_packages),
            author=spec.project.author,
            author_email=spec.project.author_email,
            package_manager_note=manager_note,
        )
    render_project_summary(summary)

    if save_config and dry_run:
        print_info(SAVE_SKIPPED_MESSAGE)
    elif save_config:
        if choice is not None:
            _save_config(choice_to_config(choice), save_config)
        else:
            _save_config(config, save_config)

    _create(
        ctx,
        spec,
        choice,
        new_folder=new_folder,
        dry_run=dry_run,
        no_venv=no_venv,
        no_install=no_install,
        assume_yes=assume_yes,
    )
