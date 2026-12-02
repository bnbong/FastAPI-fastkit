# --------------------------------------------------------------------------
# Interactive prompt definitions for FastAPI-fastkit CLI
#
# Provides user-facing prompts for:
# - Basic project information
# - Template selection
# - Database selection
# - Authentication method
# - Additional features
# - Testing configuration
# - Deployment options
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import Any, Dict, List, Optional, cast

import click

from fastapi_fastkit.backend.project_builder.config_generator import SQL_DATABASES
from fastapi_fastkit.backend.project_builder.config_schema import combination_errors
from fastapi_fastkit.core.settings import (
    NONE_CHOICE,
    FeatureAxis,
    LoggingChoice,
    MigrationsChoice,
    ToolingChoice,
    UtilityChoice,
)
from fastapi_fastkit.utils.main import console, print_error

from .selectors import BUILT_IN_UTILITIES, render_selection_table
from .validators import validate_email_format, validate_project_name


def prompt_basic_info() -> Dict[str, str]:
    """
    Prompt for basic project information.

    Returns:
        Dictionary with project_name, author, author_email, description
    """
    console.print("\n[bold cyan]📝 Project Information[/bold cyan]")
    console.print(
        "[dim]Let's start with some basic information about your project[/dim]\n"
    )

    # Project name
    while True:
        project_name = click.prompt("Project name", type=str)
        is_valid, error = validate_project_name(project_name)
        if is_valid:
            break
        print_error(error or "Invalid project name")

    # Author
    author = click.prompt("Author name", type=str)

    # Email
    while True:
        author_email = click.prompt("Author email", type=str)
        if validate_email_format(author_email):
            break
        print_error("Invalid email format. Please enter a valid email address.")

    # Description
    description = click.prompt("Project description", type=str)

    return {
        "project_name": project_name,
        "author": author,
        "author_email": author_email,
        "description": description,
    }


def prompt_architecture_preset(settings: Any) -> str:
    """
    Prompt for the project's architecture preset.

    Run early in the interactive flow so downstream prompts (and later,
    preset-specific scaffolding) can branch on the user's choice. Returns
    the canonical preset id (one of the keys in
    ``settings.ARCHITECTURE_PRESETS``).

    The recommended default (``settings.DEFAULT_ARCHITECTURE_PRESET``) is
    annotated as such in the rendered table so users can spot it at a glance
    and accept it with a single Enter press.

    Args:
        settings: FastkitConfig instance

    Returns:
        Preset id, e.g. ``"domain-starter"``.
    """
    console.print("\n[bold cyan]🧱 Architecture Preset[/bold cyan]")
    console.print("[dim]Pick how the project's code is laid out.[/dim]\n")

    presets: Dict[str, str] = settings.ARCHITECTURE_PRESETS
    default_id: str = settings.DEFAULT_ARCHITECTURE_PRESET
    # Derive a display-only mapping so the recommended default is visibly
    # annotated without mutating the canonical catalog in settings.
    display_options: Dict[str, str] = {
        preset_id: (
            f"{description} [bold green](recommended default)[/bold green]"
            if preset_id == default_id
            else description
        )
        for preset_id, description in presets.items()
    }
    render_selection_table("Architecture Presets", display_options)

    preset_ids: List[str] = list(presets.keys())
    default_idx = preset_ids.index(default_id) + 1

    choice = click.prompt(
        f"\nSelect architecture preset (default: {default_id})",
        type=click.IntRange(1, len(preset_ids)),
        default=default_idx,
    )

    result: str = preset_ids[choice - 1]
    return result


