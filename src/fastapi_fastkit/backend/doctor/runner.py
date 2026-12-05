# --------------------------------------------------------------------------
# Running doctor checks, planning fixes and applying them.
#
# ``run_checks`` runs every check, and for each fixable one with findings
# plans its edits right away (planning is read-only), so the report always
# knows which problems ``--fix`` would resolve. ``apply_edits`` writes the
# planned edits one file at a time: each file is written to a temporary
# sibling and moved into place, and a file that changed since it was read
# is left alone.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import difflib
import os
import re
import stat
import tempfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from fastapi_fastkit.utils.textio import (
    CRLF,
    read_text_preserving_newlines,
    write_text_preserving_newlines,
)

from .checks_api import (
    CommitAfterYieldCheck,
    MotorDeprecatedCheck,
    PaginationDemoCheck,
    SettingsSprawlCheck,
    SlowapiMiddlewareCheck,
)
from .checks_code import (
    AppModuleMissingCheck,
    CorsCredentialsCheck,
    McpAuthCheck,
    McpDemoUsersCheck,
    PrometheusLifespanCheck,
)
from .checks_files import (
    CrlfScriptsCheck,
    GitattributesMissingCheck,
    PreCommitPythonCheck,
    RequiresPythonCheck,
    SqlalchemyAsyncioCheck,
)
from .checks_secrets import (
    EnvExampleMissingCheck,
    EnvTrackedCheck,
    ExampleSecretCheck,
    GitignoreEnvCheck,
    SessionSecretCheck,
)
from .context import ProjectContext
from .model import (
    Check,
    CheckResult,
    CheckSkipped,
    CheckStatus,
    Finding,
    FixRefused,
    PlannedEdit,
    Severity,
)


def default_checks() -> List[Check]:
    """Every check, in report order (secrets first)."""
    return [
        EnvTrackedCheck(),
        GitignoreEnvCheck(),
        EnvExampleMissingCheck(),
        ExampleSecretCheck(),
        SessionSecretCheck(),
        McpAuthCheck(),
        McpDemoUsersCheck(),
        CorsCredentialsCheck(),
        AppModuleMissingCheck(),
        PrometheusLifespanCheck(),
        CommitAfterYieldCheck(),
        SlowapiMiddlewareCheck(),
        PaginationDemoCheck(),
        MotorDeprecatedCheck(),
        SettingsSprawlCheck(),
        SqlalchemyAsyncioCheck(),
        CrlfScriptsCheck(),
        GitattributesMissingCheck(),
        RequiresPythonCheck(),
        PreCommitPythonCheck(),
    ]


@dataclass
class DoctorReport:
    """Results of one doctor run over a project."""

    ctx: ProjectContext
    results: List[CheckResult]

    @property
    def findings(self) -> List[Tuple[CheckResult, Finding]]:
        return [(result, f) for result in self.results for f in result.findings]

    @property
    def problem_count(self) -> int:
        return len(self.findings)

    @property
    def edits(self) -> List[PlannedEdit]:
        return [edit for result in self.results for edit in result.edits]

    @property
    def errors(self) -> List[CheckResult]:
        return [r for r in self.results if r.status is CheckStatus.ERROR]

    @property
    def unreadable(self) -> Dict[str, str]:
        """Files that exist but could not be read or parsed, with the reason."""
        return dict(sorted(self.ctx.unreadable.items()))

    def count_by_severity(self) -> Dict[str, int]:
        counts = {severity.value: 0 for severity in Severity}
        for result, _ in self.findings:
            counts[result.check.severity.value] += 1
        return counts

    @property
    def exit_code(self) -> int:
        """0: no problems; 1: problems remain; 2: a check could not run."""
        if self.problem_count:
            return 1
        if self.errors:
            return 2
        return 0


def describe_unreadable(files: Dict[str, str]) -> str:
    """``could not read a.py (reason); b.toml (reason)``."""
    return "could not read " + "; ".join(
        f"{path} ({reason})" for path, reason in sorted(files.items())
    )


