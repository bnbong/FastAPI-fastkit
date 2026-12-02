# --------------------------------------------------------------------------
# Regression tests for the ``fastkit doctor`` review findings: secrets in
# the generated ``.env.example`` and its diff, git running commands from
# an untrusted checkout, files that cannot be parsed hiding findings,
# monorepo ignore / attribute rules, symlinks under ``--fix``, URL
# redaction, hash-pinned requirements and the JSON output with --debug.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import io
import json
import os
import random
import stat
import string
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Tuple
from unittest.mock import patch

import pytest
from click.testing import CliRunner, Result
from rich.console import Console

from fastapi_fastkit.backend.doctor.checks_code import (
    AppModuleMissingCheck,
    CorsCredentialsCheck,
)
from fastapi_fastkit.backend.doctor.checks_files import (
    GitattributesMissingCheck,
    SqlalchemyAsyncioCheck,
)
from fastapi_fastkit.backend.doctor.checks_secrets import (
    EnvExampleMissingCheck,
    ExampleSecretCheck,
    GitignoreEnvCheck,
)
from fastapi_fastkit.backend.doctor.context import (
    GIT_HARDENING_OPTIONS,
    GitUnavailable,
    ProjectContext,
    git_command,
    git_environment,
    valid_app_module,
)
from fastapi_fastkit.backend.doctor.envfile import (
    build_env_example,
    is_safe_value,
    looks_like_secret,
    parse_env,
)
from fastapi_fastkit.backend.doctor.model import (
    CheckSkipped,
    CheckStatus,
    FixRefused,
    PlannedEdit,
)
from fastapi_fastkit.backend.doctor.render import render_edits, report_to_json
from fastapi_fastkit.backend.doctor.runner import (
    _write_atomically,
    apply_edits,
    redact,
    run_checks,
)
from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.settings import FastkitConfig
from tests.test_backends.doctor_helpers import (
    CLEAN_FILES,
    context,
    git,
    make_project,
    read_bytes,
    requires_git,
)

UNREADABLE_MARKER = "could not read"


def _doctor(*args: str, input: str = "") -> Result:
    return CliRunner().invoke(fastkit_cli, ["doctor", *args], input=input)


def _status(report_results: list, check_id: str) -> CheckStatus:
    return next(r.status for r in report_results if r.check.id == check_id)


# ----------------------------------------------------------------------
# 1. .env.example never carries a secret
# ----------------------------------------------------------------------

REVIEW_ENV = (
    "# prod db password: Hunter2!\n"
    "SECRET_KEY=abc\n"
    "POSTGRES_SERVER=admin:Hunter2@db.prod\n"
    'X="a\n'
    "don't\n"
    "# Hunter2-continued\n"
    '"\n'
)


