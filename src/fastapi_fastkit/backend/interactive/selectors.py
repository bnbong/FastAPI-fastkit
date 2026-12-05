# --------------------------------------------------------------------------
# Selection logic and UI rendering for interactive mode
#
# Provides:
# - Table-based option displays using rich
# - Multi-select prompts
# - Confirmation dialogs
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import Any, Callable, Dict, List, Mapping, Optional, Union

import click
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import NONE_CHOICE, FeatureAxis
from fastapi_fastkit.utils.main import console

#: The catalog axis of the deployment files (not in the package catalog).
DEPLOYMENT_AXIS = "deployment"

#: Invalid answers accepted for one question before the command gives up.
#: A person never needs this many; a script or a test feeding the same
#: wrong answer forever is stopped instead of looping.
MAX_ATTEMPTS = 10


class PromptAborted(click.ClickException):
    """A question could not be answered: input ended or stayed invalid.

    Click prints ``Error: <message>`` and exits with status 1.
    """

    exit_code = 1


def too_many_attempts() -> PromptAborted:
    """The error after :data:`MAX_ATTEMPTS` invalid answers to one question."""
    return PromptAborted(
        f"No valid answer after {MAX_ATTEMPTS} attempts; project creation stopped."
    )


def bounded(convert: Callable[[str], Any]) -> Callable[[str], Any]:
    """
    A ``click.prompt`` ``value_proc`` that stops after too many bad answers.

    ``click.prompt`` asks again for as long as ``convert`` raises a usage
    error; this wrapper lets :data:`MAX_ATTEMPTS` invalid answers through and
    then raises :class:`PromptAborted`, which ``click.prompt`` does not
    catch.

    :param convert: The converter (a click type or a function) to wrap
    """
    attempts = 0

    def proc(value: str) -> Any:
        nonlocal attempts
        attempts += 1
        try:
            return convert(value)
        except click.UsageError:
            if attempts >= MAX_ATTEMPTS:
                raise too_many_attempts() from None
            raise

    return proc


def read_line(text: str, source: Optional[Console] = None) -> str:
    """
    ``console.input(text)``, stripped; end of input ends the command.

    :param text: The prompt
    :param source: Console to read with (default: fastkit's console)
    :raises PromptAborted: When stdin is closed or exhausted
    """
    try:
        return str((source or console).input(text)).strip()
    except EOFError:
        raise PromptAborted(
            "Input ended before the question was answered; project creation " "stopped."
        ) from None


#: Utilities every generated project has anyway (``built_in`` in the
#: catalog). They stay in the catalog (configs saved with them keep loading)
#: but are not offered as choices.
BUILT_IN_UTILITIES = frozenset(
    option.id
    for option in load_catalog().axis(FeatureAxis.UTILITIES).options
    if option.built_in
)


def render_selection_table(
    title: str, options: Mapping[str, Union[str, Text]], show_numbers: bool = True
) -> None:
    """
    Render a selection table using rich.

    Args:
        title: Table title
        options: Dictionary of option_key: description. A ``str`` prints as
            it is (catalog and package text such as ``uvicorn[standard]``);
            a ``Text`` carries its own styling (a highlighted hint).
        show_numbers: Whether to show numbered options (for single-select)
    """
    table = Table(title=title, show_header=True, header_style="bold magenta")

    if show_numbers:
        table.add_column("Option", style="cyan", no_wrap=True)
    table.add_column("Name", style="green")
    table.add_column("Description", style="yellow")

    for i, (key, description) in enumerate(options.items(), 1):
        cell = description if isinstance(description, Text) else Text(description)
        if show_numbers:
            table.add_row(str(i), Text(key), cell)
        else:
            table.add_row(Text(key), cell)

    console.print(table)


