# --------------------------------------------------------------------------
# The "Project summary" table ``fastkit init`` prints before it creates a
# project, with or without a terminal.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from dataclasses import dataclass
from typing import List, Mapping, Optional, Sequence, Tuple, Union

from rich.table import Table
from rich.text import Text

from fastapi_fastkit.catalog import Level, load_catalog
from fastapi_fastkit.core.settings import NONE_CHOICE
from fastapi_fastkit.utils.main import console

#: One axis selection: a choice id, or a tuple of ids for multi-select axes.
SummaryValue = Union[str, Sequence[str]]

#: The Features row of a project created in template mode.
TEMPLATE_MODE_FEATURES = "None added: the template's own code and tests"


@dataclass(frozen=True)
class ProjectSummary:
    """What ``init`` is about to create, in the words the summary shows."""

    project_name: str
    template: str
    #: Absolute target directory.
    location: str
    package_manager: str
    with_venv: bool = True
    with_install: bool = True
    #: The chosen level (level path only).
    level: Optional[Level] = None
    #: Catalog description of a template chosen with ``--template``.
    template_description: Optional[str] = None
    #: Database row (levels that ask for a database only).
    database: Optional[str] = None
    #: Effective selection in features mode; None in template mode.
    features: Optional[Mapping[str, SummaryValue]] = None
    extra_packages: Sequence[str] = ()
    #: Runtime dependencies of a template chosen with ``--template``.
    dependencies: Optional[Sequence[str]] = None
    author: str = ""
    author_email: str = ""
    #: Whether the author name or email came from ``git config``.
    identity_from_git: bool = False
    #: Why the package manager is not the one asked for (``uv is not
    #: installed``), or "".
    package_manager_note: str = ""
    #: Rule notes, printed below the table.
    notes: Sequence[str] = ()


def _values(value: Optional[SummaryValue]) -> Tuple[str, ...]:
    """The selected ids of an axis value, without the none option."""
    if value is None:
        return ()
    if isinstance(value, str):
        return () if value == NONE_CHOICE or not value else (value,)
    return tuple(item for item in value if item and item != NONE_CHOICE)


def features_text(features: Optional[Mapping[str, SummaryValue]]) -> str:
    """
    The Features row.

    :param features: Effective selection (features mode), or None (template
        mode)
    :return: ``Label: value; Label: a, b`` over every axis except the
        database (deployment included) with a selection, in catalog order;
        the template-mode text for None
    """
    if features is None:
        return TEMPLATE_MODE_FEATURES
    parts = []
    for axis in load_catalog().axes:
        if axis.id == "database":
            continue
        selected = _values(features.get(axis.id))
        if selected:
            parts.append(f"{axis.label}: {', '.join(selected)}")
    return "; ".join(parts)


def author_text(author: str, author_email: str, from_git: bool = False) -> str:
    """``Name <email>``, ``Name``, ``<email>`` or ``(not set)``."""
    if author and author_email:
        text = f"{author} <{author_email}>"
    elif author:
        text = author
    elif author_email:
        text = f"<{author_email}>"
    else:
        return "(not set)"
    return f"{text} (from git config)" if from_git else text


def environment_text(with_venv: bool, with_install: bool) -> str:
    """The Environment row for ``--no-venv`` / ``--no-install``."""
    if not with_venv:
        return "none (--no-venv)"
    if not with_install:
        return ".venv without dependencies (--no-install)"
    return ".venv with dependencies installed"


def summary_rows(summary: ProjectSummary) -> List[Tuple[str, str]]:
    """The ``(Setting, Value)`` rows of the summary, in display order."""
    rows: List[Tuple[str, str]] = [("Project name", summary.project_name)]
    if summary.level is not None:
        rows.append(("Level", f"{summary.level.id}: {summary.level.description}"))
    template = summary.template
    if summary.template_description:
        template += f" ({summary.template_description})"
    rows.append(("Template", template))
    if summary.database is not None:
        rows.append(("Database", summary.database))
    if summary.level is not None or summary.features is not None:
        # A template copied as it is (--template) has no feature selection
        # to describe; its Dependencies row says what it contains.
        rows.append(("Features", features_text(summary.features)))
    if summary.extra_packages:
        rows.append(("Extra packages", ", ".join(summary.extra_packages)))
    if summary.dependencies is not None:
        rows.append(("Dependencies", ", ".join(summary.dependencies)))
    rows.append(
        (
            "Author",
            author_text(
                summary.author, summary.author_email, summary.identity_from_git
            ),
        )
    )
    manager = summary.package_manager
    if summary.package_manager_note:
        manager += f" ({summary.package_manager_note})"
    rows.append(("Package manager", manager))
    rows.append(("Location", summary.location))
    rows.append(
        ("Environment", environment_text(summary.with_venv, summary.with_install))
    )
    return rows


def render_project_summary(summary: ProjectSummary) -> None:
    """Print the summary table and the rule notes below it."""
    table = Table(
        title="Project summary", show_header=True, header_style="bold magenta"
    )
    table.add_column("Setting", style="cyan", no_wrap=True)
    # fold, not ellipsis: the Location path must stay readable in full.
    table.add_column("Value", style="green", overflow="fold")
    # Text, not markup: names, descriptions, paths and requirements such as
    # ``uvicorn[standard]`` print as they are.
    for setting, value in summary_rows(summary):
        table.add_row(Text(setting), Text(value))
    console.print()
    console.print(table)
    for note in summary.notes:
        console.print(Text(f"Note: {note}", style="dim"))