def prompt_template_selection(settings: Any) -> Optional[str]:
    """
    Prompt for base template selection.

    Args:
        settings: FastkitConfig instance

    Returns:
        Template name or None for empty project
    """
    import os

    console.print("\n[bold cyan]📦 Base Template Selection[/bold cyan]")
    console.print("[dim]Choose a base template or start from scratch[/dim]\n")

    template_dir = settings.FASTKIT_TEMPLATE_ROOT
    excluded_dirs = ["__pycache__", "modules", "fastapi-empty"]

    templates = [
        d
        for d in os.listdir(template_dir)
        if os.path.isdir(os.path.join(template_dir, d)) and d not in excluded_dirs
    ]

    # Add "Empty Project" option
    options = {"Empty Project": "Start with minimal FastAPI setup"}

    # Add available templates
    for template in templates:
        readme_path = os.path.join(template_dir, template, "README.md-tpl")
        description = "No description"
        if os.path.exists(readme_path):
            # Template READMEs are UTF-8; the locale codec (cp949, cp1252,
            # ASCII) must never be able to crash template selection.
            with open(readme_path, "r", encoding="utf-8", errors="replace") as f:
                first_line = f.readline().strip()
                if first_line.startswith("# "):
                    description = first_line[2:]
        options[template] = description

    render_selection_table("Available Templates", options)

    choice = click.prompt(
        "\nSelect template",
        type=click.IntRange(1, len(options)),
        default=1,
    )

    template_keys: List[str] = list(options.keys())
    selected_key: str = template_keys[choice - 1]

    return selected_key if selected_key != "Empty Project" else None


def prompt_database_selection(settings: Any) -> Dict[str, Any]:
    """
    Prompt for database selection.

    Args:
        settings: FastkitConfig instance

    Returns:
        Dictionary with type and packages
    """
    console.print("\n[bold cyan]🗄️  Database Selection[/bold cyan]")
    console.print("[dim]Choose your database backend[/dim]\n")

    db_catalog = settings.PACKAGE_CATALOG["database"]
    options = {
        name: f"Packages: {', '.join(pkgs) if pkgs else 'None'}"
        for name, pkgs in db_catalog.items()
    }

    render_selection_table("Database Options", options)

    choice = click.prompt(
        "\nSelect database",
        type=click.IntRange(1, len(options)),
        default=len(options),  # Default to "None"
    )

    selected_type = list(options.keys())[choice - 1]

    return {
        "type": selected_type,
        "packages": db_catalog[selected_type],
    }


def prompt_authentication_selection(settings: Any) -> str:
    """
    Prompt for authentication method.

    Args:
        settings: FastkitConfig instance

    Returns:
        Authentication type name
    """
    console.print("\n[bold cyan]🔐 Authentication Selection[/bold cyan]")
    console.print("[dim]Choose your authentication strategy[/dim]\n")

    auth_catalog = settings.PACKAGE_CATALOG["authentication"]
    options = {}

    for name, pkgs in auth_catalog.items():
        if name == "None":
            options[name] = "No authentication"
        elif name == "JWT":
            options[name] = "OAuth2 password flow with JWT (recommended for APIs)"
        elif name == "OAuth2":
            options[name] = "OAuth2 with authlib"
        elif name == "FastAPI-Users":
            options[name] = "Complete user management (JWT; SQL databases only)"
        elif name == "Session-based":
            options[name] = "Traditional session-based authentication"
        else:
            options[name] = f"Packages: {', '.join(pkgs)}"

    render_selection_table("Authentication Options", options)

    choice = click.prompt(
        "\nSelect authentication method",
        type=click.IntRange(1, len(options)),
        default=len(options),  # Default to "None"
    )

    return cast(str, list(options.keys())[choice - 1])


def prompt_async_tasks_selection(settings: Any) -> str:
    """
    Prompt for async task queue selection.

    Args:
        settings: FastkitConfig instance

    Returns:
        Task queue type name
    """
    console.print("\n[bold cyan]⚡ Background Tasks Selection[/bold cyan]")
    console.print("[dim]Choose a task queue for background processing[/dim]\n")

    task_catalog = settings.PACKAGE_CATALOG["async_tasks"]
    options = {
        name: f"Packages: {', '.join(pkgs) if pkgs else 'None'}"
        for name, pkgs in task_catalog.items()
    }

    render_selection_table("Task Queue Options", options)

    choice = click.prompt(
        "\nSelect task queue",
        type=click.IntRange(1, len(options)),
        default=len(options),  # Default to "None"
    )

    return cast(str, list(options.keys())[choice - 1])


