# --------------------------------------------------------------------------
# Output of ``fastkit doctor``: Rich text for people, JSON for CI.
#
# Every user-controlled string is printed as a ``Text`` object, never as
# Rich markup, so paths and snippets such as ``[tool.fastapi-fastkit]`` or
# ``allow_origins=["*"]`` print verbatim. Check ids never wrap: on a narrow
# console the description columns wrap instead.
#
# JSON document (``schema_version`` 1)::
#
#     {
#       "schema_version": 1,
#       "fastkit_version": "2.0.0",
#       "project": {"path", "template", "preset", "generated_with",
#                   "app_module", "has_metadata"},
#       "summary": {"problems", "fixable", "by_severity": {"high", "medium",
#                   "low"}, "checks": {"ok", "problem", "skipped", "error"}},
#       "checks": [{"id", "title", "severity", "status", "fixable", "note"}],
#       "findings": [{"check", "severity", "title", "message", "files",
#                     "fixable", "remediation"}],
#       "fix": null | {"dry_run", "planned": [{"path", "check", "summary",
#                      "new_file", "diff"}], "applied": [path],
#                      "failed": [{"path", "reason"}]},
#       "unreadable": [{"path", "reason"}],
#       "exit_code": 0 | 1 | 2
#     }
#
# ``unreadable`` lists project files that exist but could not be read or
# parsed; the checks that needed them have status ``error``.
#
# When doctor cannot run, the document is
# ``{"schema_version": 1, "fastkit_version": ..., "error": "...",
# "exit_code": 2}``.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import Any, Dict, List, Optional, Sequence

from rich.console import Console
from rich.padding import Padding
from rich.table import Table
from rich.text import Text

from fastapi_fastkit import __version__

from .model import CheckStatus, PlannedEdit, Severity
from .runner import ApplyResult, DoctorReport, edit_diff

JSON_SCHEMA_VERSION = 1

_SEVERITY_STYLE = {
    Severity.HIGH: "bold red",
    Severity.MEDIUM: "bold yellow",
    Severity.LOW: "bold cyan",
}

_STATUS_STYLE = {
    CheckStatus.OK: "green",
    CheckStatus.PROBLEM: "bold red",
    CheckStatus.SKIPPED: "dim",
    CheckStatus.ERROR: "bold magenta",
}

#: Details of an ``ok`` row for a check that declares no ``passed`` text.
_PASSED_FALLBACK = "No problem found"


# ----------------------------------------------------------------------
# Text
# ----------------------------------------------------------------------


def render_header(report: DoctorReport, console: Console) -> None:
    """Title, project path and what generated the project.

    The absolute path gets a line of its own and folds at the console edge
    instead of being truncated or pushing the title around, so a long path
    on a narrow console stays readable and complete.
    """
    ctx = report.ctx
    console.print(Text("fastkit doctor", style="bold"))
    console.print(
        Padding(
            Text(ctx.root, overflow="fold", no_wrap=False), (0, 0, 0, 2), expand=False
        ),
        soft_wrap=False,
    )
    details = []
    if ctx.template:
        details.append(f"template {ctx.template}")
    preset = ctx.metadata.get("preset")
    if isinstance(preset, str) and preset:
        details.append(f"preset {preset}")
    version = ctx.metadata.get("version")
    if isinstance(version, str) and version:
        details.append(f"generated with fastkit {version}")
    if not ctx.has_metadata:
        details.append("no [tool.fastapi-fastkit] metadata (--force)")
    if details:
        console.print(
            Padding(
                Text(", ".join(details), style="dim", overflow="fold"),
                (0, 0, 0, 2),
                expand=False,
            )
        )


def render_findings(report: DoctorReport, console: Console) -> None:
    """Findings grouped by severity, each with its remediation."""
    for severity in Severity:
        results = [
            r for r in report.results if r.findings and r.check.severity is severity
        ]
        if not results:
            continue
        count = sum(len(r.findings) for r in results)
        console.print()
        console.rule(
            Text(
                f"{severity.value.upper()} ({count})", style=_SEVERITY_STYLE[severity]
            ),
            align="left",
        )
        for result in results:
            heading = Text()
            heading.append(f"[{result.check.id}] ", style=_SEVERITY_STYLE[severity])
            heading.append(result.check.title, style="bold")
            console.print()
            console.print(heading)
            for finding in result.findings:
                console.print(Padding(Text(f"- {finding.message}"), (0, 0, 0, 2)))
            console.print(Padding(Text("How to fix:", style="bold"), (0, 0, 0, 2)))
            console.print(Padding(Text(result.check.remediation), (0, 0, 0, 4)))
            if result.fixable:
                console.print(
                    Padding(
                        Text("Fixable with `fastkit doctor --fix`.", style="green"),
                        (0, 0, 0, 2),
                    )
                )
            elif result.note:
                console.print(Padding(Text(result.note, style="dim"), (0, 0, 0, 2)))


def build_summary_table(report: DoctorReport) -> Table:
    """One row per check: id, status, severity and details.

    A passed (``ok``) row describes what was confirmed, in the check's
    ``passed`` wording, and shows no severity: the title and the severity
    describe the problem, which a passed check did not find. Skipped rows
    show only the reason.
    """
    id_width = max(len(r.check.id) for r in report.results) if report.results else 8
    table = Table(
        title="Checks", title_style="bold magenta", expand=False, pad_edge=False
    )
    table.add_column("Check", no_wrap=True, min_width=id_width, style="cyan")
    table.add_column("Status", no_wrap=True)
    table.add_column("Severity", no_wrap=True)
    table.add_column("Details", overflow="fold")
    for result in report.results:
        severity = Text(result.check.severity.value)
        if result.status is CheckStatus.OK:
            details = Text(result.check.passed or _PASSED_FALLBACK, style="dim")
            severity = Text("-", style="dim")
        elif result.status is CheckStatus.PROBLEM:
            details = Text(result.check.title)
            if result.note:
                details.append(f"\n{result.note}", style="dim")
        else:
            details = Text(result.note or "", style="dim")
            if result.status is CheckStatus.SKIPPED:
                severity = Text("-", style="dim")
        table.add_row(
            Text(result.check.id),
            Text(result.status.value, style=_STATUS_STYLE[result.status]),
            severity,
            details,
        )
    return table


