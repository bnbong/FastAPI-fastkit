# --------------------------------------------------------------------------
# The "Next steps" panel ``fastkit init`` and ``fastkit startdemo`` print
# after a project was created.
#
# The steps come from ``fastapi_fastkit.generation.guide`` as data; this
# module only draws them. Step text is catalog text and is printed as it
# is, never parsed as Rich markup.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import TYPE_CHECKING, Optional, Sequence

from rich.console import Console, Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from fastapi_fastkit.catalog import Catalog, load_catalog
from fastapi_fastkit.utils.main import console as default_console

if TYPE_CHECKING:
    # Type-only: importing the generation package here would import the
    # pipeline, which imports backend.main, which imports this package.
    from fastapi_fastkit.generation.guide import Command, Step

#: Spaces between a step's text column and its commands.
COMMAND_INDENT = "  "


def command_line(command: "Command", windows: bool) -> str:
    """The line of ``command`` for the current OS."""
    if windows and command.windows is not None:
        return command.windows
    return command.text


def _step_body(step: "Step", windows: bool) -> Group:
    lines = [Text(step.text)]
    lines.extend(
        Text(f"{COMMAND_INDENT}{command_line(command, windows)}", style="cyan")
        for command in step.commands
    )
    return Group(*lines)


def next_steps_panel(
    steps: Sequence["Step"],
    *,
    windows: bool = False,
    readme: bool = True,
    catalog: Optional[Catalog] = None,
) -> Panel:
    """
    The panel for ``steps``: numbered items, each with its commands below it.

    :param steps: :func:`fastapi_fastkit.generation.guide.next_steps` output
    :param windows: Show the Windows line of commands that have one
    :param readme: End with the line that points to README.md
    :param catalog: Text source for the title and that line; defaults to
        the English catalog
    """
    guide = (catalog or load_catalog()).guide
    # A grid keeps wrapped text aligned under the step's first word.
    grid = Table.grid(padding=(0, 1, 0, 0))
    grid.add_column(no_wrap=True)
    grid.add_column()
    for number, step in enumerate(steps, start=1):
        grid.add_row(Text(f"{number}."), _step_body(step, windows))
    body: list[RenderableType] = [grid]
    if readme:
        body.append(Text(guide["same_in_readme"], style="dim"))
    return Panel(
        Group(*body),
        title=Text(guide["next_steps"]),
        border_style="green",
        expand=False,
    )


def render_next_steps(
    steps: Sequence["Step"],
    *,
    windows: bool = False,
    readme: bool = True,
    catalog: Optional[Catalog] = None,
    console: Optional[Console] = None,
) -> None:
    """
    Print the "Next steps" panel (see :func:`next_steps_panel`); nothing
    when there are no steps.

    :param console: Where to print; defaults to fastkit's console
    """
    if not steps:
        return
    (console or default_console).print(
        next_steps_panel(steps, windows=windows, readme=readme, catalog=catalog)
    )


__all__ = ["command_line", "next_steps_panel", "render_next_steps"]
