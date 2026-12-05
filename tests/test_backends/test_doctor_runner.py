# --------------------------------------------------------------------------
# Tests of the ``fastkit doctor`` framework: project loading, the runner,
# applying edits, diffs and the Rich / JSON output.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import io
import json
import subprocess
from pathlib import Path
from typing import List
from unittest.mock import patch

import pytest
from rich.console import Console

from fastapi_fastkit.backend.doctor import (
    Check,
    CheckSkipped,
    CheckStatus,
    DoctorError,
    Finding,
    PlannedEdit,
    ProjectContext,
    Severity,
    apply_edits,
    default_checks,
    run_checks,
)
from fastapi_fastkit.backend.doctor.context import GitUnavailable, is_test_path
from fastapi_fastkit.backend.doctor.render import (
    JSON_SCHEMA_VERSION,
    build_summary_table,
    error_to_json,
    render_edits,
    render_header,
    render_report,
    report_to_json,
)
from fastapi_fastkit.backend.doctor.runner import edit_diff, redact
from tests.test_backends.doctor_helpers import (
    CLEAN_PYPROJECT,
    DEFAULT_METADATA,
    V151_FILES,
    context,
    make_project,
    read_bytes,
)

# ----------------------------------------------------------------------
# Test doubles
# ----------------------------------------------------------------------


class _Problem(Check):
    id = "fake-problem"
    title = "Fake problem"
    severity = Severity.LOW
    remediation = "Do the thing."

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        return [self.finding("something is wrong", "a.txt")]


class _Crash(Check):
    id = "fake-crash"
    title = "Crashes"

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        raise RuntimeError("boom")


class _Skip(Check):
    id = "fake-skip"
    title = "Skips"

    def detect(self, ctx: ProjectContext) -> List[Finding]:
        raise CheckSkipped("does not apply")


class _Writer(_Problem):
    fixable = True

    def __init__(self, check_id: str, path: str = "a.txt") -> None:
        self.id = check_id
        self.path = path

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        return [
            PlannedEdit(
                path=self.path,
                content="new\n",
                newline="\n",
                original=None,
                summary="write a.txt",
                check_id=self.id,
            )
        ]


class _BrokenFixer(_Problem):
    fixable = True

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        raise ValueError("planner bug")


class _EmptyFixer(_Problem):
    fixable = True

    def plan_fix(
        self, ctx: ProjectContext, findings: List[Finding]
    ) -> List[PlannedEdit]:
        return []


# ----------------------------------------------------------------------
# ProjectContext.load
# ----------------------------------------------------------------------


class TestLoad:
    def test_missing_directory(self, tmp_path: Path) -> None:
        with pytest.raises(DoctorError, match="is not a directory"):
            ProjectContext.load(str(tmp_path / "missing"))

    def test_not_a_fastkit_project(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text(
            "[project]\nname='x'\n", encoding="utf-8"
        )

        with pytest.raises(DoctorError, match="not a FastAPI-fastkit project"):
            ProjectContext.load(str(tmp_path))

    def test_pre_metadata_project_suggests_force(self, tmp_path: Path) -> None:
        pyproject = CLEAN_PYPROJECT.replace(DEFAULT_METADATA, "")
        root = make_project(tmp_path / "p", {"pyproject.toml": pyproject})

        with pytest.raises(DoctorError, match="older than 1.4.0.*--force"):
            ProjectContext.load(str(root))
        ctx = ProjectContext.load(str(root), force=True)
        assert ctx.has_metadata is False
        assert ctx.metadata == {}

    def test_invalid_pyproject(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"pyproject.toml": "[project\n"})

        with pytest.raises(DoctorError, match="Cannot read"):
            ProjectContext.load(str(root))
        assert ProjectContext.load(str(root), force=True).has_metadata is False

    def test_metadata_is_read(self, tmp_path: Path) -> None:
        ctx = context(make_project(tmp_path / "p"))

        assert ctx.has_metadata
        assert ctx.template == "fastapi-empty"
        assert ctx.app_module == "src.main:app"
        assert ctx.app_module_file() == "src/main.py"

    @pytest.mark.parametrize(
        "path,expected",
        [
            ("tests/test_x.py", True),
            ("src/test/helpers.py", True),
            ("conftest.py", True),
            ("src/app_test.py", True),
            ("src/main.py", False),
            ("src/contest.py", False),
        ],
    )
    def test_is_test_path(self, path: str, expected: bool) -> None:
        assert is_test_path(path) is expected


