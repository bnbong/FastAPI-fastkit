# --------------------------------------------------------------------------
# The guided dialogue of ``fastkit init``: project name, level, database,
# the customise step and the final confirmation.
#
# Every function here asks; none decides whether asking is allowed. The
# caller (``commands.init``) only calls them with a terminal on stdin.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from dataclasses import replace
from typing import Any, Callable, Dict, List, Optional, Tuple

import click
from rich.table import Table

from fastapi_fastkit.catalog import evaluate, load_catalog
from fastapi_fastkit.core.settings import NONE_CHOICE, FeatureAxis
from fastapi_fastkit.generation.levels import (
    ProjectChoice,
    default_database,
    default_selection,
)
from fastapi_fastkit.generation.spec import FeatureValue
from fastapi_fastkit.utils.main import console, print_error

from .prompts import (
    MAX_ATTEMPTS,
    prompt_async_tasks_selection,
    prompt_authentication_selection,
    prompt_caching_selection,
    prompt_custom_packages,
    prompt_database_selection,
    prompt_deployment_options,
    prompt_logging_selection,
    prompt_migrations_selection,
    prompt_monitoring_selection,
    prompt_package_manager_selection,
    prompt_testing_selection,
    prompt_tooling_selection,
    prompt_utilities_selection,
)
from .selectors import bounded, too_many_attempts
from .validators import validate_email_format, validate_project_name

HEADER = "\n[bold magenta]⚡ Create a FastAPI project[/bold magenta]\n"


def print_header() -> None:
    """The dialogue's first line."""
    console.print(HEADER)


# ----------------------------------------------------------------
# Project name
# ----------------------------------------------------------------


def ask_project_name(existing: Callable[[str], Optional[str]]) -> str:
    """
    Ask for the project name until it is usable.

    :param existing: Returns the error for a name whose project directory
        already exists, or None when the name is free (or not checked)
    :return: A valid project name
    :raises PromptAborted: After too many unusable names
    """
    for _ in range(MAX_ATTEMPTS):
        name = str(click.prompt("Project name", type=str)).strip()
        valid, error = validate_project_name(name)
        if not valid:
            print_error(error or "Invalid project name")
            continue
        taken = existing(name)
        if taken:
            print_error(taken)
            continue
        return name
    raise too_many_attempts()


# ----------------------------------------------------------------
# Level
# ----------------------------------------------------------------


def parse_level(value: str) -> str:
    """
    Read a level answer: its number or its id (case-insensitive).

    :raises click.BadParameter: For anything else
    """
    ids = [level.id for level in load_catalog().levels]
    text = str(value).strip()
    if text.isdigit() and 1 <= int(text) <= len(ids):
        return ids[int(text) - 1]
    by_lower = {level_id.lower(): level_id for level_id in ids}
    if text.lower() in by_lower:
        return by_lower[text.lower()]
    raise click.BadParameter(f"Enter a number from 1 to {len(ids)} or a level name.")


def render_levels_table() -> None:
    """The ``Levels`` table, one row per catalog level, and the hint below."""
    catalog = load_catalog()
    table = Table(title="Levels", show_header=True, header_style="bold magenta")
    table.add_column("#", style="cyan", no_wrap=True)
    table.add_column("Level", style="green", no_wrap=True)
    table.add_column("What you get", style="yellow")
    for number, level in enumerate(catalog.levels, 1):
        description = level.description
        if level.id == catalog.defaults.level:
            description += " [bold green](default)[/bold green]"
        table.add_row(str(number), level.id, description)
    console.print(table)
    console.print(
        "[dim]Each level adds structure to the one above it. "
        "New to FastAPI? Start with hello.[/dim]"
    )


def ask_level() -> str:
    """Show the levels and ask for one; Enter picks the catalog default."""
    catalog = load_catalog()
    ids = [level.id for level in catalog.levels]
    render_levels_table()
    default_number = str(ids.index(catalog.defaults.level) + 1)
    return str(
        click.prompt(
            "\nSelect a level", default=default_number, value_proc=bounded(parse_level)
        )
    )


# ----------------------------------------------------------------
# Database
# ----------------------------------------------------------------


def ask_database(settings: Any, level_id: str) -> str:
    """Ask for the database of a level that has one; Enter keeps its default."""
    answer = prompt_database_selection(settings, default=default_database(level_id))
    return str(answer["type"])


# ----------------------------------------------------------------
# Customise step
# ----------------------------------------------------------------


def ask_customise(has_features: bool) -> bool:
    """
    The customise question.

    :param has_features: Whether the project has feature selections (a
        level with a preset) or only package manager and project details
        (``hello``, ``--template``)
    """
    if has_features:
        return bool(click.confirm("\nCustomise features?", default=False))
    return bool(
        click.confirm("\nCustomise package manager and project details?", default=False)
    )


def _as_feature(value: Any) -> FeatureValue:
    """A prompt answer as a selection value (lists become tuples)."""
    if isinstance(value, (list, tuple)):
        return tuple(value)
    return str(value)


def _current(choice: ProjectChoice, answers: Dict[str, FeatureValue]) -> Dict[str, Any]:
    """The selection the answers so far give: the level defaults updated by them."""
    assert choice.level is not None
    selection: Dict[str, Any] = dict(default_selection(choice.level, choice.database))
    selection.update(answers)
    return selection


