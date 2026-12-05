# --------------------------------------------------------------------------
# Interactive prompt definitions for FastAPI-fastkit CLI
#
# Provides user-facing prompts for:
# - Database selection
# - Authentication method
# - Additional features
# - Testing configuration
# - Deployment options
# - Package manager and custom packages
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import Any, Callable, Dict, List, Optional, Sequence, Union

import click
from rich.markup import escape
from rich.text import Text

from fastapi_fastkit.catalog import Axis, Option, load_catalog
from fastapi_fastkit.core.settings import NONE_CHOICE, FeatureAxis, MigrationsChoice
from fastapi_fastkit.utils.main import console

from .selectors import (
    MAX_ATTEMPTS,
    PromptAborted,
    bounded,
    read_line,
    render_selection_table,
    too_many_attempts,
)

__all__ = ["MAX_ATTEMPTS", "PromptAborted"]


def _axis(axis_id: str) -> Axis:
    """The catalog axis whose options, texts and default a prompt shows."""
    return load_catalog().axis(axis_id)


def _packages_text(option: Option) -> str:
    """``Packages: a, b`` (``Packages: None`` when the option adds nothing)."""
    return f"Packages: {', '.join(option.packages) or 'None'}"


def _option_texts(axis: Axis, fallback: Callable[[Option], str]) -> Dict[str, str]:
    """Option id -> the catalog summary, or ``fallback(option)`` without one."""
    return {
        option.id: option.summary if option.summary is not None else fallback(option)
        for option in axis.options
    }


def _default_index(axis: Axis, default: Optional[str] = None) -> int:
    """1-based position of ``default`` (the axis' default option when None)."""
    return axis.choice_ids.index(axis.default if default is None else default) + 1


def _multi_select(options: List[str], preselected: Sequence[str] = ()) -> List[str]:
    """
    Read a comma-separated list of option numbers.

    Enter keeps ``preselected`` (nothing when there is no preselection);
    with a preselection, ``0`` selects nothing. Input that is not a list of
    option numbers is refused and asked again, so a typo never silently
    drops a selection; after :data:`MAX_ATTEMPTS` invalid answers, or at the
    end of input, the command stops (:class:`PromptAborted`).

    :param options: Option ids in display order
    :param preselected: Option ids selected when Enter is pressed
    :return: The selected option ids, in the order typed
    """
    kept = [option for option in options if option in preselected]
    if kept:
        numbers = ",".join(str(options.index(option) + 1) for option in kept)
        line = f"\n[cyan]Your choice (Enter keeps {numbers}; 0 for none):[/cyan] "
    else:
        line = "\n[cyan]Your choice (or press Enter to skip):[/cyan] "

    for _ in range(MAX_ATTEMPTS):
        selected_input = read_line(line, console)
        if not selected_input:
            return kept
        if kept and selected_input == "0":
            return []
        try:
            indices = [int(x.strip()) for x in selected_input.split(",") if x.strip()]
        except ValueError:
            indices = []
        if indices and all(1 <= idx <= len(options) for idx in indices):
            chosen: List[str] = []
            for idx in indices:
                if options[idx - 1] not in chosen:
                    chosen.append(options[idx - 1])
            return chosen
        console.print(
            "[red]Invalid selection. Enter numbers between 1 and "
            f"{len(options)}, separated by commas.[/red]"
        )
    raise too_many_attempts()


def prompt_database_selection(
    settings: Any, default: Optional[str] = None
) -> Dict[str, Any]:
    """
    Prompt for database selection.

    Args:
        settings: FastkitConfig instance
        default: Database selected by Enter (default: the catalog default)

    Returns:
        Dictionary with type and packages
    """
    console.print("\n[bold cyan]🗄️  Database Selection[/bold cyan]")
    console.print("[dim]Choose your database backend[/dim]\n")

    axis = _axis(FeatureAxis.DATABASE)
    options = _option_texts(axis, _packages_text)

    render_selection_table("Database Options", options)

    choice = click.prompt(
        "\nSelect database",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default),
    )

    selected = axis.options[choice - 1]

    return {
        "type": selected.id,
        "packages": list(selected.packages),
    }


def prompt_authentication_selection(
    settings: Any, default: Optional[str] = None
) -> str:
    """
    Prompt for authentication method.

    Args:
        settings: FastkitConfig instance
        default: Option selected by Enter (default: the catalog default)

    Returns:
        Authentication type name
    """
    console.print("\n[bold cyan]🔐 Authentication Selection[/bold cyan]")
    console.print("[dim]Choose your authentication strategy[/dim]\n")

    axis = _axis(FeatureAxis.AUTHENTICATION)
    options = _option_texts(axis, _packages_text)

    render_selection_table("Authentication Options", options)

    choice = click.prompt(
        "\nSelect authentication method",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default),
    )

    selected: str = list(options.keys())[choice - 1]
    return selected