class TestGitHelpers:
    def test_git_that_cannot_start(self, tmp_path: Path) -> None:
        ctx = context(make_project(tmp_path / "p"))
        with patch(
            "fastapi_fastkit.backend.doctor.context.subprocess.run",
            side_effect=OSError("denied"),
        ):
            with pytest.raises(GitUnavailable, match="could not be run"):
                ctx.git_root()

    def test_ls_files_failure(self, tmp_path: Path) -> None:
        ctx = context(make_project(tmp_path / "p"))
        ok = subprocess.CompletedProcess([], 0, stdout=str(tmp_path) + "\n", stderr="")
        failed = subprocess.CompletedProcess([], 128, stdout="", stderr="fatal: bad")
        with patch(
            "fastapi_fastkit.backend.doctor.context.subprocess.run",
            side_effect=[ok, failed],
        ):
            with pytest.raises(GitUnavailable, match="fatal: bad"):
                ctx.git_tracked(".env")


# ----------------------------------------------------------------------
# Runner
# ----------------------------------------------------------------------


class TestRunner:
    def test_statuses_and_exit_codes(self, tmp_path: Path) -> None:
        ctx = context(make_project(tmp_path / "p"))

        report = run_checks(ctx, [_Problem(), _Crash(), _Skip()])

        statuses = [r.status for r in report.results]
        assert statuses == [CheckStatus.PROBLEM, CheckStatus.ERROR, CheckStatus.SKIPPED]
        assert report.results[1].note == "check failed: RuntimeError: boom"
        assert report.results[2].note == "does not apply"
        assert report.exit_code == 1
        assert run_checks(ctx, [_Crash()]).exit_code == 2
        assert run_checks(ctx, [_Skip()]).exit_code == 0

    def test_fixer_failures_become_notes(self, tmp_path: Path) -> None:
        ctx = context(make_project(tmp_path / "p"))

        broken, empty = run_checks(ctx, [_BrokenFixer(), _EmptyFixer()]).results

        assert broken.note == "no automatic fix: ValueError: planner bug"
        assert empty.note == "no automatic fix: nothing to change"
        assert not broken.fixable and not empty.fixable

    def test_two_fixes_of_one_file_are_not_combined(self, tmp_path: Path) -> None:
        ctx = context(make_project(tmp_path / "p"))

        first, second = run_checks(ctx, [_Writer("one"), _Writer("two")]).results

        assert [e.check_id for e in first.edits] == ["one"]
        assert second.edits == []
        assert second.note and "next run" in second.note

    def test_default_checks_have_unique_ids(self) -> None:
        checks = default_checks()
        ids = [check.id for check in checks]

        assert len(ids) == len(set(ids)) == 20
        for check in checks:
            assert check.title and check.remediation
            assert isinstance(check.severity, Severity)

    def test_count_by_severity(self, tmp_path: Path) -> None:
        report = run_checks(context(make_project(tmp_path / "p")), [_Problem()])

        assert report.count_by_severity() == {"high": 0, "medium": 0, "low": 1}

    @pytest.mark.parametrize("base", ["clean", "v151"])
    def test_legacy_fastapi_empty_project_runs_every_check(
        self, tmp_path: Path, base: str
    ) -> None:
        """``fastapi-empty`` (``preset = "minimal"``) was removed in 2.0.

        Projects 1.x generated from it still get every check, and none of them
        fails to run; the report shows the recorded template and preset.
        """
        files = None if base == "clean" else V151_FILES
        root = make_project(tmp_path / "p", base=files, remove=(".gitattributes",))
        ctx = context(root)

        report = run_checks(ctx)
        document = report_to_json(report)

        assert ctx.template == "fastapi-empty"
        assert {r.check.id for r in report.results} == {c.id for c in default_checks()}
        assert not [r for r in report.results if r.status is CheckStatus.ERROR]
        gitattributes = next(
            r for r in report.results if r.check.id == "gitattributes-missing"
        )
        assert gitattributes.status is CheckStatus.PROBLEM
        assert gitattributes.fixable
        assert document["project"]["template"] == "fastapi-empty"
        assert document["project"]["preset"] == (None if base == "clean" else "minimal")