def _errors(choice: ProjectChoice, answers: Dict[str, FeatureValue]) -> Tuple[str, ...]:
    """The catalog rule errors of the selection the answers give."""
    return evaluate(_current(choice, answers)).errors


def _multi_default(selection: Dict[str, Any], axis_id: str) -> Tuple[str, ...]:
    value = selection.get(axis_id) or ()
    if isinstance(value, str):
        return () if value == NONE_CHOICE else (value,)
    return tuple(value)


def _single_default(selection: Dict[str, Any], axis_id: str) -> str:
    value = selection.get(axis_id)
    return value if isinstance(value, str) and value else NONE_CHOICE


def customise_features(settings: Any, choice: ProjectChoice) -> ProjectChoice:
    """
    Ask every feature question of a preset level (customise questions 1-11).

    Each question defaults to the value the project has so far, so Enter
    keeps what answering "No" to the customise question would give. A
    single-select answer that breaks a catalog rule is reported and asked
    again.

    :param settings: FastkitConfig instance
    :param choice: The level choice (level and database set)
    :return: ``choice`` with the answers as explicit features and the custom
        packages
    """
    answers: Dict[str, FeatureValue] = dict(choice.features or {})
    database = str(_current(choice, answers).get(FeatureAxis.DATABASE) or NONE_CHOICE)

    single: List[Tuple[str, Callable[..., str]]] = [
        (FeatureAxis.AUTHENTICATION, prompt_authentication_selection),
        (FeatureAxis.ASYNC_TASKS, prompt_async_tasks_selection),
        (FeatureAxis.CACHING, prompt_caching_selection),
        (FeatureAxis.MONITORING, prompt_monitoring_selection),
        (FeatureAxis.LOGGING, prompt_logging_selection),
        (FeatureAxis.TESTING, prompt_testing_selection),
    ]
    for axis_id, prompt in single:
        _ask_single(choice, answers, axis_id, _bound(prompt, settings))
    _ask_single(
        choice,
        answers,
        FeatureAxis.MIGRATIONS,
        lambda default: prompt_migrations_selection(
            settings, database, default=default
        ),
    )

    selection = _current(choice, answers)
    answers[FeatureAxis.UTILITIES] = tuple(
        prompt_utilities_selection(
            settings, preselected=_multi_default(selection, FeatureAxis.UTILITIES)
        )
    )
    answers[FeatureAxis.TOOLING] = tuple(
        prompt_tooling_selection(
            settings, preselected=_multi_default(selection, FeatureAxis.TOOLING)
        )
    )
    answers["deployment"] = tuple(
        prompt_deployment_options(default=_multi_default(selection, "deployment"))
    )
    custom_packages = tuple(prompt_custom_packages())

    return replace(
        choice,
        features=answers,
        custom_packages=tuple(choice.custom_packages) + custom_packages,
    )


def _bound(prompt: Callable[..., str], settings: Any) -> Callable[[str], str]:
    """``prompt(settings, default=...)`` as a function of the default."""

    def ask(default: str) -> str:
        return prompt(settings, default=default)

    return ask


def _ask_single(
    choice: ProjectChoice,
    answers: Dict[str, FeatureValue],
    axis_id: str,
    prompt: Callable[[str], str],
) -> None:
    """Ask one single-select axis until its answer breaks no rule.

    :raises PromptAborted: After too many answers that break a rule
    """
    for _ in range(MAX_ATTEMPTS):
        default = _single_default(_current(choice, answers), axis_id)
        answers[axis_id] = _as_feature(prompt(default))
        errors = _errors(choice, answers)
        if not errors:
            return
        for error in errors:
            print_error(error)
    raise too_many_attempts()


def ask_package_manager(settings: Any, default: str) -> str:
    """Customise question 12."""
    return prompt_package_manager_selection(settings, default=default)


def ask_project_details(author: str, author_email: str) -> Tuple[str, str, str]:
    """
    Customise questions 13-15: author, email and description.

    :param author: Default author (git ``user.name`` or a flag), may be ""
    :param author_email: Default email, may be ""
    :return: ``(author, author_email, description)``
    :raises PromptAborted: After too many invalid emails
    """
    author = click.prompt(
        "Author name", default=author, show_default=bool(author), type=str
    ).strip()
    for _ in range(MAX_ATTEMPTS):
        email = click.prompt(
            "Author email",
            default=author_email,
            show_default=bool(author_email),
            type=str,
        ).strip()
        if not email or validate_email_format(email):
            break
        print_error("Invalid email format. Please enter a valid email address.")
    else:
        raise too_many_attempts()
    description = click.prompt(
        "Project description", default="", show_default=False, type=str
    ).strip()
    return author, email, description


def ask_new_folder(project_name: str, default: bool = True) -> bool:
    """Customise question 16: a new folder (True) or the current directory."""
    return bool(
        click.confirm(
            f"Create the project in a new folder '{project_name}'?", default=default
        )
    )


def confirm_creation() -> bool:
    """The last question of the dialogue."""
    return bool(click.confirm("\nCreate the project?", default=True))