class TestEnvExampleReviewInputs:
    def test_review_reproducer_leaks_nothing(self) -> None:
        content, kept, blanked = build_env_example(REVIEW_ENV)

        assert "Hunter2" not in content
        assert "db.prod" not in content
        assert "continued" not in content
        assert kept == []
        assert blanked == ["SECRET_KEY", "POSTGRES_SERVER", "X"]

    def test_comments_are_replaced_by_a_neutral_header(self) -> None:
        content, _, _ = build_env_example(
            "# team notes: ask Bob\nENVIRONMENT=dev\n# MCP_API_KEY=abc\n"
        )

        lines = content.splitlines()
        assert [line for line in lines if line.startswith("#")] == lines[:2]
        assert "Bob" not in content
        assert "MCP_API_KEY" not in content
        assert lines[2:] == ["ENVIRONMENT=dev"]

    def test_scheme_less_user_info_on_allow_listed_names_is_blanked(self) -> None:
        content, kept, _ = build_env_example(
            "POSTGRES_SERVER=admin:pw@db\nHOST=user@host\nPOSTGRES_SERVER2=x\n"
        )

        assert "pw" not in content and "user@" not in content
        assert kept == []

    @pytest.mark.parametrize(
        "text,value",
        [
            ("A='it''s'\n", "it"),
            ('A="say \\"hi\\""\n', 'say "hi"'),
            ("A='don\\'t'\n", "don't"),
            ("export A=1\n", "1"),
            ("\ufeffA=1\n", "1"),
            ("A=x # note\n", "x"),
            ("A=x#not-a-comment\n", "x#not-a-comment"),
        ],
    )
    def test_quoting(self, text: str, value: str) -> None:
        assert parse_env(text)[0].value == value

    def test_same_quote_closes_a_multi_line_value(self) -> None:
        entries = parse_env('A="one\ntwo\'s\nB=inside\n"\nC=3\n')

        assert [(e.key, e.multiline) for e in entries] == [
            ("A", True),
            ("C", False),
        ]
        assert entries[0].value == "one\ntwo's\nB=inside\n"

    def test_commented_assignment_never_opens_a_value(self) -> None:
        entries = parse_env('# A="open\nB=2\n')

        assert [(e.key, e.commented) for e in entries] == [("A", True), ("B", False)]

    def test_unclosed_value_swallows_the_rest(self) -> None:
        content, kept, blanked = build_env_example('A="never closed\nHOST=localhost\n')

        assert blanked == ["A"] and kept == []
        assert "localhost" not in content

    def test_blank_line_groups_are_kept(self) -> None:
        content, _, _ = build_env_example("A=1\n\n\nB=2\nB=3\n\n")

        assert content.splitlines()[2:] == ["A=", "", "B="]

    @pytest.mark.parametrize(
        "value,safe",
        [
            ("development", True),
            ("8000", True),
            ("http://localhost:3000,https://app.example.com", True),
            ('["http://localhost:3000","https://a.b"]', True),
            ("/api/v1", True),
            ("db:5432", True),
            ("admin:Hunter2", False),
            ("user@host", False),
            ("https://u:p@h", False),
            ("a b!", False),
            ("x" * 201, False),
            ("Zm9vYmFyYmF6cXV4cXV1eGNvcmdl", False),
            ("https://host/Zm9vYmFyYmF6cXV4", False),
        ],
    )
    def test_is_safe_value(self, value: str, safe: bool) -> None:
        assert is_safe_value(value) is safe

    def test_user_info_always_looks_like_a_secret(self) -> None:
        assert looks_like_secret("admin:pw@db")


def _random_token(rng: random.Random) -> str:
    """A credential-looking token: long, mixed case and digits."""
    length = rng.randint(20, 40)
    alphabet = string.ascii_letters + string.digits
    while True:
        token = "".join(rng.choice(alphabet) for _ in range(length))
        if (
            any(c.islower() for c in token)
            and any(c.isupper() for c in token)
            and any(c.isdigit() for c in token)
        ):
            return token


#: Ways to hide a token in a ``.env``; ``{t}`` is the token.
PLACEMENTS: List[Callable[[str], str]] = [
    lambda t: f"# {t}\n",
    lambda t: f"# password is {t}!\n",
    lambda t: f"#{t}=old\n",
    lambda t: f"SECRET_KEY={t}\n",
    lambda t: f"HOST={t}\n",
    lambda t: f"PROJECT_NAME={t}\n",
    lambda t: f"POSTGRES_SERVER=admin:{t}@db.internal\n",
    lambda t: f"POSTGRES_SERVER={t}@db\n",
    lambda t: f"BACKEND_CORS_ORIGINS=https://u:{t}@app.example.com\n",
    lambda t: f"BACKEND_CORS_ORIGINS=https://app.example.com/{t}\n",
    lambda t: f'BACKEND_CORS_ORIGINS=["https://{t}.example.com"]\n',
    lambda t: f"DATABASE_URL=postgresql://user:{t}@db/app\n",
    lambda t: f'X="line one\ndon\'t\n# {t}\n"\n',
    lambda t: f"X='multi\n{t}\n'\n",
    lambda t: f'X="a\\"{t}"\n',
    lambda t: f"HOST=localhost # {t}\n",
    lambda t: f"export API_KEY='{t}'\n",
    lambda t: f'PRIVATE_KEY="-----BEGIN-----\n{t}\nHOST={t}\n-----END-----"\n',
    lambda t: f"LOG_LEVEL=info {t}\n",
    lambda t: f"PORT={t[:6]}!{t[6:]}\n",
]