class TestApplyEdits:
    def _edit(self, **kwargs: object) -> PlannedEdit:
        values = dict(
            path="a.txt",
            content="new\n",
            newline="\n",
            original=None,
            summary="s",
            check_id="c",
        )
        values.update(kwargs)
        return PlannedEdit(**values)  # type: ignore[arg-type]

    def test_creates_and_modifies(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"b.txt": b"old\r\n"})
        ctx = context(root)
        edits = [
            self._edit(),
            self._edit(
                path="b.txt",
                content="old\nmore\n",
                newline="\r\n",
                original="old\n",
                original_newline="\r\n",
            ),
        ]

        outcome = apply_edits(ctx, edits)

        assert outcome.applied == ["a.txt", "b.txt"]
        assert read_bytes(root, "a.txt") == b"new\n"
        assert read_bytes(root, "b.txt") == b"old\r\nmore\r\n"
        assert (
            sorted(p.name for p in root.iterdir() if "fastkit-doctor" in p.name) == []
        )

    def test_refuses_files_changed_since_planning(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"a.txt": "edited\n", "b.txt": "x\n"})
        ctx = context(root)

        outcome = apply_edits(
            ctx,
            [
                self._edit(),  # planned as new, but now exists
                self._edit(path="b.txt", original="y\n"),
            ],
        )

        assert outcome.applied == []
        assert [p for p, _ in outcome.failed] == ["a.txt", "b.txt"]
        assert read_bytes(root, "a.txt") == b"edited\n"

    def test_write_errors_leave_no_temp_file(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"a.txt": "x\n"})
        ctx = context(root)
        with patch(
            "fastapi_fastkit.backend.doctor.runner.os.replace",
            side_effect=OSError("disk full"),
        ):
            outcome = apply_edits(ctx, [self._edit(original="x\n")])

        assert outcome.failed == [("a.txt", "disk full")]
        assert read_bytes(root, "a.txt") == b"x\n"
        assert [p.name for p in root.iterdir() if p.name.endswith(".tmp")] == []


class TestDiffs:
    def test_new_file_diff(self) -> None:
        edit = PlannedEdit("x.txt", "a\nb", "\n", None, "s", "c")

        diff = edit_diff(edit)

        assert diff.startswith("--- /dev/null\n+++ b/x.txt\n")
        assert "+a\n+b\n" in diff

    def test_crlf_is_shown_as_lf_and_credentials_redacted(self) -> None:
        edit = PlannedEdit(
            "requirements.txt",
            "--index-url https://user:tok3n@pypi.example/simple\r\nb==1\r\n",
            "",
            "--index-url https://user:tok3n@pypi.example/simple\r\na==1\r\n",
            "s",
            "c",
        )

        diff = edit_diff(edit)

        assert "\r" not in diff
        assert "tok3n" not in diff
        assert "https://***@pypi.example" in diff
        assert "-a==1\n+b==1\n" in diff

    def test_redact(self) -> None:
        assert redact("postgres://u:p@db/x and http://plain/x") == (
            "postgres://***@db/x and http://plain/x"
        )


# ----------------------------------------------------------------------
# Output
# ----------------------------------------------------------------------


def _console(width: int) -> Console:
    return Console(file=io.StringIO(), width=width, no_color=True, color_system=None)