def prompt_async_tasks_selection(settings: Any, default: Optional[str] = None) -> str:
    """
    Prompt for async task queue selection.

    Args:
        settings: FastkitConfig instance
        default: Option selected by Enter (default: the catalog default)

    Returns:
        Task queue type name
    """
    console.print("\n[bold cyan]⚡ Background Tasks Selection[/bold cyan]")
    console.print("[dim]Choose a task queue for background processing[/dim]\n")

    axis = _axis(FeatureAxis.ASYNC_TASKS)
    options = _option_texts(axis, _packages_text)

    render_selection_table("Task Queue Options", options)

    choice = click.prompt(
        "\nSelect task queue",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default),
    )

    selected: str = list(options.keys())[choice - 1]
    return selected


def prompt_caching_selection(settings: Any, default: Optional[str] = None) -> str:
    """
    Prompt for caching selection.

    Args:
        settings: FastkitConfig instance
        default: Option selected by Enter (default: the catalog default)

    Returns:
        Caching type name
    """
    console.print("\n[bold cyan]💾 Caching Selection[/bold cyan]")
    console.print("[dim]Add caching layer for better performance[/dim]\n")

    axis = _axis(FeatureAxis.CACHING)
    options = _option_texts(axis, _packages_text)

    render_selection_table("Caching Options", options)

    choice = click.prompt(
        "\nSelect caching",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default),
    )

    selected: str = list(options.keys())[choice - 1]
    return selected


def prompt_monitoring_selection(settings: Any, default: Optional[str] = None) -> str:
    """
    Prompt for monitoring/logging selection.

    Args:
        settings: FastkitConfig instance
        default: Option selected by Enter (default: the catalog default)

    Returns:
        Monitoring type name
    """
    console.print("\n[bold cyan]📊 Monitoring & Logging Selection[/bold cyan]")
    console.print("[dim]Add monitoring and logging capabilities[/dim]\n")

    axis = _axis(FeatureAxis.MONITORING)
    options = _option_texts(axis, _packages_text)

    render_selection_table("Monitoring Options", options)

    choice = click.prompt(
        "\nSelect monitoring",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default),
    )

    selected: str = list(options.keys())[choice - 1]
    return selected


def prompt_testing_selection(settings: Any, default: Optional[str] = None) -> str:
    """
    Prompt for testing framework selection.

    Args:
        settings: FastkitConfig instance
        default: Option selected by Enter (default: the catalog default)

    Returns:
        Testing type name
    """
    console.print("\n[bold cyan]🧪 Testing Framework Selection[/bold cyan]")
    console.print("[dim]Choose testing tools and coverage[/dim]\n")

    axis = _axis(FeatureAxis.TESTING)
    options = _option_texts(axis, _packages_text)

    render_selection_table("Testing Options", options)

    choice = click.prompt(
        "\nSelect testing framework",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default),
    )

    selected: str = list(options.keys())[choice - 1]
    return selected


def prompt_utilities_selection(
    settings: Any, preselected: Sequence[str] = ()
) -> List[str]:
    """
    Prompt for utilities selection (multi-select).

    Args:
        settings: FastkitConfig instance
        preselected: Utilities kept when Enter is pressed

    Returns:
        List of selected utility names
    """
    console.print("\n[bold cyan]🛠️  Additional Utilities[/bold cyan]")
    console.print(
        "[dim]Every project already includes CORS support (set "
        "BACKEND_CORS_ORIGINS in .env to allow browser origins) and paginated "
        "list endpoints.[/dim]"
    )
    console.print(
        "[dim]Select additional utilities (comma-separated numbers, e.g., 1,2)[/dim]\n"
    )

    # Built-in behaviour is described above rather than offered as a
    # choice; the catalog keeps the values so saved configs still load.
    offered = _axis(FeatureAxis.UTILITIES).offered
    options = [option.id for option in offered]
    descriptions = {
        option.id: (
            option.summary
            if option.summary is not None
            else f"({', '.join(option.packages)})"
        )
        for option in offered
    }

    for i, option in enumerate(options, 1):
        desc = descriptions.get(option, "")
        console.print(f"  [cyan]{i}[/cyan]. {escape(option)} {escape(desc)}")

    return _multi_select(options, preselected)


def prompt_logging_selection(settings: Any, default: Optional[str] = None) -> str:
    """
    Prompt for the application logging format.

    Args:
        settings: FastkitConfig instance
        default: Option selected by Enter (default: the catalog default)

    Returns:
        Logging style name
    """
    console.print("\n[bold cyan]🪵 Logging Format[/bold cyan]")
    console.print("[dim]Choose how the application emits its logs[/dim]\n")

    axis = _axis(FeatureAxis.LOGGING)
    options = _option_texts(axis, _packages_text)

    render_selection_table("Logging Options", options)

    choice = click.prompt(
        "\nSelect logging format",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default),
    )

    selected: str = list(options.keys())[choice - 1]
    return selected