def render_unreadable(report: DoctorReport, console: Console) -> None:
    """Files that exist but could not be read or parsed."""
    unreadable = report.unreadable
    if not unreadable:
        return
    console.print()
    console.rule(
        Text(f"UNREADABLE FILES ({len(unreadable)})", style="bold magenta"),
        align="left",
    )
    console.print(
        Padding(
            Text(
                "These files exist but could not be read or parsed, so the "
                "checks that need them could not run (status error):"
            ),
            (0, 0, 0, 2),
        )
    )
    for path, reason in unreadable.items():
        console.print(Padding(Text(f"- {path}: {reason}"), (0, 0, 0, 2)))


def render_report(report: DoctorReport, console: Console) -> None:
    render_header(report, console)
    render_findings(report, console)
    render_unreadable(report, console)
    console.print()
    console.print(build_summary_table(report))


def render_edits(edits: Sequence[PlannedEdit], console: Console) -> None:
    """Planned edits as unified diffs (new files as full additions)."""
    for edit in edits:
        console.print()
        title = Text(
            f"{'create' if edit.is_new_file else 'modify'} {edit.path}", style="bold"
        )
        title.append(f"  ({edit.summary})", style="dim")
        console.print(title)
        if not edit.show_diff:
            continue
        for line in edit_diff(edit).splitlines():
            style = ""
            if line.startswith(("+++", "---")):
                style = "bold"
            elif line.startswith("+"):
                style = "green"
            elif line.startswith("-"):
                style = "red"
            elif line.startswith("@@"):
                style = "cyan"
            console.print(Text(line, style=style), soft_wrap=True)


# ----------------------------------------------------------------------
# JSON
# ----------------------------------------------------------------------


def report_to_json(
    report: DoctorReport,
    planned: Optional[Sequence[PlannedEdit]] = None,
    applied: Optional[ApplyResult] = None,
    dry_run: bool = False,
    exit_code: Optional[int] = None,
) -> Dict[str, Any]:
    """The machine-readable document (see the module header for the schema).

    :param report: The report whose findings are listed (after fixes, when
        fixes were applied)
    :param planned: Edits planned by ``--fix`` (None without ``--fix``)
    :param applied: Outcome of applying them (None when nothing was written)
    :param dry_run: Whether the edits were only shown
    :param exit_code: Exit status of the command (defaults to the report's)
    """
    ctx = report.ctx

    def text_or_none(value: Any) -> Optional[str]:
        return value if isinstance(value, str) and value else None

    status_counts = {status.value: 0 for status in CheckStatus}
    for result in report.results:
        status_counts[result.status.value] += 1

    findings: List[Dict[str, Any]] = []
    for result, finding in report.findings:
        findings.append(
            {
                "check": result.check.id,
                "severity": result.check.severity.value,
                "title": result.check.title,
                "message": finding.message,
                "files": list(finding.files),
                "fixable": result.fixable,
                "remediation": result.check.remediation,
            }
        )

    fix: Optional[Dict[str, Any]] = None
    if planned is not None:
        fix = {
            "dry_run": dry_run,
            "planned": [
                {
                    "path": edit.path,
                    "check": edit.check_id,
                    "summary": edit.summary,
                    "new_file": edit.is_new_file,
                    "diff": edit_diff(edit) if edit.show_diff else None,
                }
                for edit in planned
            ],
            "applied": list(applied.applied) if applied else [],
            "failed": [
                {"path": path, "reason": reason}
                for path, reason in (applied.failed if applied else [])
            ],
        }

    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "fastkit_version": __version__,
        "project": {
            "path": ctx.root,
            "template": ctx.template,
            "preset": text_or_none(ctx.metadata.get("preset")),
            "generated_with": text_or_none(ctx.metadata.get("version")),
            "app_module": ctx.app_module,
            "has_metadata": ctx.has_metadata,
        },
        "summary": {
            "problems": report.problem_count,
            "fixable": sum(len(r.findings) for r in report.results if r.fixable),
            "by_severity": report.count_by_severity(),
            "checks": status_counts,
        },
        "checks": [
            {
                "id": result.check.id,
                "title": result.check.title,
                "severity": result.check.severity.value,
                "status": result.status.value,
                "fixable": result.fixable,
                "note": result.note,
            }
            for result in report.results
        ],
        "findings": findings,
        "fix": fix,
        "unreadable": [
            {"path": path, "reason": reason}
            for path, reason in report.unreadable.items()
        ],
        "exit_code": report.exit_code if exit_code is None else exit_code,
    }


def error_to_json(message: str) -> Dict[str, Any]:
    return {
        "schema_version": JSON_SCHEMA_VERSION,
        "fastkit_version": __version__,
        "error": message,
        "exit_code": 2,
    }


__all__ = [
    "JSON_SCHEMA_VERSION",
    "build_summary_table",
    "error_to_json",
    "render_edits",
    "render_findings",
    "render_header",
    "render_report",
    "render_unreadable",
    "report_to_json",
]
