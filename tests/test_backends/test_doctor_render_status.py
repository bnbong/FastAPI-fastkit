# --------------------------------------------------------------------------
# Tests of how ``fastkit doctor``'s summary table words each status: a
# passed check reads as a pass, without the problem title or a severity.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import io
from pathlib import Path
from typing import Dict, List, Optional

from rich.console import Console

from fastapi_fastkit.backend.doctor import (
    Check,
    CheckSkipped,
    Finding,
    ProjectContext,
    Severity,
    default_checks,
    run_checks,
)
from fastapi_fastkit.backend.doctor.render import build_summary_table, report_to_json
from tests.test_backends.doctor_helpers import V151_FILES, context, make_project


class _Passes(Check):
    id = "fake-pass"
    title = "Something is badly wrong"
    passed = "Everything is in order"
    severity = Severity.HIGH
    remediation = "Nothing."

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        return []


class _PassesWithoutText(_Passes):
    id = "fake-pass-plain"
    passed = ""


class _Fails(_Passes):
    id = "fake-fail"

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        return [self.finding("found it", "a.txt")]


class _Skips(_Passes):
    id = "fake-skip"

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        raise CheckSkipped("does not apply here")


def _table_rows(checks: Optional[List[Check]], root: Path) -> Dict[str, List[str]]:
    """Rendered table cells keyed by check id (wide enough for one line per row)."""
    report = run_checks(context(make_project(root)), checks)
    console = Console(file=io.StringIO(), width=240, no_color=True)
    console.print(build_summary_table(report))
    output = console.file.getvalue()  # type: ignore[attr-defined]
    ids = {result.check.id for result in report.results}
    rows: Dict[str, List[str]] = {}
    for line in output.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("│").split("│")]
        if cells and cells[0] in ids:
            rows[cells[0]] = cells[1:]
    assert set(rows) == ids
    return rows


def _rows(checks: List[Check], root: Path) -> Dict[str, str]:
    return {
        check_id: " | ".join(cells)
        for check_id, cells in _table_rows(checks, root).items()
    }


class TestSummaryTableWording:
    def test_ok_row_reads_as_a_pass_without_severity(self, tmp_path: Path) -> None:
        rows = _rows([_Passes()], tmp_path / "p")

        assert rows["fake-pass"] == "ok | - | Everything is in order"

    def test_ok_row_without_passed_text_falls_back(self, tmp_path: Path) -> None:
        rows = _rows([_PassesWithoutText()], tmp_path / "p")

        assert rows["fake-pass-plain"] == "ok | - | No problem found"
        assert "badly wrong" not in rows["fake-pass-plain"]

    def test_problem_row_keeps_title_and_severity(self, tmp_path: Path) -> None:
        rows = _rows([_Fails()], tmp_path / "p")

        assert rows["fake-fail"] == "problem | high | Something is badly wrong"

    def test_skipped_row_shows_reason_without_severity(self, tmp_path: Path) -> None:
        rows = _rows([_Skips()], tmp_path / "p")

        assert rows["fake-skip"] == "skipped | - | does not apply here"

    def test_clean_project_shows_no_problem_titles(self, tmp_path: Path) -> None:
        # given: a project no check finds a problem in
        titles = {check.id: check.title for check in default_checks()}

        # when
        rows = _table_rows(None, tmp_path / "p")

        # then: no row names a problem or carries a severity
        for check_id, (status, severity, details) in rows.items():
            assert status in ("ok", "skipped"), check_id
            assert severity == "-", check_id
            assert details != titles[check_id], check_id

    def test_problem_project_names_the_problem(self, tmp_path: Path) -> None:
        report = run_checks(context(make_project(tmp_path / "p", base=V151_FILES)))
        console = Console(file=io.StringIO(), width=200, no_color=True)

        console.print(build_summary_table(report))

        output = console.file.getvalue()  # type: ignore[attr-defined]
        assert 'CORS allows every origin ("*") with credentials' in output