class TestRender:
    @pytest.mark.parametrize("width", [60, 80, 120])
    def test_check_ids_never_wrap(self, tmp_path: Path, width: int) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)
        report = run_checks(context(root))
        console = _console(width)

        render_report(report, console)

        output = console.file.getvalue()  # type: ignore[attr-defined]
        lines = output.splitlines()
        for result in report.results:
            assert any(result.check.id in line for line in lines), result.check.id
        assert max(len(line) for line in lines) <= width

    @pytest.mark.parametrize("width", [60, 80])
    def test_long_project_path_folds_on_its_own_line(
        self, tmp_path: Path, width: int
    ) -> None:
        deep = tmp_path.joinpath(*(f"segment{i}_" + "x" * 30 for i in range(3)))
        root = make_project(deep / "p", base=V151_FILES)
        report = run_checks(context(root))
        assert len(report.ctx.root) > width
        console = _console(width)

        render_header(report, console)

        lines = console.file.getvalue().splitlines()  # type: ignore[attr-defined]
        assert lines[0] == "fastkit doctor"
        assert max(len(line) for line in lines) <= width
        # The path is folded, not truncated: its lines rejoin to the full path.
        joined = ""
        for line in lines[1:]:
            assert line.startswith("  ")  # indented under the title
            joined += line.strip()
            if len(joined) >= len(report.ctx.root):
                break
        assert joined == report.ctx.root
        assert "…" not in "".join(lines)
        # JSON output keeps the path as one string.
        assert report_to_json(report)["project"]["path"] == report.ctx.root

    def test_markup_is_printed_verbatim(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)
        console = _console(100)

        render_report(run_checks(context(root)), console)

        output = console.file.getvalue()  # type: ignore[attr-defined]
        assert 'allow_origins=["*"]' in output
        assert "[cors-credentials]" in output
        assert "hunter2hunter2" not in output
        assert "change-me-in-production" not in output

    def test_summary_table_has_one_row_per_check(self, tmp_path: Path) -> None:
        report = run_checks(
            context(make_project(tmp_path / "p")), [_Problem(), _Skip()]
        )

        assert build_summary_table(report).row_count == 2

    def test_render_edits_hides_line_ending_diffs(self) -> None:
        console = _console(80)
        render_edits(
            [
                PlannedEdit(
                    "a.sh", "x\n", "\n", "x\n", "convert a.sh", "c", "\r\n", False
                ),
                PlannedEdit("b.txt", "y\n", "\n", None, "create b.txt", "c"),
            ],
            console,
        )

        output = console.file.getvalue()  # type: ignore[attr-defined]
        assert "modify a.sh" in output and "--- a/a.sh" not in output
        assert "create b.txt" in output and "+y" in output


class TestJson:
    def test_document_shape(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)
        report = run_checks(context(root))

        document = report_to_json(report)

        json.dumps(document)  # serialisable
        assert document["schema_version"] == JSON_SCHEMA_VERSION
        assert set(document) == {
            "schema_version",
            "fastkit_version",
            "project",
            "summary",
            "checks",
            "findings",
            "fix",
            "unreadable",
            "exit_code",
        }
        assert set(document["project"]) == {
            "path",
            "template",
            "preset",
            "generated_with",
            "app_module",
            "has_metadata",
        }
        assert document["project"]["generated_with"] == "1.5.1"
        assert document["project"]["preset"] == "minimal"
        assert set(document["summary"]) == {
            "problems",
            "fixable",
            "by_severity",
            "checks",
        }
        assert document["summary"]["problems"] == len(document["findings"])
        assert set(document["findings"][0]) == {
            "check",
            "severity",
            "title",
            "message",
            "files",
            "fixable",
            "remediation",
        }
        assert set(document["checks"][0]) == {
            "id",
            "title",
            "severity",
            "status",
            "fixable",
            "note",
        }
        assert document["fix"] is None
        assert document["exit_code"] == 1
        assert "hunter2hunter2" not in json.dumps(document)

    def test_fix_section(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))
        report = run_checks(context(root))

        document = report_to_json(report, planned=report.edits, dry_run=True)

        assert document["fix"]["dry_run"] is True
        assert document["fix"]["planned"][0]["path"] == ".gitattributes"
        assert document["fix"]["planned"][0]["new_file"] is True
        assert document["fix"]["planned"][0]["diff"].startswith("--- /dev/null")
        assert document["fix"]["applied"] == [] and document["fix"]["failed"] == []

    def test_error_document(self) -> None:
        document = error_to_json("nope")

        assert document["error"] == "nope"
        assert document["exit_code"] == 2
        assert document["schema_version"] == JSON_SCHEMA_VERSION


def test_render_shows_why_a_problem_is_not_fixable(tmp_path: Path) -> None:
    report = run_checks(context(make_project(tmp_path / "p")), [_BrokenFixer()])
    console = _console(100)

    render_report(report, console)

    output = console.file.getvalue()  # type: ignore[attr-defined]
    assert output.count("no automatic fix: ValueError: planner bug") == 2