def _run_one(check: Check, ctx: ProjectContext) -> CheckResult:
    """Run one check.

    A check that touched a file which exists but could not be read or
    parsed never passes silently: without findings it is an error naming
    the files; with findings it stays a problem and the note names them.
    """
    with ctx.tracking_unreadable() as touched:
        try:
            findings = check.detect(ctx)
        except CheckSkipped as e:
            if touched:
                return CheckResult(
                    check, CheckStatus.ERROR, note=describe_unreadable(touched)
                )
            return CheckResult(check, CheckStatus.SKIPPED, note=str(e))
        except Exception as e:  # a broken check must not hide the others
            return CheckResult(
                check, CheckStatus.ERROR, note=f"check failed: {type(e).__name__}: {e}"
            )
    if not findings:
        if touched:
            return CheckResult(
                check, CheckStatus.ERROR, note=describe_unreadable(touched)
            )
        return CheckResult(check, CheckStatus.OK)

    result = CheckResult(check, CheckStatus.PROBLEM, findings=list(findings))
    unread_note = describe_unreadable(touched) if touched else None
    if check.fixable:
        try:
            result.edits = check.plan_fix(ctx, result.findings)
        except FixRefused as e:
            result.note = f"no automatic fix: {e}"
        except Exception as e:
            result.note = f"no automatic fix: {type(e).__name__}: {e}"
        if not result.edits and result.note is None:
            result.note = "no automatic fix: nothing to change"
        refused = []
        for edit in list(result.edits):
            reason = ctx.unsafe_write_reason(edit.path)
            if reason is not None:
                result.edits.remove(edit)
                refused.append(reason)
        if refused:
            result.note = "not fixable automatically: " + "; ".join(refused)
    if unread_note:
        result.note = f"{result.note}; {unread_note}" if result.note else unread_note
    return result


def run_checks(
    ctx: ProjectContext, checks: Optional[Sequence[Check]] = None
) -> DoctorReport:
    """Run ``checks`` (all by default) against ``ctx`` and plan their fixes.

    When two checks plan an edit of the same file, the later one is
    dropped (and reported as fixable on the next run), so the edits of one
    run never overwrite each other.
    """
    results = [_run_one(check, ctx) for check in (checks or default_checks())]
    claimed: Dict[str, str] = {}
    for result in results:
        kept = []
        for edit in result.edits:
            if edit.path in claimed:
                continue
            claimed[edit.path] = result.check.id
            kept.append(edit)
        if result.edits and not kept:
            result.note = "fixable on the next run (another fix edits the same file)"
        result.edits = kept
    return DoctorReport(ctx, results)


# ----------------------------------------------------------------------
# Diffs
# ----------------------------------------------------------------------

#: A URL scheme followed by the rest of its whitespace-delimited token. A
#: match starts only where a run of scheme characters starts (``lead`` holds
#: the digits, ``+``, ``.`` and ``-`` before its first letter), so a long run
#: without ``://`` is scanned once instead of once per character.
_URL_TOKEN = re.compile(
    r"(?<![A-Za-z0-9+.-])(?P<lead>[0-9+.-]*)"
    r"(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*://)(?P<rest>\S*)"
)


def _redact_url(match: "re.Match[str]") -> str:
    return match.group("lead") + _redacted_url(match)


def _redacted_url(match: "re.Match[str]") -> str:
    scheme, rest = match.group("scheme"), match.group("rest")
    if "@" not in rest:
        return scheme + rest
    # User info ends at the *last* ``@`` before the host: passwords may
    # contain ``@`` and ``/``. Keep the host only when what follows the
    # last ``@`` looks like one; otherwise hide the whole value.
    at = rest.rfind("@")
    host = rest[at + 1 :]
    if re.match(r"^[A-Za-z0-9.\-\[\]:]+(?:[/?#][^@]*)?$", host):
        return f"{scheme}***@{host}"
    return f"{scheme}***"


