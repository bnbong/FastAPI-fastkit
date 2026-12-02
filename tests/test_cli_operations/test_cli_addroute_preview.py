# --------------------------------------------------------------------------
# ``fastkit addroute --dry-run / --diff / --entity``.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path
from typing import Dict

import pytest
from click.testing import CliRunner

from fastapi_fastkit.backend.route_generators import plan_new_route
from fastapi_fastkit.backend.route_plan import PlannedFile
from fastapi_fastkit.cli import fastkit_cli
from tests.test_backends.test_route_generators import make_project, snapshot


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    make_project(tmp_path, preset="minimal")
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.mark.parametrize("flag", ["--dry-run", "--diff"])
def test_preview_lists_the_plan_and_writes_nothing(project: Path, flag: str) -> None:
    before = snapshot(project)

    result = CliRunner().invoke(fastkit_cli, ["addroute", "orders", ".", flag])

    assert result.exit_code == 0, result.output
    assert snapshot(project) == before
    assert "Files to create" in result.output
    assert "  + src/app/api/routes/orders.py" in result.output
    assert "  + src/app/core/pagination.py" in result.output
    assert "  ~ src/app/api/router.py" in result.output
    assert "Dry run: no files were written." in result.output
    assert "Do you want to add route" not in result.output
    has_diff = "+++ b/src/app/api/router.py" in result.output
    assert has_diff is (flag == "--diff")
    assert ("+++ b/src/app/crud/orders.py" in result.output) is (flag == "--diff")


def _expected_bytes(planned: PlannedFile) -> bytes:
    """The bytes ``RoutePlan.apply`` writes for a planned file."""
    content = planned.content
    if planned.newline == "\r\n":
        content = content.replace("\n", "\r\n")
    return content.encode("utf-8")


def _preview_new_files(output: str) -> Dict[str, str]:
    """``{path: content}`` of the new files a ``--diff`` preview prints."""
    files: Dict[str, str] = {}
    lines = output.splitlines()
    for index, line in enumerate(lines):
        if line != "--- /dev/null" or not lines[index + 1].startswith("+++ b/"):
            continue
        name = lines[index + 1][len("+++ b/") :]
        hunk = lines[index + 2]
        count = 0 if "+0,0" in hunk else int(hunk.split("+1,")[1].split()[0])
        body = lines[index + 3 : index + 3 + count]
        assert all(item.startswith("+") for item in body), name
        files[name] = "".join(item[1:] + "\n" for item in body)
    return files


def test_preview_matches_what_the_real_run_writes(project: Path) -> None:
    plan = plan_new_route(str(project), "orders")
    planned = {plan.display(item.path): item for item in plan.created + plan.modified}
    preview = CliRunner().invoke(fastkit_cli, ["addroute", "orders", ".", "--diff"])
    listed = {
        line[4:]
        for line in preview.output.splitlines()
        if line.startswith(("  + ", "  ~ "))
    }
    before = snapshot(project)

    result = CliRunner().invoke(fastkit_cli, ["addroute", "orders", "."], input="Y\n")

    assert result.exit_code == 0, result.output
    assert "Successfully added new route 'orders'" in result.output
    after = snapshot(project)
    changed = {
        name.replace("\\", "/")
        for name, data in after.items()
        if before.get(name) != data
    }
    # The preview lists exactly the files the real run writes ...
    assert listed == set(planned) == changed
    # ... the files are byte for byte what was planned ...
    for name, item in planned.items():
        assert (project / name).read_bytes() == _expected_bytes(item), name
    # ... and the preview printed each new file's full planned content.
    shown = _preview_new_files(preview.output)
    created = {plan.display(item.path): item.content for item in plan.created}
    assert shown == created


def test_rerun_preview_reports_nothing_to_change(project: Path) -> None:
    runner = CliRunner()
    runner.invoke(fastkit_cli, ["addroute", "orders", "."], input="Y\n")
    before = snapshot(project)

    preview = runner.invoke(fastkit_cli, ["addroute", "orders", ".", "--diff"])
    rerun = runner.invoke(fastkit_cli, ["addroute", "orders", "."])

    assert preview.exit_code == 0 and rerun.exit_code == 0
    assert "Nothing to change" in preview.output
    assert "already in place; nothing to do" in rerun.output
    assert "Do you want to add route" not in rerun.output
    assert snapshot(project) == before


def test_confirmation_table_shows_resolved_names(project: Path) -> None:
    result = CliRunner().invoke(
        fastkit_cli,
        ["addroute", "health_checks", ".", "--dry-run"],
    )
    assert "HealthCheck" in result.output
    assert "HealthCheckCreate, HealthCheckUpdate, HealthCheckRead" in result.output
    assert "/health_checks" in result.output

    custom = CliRunner().invoke(
        fastkit_cli,
        ["addroute", "people", ".", "--entity", "Member", "--dry-run"],
    )
    assert "MemberCreate, MemberUpdate, MemberRead" in custom.output


def test_invalid_entity_is_reported_without_writing(project: Path) -> None:
    before = snapshot(project)
    result = CliRunner().invoke(
        fastkit_cli, ["addroute", "orders", ".", "--entity", "order"], input="Y\n"
    )
    assert result.exit_code == 1, result.output
    assert "PascalCase" in result.output
    assert "Traceback" not in result.output
    assert snapshot(project) == before


def test_cancelled_run_writes_nothing(project: Path) -> None:
    before = snapshot(project)
    result = CliRunner().invoke(fastkit_cli, ["addroute", "orders", "."], input="N\n")
    assert result.exit_code == 0, result.output
    assert "Operation cancelled" in result.output
    assert snapshot(project) == before
