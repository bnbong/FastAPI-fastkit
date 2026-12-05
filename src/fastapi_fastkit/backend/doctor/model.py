# --------------------------------------------------------------------------
# Data model of ``fastkit doctor``.
#
# A check is a small object with a stable id, a title, a severity, a
# ``detect`` method that returns findings and, for the safe cases, a
# ``plan_fix`` method that returns the edits it would make. Checks never
# write anything themselves: the runner plans every edit first, shows it,
# and only then applies it, so a check can be unit-tested by calling
# ``detect`` / ``plan_fix`` on a project directory.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Tuple

from .context import ProjectContext


class Severity(str, Enum):
    """How urgent a finding is. Ordered from most to least urgent."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class CheckStatus(str, Enum):
    """Outcome of running one check."""

    OK = "ok"
    PROBLEM = "problem"
    SKIPPED = "skipped"
    ERROR = "error"


class CheckSkipped(Exception):
    """Raised by ``detect`` when the check does not apply or cannot look.

    The message is shown to the user as the reason (a missing ``git``, a
    project without the file the check reads, ...). A skipped check is not
    a problem.
    """


class FixRefused(Exception):
    """Raised by ``plan_fix`` when the safe edit cannot be made.

    The finding is then reported as advisory, with the message appended to
    its remediation text.
    """


@dataclass(frozen=True)
class Finding:
    """One problem found by a check.

    ``message`` and ``files`` must never contain a secret value: report
    file and variable names only.
    """

    check_id: str
    message: str
    files: Tuple[str, ...] = ()


@dataclass
class PlannedEdit:
    """A whole-file edit a fixer wants to make.

    :param path: Path relative to the project root, ``/``-separated
    :param content: Full new text of the file, as handed to
        :func:`fastapi_fastkit.utils.textio.write_text_preserving_newlines`
    :param newline: The ``newline`` mode that write uses (``"\\r\\n"`` to
        restore CRLF, ``""`` to write ``content`` untranslated)
    :param original: The file's text as read before planning, in the same
        form as ``content`` (``None`` for a new file). Used for the diff and
        to refuse the write when the file changed in the meantime.
    :param summary: One line describing the edit
    :param check_id: The check that planned it
    :param original_newline: The ``newline`` mode the read reported for
        ``original``; together they identify the file's exact bytes
    :param show_diff: False for edits whose diff would be noise (a line
        ending conversion touches every line); ``summary`` is shown instead
    """

    path: str
    content: str
    newline: str
    original: Optional[str]
    summary: str
    check_id: str
    original_newline: str = ""
    show_diff: bool = True

    @property
    def is_new_file(self) -> bool:
        return self.original is None


@dataclass
class CheckResult:
    """What one check reported for a project."""

    check: "Check"
    status: CheckStatus
    findings: List[Finding] = field(default_factory=list)
    edits: List[PlannedEdit] = field(default_factory=list)
    note: Optional[str] = None

    @property
    def fixable(self) -> bool:
        return bool(self.edits)


class Check:
    """Base class of a doctor check.

    Subclasses set the class attributes and implement :meth:`detect`;
    fixable checks also implement :meth:`plan_fix`.
    """

    #: Stable identifier used in the output and in ``--format json``.
    id: str = ""
    #: Short human title.
    title: str = ""
    #: What the check confirmed when it found nothing, worded as a pass
    #: (shown on ``ok`` rows instead of :attr:`title`, which names the
    #: problem).
    passed: str = ""
    severity: Severity = Severity.MEDIUM
    #: What the user should do, shown with every finding of the check.
    remediation: str = ""
    #: Whether :meth:`plan_fix` exists for this check.
    fixable: bool = False

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        """Return the problems this check finds (empty when there are none).

        :raises CheckSkipped: when the check does not apply to the project
        """
        raise NotImplementedError

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        """Return the edits that would fix ``findings`` without writing them.

        :raises FixRefused: when the edit cannot be made safely
        """
        raise FixRefused("this check has no automatic fix")

    def finding(self, message: str, *files: str) -> Finding:
        return Finding(check_id=self.id, message=message, files=tuple(files))


__all__ = [
    "Check",
    "CheckResult",
    "CheckSkipped",
    "CheckStatus",
    "Finding",
    "FixRefused",
    "PlannedEdit",
    "Severity",
]