def redact(text: str) -> str:
    """Hide credentials embedded in URLs (``https://user:token@host``).

    Everything between ``://`` and the last ``@`` of the URL is replaced, so
    a password containing ``@`` or ``/`` is hidden completely; when the
    part after the last ``@`` does not look like a host the whole URL after
    the scheme is hidden.
    """
    return _URL_TOKEN.sub(_redact_url, text)


def edit_diff(edit: PlannedEdit) -> str:
    """Unified diff of an edit (``/dev/null`` as the old side of new files).

    Line endings are shown as ``\\n``; URL credentials are redacted.
    """
    before = (edit.original or "").replace(CRLF, "\n")
    after = edit.content.replace(CRLF, "\n")
    diff = difflib.unified_diff(
        before.splitlines(keepends=True),
        after.splitlines(keepends=True),
        fromfile="/dev/null" if edit.is_new_file else f"a/{edit.path}",
        tofile=f"b/{edit.path}",
    )
    lines = []
    for line in diff:
        lines.append(line if line.endswith("\n") else line + "\n")
    return redact("".join(lines))


# ----------------------------------------------------------------------
# Applying
# ----------------------------------------------------------------------


@dataclass
class ApplyResult:
    applied: List[str] = field(default_factory=list)
    failed: List[Tuple[str, str]] = field(default_factory=list)


def _current_state(path: str) -> Optional[Tuple[str, str]]:
    if not os.path.lexists(path):
        return None
    return read_text_preserving_newlines(path)


def _default_file_mode() -> int:
    """Mode a newly created regular file gets under the current umask."""
    mask = os.umask(0o022)
    os.umask(mask)
    return 0o666 & ~mask


def _write_atomically(path: str, content: str, newline: str) -> None:
    """Write through a temporary sibling so readers never see half a file.

    The temporary file is created with :func:`tempfile.mkstemp` in the same
    directory (an unpredictable name, never an existing file or link). An
    existing file keeps its permission bits (shell scripts stay
    executable); a new one gets the usual umask-based mode.
    """
    directory = os.path.dirname(path) or "."
    fd, temp_path = tempfile.mkstemp(
        dir=directory, prefix=f".{os.path.basename(path)}.", suffix=".fastkit-tmp"
    )
    os.close(fd)
    try:
        write_text_preserving_newlines(temp_path, content, newline)
        if os.path.exists(path):
            os.chmod(temp_path, stat.S_IMODE(os.stat(path).st_mode))
        else:
            os.chmod(temp_path, _default_file_mode())
        os.replace(temp_path, path)
    except BaseException:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise


def apply_edits(ctx: ProjectContext, edits: Sequence[PlannedEdit]) -> ApplyResult:
    """Apply planned edits file by file.

    A file is skipped (and reported in ``failed``) when it is a symbolic
    link, sits below one, or resolves outside the project; when it changed
    after the edit was planned; or when writing it fails. The other files
    are still written.
    """
    outcome = ApplyResult()
    for edit in edits:
        path = ctx.path(edit.path)
        unsafe = ctx.unsafe_write_reason(edit.path)
        if unsafe is not None:
            outcome.failed.append((edit.path, unsafe))
            continue
        try:
            state = _current_state(path)
            expected = (
                None
                if edit.original is None
                else (edit.original, edit.original_newline)
            )
            if state != expected:
                outcome.failed.append(
                    (edit.path, "the file changed after the fix was planned")
                )
                continue
            _write_atomically(path, edit.content, edit.newline)
        except (OSError, UnicodeDecodeError) as e:
            outcome.failed.append((edit.path, str(e)))
            continue
        outcome.applied.append(edit.path)
    return outcome


__all__ = [
    "ApplyResult",
    "DoctorReport",
    "apply_edits",
    "default_checks",
    "describe_unreadable",
    "edit_diff",
    "redact",
    "run_checks",
]