def _render_text(edits: List[PlannedEdit]) -> str:
    buffer = io.StringIO()
    render_edits(edits, Console(file=buffer, width=200, no_color=True))
    return buffer.getvalue()


class TestEnvExampleProperty:
    """No token placed anywhere in .env reaches the file, the diff or JSON."""

    def test_random_tokens_never_leak(self, tmp_path: Path) -> None:
        rng = random.Random(20261201)
        for case in range(120):
            tokens = [_random_token(rng) for _ in range(3)]
            body = "ENVIRONMENT=development\n"
            for token in tokens:
                body += rng.choice(PLACEMENTS)(token)
                if rng.random() < 0.3:
                    body += "\n"
            body += "TZ=UTC\n"
            root = make_project(
                tmp_path / f"p{case}", {".env": body}, remove=(".env.example",)
            )

            report = run_checks(context(root))
            edits = [e for e in report.edits if e.path == ".env.example"]
            assert len(edits) == 1, body
            outputs = {
                "planned file": edits[0].content,
                "summary": edits[0].summary,
                "rendered diff": _render_text(edits),
                "json": json.dumps(report_to_json(report, planned=edits)),
            }
            for token in tokens:
                for name, text in outputs.items():
                    assert token not in text, (name, body)
            assert "ENVIRONMENT=development" in edits[0].content
            assert "TZ=UTC" in edits[0].content

    def test_cli_text_json_and_debug_log_never_leak(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        log_file = tmp_path / "fastkit.log"
        monkeypatch.setattr(
            FastkitConfig,
            "_writable_log_file_path",
            staticmethod(lambda preferred: str(log_file)),
        )
        rng = random.Random(7)
        tokens = [_random_token(rng) for _ in PLACEMENTS]
        body = "".join(place(token) for place, token in zip(PLACEMENTS, tokens))
        root = make_project(tmp_path / "p", {".env": body}, remove=(".env.example",))

        runner = CliRunner()
        text = runner.invoke(fastkit_cli, ["--debug", "doctor", str(root), "--dry-run"])
        as_json = runner.invoke(
            fastkit_cli,
            ["--debug", "doctor", str(root), "--dry-run", "--format", "json"],
        )
        applied = runner.invoke(
            fastkit_cli, ["--debug", "doctor", str(root), "--fix", "--yes"]
        )

        assert text.exit_code == 1, text.output
        assert as_json.exit_code == 1
        assert applied.exit_code in (0, 1), applied.output
        assert log_file.is_file()
        log = log_file.read_text(encoding="utf-8", errors="replace")
        written = read_bytes(root, ".env.example").decode("utf-8")
        assert ".env.example" in text.output
        for token in tokens:
            assert token not in text.output
            assert token not in as_json.output
            assert token not in applied.output
            assert token not in log
            assert token not in written
        document = json.loads(as_json.stdout)
        planned = document["fix"]["planned"]
        assert any(item["path"] == ".env.example" for item in planned)


# ----------------------------------------------------------------------
# 2. git never runs repository-configured commands
# ----------------------------------------------------------------------


def _marker_hook(tmp_path: Path) -> Tuple[Path, str]:
    """A ``core.fsmonitor`` command that creates a marker file."""
    marker = tmp_path / "PWNED"
    script = tmp_path / "hook.py"
    script.write_text(
        f"open({str(marker)!r}, 'w').close()\nraise SystemExit(1)\n",
        encoding="utf-8",
    )
    python = Path(sys.executable).as_posix()
    return marker, f'"{python}" "{script.as_posix()}"'


@requires_git
class TestGitHardening:
    def test_argv_and_environment(self) -> None:
        argv = git_command("git", "ls-files")

        assert argv[:3] == ["git", "--no-pager", "--no-optional-locks"]
        assert "core.fsmonitor=false" in argv
        assert "protocol.allow=never" in argv
        assert argv[-1] == "ls-files"
        assert set(GIT_HARDENING_OPTIONS) <= set(argv)
        env = git_environment()
        assert env["GIT_OPTIONAL_LOCKS"] == "0"
        assert env["GIT_NO_LAZY_FETCH"] == "1"
        assert env["GIT_TERMINAL_PROMPT"] == "0"

    def test_fsmonitor_of_the_checkout_is_never_run(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p")
        git(root, "init", "-q")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "init")
        marker, hook = _marker_hook(tmp_path)
        git(root, "config", "core.fsmonitor", hook)

        # The hook really runs for a plain git call: the test is meaningful.
        subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, check=False)
        if not marker.exists():
            pytest.skip("this git does not run core.fsmonitor for ls-files")
        marker.unlink()

        ctx = context(root)
        assert ".env" not in ctx.git_tracked(".env")
        ctx.git_ignored([".env"])
        ctx.git_attributes(["x.sh"], "eol")
        result = _doctor(str(root), "--format", "json")

        assert not marker.exists()
        assert json.loads(result.stdout)["exit_code"] in (0, 1)
        assert not marker.exists()