class TestPassedText:
    def test_every_default_check_has_distinct_pass_wording(self) -> None:
        for check in default_checks():
            assert check.passed, check.id
            assert check.passed != check.title, check.id

    def test_json_checks_keep_their_keys(self, tmp_path: Path) -> None:
        report = run_checks(context(make_project(tmp_path / "p")), [_Passes()])

        (entry,) = report_to_json(report)["checks"]

        assert set(entry) == {"id", "title", "severity", "status", "fixable", "note"}
        assert entry["title"] == "Something is badly wrong"
        assert entry["severity"] == "high"


#: ``ok`` row text of every check that passes on a project without the
#: subject it looks at: each one must stay true when the subject is absent.
ABSENT_SUBJECT_PASSES = {
    "gitignore-env": "Git ignores .env and .env.* files, except .env.example",
    "cors-credentials": (
        'No CORS setup allows every origin ("*") together with credentials'
    ),
    "app-module-missing": "The recorded app entry point exists",
    "prometheus-lifespan": "No Prometheus instrumentation runs inside the lifespan",
    "commit-after-yield": "No session dependency commits after yield",
    "slowapi-middleware": "No code adds SlowAPIMiddleware",
    "pagination-demo": "No fastapi-pagination demo router duplicates an items route",
    "motor-deprecated": "No dependency or import uses the deprecated Motor driver",
    "sqlalchemy-asyncio": "No code uses async SQLAlchemy without greenlet declared",
    "crlf-scripts": "No shell script or Dockerfile has CRLF line endings",
    "requires-python": (
        "requires-python stays within the Python versions the template supports"
    ),
}


def _ok_rows(root: Path) -> Dict[str, str]:
    """Details of the ``ok`` rows of the default checks, keyed by check id."""
    report = run_checks(context(root))
    console = Console(file=io.StringIO(), width=240, no_color=True)
    console.print(build_summary_table(report))
    output = console.file.getvalue()  # type: ignore[attr-defined]
    ids = {result.check.id for result in report.results}
    rows: Dict[str, str] = {}
    for line in output.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("│").split("│")]
        if cells and cells[0] in ids and cells[1] == "ok":
            rows[cells[0]] = cells[3]
    return rows


class TestPassWordingWithoutTheSubject:
    def test_bare_project_ok_rows_claim_nothing_that_is_absent(
        self, tmp_path: Path
    ) -> None:
        # given: one main.py, no database, rate limiting, CORS, MongoDB,
        # Prometheus, shell scripts or Dockerfile (like fastapi-hello)
        root = make_project(
            tmp_path / "p", remove=(".env", ".env.example", ".gitattributes")
        )

        # when
        rows = _ok_rows(root)

        # then: every ok row is a "nothing is wrong" statement
        assert rows == ABSENT_SUBJECT_PASSES
        output = " ".join(rows.values())
        for misleading in (
            "has greenlet available",
            "default rate limit",
            "MongoDB is not accessed",
            "Shell scripts and Dockerfiles use",
        ):
            assert misleading not in output

    def test_same_wording_holds_when_the_subject_exists_and_is_fine(
        self, tmp_path: Path
    ) -> None:
        # given: a Dockerfile and a shell script with LF, async SQLAlchemy
        # with the asyncio extra, and CORS with explicit origins
        root = make_project(
            tmp_path / "p",
            files={
                "Dockerfile": "FROM python:3.12-slim\nCOPY . /app\n",
                "scripts/run.sh": "#!/usr/bin/env bash\nuvicorn src.main:app\n",
                "requirements.txt": "fastapi\nsqlalchemy[asyncio]>=2.0\n",
                "src/db.py": (
                    "from sqlalchemy.ext.asyncio import create_async_engine\n\n"
                    'engine = create_async_engine("sqlite+aiosqlite://")\n'
                ),
                "src/main.py": (
                    "from fastapi import FastAPI\n"
                    "from fastapi.middleware.cors import CORSMiddleware\n\n"
                    "app = FastAPI()\n"
                    "app.add_middleware(\n"
                    "    CORSMiddleware,\n"
                    '    allow_origins=["https://app.example.com"],\n'
                    "    allow_credentials=True,\n"
                    ")\n"
                ),
            },
        )

        # when
        rows = _ok_rows(root)

        # then
        for check_id in ("crlf-scripts", "sqlalchemy-asyncio", "cors-credentials"):
            assert rows[check_id] == ABSENT_SUBJECT_PASSES[check_id]
