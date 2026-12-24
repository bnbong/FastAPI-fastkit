# --------------------------------------------------------------------------
# Testcases of ``fastkit doctor``: exit statuses, JSON output, --fix with
# and without confirmation, and real projects (every current template,
# and a v1.5.1-style project built from inline files).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

import pytest
from click.testing import CliRunner, Result

from fastapi_fastkit.backend.doctor.context import GitUnavailable, ProjectContext
from fastapi_fastkit.backend.doctor.runner import ApplyResult
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.settings import FastkitConfig
from tests.test_backends.doctor_helpers import (
    CLEAN_PYPROJECT,
    DEFAULT_METADATA,
    V151_FILES,
    git_init_and_commit,
    make_project,
    read_bytes,
    requires_git,
)

#: Problems of the v1.5.1 fixture that ``--fix`` resolves.
V151_FIXABLE = {
    "gitignore-env",
    "env-example-missing",
    "sqlalchemy-asyncio",
    "crlf-scripts",
    "gitattributes-missing",
    "pre-commit-python",
}
#: Problems of the v1.5.1 fixture that stay advisory.
V151_ADVISORY = {
    "example-secret",
    "session-secret",
    "cors-credentials",
    "prometheus-lifespan",
}
SECRET_VALUES = ("hunter2hunter2", "changethis", "change-me-in-production")


def _doctor(*args: str, input: str = "") -> Result:
    return CliRunner().invoke(fastkit_cli, ["doctor", *args], input=input)


def _out(result: Result) -> str:
    """Output with panel borders and line wrapping removed."""
    return " ".join(re.sub(r"[\u2500-\u257f]", " ", result.output).split())


def _json(result: Result) -> Dict[str, Any]:
    return json.loads(result.stdout)


def _problem_ids(document: Dict[str, Any]) -> set:
    return {c["id"] for c in document["checks"] if c["status"] == "problem"}