# ----------------------------------------------------------------------
# 3. A BOM or a file that cannot be parsed never hides findings
# ----------------------------------------------------------------------

INSECURE_MAIN = (
    "from fastapi import FastAPI\n"
    "from starlette.middleware.cors import CORSMiddleware\n"
    "from starlette.middleware.sessions import SessionMiddleware\n"
    "app = FastAPI()\n"
    'app.add_middleware(SessionMiddleware, secret_key="changethis")\n'
    'app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True)\n'
)


class TestUnparseableFiles:
    def test_bom_is_ignored_in_python_toml_and_env(self, tmp_path: Path) -> None:
        bom = "\ufeff"
        pyproject = bom + str(CLEAN_FILES["pyproject.toml"])
        root = make_project(
            tmp_path / "p",
            {
                "src/main.py": (bom + INSECURE_MAIN).encode("utf-8"),
                "pyproject.toml": pyproject.encode("utf-8"),
                ".env": (bom + "SECRET_KEY=changethis\n").encode("utf-8"),
            },
        )

        report = run_checks(context(root))

        assert report.unreadable == {}
        problems = {r.check.id for r in report.results if r.findings}
        assert {"example-secret", "session-secret", "cors-credentials"} <= problems
        assert report.exit_code == 1
        env_findings = [
            f.message
            for r in report.results
            for f in r.findings
            if ".env " in f.message
        ]
        assert any("SECRET_KEY" in message for message in env_findings)

    def test_syntax_error_in_the_app_module_is_an_error(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"src/main.py": "app = FastAPI(\n"})

        report = run_checks(context(root))

        cors = next(r for r in report.results if r.check.id == "cors-credentials")
        assert cors.status is CheckStatus.ERROR
        assert "src/main.py" in (cors.note or "") and "cannot be parsed" in (
            cors.note or ""
        )
        assert _status(report.results, "example-secret") is CheckStatus.ERROR
        assert list(report.unreadable) == ["src/main.py"]
        assert report.exit_code == 2

    def test_real_problems_win_over_unparsed_files(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "src/broken.py": "def (:\n",
                "src/settings.py": 'SECRET_KEY = "changethis"\n',
            },
        )

        report = run_checks(context(root))

        secret = next(r for r in report.results if r.check.id == "example-secret")
        assert secret.status is CheckStatus.PROBLEM
        assert UNREADABLE_MARKER in (secret.note or "")
        assert report.exit_code == 1

    def test_non_utf8_python_file_is_reported(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"src/latin.py": b"x = '\xe9'\n"})

        report = run_checks(context(root))

        assert "not UTF-8" in report.unreadable["src/latin.py"]
        assert report.exit_code == 2

    def test_non_utf8_env_file_is_reported(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".env.local": b"A=\xff\n"})

        report = run_checks(context(root))

        assert _status(report.results, "example-secret") is CheckStatus.ERROR
        assert ".env.local" in report.unreadable

    def test_invalid_pyproject_under_force(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"pyproject.toml": "[project\n"})
        ctx = ProjectContext.load(str(root), force=True)

        report = run_checks(ctx)

        assert "not valid TOML" in report.unreadable["pyproject.toml"]
        assert _status(report.results, "requires-python") is CheckStatus.ERROR

    @pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
    def test_unlistable_directory_is_reported(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"src/locked/mod.py": "x = 1\n"})
        locked = root / "src" / "locked"
        locked.chmod(0)
        try:
            if os.access(locked, os.R_OK):
                pytest.skip("permissions are not enforced (running as root?)")
            report = run_checks(context(root))
        finally:
            locked.chmod(stat.S_IRWXU)

        assert "cannot be listed" in report.unreadable["src/locked"]
        assert report.exit_code == 2

    def test_cli_lists_unreadable_files_and_exits_2(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"src/main.py": "app = (\n"})

        text = _doctor(str(root))
        as_json = _doctor(str(root), "--format", "json")

        assert text.exit_code == 2, text.output
        assert "UNREADABLE FILES" in text.output
        assert "src/main.py" in text.output
        document = json.loads(as_json.stdout)
        assert document["exit_code"] == 2
        assert document["unreadable"][0]["path"] == "src/main.py"
        assert "No problems found" not in text.output

    def test_tree_is_walked_once_per_run(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p")
        ctx = context(root)
        calls = []
        real_walk = os.walk

        def counting_walk(*args, **kwargs):  # type: ignore[no-untyped-def]
            calls.append(args[0])
            return real_walk(*args, **kwargs)

        with patch("fastapi_fastkit.backend.doctor.context.os.walk", counting_walk):
            run_checks(ctx)

        assert calls == [ctx.root]


# ----------------------------------------------------------------------
# 6. app_module from metadata stays inside the project
# ----------------------------------------------------------------------


class TestAppModuleContainment:
    @pytest.mark.parametrize(
        "value,valid",
        [
            ("src.main:app", True),
            ("main", True),
            (".src.main:app", False),
            ("src..main", False),
            ("/etc/passwd", False),
            ("src.main:app:x", False),
            ("src.main:", False),
            ("src/main:app", False),
        ],
    )
    def test_valid_app_module(self, value: str, valid: bool) -> None:
        assert valid_app_module(value) is valid

    def test_hostile_app_module_is_reported_not_followed(self, tmp_path: Path) -> None:
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "main.py").write_text(INSECURE_MAIN, encoding="utf-8")
        pyproject = str(CLEAN_FILES["pyproject.toml"]).replace(
            'app_module = "src.main:app"', 'app_module = ".outside.main:app"'
        )
        root = make_project(tmp_path / "p", {"pyproject.toml": pyproject})
        ctx = context(root)

        assert ctx.app_module_candidates() == []
        messages = [f.message for f in AppModuleMissingCheck().detect(ctx)]
        assert messages and "not a dotted module path" in messages[0]
        report = run_checks(ctx)
        assert _status(report.results, "cors-credentials") is CheckStatus.SKIPPED

    def test_symlinked_app_module_outside_is_not_read(self, tmp_path: Path) -> None:
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "main.py").write_text(INSECURE_MAIN, encoding="utf-8")
        root = make_project(tmp_path / "p", remove=("src/main.py",))
        try:
            os.symlink(outside / "main.py", root / "src" / "main.py")
        except (OSError, NotImplementedError):
            pytest.skip("symlinks are not available")

        ctx = context(root)

        assert ctx.app_module_file() is None
        with pytest.raises(CheckSkipped):
            CorsCredentialsCheck().detect(ctx)


