# --------------------------------------------------------------------------
# ``fastkit doctor``: checks a generated project for the problems newer
# fastkit releases fixed in their templates, and fixes the safe ones.
#
# - ``model``          : Check / Finding / PlannedEdit / Severity
# - ``context``        : read-only project access (files, AST, git)
# - ``checks_secrets`` : .env handling, example and session secrets
# - ``checks_code``    : entry point, MCP auth, CORS, Prometheus
# - ``checks_api``     : transactions, rate limiting, Motor, settings,
#                        pagination demo (code older releases generated)
# - ``checks_files``   : line endings, requires-python, sqlalchemy, pre-commit
# - ``runner``         : running checks, diffs, applying edits
# - ``render``         : Rich and JSON output
# - ``command``        : the command flow used by the CLI
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from .command import DoctorOptions, run_doctor
from .context import DoctorError, ProjectContext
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
from .runner import DoctorReport, apply_edits, default_checks, run_checks

__all__ = [
    "Check",
    "CheckResult",
    "CheckSkipped",
    "CheckStatus",
    "DoctorError",
    "DoctorOptions",
    "DoctorReport",
    "Finding",
    "FixRefused",
    "PlannedEdit",
    "ProjectContext",
    "Severity",
    "apply_edits",
    "default_checks",
    "run_checks",
    "run_doctor",
]