def prompt_caching_selection(settings: Any) -> str:
    """
    Prompt for caching selection.

    Args:
        settings: FastkitConfig instance

    Returns:
        Caching type name
    """
    console.print("\n[bold cyan]💾 Caching Selection[/bold cyan]")
    console.print("[dim]Add caching layer for better performance[/dim]\n")

    cache_catalog = settings.PACKAGE_CATALOG["caching"]
    options = {
        name: f"Packages: {', '.join(pkgs) if pkgs else 'None'}"
        for name, pkgs in cache_catalog.items()
    }

    render_selection_table("Caching Options", options)

    choice = click.prompt(
        "\nSelect caching",
        type=click.IntRange(1, len(options)),
        default=len(options),  # Default to "None"
    )

    return cast(str, list(options.keys())[choice - 1])


def prompt_monitoring_selection(settings: Any) -> str:
    """
    Prompt for monitoring/logging selection.

    Args:
        settings: FastkitConfig instance

    Returns:
        Monitoring type name
    """
    console.print("\n[bold cyan]📊 Monitoring & Logging Selection[/bold cyan]")
    console.print("[dim]Add monitoring and logging capabilities[/dim]\n")

    monitoring_catalog = settings.PACKAGE_CATALOG["monitoring"]
    options = {}

    for name, pkgs in monitoring_catalog.items():
        if name == "None":
            options[name] = "No additional monitoring"
        elif name == "Loguru":
            options[name] = "Enhanced logging with Loguru"
        elif name == "OpenTelemetry":
            options[name] = "Distributed tracing and metrics"
        elif name == "Prometheus":
            options[name] = "Prometheus metrics instrumentation"
        else:
            options[name] = f"Packages: {', '.join(pkgs)}"

    render_selection_table("Monitoring Options", options)

    choice = click.prompt(
        "\nSelect monitoring",
        type=click.IntRange(1, len(options)),
        default=len(options),  # Default to "None"
    )

    return cast(str, list(options.keys())[choice - 1])


def prompt_testing_selection(settings: Any) -> str:
    """
    Prompt for testing framework selection.

    Args:
        settings: FastkitConfig instance

    Returns:
        Testing type name
    """
    console.print("\n[bold cyan]🧪 Testing Framework Selection[/bold cyan]")
    console.print("[dim]Choose testing tools and coverage[/dim]\n")

    testing_catalog = settings.PACKAGE_CATALOG["testing"]
    options = {}

    for name, pkgs in testing_catalog.items():
        if name == "None":
            options[name] = "No testing framework"
        elif name == "Basic":
            options[name] = "pytest + httpx for API testing"
        elif name == "Coverage":
            options[name] = "Basic + code coverage"
        elif name == "Advanced":
            options[name] = "Coverage + faker + factory-boy for fixtures"
        else:
            options[name] = f"Packages: {', '.join(pkgs)}"

    render_selection_table("Testing Options", options)

    choice = click.prompt(
        "\nSelect testing framework",
        type=click.IntRange(1, len(options)),
        default=2,  # Default to "Basic"
    )

    return cast(str, list(options.keys())[choice - 1])