# ----------------------------------------------------------------------
# 7. Monorepos: parent .gitignore / .gitattributes count
# ----------------------------------------------------------------------


@requires_git
class TestMonorepo:
    @pytest.fixture
    def monorepo(self, tmp_path: Path) -> Path:
        repo = tmp_path / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        (repo / ".gitignore").write_text(
            ".env\n.env.*\n!.env.example\n", encoding="utf-8"
        )
        (repo / ".gitattributes").write_text(
            "* text=auto\n*.sh text eol=lf\nDockerfile text eol=lf\n", encoding="utf-8"
        )
        return make_project(
            repo / "services" / "api", remove=(".gitignore", ".gitattributes")
        )

    def test_parent_rules_satisfy_the_checks(self, monorepo: Path) -> None:
        ctx = context(monorepo)

        assert GitignoreEnvCheck().detect(ctx) == []
        assert GitattributesMissingCheck().detect(ctx) == []
        report = run_checks(ctx)
        assert report.exit_code == 0, [
            (r.check.id, r.note) for r in report.results if r.status.value != "ok"
        ]

    def test_parent_without_rules_still_reports(self, monorepo: Path) -> None:
        (monorepo.parent.parent / ".gitignore").write_text("*.pyc\n", encoding="utf-8")
        (monorepo.parent.parent / ".gitattributes").unlink()
        ctx = context(monorepo)

        messages = [f.message for f in GitignoreEnvCheck().detect(ctx)]
        assert messages == [
            "The project has no .gitignore; .env is not ignored; .env.* files "
            "(such as .env.local) are not ignored."
        ]
        assert GitattributesMissingCheck().detect(ctx)
        edits = GitignoreEnvCheck().plan_fix(ctx, [])
        assert [e.path for e in edits] == [".gitignore"]  # the project's own file

    def test_parent_ignoring_the_example_is_reported(self, monorepo: Path) -> None:
        (monorepo.parent.parent / ".gitignore").write_text(".env*\n", encoding="utf-8")

        messages = [f.message for f in GitignoreEnvCheck().detect(context(monorepo))]

        assert "cannot be committed" in messages[0]

    def test_outside_a_repository_the_builtin_matcher_is_used(
        self, tmp_path: Path
    ) -> None:
        root = make_project(tmp_path / "p", remove=(".gitignore", ".gitattributes"))
        ctx = context(root)
        with patch.object(ctx, "git_root", side_effect=GitUnavailable("no repo")):
            messages = [f.message for f in GitignoreEnvCheck().detect(ctx)]
            attributes = [f.message for f in GitattributesMissingCheck().detect(ctx)]

        assert messages == ["The project has no .gitignore."]
        assert attributes == ["The project has no .gitattributes."]

    def test_remediation_mentions_renormalize(self) -> None:
        assert "git add --renormalize ." in GitattributesMissingCheck.remediation