def prompt_migrations_selection(
    settings: Any, database_type: str = "None", default: Optional[str] = None
) -> str:
    """
    Prompt for the schema migration tool.

    Alembic only has something to migrate on a relational database; the
    table recommends it for one and says it needs one otherwise. The
    default is ``default`` (the catalog default when None), never derived
    from the database: it is what the project gets without customising.

    Args:
        settings: FastkitConfig instance
        database_type: The database chosen earlier in the flow
        default: Option selected by Enter (default: the catalog default)

    Returns:
        Migration tool name
    """
    console.print("\n[bold cyan]🧬 Database Migrations[/bold cyan]")
    console.print("[dim]Version-control your database schema[/dim]\n")

    axis = _axis(FeatureAxis.MIGRATIONS)
    try:
        database = _axis(FeatureAxis.DATABASE).option(database_type)
    except KeyError:
        is_sql = False
    else:
        is_sql = "sql" in database.tags

    options: Dict[str, Union[str, Text]] = dict(_option_texts(axis, lambda option: ""))
    # The catalog text prints as it is; only the hint is styled.
    options[MigrationsChoice.ALEMBIC] = Text(
        str(options[MigrationsChoice.ALEMBIC])
    ).append(
        *(
            (" (recommended for SQL databases)", "bold green")
            if is_sql
            else (" (needs a relational database)", "yellow")
        )
    )

    render_selection_table("Migration Options", options)

    option_names = list(options.keys())

    choice = click.prompt(
        "\nSelect migration tool",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default),
    )

    selected: str = option_names[choice - 1]
    return selected


def prompt_tooling_selection(
    settings: Any, preselected: Sequence[str] = ()
) -> List[str]:
    """
    Prompt for developer tooling (multi-select).

    Args:
        settings: FastkitConfig instance
        preselected: Tools kept when Enter is pressed

    Returns:
        List of selected tooling names
    """
    console.print("\n[bold cyan]🧰 Developer Tooling[/bold cyan]")
    console.print(
        "[dim]Select tooling to generate (comma-separated numbers, e.g., 1,3)[/dim]\n"
    )

    offered = _axis(FeatureAxis.TOOLING).offered
    descriptions = {option.id: option.summary or "" for option in offered}

    options = [option.id for option in offered]
    for i, option in enumerate(options, 1):
        console.print(
            f"  [cyan]{i}[/cyan]. {escape(option)} "
            f"[dim]{escape(descriptions.get(option, ''))}[/dim]"
        )

    return _multi_select(options, preselected)


def prompt_deployment_options(default: Sequence[str] = ()) -> List[str]:
    """
    Prompt for deployment configuration.

    Args:
        default: Deployment values selected by Enter: ``docker-compose``
            among them selects docker-compose, else ``Docker`` selects
            Docker, else None

    Returns:
        List of deployment options
    """
    console.print("\n[bold cyan]🚀 Deployment Configuration[/bold cyan]")
    console.print("[dim]Select deployment options (comma-separated numbers)[/dim]\n")

    axis = _axis("deployment")
    options = list(axis.choice_ids)
    descriptions = _option_texts(axis, lambda option: "")

    for i, option in enumerate(options, 1):
        desc = descriptions.get(option, "")
        console.print(f"  [cyan]{i}[/cyan]. {escape(option)} - {escape(desc)}")

    if "docker-compose" in default:
        default_option: Optional[str] = "docker-compose"
    elif "Docker" in default:
        default_option = "Docker"
    else:
        default_option = None

    choice = click.prompt(
        "\nSelect deployment option",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=_default_index(axis, default_option),
    )

    selected = options[choice - 1]

    if selected == NONE_CHOICE:
        return []
    elif selected == "docker-compose":
        return ["Docker", "docker-compose"]
    else:
        return [selected]


def prompt_package_manager_selection(
    settings: Any, default: Optional[str] = None
) -> str:
    """
    Prompt for package manager selection.

    Args:
        settings: FastkitConfig instance
        default: Manager selected by Enter (default: the catalog default)

    Returns:
        Package manager name
    """
    console.print("\n[bold cyan]📦 Package Manager Selection[/bold cyan]")
    console.print("[dim]Choose your preferred package manager[/dim]\n")

    catalog = load_catalog()
    options = {manager.id: manager.description for manager in catalog.package_managers}

    render_selection_table("Package Managers", options)

    # Find default index
    default_idx = (
        list(options.keys()).index(default or catalog.defaults.package_manager) + 1
    )

    choice = click.prompt(
        "\nSelect package manager",
        type=click.IntRange(1, len(options)),
        value_proc=bounded(click.IntRange(1, len(options))),
        default=default_idx,
    )

    selected: str = list(options.keys())[choice - 1]
    return selected


def prompt_custom_packages() -> List[str]:
    """
    Prompt for custom package names (manual entry).

    Returns:
        List of custom package names
    """
    console.print("\n[bold cyan]➕ Additional Custom Packages[/bold cyan]")
    console.print(
        "[dim]Enter any additional packages (comma-separated) or press Enter to skip[/dim]\n"
    )

    packages_input = read_line("[cyan]Package names:[/cyan] ", console)

    if not packages_input:
        return []

    # Split by comma and clean
    packages = [pkg.strip() for pkg in packages_input.split(",") if pkg.strip()]

    return packages