def prompt_utilities_selection(settings: Any) -> List[str]:
    """
    Prompt for utilities selection (multi-select).

    Args:
        settings: FastkitConfig instance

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

    utilities_catalog = settings.PACKAGE_CATALOG["utilities"]
    options = []
    descriptions = {}

    for name, pkgs in utilities_catalog.items():
        # Built-in behaviour is described above rather than offered as a
        # choice; the catalog keeps the values so saved configs still load.
        if name in BUILT_IN_UTILITIES or name == NONE_CHOICE:
            continue
        options.append(name)
        if name == UtilityChoice.RATE_LIMITING:
            descriptions[name] = "Per-client API rate limits (limits)"
        elif name == UtilityChoice.WEBSOCKET:
            descriptions[name] = "Example WebSocket endpoint (websockets)"
        else:
            descriptions[name] = f"({', '.join(pkgs)})"

    for i, option in enumerate(options, 1):
        desc = descriptions.get(option, "")
        console.print(f"  [cyan]{i}[/cyan]. {option} {desc}")

    selected_input = console.input(
        "\n[cyan]Your choice (or press Enter to skip):[/cyan] "
    ).strip()

    if not selected_input:
        return []

    try:
        indices = [int(x.strip()) for x in selected_input.split(",") if x.strip()]
        selected = [options[idx - 1] for idx in indices if 1 <= idx <= len(options)]
        return selected
    except (ValueError, IndexError):
        console.print("[yellow]Invalid selection. Skipping utilities.[/yellow]")
        return []


def prompt_logging_selection(settings: Any) -> str:
    """
    Prompt for the application logging format.

    Args:
        settings: FastkitConfig instance

    Returns:
        Logging style name
    """
    console.print("\n[bold cyan]🪵 Logging Format[/bold cyan]")
    console.print("[dim]Choose how the application emits its logs[/dim]\n")

    logging_catalog = settings.PACKAGE_CATALOG[FeatureAxis.LOGGING]
    descriptions = {
        LoggingChoice.STRUCTURED: (
            "JSON logs + X-Request-ID correlation middleware (stdlib only)"
        ),
        LoggingChoice.NONE: "Uvicorn's default plain-text logging",
    }
    options = {
        name: descriptions.get(name, f"Packages: {', '.join(pkgs) or 'None'}")
        for name, pkgs in logging_catalog.items()
    }

    render_selection_table("Logging Options", options)

    choice = click.prompt(
        "\nSelect logging format",
        type=click.IntRange(1, len(options)),
        default=len(options),  # Default to "None"
    )

    return cast(str, list(options.keys())[choice - 1])


def prompt_migrations_selection(settings: Any, database_type: str = "None") -> str:
    """
    Prompt for the schema migration tool.

    Alembic only has something to migrate on a relational database, so it is
    pre-selected as the default when the user picked one and the prompt
    defaults to ``None`` otherwise.

    Args:
        settings: FastkitConfig instance
        database_type: The database chosen earlier in the flow

    Returns:
        Migration tool name
    """
    console.print("\n[bold cyan]🧬 Database Migrations[/bold cyan]")
    console.print("[dim]Version-control your database schema[/dim]\n")

    migrations_catalog = settings.PACKAGE_CATALOG[FeatureAxis.MIGRATIONS]
    is_sql = database_type in SQL_DATABASES

    descriptions = {
        MigrationsChoice.ALEMBIC: (
            "alembic.ini + async alembic/env.py + scripts/migrate.sh"
            + (
                " [bold green](recommended for SQL databases)[/bold green]"
                if is_sql
                else " [yellow](needs a relational database)[/yellow]"
            )
        ),
        MigrationsChoice.NONE: "No migration tooling",
    }
    options = {name: descriptions.get(name, "") for name in migrations_catalog}

    render_selection_table("Migration Options", options)

    option_names = list(options.keys())
    default_idx = (
        option_names.index(MigrationsChoice.ALEMBIC) + 1 if is_sql else len(options)
    )

    choice = click.prompt(
        "\nSelect migration tool",
        type=click.IntRange(1, len(options)),
        default=default_idx,
    )

    return cast(str, option_names[choice - 1])


def prompt_tooling_selection(settings: Any) -> List[str]:
    """
    Prompt for developer tooling (multi-select).

    Args:
        settings: FastkitConfig instance

    Returns:
        List of selected tooling names
    """
    console.print("\n[bold cyan]🧰 Developer Tooling[/bold cyan]")
    console.print(
        "[dim]Select tooling to generate (comma-separated numbers, e.g., 1,3)[/dim]\n"
    )

    tooling_catalog = settings.PACKAGE_CATALOG[FeatureAxis.TOOLING]
    descriptions = {
        ToolingChoice.RUFF: "ruff + ruff-format config in pyproject.toml (replaces black/isort)",
        ToolingChoice.PRE_COMMIT: ".pre-commit-config.yaml",
        ToolingChoice.GITHUB_ACTIONS: ".github/workflows/test.yml (Python 3.12)",
        ToolingChoice.DEVCONTAINER: ".devcontainer/devcontainer.json",
        ToolingChoice.MAKEFILE: "Makefile with install/test/lint/format/run",
    }

    options = [name for name in tooling_catalog if name != NONE_CHOICE]
    for i, option in enumerate(options, 1):
        console.print(
            f"  [cyan]{i}[/cyan]. {option} [dim]{descriptions.get(option, '')}[/dim]"
        )

    selected_input = console.input(
        "\n[cyan]Your choice (or press Enter to skip):[/cyan] "
    ).strip()

    if not selected_input:
        return []

    try:
        indices = [int(x.strip()) for x in selected_input.split(",") if x.strip()]
        return [options[idx - 1] for idx in indices if 1 <= idx <= len(options)]
    except (ValueError, IndexError):
        console.print("[yellow]Invalid selection. Skipping tooling.[/yellow]")
        return []


def prompt_deployment_options() -> List[str]:
    """
    Prompt for deployment configuration.

    Returns:
        List of deployment options
    """
    console.print("\n[bold cyan]🚀 Deployment Configuration[/bold cyan]")
    console.print("[dim]Select deployment options (comma-separated numbers)[/dim]\n")

    options = [
        "Docker",
        "docker-compose",
        "None",
    ]

    descriptions = {
        "Docker": "Generate Dockerfile",
        "docker-compose": "Generate docker-compose.yml (includes Docker)",
        "None": "No deployment configuration",
    }

    for i, option in enumerate(options, 1):
        desc = descriptions.get(option, "")
        console.print(f"  [cyan]{i}[/cyan]. {option} - {desc}")

    choice = click.prompt(
        "\nSelect deployment option",
        type=click.IntRange(1, len(options)),
        default=3,  # Default to "None"
    )

    selected = options[choice - 1]

    if selected == "None":
        return []
    elif selected == "docker-compose":
        return ["Docker", "docker-compose"]
    else:
        return [selected]


def prompt_package_manager_selection(settings: Any) -> str:
    """
    Prompt for package manager selection.

    Args:
        settings: FastkitConfig instance

    Returns:
        Package manager name
    """
    console.print("\n[bold cyan]📦 Package Manager Selection[/bold cyan]")
    console.print("[dim]Choose your preferred package manager[/dim]\n")

    options = {}
    for manager, config in settings.PACKAGE_MANAGER_CONFIG.items():
        options[manager] = config["description"]

    render_selection_table("Package Managers", options)

    # Find default index
    default_idx = list(options.keys()).index(settings.DEFAULT_PACKAGE_MANAGER) + 1

    choice = click.prompt(
        "\nSelect package manager",
        type=click.IntRange(1, len(options)),
        default=default_idx,
    )

    return cast(str, list(options.keys())[choice - 1])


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

    packages_input = console.input("[cyan]Package names:[/cyan] ").strip()

    if not packages_input:
        return []

    # Split by comma and clean
    packages = [pkg.strip() for pkg in packages_input.split(",") if pkg.strip()]

    return packages


def prompt_additional_features(settings: Any) -> Dict[str, Any]:
    """
    Prompt for all additional features in sequence.

    This is a convenience function that calls all feature prompts.

    Args:
        settings: FastkitConfig instance

    Returns:
        Dictionary with all feature selections
    """
    features: Dict[str, Any] = {}

    # Database
    features["database"] = prompt_database_selection(settings)

    # Authentication — FastAPI-Users is generated on a SQL database only.
    database_type = features["database"].get("type", NONE_CHOICE)
    while True:
        features["authentication"] = prompt_authentication_selection(settings)
        errors = combination_errors(features)
        if not errors:
            break
        for error in errors:
            print_error(error)

    # Async tasks
    features["async_tasks"] = prompt_async_tasks_selection(settings)

    # Caching
    features["caching"] = prompt_caching_selection(settings)

    # Monitoring
    features["monitoring"] = prompt_monitoring_selection(settings)

    # Logging format
    features["logging"] = prompt_logging_selection(settings)

    # Testing
    features["testing"] = prompt_testing_selection(settings)

    # Migrations — the database choice decides the recommended default.
    features["migrations"] = prompt_migrations_selection(settings, database_type)

    # Utilities
    features["utilities"] = prompt_utilities_selection(settings)

    # Developer tooling
    features["tooling"] = prompt_tooling_selection(settings)

    # Deployment
    features["deployment"] = prompt_deployment_options()

    # Package manager
    features["package_manager"] = prompt_package_manager_selection(settings)

    # Custom packages
    features["custom_packages"] = prompt_custom_packages()

    return features