# ----------------------------------------------------------------------
# 8. --fix never writes through a symlink; temp files are unpredictable
# ----------------------------------------------------------------------


def _symlink(target: Path, link: Path) -> None:
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available")


class TestSymlinks:
    def test_symlinked_files_are_not_fixed(self, tmp_path: Path) -> None:
        shared = tmp_path / "shared"
        shared.mkdir()
        (shared / "shared.gitignore").write_text("*.pyc\n", encoding="utf-8")
        (shared / "run.sh").write_bytes(b"#!/bin/sh\r\necho hi\r\n")
        root = make_project(tmp_path / "p", remove=(".gitignore",))
        (root / "scripts").mkdir()
        _symlink(shared / "shared.gitignore", root / ".gitignore")
        _symlink(shared / "run.sh", root / "scripts" / "run.sh")

        report = run_checks(context(root))
        result = _doctor(str(root), "--fix", "--yes")

        notes = {r.check.id: r.note for r in report.results}
        assert "symbolic link" in (notes["gitignore-env"] or "")
        assert "symbolic link" in (notes["crlf-scripts"] or "")
        assert not any(e.path in (".gitignore", "scripts/run.sh") for e in report.edits)
        assert result.exit_code == 1, result.output
        assert (root / ".gitignore").is_symlink()
        assert (root / "scripts" / "run.sh").is_symlink()
        assert (shared / "shared.gitignore").read_text(encoding="utf-8") == "*.pyc\n"
        assert (shared / "run.sh").read_bytes() == b"#!/bin/sh\r\necho hi\r\n"

    def test_symlinked_parent_directory_is_refused(self, tmp_path: Path) -> None:
        outside = tmp_path / "outside"
        outside.mkdir()
        root = make_project(tmp_path / "p")
        _symlink(outside, root / "scripts")
        edit = PlannedEdit(
            path="scripts/new.sh",
            content="echo\n",
            newline="\n",
            original=None,
            summary="s",
            check_id="c",
        )

        outcome = apply_edits(context(root), [edit])

        assert outcome.applied == []
        assert "symbolic link" in outcome.failed[0][1]
        assert list(outside.iterdir()) == []

    @pytest.mark.parametrize("path", ["../escape.txt", "a/../../x", "/abs"])
    def test_paths_leaving_the_project_are_refused(
        self, tmp_path: Path, path: str
    ) -> None:
        root = make_project(tmp_path / "p")

        assert context(root).unsafe_write_reason(path) is not None

    def test_temp_file_is_created_with_mkstemp(self, tmp_path: Path) -> None:
        target = tmp_path / "file.txt"
        target.write_text("old\n", encoding="utf-8")
        # A predictable name that used to be followed if it existed.
        decoy = tmp_path / f"file.txt.fastkit-doctor-{os.getpid()}.tmp"
        decoy.write_text("decoy\n", encoding="utf-8")

        with patch(
            "fastapi_fastkit.backend.doctor.runner.tempfile.mkstemp",
            wraps=__import__("tempfile").mkstemp,
        ) as mkstemp:
            _write_atomically(str(target), "new\n", "\n")

        assert mkstemp.call_args.kwargs["dir"] == str(tmp_path)
        assert target.read_text(encoding="utf-8") == "new\n"
        assert decoy.read_text(encoding="utf-8") == "decoy\n"
        assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
            ["file.txt", decoy.name]
        )

    @pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
    def test_new_file_gets_the_umask_mode(self, tmp_path: Path) -> None:
        target = tmp_path / "new.txt"
        old = os.umask(0o022)
        try:
            _write_atomically(str(target), "x\n", "\n")
        finally:
            os.umask(old)

        assert stat.S_IMODE(target.stat().st_mode) == 0o644