@pytest.fixture
def no_git_repo(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Make doctor see every project as outside a git work tree.

    The git runner itself is replaced, so the result does not depend on
    where pytest's temporary directory lives (inside a checkout, a git
    repository in a parent directory, ...).
    """

    def not_a_repository(self: ProjectContext) -> str:
        raise GitUnavailable("the project is not inside a git repository")

    monkeypatch.setattr(ProjectContext, "git_root", not_a_repository)
    with pytest.raises(GitUnavailable):
        ProjectContext(str(tmp_path)).git_tracked(".env")


class TestExitCodes:
    def test_clean_project_exits_0(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p")

        result = _doctor(str(root))

        assert result.exit_code == 0, result.output
        assert "No problems found" in _out(result)
        assert "env-tracked" in _out(result)  # summary table lists every check

    def test_problems_exit_1(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)

        result = _doctor(str(root))

        assert result.exit_code == 1
        assert "problem(s) found" in _out(result)
        assert "fastkit doctor --fix" in _out(result)
        for secret in SECRET_VALUES:
            assert secret not in _out(result).replace(" ", "")

    def test_default_path_is_the_current_directory(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_git_repo: None
    ) -> None:
        root = make_project(tmp_path / "p")
        monkeypatch.chdir(root)

        assert _doctor().exit_code == 0

    def test_missing_path_exits_2(self, tmp_path: Path) -> None:
        result = _doctor(str(tmp_path / "missing"))

        assert result.exit_code == 2
        assert "is not a directory" in _out(result)

    def test_non_fastkit_directory_exits_2(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text(
            "[project]\nname = 'x'\n", encoding="utf-8"
        )

        result = _doctor(str(tmp_path))

        assert result.exit_code == 2
        assert "not a FastAPI-fastkit project" in _out(result)

    def test_pre_metadata_project_needs_force(
        self, tmp_path: Path, no_git_repo: None
    ) -> None:
        pyproject = CLEAN_PYPROJECT.replace(DEFAULT_METADATA, "")
        root = make_project(tmp_path / "p", {"pyproject.toml": pyproject})

        refused = _doctor(str(root))
        forced = _doctor(str(root), "--force")

        assert refused.exit_code == 2
        assert "--force" in " ".join(refused.output.split())
        assert forced.exit_code == 0, forced.output
        assert "no [tool.fastapi-fastkit] metadata" in " ".join(forced.output.split())

    def test_crashing_check_exits_2(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p")
        with patch(
            "fastapi_fastkit.backend.doctor.checks_files.RequiresPythonCheck.detect",
            side_effect=RuntimeError("bug"),
        ):
            result = _doctor(str(root))

        assert result.exit_code == 2
        assert "could not run" in _out(result)


class TestJsonOutput:
    def test_clean_project(self, tmp_path: Path, no_git_repo: None) -> None:
        result = _doctor(str(make_project(tmp_path / "p")), "--format", "json")

        document = _json(result)
        assert result.exit_code == 0
        assert document["exit_code"] == 0
        assert document["summary"]["problems"] == 0
        assert document["findings"] == []
        statuses = {c["id"]: c["status"] for c in document["checks"]}
        assert statuses["env-tracked"] == "skipped"

    def test_problems_are_listed(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)

        result = _doctor(str(root), "--format", "json")

        document = _json(result)
        assert result.exit_code == 1 == document["exit_code"]
        assert _problem_ids(document) == V151_FIXABLE | V151_ADVISORY
        fixable = {f["check"] for f in document["findings"] if f["fixable"]}
        assert fixable == V151_FIXABLE
        for secret in SECRET_VALUES:
            assert secret not in result.stdout

    def test_error_is_a_json_document(self, tmp_path: Path) -> None:
        result = _doctor(str(tmp_path), "--format", "json")

        document = _json(result)
        assert result.exit_code == 2
        assert document["exit_code"] == 2
        assert "not a FastAPI-fastkit project" in document["error"]

    def test_fix_needs_yes_or_dry_run(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)

        result = _doctor(str(root), "--format", "json", "--fix")

        assert result.exit_code == 2
        assert "--yes" in _json(result)["error"]
        assert not (root / ".gitattributes").exists()

    def test_fix_dry_run_lists_diffs(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)

        result = _doctor(str(root), "--format", "json", "--dry-run")

        document = _json(result)
        assert result.exit_code == 1
        assert document["fix"]["dry_run"] is True
        planned = {item["path"] for item in document["fix"]["planned"]}
        assert {".gitattributes", ".env.example", ".gitignore"} <= planned
        assert document["fix"]["applied"] == []
        assert not (root / ".gitattributes").exists()

    def test_fix_yes_reports_applied_files(
        self, tmp_path: Path, no_git_repo: None
    ) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)

        result = _doctor(str(root), "--format", "json", "--fix", "--yes")

        document = _json(result)
        assert result.exit_code == 1
        assert ".gitattributes" in document["fix"]["applied"]
        assert _problem_ids(document) == V151_ADVISORY

    def test_nothing_fixable(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", remove=("src/main.py",))

        result = _doctor(str(root), "--format", "json", "--fix", "--yes")

        document = _json(result)
        assert result.exit_code == 1
        assert document["fix"]["planned"] == []


class TestFix:
    def test_yes_applies_and_rechecks(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)

        result = _doctor(str(root), "--fix", "--yes")

        assert result.exit_code == 1  # advisory problems remain
        assert "Planned changes" in _out(result)
        assert "updated .gitattributes" in _out(result)
        assert "After the fixes" in _out(result)
        assert (root / ".gitattributes").is_file()
        assert read_bytes(root, "scripts/run-server.sh") == (
            b"#!/usr/bin/env bash\nuvicorn src.main:app\n"
        )
        example = read_bytes(root, ".env.example").decode()
        assert "SECRET_KEY=\n" in example and "hunter2hunter2" not in example
        for secret in SECRET_VALUES:
            assert secret not in _out(result).replace(" ", "")

        again = _doctor(str(root), "--format", "json")
        assert _problem_ids(_json(again)) == V151_ADVISORY

    def test_all_fixed_exits_0(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(
            tmp_path / "p",
            {".gitignore": "env\n", "scripts/a.sh": b"echo\r\n"},
            remove=(".gitattributes", ".env.example"),
        )

        result = _doctor(str(root), "--fix", "--yes")

        assert result.exit_code == 0, result.output
        assert "No problems found" in _out(result)

    def test_without_terminal_refuses(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))

        result = _doctor(str(root), "--fix")

        assert result.exit_code == 2
        assert "Refusing to change files" in _out(result)
        assert "+++ b/.gitattributes" in _out(result)  # the diff is still shown
        assert not (root / ".gitattributes").exists()

    def test_confirmed_interactively(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))
        with patch(
            "fastapi_fastkit.backend.doctor.command.stdin_is_interactive",
            return_value=True,
        ):
            result = _doctor(str(root), "--fix", input="y\n")

        assert result.exit_code == 0, result.output
        assert (root / ".gitattributes").is_file()

    def test_declined_interactively(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))
        with patch(
            "fastapi_fastkit.backend.doctor.command.stdin_is_interactive",
            return_value=True,
        ):
            result = _doctor(str(root), "--fix", input="n\n")

        assert result.exit_code == 1
        assert "No changes were made" in _out(result)
        assert not (root / ".gitattributes").exists()

    @pytest.mark.parametrize("flag", ["--dry-run", "--diff"])
    def test_dry_run_writes_nothing(
        self, tmp_path: Path, no_git_repo: None, flag: str
    ) -> None:
        root = make_project(tmp_path / "p", base=V151_FILES)
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}

        result = _doctor(str(root), "--fix", flag)

        assert result.exit_code == 1
        assert "Dry run" in _out(result)
        assert "--- /dev/null" in _out(result)
        assert "create .env.example" in _out(result)
        assert "convert scripts/run-server.sh from CRLF to LF" in _out(result)
        after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert after == before

    def test_nothing_fixable_is_explained(
        self, tmp_path: Path, no_git_repo: None
    ) -> None:
        root = make_project(tmp_path / "p", remove=("src/main.py",))

        result = _doctor(str(root), "--fix")

        assert result.exit_code == 1
        assert "None of the problems can be fixed automatically" in _out(result)

    def test_failed_write_is_reported(self, tmp_path: Path, no_git_repo: None) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))
        with patch(
            "fastapi_fastkit.backend.doctor.command.apply_edits",
            return_value=ApplyResult(failed=[(".gitattributes", "read-only")]),
        ):
            result = _doctor(str(root), "--fix", "--yes")

        assert result.exit_code == 1
        assert "Could not update .gitattributes" in _out(result)

    def test_crlf_project_keeps_line_endings(
        self, tmp_path: Path, no_git_repo: None
    ) -> None:
        files = {
            name: content.encode().replace(b"\n", b"\r\n")
            for name, content in V151_FILES.items()
            if isinstance(content, str)
        }
        root = make_project(tmp_path / "p", files, base=V151_FILES)

        result = _doctor(str(root), "--fix", "--yes")

        assert result.exit_code == 1, result.output
        for name in (".gitignore", "requirements.txt", "pyproject.toml"):
            data = read_bytes(root, name)
            assert data.count(b"\r\n") == data.count(b"\n"), name
        assert b"sqlalchemy[asyncio]" in read_bytes(root, "pyproject.toml")


class TestGit:
    @requires_git
    def test_committed_env_is_reported_not_fixed(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p")
        git_init_and_commit(root, ".env", "pyproject.toml")

        result = _doctor(str(root), "--fix", "--yes", "--format", "json")

        document = _json(result)
        assert result.exit_code == 1
        assert _problem_ids(document) == {"env-tracked"}
        assert document["fix"]["planned"] == []
        assert "git rm --cached" in document["findings"][0]["remediation"]

    def test_non_git_directory_is_fine(self, tmp_path: Path, no_git_repo: None) -> None:
        result = _doctor(str(make_project(tmp_path / "p")), "--format", "json")

        checks = {c["id"]: c for c in _json(result)["checks"]}
        assert result.exit_code == 0
        assert checks["env-tracked"]["status"] == "skipped"
        assert checks["env-tracked"]["note"]


# ----------------------------------------------------------------------
# Projects generated by the current version
# ----------------------------------------------------------------------


def _templates() -> List[str]:
    root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
    return sorted(
        d.name
        for d in root.iterdir()
        if d.is_dir() and d.name not in {"__pycache__", "modules"}
    )


@pytest.mark.parametrize("template", _templates())
def test_current_template_has_no_problems(
    template: str, tmp_path: Path, no_git_repo: None
) -> None:
    # given
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(tmp_path)
    options = ScaffoldOptions(
        project_name="doctor-app",
        author="bnbong",
        author_email="bbbong9@gmail.com",
        description="doctor smoke test",
        package_manager="pip",
        template=template,
        with_venv=False,
        with_install=False,
    )
    project = ProjectScaffolder(settings, options).run().project_dir

    # when
    result = _doctor(project, "--format", "json")

    # then
    document = _json(result)
    assert document["findings"] == [], document["findings"]
    assert result.exit_code == 0
    assert document["project"]["template"] == template


@pytest.mark.parametrize(
    "preset,auth",
    [
        ("minimal", "Session-based"),
        ("single-module", "OAuth2"),
        ("classic-layered", "JWT"),
        ("domain-starter", "Session-based"),
    ],
)
def test_current_init_project_has_no_problems(
    preset: str,
    auth: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_git_repo: None,
) -> None:
    # given: the features whose v1.5.1 output doctor reports
    config = {
        "project_name": "initapp",
        "author": "bnbong",
        "author_email": "bbbong9@gmail.com",
        "description": "doctor init smoke test",
        "package_manager": "uv",
        "architecture_preset": preset,
        "database": {"type": "PostgreSQL"},
        "authentication": {"type": auth},
        "monitoring": "Prometheus",
        "tooling": ["ruff", "pre-commit"],
        "deployment": ["Docker", "docker-compose"],
        "utilities": ["CORS", "Pagination"],
    }
    config_path = tmp_path / "fastkit.config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    created = CliRunner().invoke(
        fastkit_cli, ["init", "--config", str(config_path), "--no-venv"]
    )
    assert created.exit_code == 0, created.output

    # when
    result = _doctor(str(tmp_path / "initapp"), "--format", "json")

    # then
    document = _json(result)
    assert document["findings"] == [], document["findings"]
    assert result.exit_code == 0


def test_templates_are_all_covered() -> None:
    # fastapi-empty was removed in fastkit 2.0.
    assert len(_templates()) == 10


# ----------------------------------------------------------------------
# Real process, no terminal
# ----------------------------------------------------------------------


def test_fix_without_terminal_in_a_child_process(tmp_path: Path) -> None:
    root = make_project(tmp_path / "p", remove=(".gitattributes",))
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env["GIT_CEILING_DIRECTORIES"] = str(tmp_path)

    result = subprocess.run(
        [sys.executable, "-m", "fastapi_fastkit", "doctor", str(root), "--fix"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=120,
    )

    assert result.returncode == 2, result.stdout
    assert "Refusing to change files" in result.stdout
    assert not (root / ".gitattributes").exists()
