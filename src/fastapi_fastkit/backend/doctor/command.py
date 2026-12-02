# --------------------------------------------------------------------------
# The ``fastkit doctor`` command flow, kept apart from Click option parsing.
#
# check -> report -> (with --fix) plan -> show diffs -> confirm -> apply
# -> check again. Exit status: 0 no problem remains, 1 problems remain,
# 2 doctor could not run (not a fastkit project, unreadable project, a
# check crashed, or --fix refused to ask for confirmation without a
# terminal).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

import click
from rich.console import Console
from rich.text import Text

from fastapi_fastkit.utils.main import console as default_console
from fastapi_fastkit.utils.main import (
    print_error,
    print_info,
    print_success,
    print_warning,
)
from fastapi_fastkit.utils.platform import stdin_is_interactive

from .context import DoctorError, ProjectContext
from .render import (
    error_to_json,
    render_edits,
    render_findings,
    render_report,
    report_to_json,
)
from .runner import DoctorReport, apply_edits, run_checks

EXIT_OK = 0
EXIT_PROBLEMS = 1
EXIT_CANNOT_RUN = 2


@dataclass
class DoctorOptions:
    """Inputs of one ``fastkit doctor`` run."""

    path: str = "."
    fix: bool = False
    dry_run: bool = False
    assume_yes: bool = False
    output_format: str = "text"
    force: bool = False
    template_root: Optional[str] = None


def _summary(report: DoctorReport, console: Console) -> None:
    if report.unreadable:
        print_warning(
            f"{len(report.unreadable)} file(s) could not be read or parsed: "
            + ", ".join(report.unreadable)
            + ". Checks that need them report status error.",
            console=console,
        )
    if report.problem_count == 0:
        if report.errors:
            print_warning(
                f"{len(report.errors)} check(s) could not run; see the table above.",
                console=console,
            )
        else:
            print_success("No problems found.", console=console)
        return
    counts = report.count_by_severity()
    breakdown = ", ".join(f"{n} {name}" for name, n in counts.items() if n)
    fixable = sum(len(r.findings) for r in report.results if r.fixable)
    message = f"{report.problem_count} problem(s) found ({breakdown})."
    if fixable:
        message += (
            f" {fixable} can be fixed automatically: run `fastkit doctor --fix` "
            "to review and apply the changes."
        )
    print_warning(message, console=console)


def run_doctor(
    options: DoctorOptions,
    console: Optional[Console] = None,
    echo: Callable[[str], Any] = click.echo,
    confirm: Callable[..., bool] = click.confirm,
) -> int:
    """
    Run ``fastkit doctor`` and return its exit status.

    :param options: Command options
    :param console: Rich console for text output (the shared fastkit
        console by default)
    :param echo: Writes the JSON document to stdout
    :param confirm: Asks the ``--fix`` confirmation question
    :return: 0, 1 or 2 (see the module header)
    """
    out = console or default_console
    as_json = options.output_format == "json"
    fix = options.fix or options.dry_run

    def emit(document: Dict[str, Any]) -> None:
        echo(json.dumps(document, indent=2))

    def fail(message: str) -> int:
        if as_json:
            emit(error_to_json(message))
        else:
            print_error(message, console=out)
        return EXIT_CANNOT_RUN

    if as_json and fix and not options.dry_run and not options.assume_yes:
        return fail(
            "--fix with --format json cannot ask for confirmation: add --yes to "
            "apply the fixes, or --dry-run to only list them."
        )

    try:
        ctx = ProjectContext.load(
            options.path, template_root=options.template_root, force=options.force
        )
    except DoctorError as e:
        return fail(str(e))

    report = run_checks(ctx)
    edits = report.edits

    if not as_json:
        render_report(report, out)

    if not fix:
        if as_json:
            emit(report_to_json(report))
        else:
            _summary(report, out)
        return report.exit_code

    if not edits:
        if as_json:
            emit(report_to_json(report, planned=[], dry_run=options.dry_run))
        else:
            if report.problem_count:
                print_info(
                    "None of the problems can be fixed automatically; follow "
                    "the 'How to fix' steps above.",
                    console=out,
                )
            _summary(report, out)
        return report.exit_code

    if not as_json:
        out.print()
        out.rule(Text("Planned changes", style="bold"), align="left")
        render_edits(edits, out)
        out.print()

    if options.dry_run:
        if as_json:
            emit(report_to_json(report, planned=edits, dry_run=True))
        else:
            print_info(
                f"Dry run: {len(edits)} file change(s) shown, nothing was written.",
                console=out,
            )
        return report.exit_code

    if not options.assume_yes:
        if not stdin_is_interactive():
            print_error(
                "Refusing to change files without confirmation: there is no "
                "terminal to ask. Re-run with --yes to apply the changes shown "
                "above, or with --dry-run to only show them.",
                console=out,
            )
            return EXIT_CANNOT_RUN
        if not confirm(f"Apply these {len(edits)} file change(s)?", default=False):
            print_warning("No changes were made.", console=out)
            return report.exit_code

    outcome = apply_edits(ctx, edits)
    after = run_checks(
        ProjectContext(
            ctx.root,
            ctx.metadata if ctx.has_metadata else None,
            ctx.template_root,
        )
    )

    if as_json:
        emit(report_to_json(after, planned=edits, applied=outcome))
        return after.exit_code

    for path in outcome.applied:
        out.print(Text(f"updated {path}", style="green"))
    for path, reason in outcome.failed:
        print_error(f"Could not update {path}: {reason}", console=out)
    out.print()
    out.rule(Text("After the fixes", style="bold"), align="left")
    render_findings(after, out)
    _summary(after, out)
    return after.exit_code


__all__ = [
    "DoctorOptions",
    "EXIT_CANNOT_RUN",
    "EXIT_OK",
    "EXIT_PROBLEMS",
    "run_doctor",
]