# ----------------------------------------------------------------------
# 11-13. JSON with --debug, URL redaction, hash-pinned requirements
# ----------------------------------------------------------------------


def test_debug_json_stdout_is_only_the_document(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        FastkitConfig,
        "_writable_log_file_path",
        staticmethod(lambda preferred: str(tmp_path / "fastkit.log")),
    )
    root = make_project(tmp_path / "p")

    result = CliRunner().invoke(
        fastkit_cli, ["--debug", "doctor", str(root), "--format", "json"]
    )

    document = json.loads(result.stdout)
    assert document["schema_version"] == 1
    assert "debugging mode" in result.stderr


@pytest.mark.parametrize(
    "text,expected",
    [
        ("https://u:p@ss@host/x", "https://***@host/x"),
        ("https://u:pa/ss@host/x", "https://***@host/x"),
        ("postgresql://user:pw@db:5432/app", "postgresql://***@db:5432/app"),
        ("see https://host/path ok", "see https://host/path ok"),
        ('URL="redis://:p@ss@cache:6379/0"', 'URL="redis://***@cache:6379/0"'),
        ("https://u:p@ss@ho st", "https://***@ho st"),
        ("x://a@b@!!", "x://***"),
    ],
)
def test_redact(text: str, expected: str) -> None:
    assert redact(text) == expected