def render_feature_options(
    category: str, options: List[str], descriptions: Dict[str, str]
) -> None:
    """
    Render feature options for multi-select.

    Args:
        category: Feature category name
        options: List of option names
        descriptions: Dictionary of option descriptions
    """
    console.print(f"\n[bold cyan]{escape(category)}[/bold cyan]")
    console.print(
        "[dim]Select options by entering numbers (comma-separated, e.g., 1,3,4)[/dim]\n"
    )

    for i, option in enumerate(options, 1):
        desc = descriptions.get(option, "")
        console.print(f"  [cyan]{i}[/cyan]. {escape(option)} [dim]{escape(desc)}[/dim]")


def multi_select_prompt(
    title: str, options: List[str], descriptions: Optional[Dict[str, str]] = None
) -> List[int]:
    """
    Multi-select prompt with comma-separated input.

    Args:
        title: Prompt title
        options: List of options
        descriptions: Optional descriptions for each option

    Returns:
        List of selected indices (0-based)
    """
    descriptions = descriptions or {}

    console.print(f"\n[bold]{escape(title)}[/bold]")
    render_feature_options(title, options, descriptions)

    for _ in range(MAX_ATTEMPTS):
        selected = read_line("\n[cyan]Your choice (or press Enter to skip):[/cyan] ")

        if not selected:
            return []

        try:
            # Parse comma-separated numbers
            indices = [int(x.strip()) for x in selected.split(",") if x.strip()]

            # Validate indices
            if all(1 <= idx <= len(options) for idx in indices):
                # Convert to 0-based indices
                return [idx - 1 for idx in indices]
            else:
                console.print(
                    f"[red]Invalid selection. Please enter numbers between 1 and {len(options)}[/red]"
                )
        except ValueError:
            console.print(
                "[red]Invalid input. Please enter comma-separated numbers (e.g., 1,3,4)[/red]"
            )
    raise too_many_attempts()


def display_feature_catalog(
    catalog: Dict[str, Dict[str, List[str]]], descriptions: Dict[str, str]
) -> None:
    """
    Display the complete feature catalog.

    Args:
        catalog: Package catalog from settings
        descriptions: Feature descriptions from settings
    """
    panel = Panel(
        "[bold cyan]FastAPI-fastkit Feature Catalog[/bold cyan]\n\n"
        "Available features and their associated packages for interactive project creation.",
        title="📚 Feature Catalog",
        border_style="cyan",
    )
    console.print(panel)

    groups = dict(catalog)
    group_descriptions = dict(descriptions)
    # The deployment files (Docker, docker-compose) add no packages, so the
    # package catalog has no entry for them; they are features all the same.
    deployment = load_catalog().axis(DEPLOYMENT_AXIS)
    if DEPLOYMENT_AXIS not in groups:
        groups[DEPLOYMENT_AXIS] = {
            option.id: list(option.runtime) + list(option.dev)
            for option in deployment.options
        }
        group_descriptions.setdefault(DEPLOYMENT_AXIS, deployment.description)

    built_in: List[str] = []
    for category, options in groups.items():
        desc = group_descriptions.get(category, category.title())
        table = Table(title=f"{desc}", show_header=True, header_style="bold yellow")
        table.add_column("Option", style="cyan", no_wrap=True)
        table.add_column("Packages", style="green")

        for option_name, packages in options.items():
            if option_name == NONE_CHOICE:
                continue
            if category == FeatureAxis.UTILITIES and option_name in BUILT_IN_UTILITIES:
                built_in.append(option_name)
                continue  # listed after the tables as built in, not as a choice
            # Text, not markup: ``pyjwt[crypto]`` keeps its extra.
            pkg_list = (
                Text(", ".join(packages))
                if packages
                else Text("(No additional packages)", style="dim")
            )
            table.add_row(Text(option_name), pkg_list)

        console.print("\n")
        console.print(table)

    if built_in:
        # After every table: these are not choices.
        console.print(f"\n[dim]Built into every project: {', '.join(built_in)}.[/dim]")