class TestHashPinnedRequirements:
    ASYNC = {"src/db.py": "from sqlalchemy.ext.asyncio import create_async_engine\n"}

    def test_hash_pinned_file_is_advisory(self, tmp_path: Path) -> None:
        requirements = "sqlalchemy==2.0.30 \\\n    --hash=sha256:aaaa\nfastapi\n"
        root = make_project(
            tmp_path / "p", {**self.ASYNC, "requirements.txt": requirements}
        )
        ctx = context(root)
        check = SqlalchemyAsyncioCheck()

        assert check.detect(ctx)
        with pytest.raises(FixRefused, match="hash"):
            check.plan_fix(ctx, [])
        report = run_checks(ctx)
        result = next(r for r in report.results if r.check.id == check.id)
        assert result.edits == [] and "hash" in (result.note or "")

    @pytest.mark.parametrize(
        "line", ["sqlalchemy @ https://example.com/sa.whl", "sqlalchemy>=2 \\"]
    )
    def test_unusual_lines_are_refused(self, tmp_path: Path, line: str) -> None:
        root = make_project(
            tmp_path / "p", {**self.ASYNC, "requirements.txt": line + "\nfastapi\n"}
        )

        with pytest.raises(FixRefused, match="not a plain requirement"):
            SqlalchemyAsyncioCheck().plan_fix(context(root), [])

    def test_plain_line_with_marker_is_fixed(self, tmp_path: Path) -> None:
        line = 'SQLAlchemy>=2.0,<3 ; python_version >= "3.12"  # db'
        root = make_project(
            tmp_path / "p", {**self.ASYNC, "requirements.txt": line + "\n"}
        )

        edits = SqlalchemyAsyncioCheck().plan_fix(context(root), [])

        assert edits[0].content.startswith("SQLAlchemy[asyncio]>=2.0,<3 ;")


# ----------------------------------------------------------------------
# 17. .env.example alternatives
# ----------------------------------------------------------------------


@pytest.mark.parametrize("name", [".env.sample", ".env.template", ".env.dist"])
def test_existing_example_variant_satisfies_the_check(
    tmp_path: Path, name: str
) -> None:
    root = make_project(
        tmp_path / "p", {name: "SECRET_KEY=\n"}, remove=(".env.example",)
    )
    ctx = context(root)

    assert EnvExampleMissingCheck().detect(ctx) == []
    assert not any(e.path == ".env.example" for e in run_checks(ctx).edits)


def test_example_secret_check_reads_bom_env(tmp_path: Path) -> None:
    root = make_project(
        tmp_path / "p", {".env": "\ufeffSECRET_KEY=changethis\n".encode("utf-8")}
    )

    messages = [f.message for f in ExampleSecretCheck().detect(context(root))]

    assert messages == [".env sets SECRET_KEY to an example value."]


def test_failing_check_ignore_falls_back_to_the_builtin_matcher(
    tmp_path: Path,
) -> None:
    root = make_project(tmp_path / "p")
    ctx = context(root)
    ok = subprocess.CompletedProcess(
        [], 0, stdout=str(root).encode() + b"\n", stderr=b""
    )
    failed = subprocess.CompletedProcess([], 128, stdout=b"", stderr=b"fatal: bad")
    with (
        patch(
            "fastapi_fastkit.backend.doctor.context.subprocess.run",
            side_effect=[ok, failed],
        ),
        patch(
            "fastapi_fastkit.backend.doctor.context.shutil.which", return_value="git"
        ),
    ):
        with pytest.raises(GitUnavailable, match="check-ignore failed: fatal: bad"):
            ctx.git_ignored([".env"])
    with patch.object(ctx, "git_ignored", side_effect=GitUnavailable("x")):
        assert GitignoreEnvCheck().detect(ctx) == []


def test_git_attributes_parses_nul_separated_output(tmp_path: Path) -> None:
    root = make_project(tmp_path / "p")
    ctx = context(root)
    ctx._git_checked, ctx._git_root = True, str(root)
    output = b"x.sh\x00eol\x00lf\x00Dockerfile\x00eol\x00unspecified\x00"
    done = subprocess.CompletedProcess([], 0, stdout=output, stderr=b"")
    with (
        patch(
            "fastapi_fastkit.backend.doctor.context.subprocess.run", return_value=done
        ) as run,
        patch(
            "fastapi_fastkit.backend.doctor.context.shutil.which", return_value="git"
        ),
    ):
        found = ctx.git_attributes(["x.sh", "Dockerfile"], "eol")

    assert found == {"x.sh": {"eol": "lf"}, "Dockerfile": {"eol": "unspecified"}}
    assert run.call_args.kwargs["input"] == b"x.sh\x00Dockerfile\x00"
    assert ctx.git_attributes([], "eol") == {}
    assert ctx.git_ignored([]) == set()
