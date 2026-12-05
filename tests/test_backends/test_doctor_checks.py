# --------------------------------------------------------------------------
# Unit tests of every ``fastkit doctor`` check: it detects the problem,
# stays quiet on a clean project, fixes it (when fixable) and finds nothing
# left on a second run.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
import stat
from pathlib import Path
from typing import List
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.doctor import (
    Check,
    CheckSkipped,
    CheckStatus,
    FixRefused,
    ProjectContext,
    apply_edits,
    run_checks,
)
from fastapi_fastkit.backend.doctor.checks_code import (
    AppModuleMissingCheck,
    CorsCredentialsCheck,
    McpAuthCheck,
    McpDemoUsersCheck,
    PrometheusLifespanCheck,
)
from fastapi_fastkit.backend.doctor.checks_files import (
    CrlfScriptsCheck,
    GitattributesMissingCheck,
    PreCommitPythonCheck,
    RequiresPythonCheck,
    SqlalchemyAsyncioCheck,
    is_lf_only_file,
    python_floor,
    with_asyncio_extra,
)
from fastapi_fastkit.backend.doctor.checks_secrets import (
    EnvExampleMissingCheck,
    EnvTrackedCheck,
    ExampleSecretCheck,
    GitignoreEnvCheck,
    SessionSecretCheck,
    append_lines,
    gitignore_ignores,
)
from fastapi_fastkit.backend.doctor.envfile import (
    build_env_example,
    looks_like_secret,
    parse_env,
)
from fastapi_fastkit.backend.doctor.known import KNOWN_EXAMPLE_SECRETS
from fastapi_fastkit.backend.project_builder.config_generator import (
    PUBLIC_EXAMPLE_SECRET_KEYS,
    DynamicConfigGenerator,
)
from tests.test_backends.doctor_helpers import (
    CLEAN_PYPROJECT,
    DEFAULT_METADATA,
    TEMPLATE_ROOT,
    context,
    git_init_and_commit,
    make_project,
    read_bytes,
    requires_git,
)


def _fix_and_recheck(check: Check, root: Path) -> None:
    """Apply the check's fix, then assert a second run finds nothing."""
    ctx = context(root)
    findings = check.detect(ctx)
    assert findings
    edits = check.plan_fix(ctx, findings)
    assert edits
    outcome = apply_edits(ctx, edits)
    assert outcome.failed == []
    second = context(root)
    assert check.detect(second) == []
    # idempotent: nothing more to change
    report = run_checks(second, [check])
    assert report.results[0].status is CheckStatus.OK
    assert report.edits == []


def _messages(check: Check, root: Path) -> List[str]:
    return [f.message for f in check.detect(context(root))]


# ----------------------------------------------------------------------
# 1. env-tracked
# ----------------------------------------------------------------------


class TestEnvTracked:
    @requires_git
    def test_detects_committed_env(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".env.local": "A=1\n"})
        git_init_and_commit(root, ".env", ".env.local", ".env.example", "src/main.py")

        findings = EnvTrackedCheck().detect(context(root))

        assert len(findings) == 1
        assert findings[0].files == (".env", ".env.local")
        assert "SECRET_KEY" not in findings[0].message

    @requires_git
    def test_example_and_untracked_env_are_fine(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p")
        git_init_and_commit(root, ".env.example", ".gitignore", "src/main.py")

        assert EnvTrackedCheck().detect(context(root)) == []

    @requires_git
    def test_project_in_a_subdirectory_of_the_repository(self, tmp_path: Path) -> None:
        make_project(tmp_path / "repo" / "app")
        git_init_and_commit(tmp_path / "repo", "app/.env")

        findings = EnvTrackedCheck().detect(context(tmp_path / "repo" / "app"))

        assert findings[0].files == (".env",)

    @requires_git
    def test_not_a_git_repository_is_skipped(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p")
        with patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(tmp_path)}):
            ctx = context(root)
            with pytest.raises(CheckSkipped, match="not inside a git repository"):
                EnvTrackedCheck().detect(ctx)

    def test_missing_git_is_skipped(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p")
        with patch(
            "fastapi_fastkit.backend.doctor.context.shutil.which", return_value=None
        ):
            with pytest.raises(CheckSkipped, match="git is not installed"):
                EnvTrackedCheck().detect(context(root))

    def test_is_never_fixable(self) -> None:
        with pytest.raises(FixRefused):
            EnvTrackedCheck().plan_fix(None, [])  # type: ignore[arg-type]


# ----------------------------------------------------------------------
# 2. gitignore-env
# ----------------------------------------------------------------------


class TestGitignoreEnv:
    @pytest.mark.parametrize(
        "lines,name,expected",
        [
            ([".env"], ".env", True),
            (["/.env"], ".env", True),
            (["**/.env"], ".env", True),
            ([".env*"], ".env.example", True),
            ([".env*", "!.env.example"], ".env.example", False),
            (["env"], ".env", False),
            ([".env/"], ".env", False),
            (["config/.env"], ".env", False),
            (["# .env", ""], ".env", False),
            (["\\#.env"], "#.env", True),
            ([".env.*"], ".env.local", True),
        ],
    )
    def test_matcher(self, lines: List[str], name: str, expected: bool) -> None:
        assert gitignore_ignores(lines, name) is expected

    def test_detects_missing_rules(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".gitignore": "__pycache__/\nenv\n"})

        messages = _messages(GitignoreEnvCheck(), root)

        assert len(messages) == 1
        assert ".env is not ignored" in messages[0]
        assert ".env.*" in messages[0]

    def test_detects_ignored_example(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".gitignore": ".env*\n"})

        messages = _messages(GitignoreEnvCheck(), root)

        assert messages == [".env.example is ignored and cannot be committed."]

    def test_clean_gitignore_passes(self, tmp_path: Path) -> None:
        assert _messages(GitignoreEnvCheck(), make_project(tmp_path / "p")) == []

    def test_fix_appends_and_is_idempotent(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".gitignore": "__pycache__/\nenv"})

        _fix_and_recheck(GitignoreEnvCheck(), root)

        text = read_bytes(root, ".gitignore").decode()
        assert text.startswith("__pycache__/\nenv\n\n# Local environment files")
        assert text.endswith(".env\n.env.*\n!.env.example\n")

    def test_fix_keeps_crlf(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".gitignore": b"node_modules/\r\nenv\r\n"})

        _fix_and_recheck(GitignoreEnvCheck(), root)

        data = read_bytes(root, ".gitignore")
        assert data.count(b"\r\n") == data.count(b"\n")
        assert data.endswith(b"!.env.example\r\n")

    def test_fix_creates_missing_gitignore(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".gitignore",))

        assert _messages(GitignoreEnvCheck(), root) == [
            "The project has no .gitignore."
        ]
        _fix_and_recheck(GitignoreEnvCheck(), root)

    def test_unreadable_gitignore_is_skipped(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".gitignore": b"\xff\xfe\x00bad"})

        with pytest.raises(CheckSkipped):
            GitignoreEnvCheck().detect(context(root))

    @pytest.mark.parametrize(
        "text,newline,expected",
        [
            ("", "\n", "a\nb\n"),
            ("x\n", "\n", "x\n\na\nb\n"),
            ("x", "\n", "x\n\na\nb\n"),
            ("x\r\ny\n", "", "x\r\ny\n\r\na\r\nb\r\n"),
        ],
    )
    def test_append_lines(self, text: str, newline: str, expected: str) -> None:
        assert append_lines(text, newline, ["a", "b"]) == expected


# ----------------------------------------------------------------------
# 3. env-example-missing
# ----------------------------------------------------------------------

SECRET_ENV = (
    "# local settings\n"
    "SECRET_KEY=Zm9vYmFyYmF6cXV4cXV1eGNvcmdlZ3JhdWx0\n"
    "ENVIRONMENT=development\n"
    "PORT=8000\n"
    "POSTGRES_PASSWORD=hunter2\n"
    "DATABASE_URL=postgresql://user:pa55@db:5432/app\n"
    'export ANTHROPIC_API_KEY="sk-ant-abc123DEF456ghi789"\n'
    "PROJECT_NAME=AbCdEfGhIjKlMnOpQrStUvWx12\n"
    "# MCP_API_KEY=Xy12Ab34Cd56Ef78Gh90Ij12\n"
    "# old key: Qw12Er34Ty56Ui78Op90As12Df34\n"
    'PRIVATE_KEY="-----BEGIN KEY-----\n'
    "c2VjcmV0c2VjcmV0c2VjcmV0c2VjcmV0\n"
    '-----END KEY-----"\n'
    "DEBUG=true # verbose\n"
    # Found by review: a comment that does not look like a token, a
    # scheme-less user:password@host on an allow-listed name, and an
    # apostrophe inside a multi-line value followed by a "comment" line.
    "# prod db password: Hunter2!\n"
    "POSTGRES_SERVER=admin:Hunter2@db.prod\n"
    'MULTI="first\n'
    "don't\n"
    "# Hunter2-continued\n"
    'last"\n'
    "HOST=localhost\n"
)

SECRET_VALUES = [
    "Zm9vYmFyYmF6cXV4cXV1eGNvcmdlZ3JhdWx0",
    "hunter2",
    "pa55",
    "sk-ant-abc123DEF456ghi789",
    "AbCdEfGhIjKlMnOpQrStUvWx12",
    "Xy12Ab34Cd56Ef78Gh90Ij12",
    "Qw12Er34Ty56Ui78Op90As12Df34",
    "c2VjcmV0c2VjcmV0c2VjcmV0c2VjcmV0",
    "Hunter2",
    "db.prod",
    "continued",
]


class TestEnvExampleMissing:
    def test_detects_missing_example(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".env.example",))

        assert _messages(EnvExampleMissingCheck(), root) == [
            "There is no .env.example next to .env."
        ]

    def test_example_present_passes(self, tmp_path: Path) -> None:
        assert _messages(EnvExampleMissingCheck(), make_project(tmp_path / "p")) == []

    def test_no_env_is_skipped(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".env", ".env.example"))

        with pytest.raises(CheckSkipped):
            EnvExampleMissingCheck().detect(context(root))

    def test_fix_never_copies_a_secret(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p", {".env": SECRET_ENV}, remove=(".env.example",)
        )
        ctx = context(root)
        edits = EnvExampleMissingCheck().plan_fix(
            ctx, EnvExampleMissingCheck().detect(ctx)
        )

        content = edits[0].content
        for secret in SECRET_VALUES:
            assert secret not in content
            assert secret not in edits[0].summary
        assert "SECRET_KEY=\n" in content
        assert "ENVIRONMENT=development\n" in content
        assert "PORT=8000\n" in content
        assert "DEBUG=true\n" in content
        assert "export ANTHROPIC_API_KEY=\n" in content
        assert "PROJECT_NAME=\n" in content  # value looks like a secret
        # Comments and commented-out assignments are dropped (fail closed).
        assert "MCP_API_KEY" not in content
        assert "local settings" not in content
        assert "old key" not in content
        assert "PRIVATE_KEY=\n" in content
        assert "END KEY" not in content
        assert "POSTGRES_SERVER=\n" in content  # user info: blanked
        assert "MULTI=\n" in content
        assert "HOST=localhost\n" in content
        assert "don't" not in content
        # Only the header is a comment.
        comments = [line for line in content.splitlines() if line.startswith("#")]
        assert comments == content.splitlines()[: len(comments)] and len(comments) == 2

    def test_fix_and_second_run(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".env.example",))

        _fix_and_recheck(EnvExampleMissingCheck(), root)

        assert read_bytes(root, ".env.example").endswith(b"SECRET_KEY=\n")

    def test_unreadable_env_refuses_the_fix(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p", {".env": b"\xff\xfeA=1"}, remove=(".env.example",)
        )
        ctx = context(root)

        with pytest.raises(FixRefused):
            EnvExampleMissingCheck().plan_fix(ctx, [])

    def test_parse_env_forms(self) -> None:
        entries = parse_env(
            "A=1\nexport B='two words' # c\n# C=3\nD=x #y\nE=\"open\nstill\"\nF=6\n"
        )

        assert [(e.key, e.value, e.commented) for e in entries] == [
            ("A", "1", False),
            ("B", "two words", False),
            ("C", "3", True),
            ("D", "x", False),
            ("E", "open\nstill", False),
            ("F", "6", False),
        ]

    @pytest.mark.parametrize(
        "value,expected",
        [
            ("development", False),
            ("8000", False),
            ("http://localhost:3000,https://app.example.com", False),
            ("postgresql://u:p@db/app", True),
            ("Zm9vYmFyYmF6cXV4cXV1eGNvcmdl", True),
            ("abcdefghijklmnopqrstuvwxyz", False),
        ],
    )
    def test_looks_like_secret(self, value: str, expected: bool) -> None:
        assert looks_like_secret(value) is expected

    def test_build_env_example_reports_keys(self) -> None:
        _, kept, blanked = build_env_example("ENVIRONMENT=dev\nSECRET_KEY=x\n\n\n")

        assert kept == ["ENVIRONMENT"]
        assert blanked == ["SECRET_KEY"]


# ----------------------------------------------------------------------
# 4. example-secret
# ----------------------------------------------------------------------


class TestExampleSecret:
    @pytest.mark.parametrize("value", sorted(KNOWN_EXAMPLE_SECRETS))
    def test_detects_example_value_in_env(self, tmp_path: Path, value: str) -> None:
        root = make_project(tmp_path / "p", {".env": f"SECRET_KEY={value}\n"})

        messages = _messages(ExampleSecretCheck(), root)

        assert messages == [".env sets SECRET_KEY to an example value."]
        assert value not in messages[0]

    def test_detects_env_variants_but_not_examples(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                ".env.production": "SESSION_SECRET_KEY='change-me-in-production'\n",
                ".env.example": "SECRET_KEY=changethis\n",
                ".env.sample": "SECRET_KEY=changethis\n",
            },
        )

        assert _messages(ExampleSecretCheck(), root) == [
            ".env.production sets SESSION_SECRET_KEY to an example value."
        ]

    def test_detects_hard_coded_values(self, tmp_path: Path) -> None:
        code = (
            "import os\n"
            "from pydantic import Field\n"
            "\n"
            "class Settings:\n"
            '    SECRET_KEY: str = "your-secret-key-here-change-in-production"\n'
            '    OTHER = Field(default="changethis")\n'
            "\n"
            'KEY = os.getenv("JWT_SECRET", "changethis-please-use-openssl-rand-hex-32")\n'
            'def sign(data, key="changethis", *, alt="your-secret-key-here"):\n'
            "    return data\n"
            'self_key = os.environ.get("X", "change-me-in-production")\n'
        )
        root = make_project(tmp_path / "p", {"src/core/config.py": code})

        messages = _messages(ExampleSecretCheck(), root)

        assert messages == [
            "src/core/config.py:5 sets SECRET_KEY to an example value.",
            "src/core/config.py:6 sets default to an example value.",
            "src/core/config.py:8 sets JWT_SECRET to an example value.",
            "src/core/config.py:9 sets alt to an example value.",
            "src/core/config.py:9 sets key to an example value.",
            "src/core/config.py:11 sets X to an example value.",
        ]
        for value in KNOWN_EXAMPLE_SECRETS:
            assert all(value not in m for m in messages)

    def test_guards_tests_and_comments_do_not_count(self, tmp_path: Path) -> None:
        guard = (
            "KNOWN_EXAMPLE_SECRET_KEYS = frozenset({'changethis', 'changethis-please-use-openssl-rand-hex-32'})\n"
            "def check(value):\n"
            "    if value == 'changethis':\n"
            "        raise ValueError('example key')\n"
            "# SECRET_KEY = 'changethis'\n"
        )
        root = make_project(
            tmp_path / "p",
            {
                "src/core/config.py": guard,
                "tests/test_config.py": "Settings(SECRET_KEY='changethis')\n",
                "src/broken.py": "def (:\n",
            },
        )

        assert _messages(ExampleSecretCheck(), root) == []

    def test_virtualenvs_are_not_scanned(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                ".venv/lib/x.py": "SECRET_KEY = 'changethis'\n",
                "myenv/pyvenv.cfg": "home = /usr\n",
                "myenv/lib/y.py": "SECRET_KEY = 'changethis'\n",
            },
        )

        assert _messages(ExampleSecretCheck(), root) == []

    def test_is_advisory(self) -> None:
        assert ExampleSecretCheck.fixable is False
        assert "token_urlsafe" in ExampleSecretCheck.remediation
        assert "log in again" in ExampleSecretCheck.remediation


# ----------------------------------------------------------------------
# 5. app-module-missing
# ----------------------------------------------------------------------


class TestAppModuleMissing:
    def test_detects_missing_module(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=("src/main.py",))

        assert _messages(AppModuleMissingCheck(), root) == [
            "app_module = src.main:app but src/main.py / src/main/__init__.py "
            "does not exist."
        ]

    def test_module_or_package_passes(self, tmp_path: Path) -> None:
        assert _messages(AppModuleMissingCheck(), make_project(tmp_path / "a")) == []
        package = make_project(
            tmp_path / "b",
            {"src/main/__init__.py": ""},
            remove=("src/main.py",),
        )
        assert _messages(AppModuleMissingCheck(), package) == []

    def test_no_app_module_recorded_is_skipped(self, tmp_path: Path) -> None:
        pyproject = CLEAN_PYPROJECT.replace('app_module = "src.main:app"\n', "")
        root = make_project(tmp_path / "p", {"pyproject.toml": pyproject})

        with pytest.raises(CheckSkipped, match="no app_module"):
            AppModuleMissingCheck().detect(context(root))

    def test_without_metadata_is_skipped(self, tmp_path: Path) -> None:
        pyproject = CLEAN_PYPROJECT.replace(DEFAULT_METADATA, "")
        root = make_project(tmp_path / "p", {"pyproject.toml": pyproject})
        ctx = ProjectContext.load(str(root), force=True)

        with pytest.raises(CheckSkipped, match="metadata"):
            AppModuleMissingCheck().detect(ctx)


# ----------------------------------------------------------------------
# 6. mcp-auth / mcp-demo-users
# ----------------------------------------------------------------------

MCP_PYPROJECT = CLEAN_PYPROJECT.replace(
    'template = "fastapi-empty"', 'template = "fastapi-mcp"'
)

OLD_MCP_ROUTER = """from fastapi import FastAPI
from fastapi_mcp import FastApiMCP


def create_mcp_router(app: FastAPI) -> FastApiMCP:
    mcp = FastApiMCP(app)
    return mcp
"""

NEW_MCP_ROUTER = """from fastapi import Depends, FastAPI
from fastapi_mcp import AuthConfig, FastApiMCP

from src.auth.dependencies import verify_mcp_access


def create_mcp_router(app: FastAPI) -> FastApiMCP:
    return FastApiMCP(
        app,
        auth_config=AuthConfig(dependencies=[Depends(verify_mcp_access)]),
    )
"""

OLD_MCP_USERS = """mock_users = {
    "user1": {"username": "user1", "hashed_password": hash("password123")},
    "admin": {"username": "admin", "hashed_password": hash("admin123")},
}
"""

NEW_MCP_USERS = """from src.core.config import settings

DEMO_USER_CREDENTIALS = {"user1": "password123", "admin": "admin123"}


def get_users_db() -> dict:
    if settings.ENABLE_DEMO_USERS:
        return dict(DEMO_USER_CREDENTIALS)
    return {}
"""


class TestMcp:
    def test_detects_unauthenticated_server(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "pyproject.toml": MCP_PYPROJECT,
                "src/mcp_server/router.py": OLD_MCP_ROUTER,
            },
        )

        assert _messages(McpAuthCheck(), root) == [
            "src/mcp_server/router.py:6 creates FastApiMCP without auth_config."
        ]

    def test_authenticated_server_passes(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "pyproject.toml": MCP_PYPROJECT,
                "src/mcp_server/router.py": NEW_MCP_ROUTER,
            },
        )

        assert _messages(McpAuthCheck(), root) == []

    def test_mcp_found_through_imports(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "src/mcp.py": "import fastapi_mcp\n\nfastapi_mcp.FastApiMCP(app)\n",
            },
        )

        assert len(_messages(McpAuthCheck(), root)) == 1

    def test_non_mcp_project_is_skipped(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p")

        for check in (McpAuthCheck(), McpDemoUsersCheck()):
            with pytest.raises(CheckSkipped, match="not a fastapi-mcp project"):
                check.detect(context(root))

    def test_detects_ungated_demo_users(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {"pyproject.toml": MCP_PYPROJECT, "src/api/routes/auth.py": OLD_MCP_USERS},
        )

        messages = _messages(McpDemoUsersCheck(), root)

        assert messages == [
            "src/api/routes/auth.py:2 defines demo accounts with known passwords "
            "that are not gated by ENABLE_DEMO_USERS."
        ]
        assert "password123" not in messages[0]

    def test_gated_demo_users_pass(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "pyproject.toml": MCP_PYPROJECT,
                "src/api/routes/auth.py": NEW_MCP_USERS,
                "tests/test_auth.py": OLD_MCP_USERS,
                "src/other.py": "from x import ENABLE_DEMO_USERS\nP = 'admin123'\n",
            },
        )

        assert _messages(McpDemoUsersCheck(), root) == []


# ----------------------------------------------------------------------
# 7. gitattributes-missing / crlf-scripts
# ----------------------------------------------------------------------


class TestGitattributes:
    def test_detects_missing_file(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))

        assert _messages(GitattributesMissingCheck(), root) == [
            "The project has no .gitattributes."
        ]

    def test_present_file_passes(self, tmp_path: Path) -> None:
        assert (
            _messages(GitattributesMissingCheck(), make_project(tmp_path / "p")) == []
        )

    def test_fix_writes_the_template_file(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))

        _fix_and_recheck(GitattributesMissingCheck(), root)

        # The project records ``fastapi-empty`` (removed in 2.0), so the fix
        # falls back to the ``fastapi-default`` file.
        template = Path(TEMPLATE_ROOT, "fastapi-default", ".gitattributes-tpl")
        expected = template.read_bytes().replace(b"\r\n", b"\n")
        assert read_bytes(root, ".gitattributes") == expected
        assert b"*.sh text eol=lf" in expected

    def test_unknown_template_falls_back(self, tmp_path: Path) -> None:
        pyproject = CLEAN_PYPROJECT.replace("fastapi-empty", "no-such-template")
        root = make_project(
            tmp_path / "p", {"pyproject.toml": pyproject}, remove=(".gitattributes",)
        )

        _fix_and_recheck(GitattributesMissingCheck(), root)

    def test_fix_refused_without_templates(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))
        ctx = ProjectContext.load(str(root), template_root=str(tmp_path / "none"))

        with pytest.raises(FixRefused):
            GitattributesMissingCheck().plan_fix(ctx, [])
        result = run_checks(ctx, [GitattributesMissingCheck()]).results[0]
        assert result.status is CheckStatus.PROBLEM
        assert not result.fixable
        assert result.note and result.note.startswith("no automatic fix")


class TestCrlfScripts:
    @pytest.mark.parametrize(
        "path,expected",
        [
            ("scripts/run.sh", True),
            ("x.bash", True),
            ("Dockerfile", True),
            ("docker/Dockerfile.dev", True),
            ("app.dockerfile", True),
            ("README.md", False),
            ("src/main.py", False),
        ],
    )
    def test_file_selection(self, path: str, expected: bool) -> None:
        assert is_lf_only_file(path) is expected

    def test_detects_crlf_and_mixed_files(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "scripts/run.sh": b"#!/bin/sh\r\necho hi\r\n",
                "Dockerfile": b"FROM python:3.12\r\nRUN true\n",
                "scripts/ok.sh": b"#!/bin/sh\necho ok\n",
                "README.md": b"crlf\r\n",
            },
        )

        assert _messages(CrlfScriptsCheck(), root) == [
            "Dockerfile has CRLF line endings.",
            "scripts/run.sh has CRLF line endings.",
        ]

    def test_lf_files_pass(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"scripts/run.sh": b"#!/bin/sh\n"})

        assert _messages(CrlfScriptsCheck(), root) == []

    def test_fix_converts_and_is_idempotent(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "scripts/run.sh": b"#!/bin/sh\r\necho hi\r\n",
                "Dockerfile": b"FROM python:3.12\r\nRUN true\n",
            },
        )

        _fix_and_recheck(CrlfScriptsCheck(), root)

        assert read_bytes(root, "scripts/run.sh") == b"#!/bin/sh\necho hi\n"
        assert read_bytes(root, "Dockerfile") == b"FROM python:3.12\nRUN true\n"

    def test_edits_show_no_diff(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"a.sh": b"x\r\n"})
        edits = CrlfScriptsCheck().plan_fix(context(root), [])

        assert [e.show_diff for e in edits] == [False]

    @pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
    def test_fix_keeps_the_executable_bit(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"scripts/run.sh": b"#!/bin/sh\r\n"})
        script = root / "scripts" / "run.sh"
        script.chmod(0o755)

        _fix_and_recheck(CrlfScriptsCheck(), root)

        assert stat.S_IMODE(script.stat().st_mode) == 0o755


# ----------------------------------------------------------------------
# 8. requires-python
# ----------------------------------------------------------------------


class TestRequiresPython:
    @pytest.mark.parametrize(
        "constraint,expected",
        [
            (">=3.12", (3, 12)),
            (">=3.8", (3, 8)),
            (">=3.12,<4", (3, 12)),
            ("~=3.12", (3, 12)),
            ("==3.12.*", (3, 12)),
            ("^3.11", (3, 11)),
            ("~3.13", (3, 13)),
            (">=3.12 || >=3.9", (3, 9)),
            ("<3.13", None),
            ("^3.12 || <3.10", None),
            ("3.12", (3, 12)),
            ("", None),
        ],
    )
    def test_python_floor(self, constraint: str, expected: object) -> None:
        assert python_floor(constraint) == expected

    def test_detects_low_floor(self, tmp_path: Path) -> None:
        pyproject = CLEAN_PYPROJECT.replace(">=3.12", ">=3.8")
        root = make_project(tmp_path / "p", {"pyproject.toml": pyproject})

        assert _messages(RequiresPythonCheck(), root) == [
            'requires-python = ">=3.8" allows Python older than 3.12.'
        ]

    def test_detects_missing_constraint(self, tmp_path: Path) -> None:
        pyproject = CLEAN_PYPROJECT.replace('requires-python = ">=3.12"\n', "")
        root = make_project(tmp_path / "p", {"pyproject.toml": pyproject})

        assert _messages(RequiresPythonCheck(), root) == [
            "pyproject.toml declares no requires-python."
        ]

    def test_poetry_constraint(self, tmp_path: Path) -> None:
        pyproject = (
            '[tool.poetry]\nname = "x"\n\n[tool.poetry.dependencies]\n'
            'python = "^3.11"\n' + DEFAULT_METADATA
        )
        root = make_project(tmp_path / "p", {"pyproject.toml": pyproject})

        assert len(_messages(RequiresPythonCheck(), root)) == 1

    def test_template_floor_passes(self, tmp_path: Path) -> None:
        assert _messages(RequiresPythonCheck(), make_project(tmp_path / "p")) == []

    def test_invalid_toml_is_skipped(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"pyproject.toml": "[project\n"})
        ctx = ProjectContext.load(str(root), force=True)

        with pytest.raises(CheckSkipped):
            RequiresPythonCheck().detect(ctx)


# ----------------------------------------------------------------------
# 9. sqlalchemy-asyncio
# ----------------------------------------------------------------------

ASYNC_SESSION = "from sqlalchemy.ext.asyncio import create_async_engine\n"


def _sqlalchemy_pyproject(dependency: str = '"SQLAlchemy>=2.0.52",') -> str:
    return CLEAN_PYPROJECT.replace(
        '    "fastapi>=0.115",\n', f'    "fastapi>=0.115",\n    {dependency}\n'
    )


class TestSqlalchemyAsyncio:
    @pytest.mark.parametrize(
        "spec,expected",
        [
            ("SQLAlchemy>=2.0", "SQLAlchemy[asyncio]>=2.0"),
            ("sqlalchemy", "sqlalchemy[asyncio]"),
            ("sqlalchemy[mypy] ==2.0.1", "sqlalchemy[mypy,asyncio] ==2.0.1"),
            ("  SQLAlchemy==2.0.52  ", "  SQLAlchemy[asyncio]==2.0.52  "),
        ],
    )
    def test_with_asyncio_extra(self, spec: str, expected: str) -> None:
        assert with_asyncio_extra(spec) == expected

    def test_detects_plain_dependency(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "pyproject.toml": _sqlalchemy_pyproject(),
                "requirements.txt": "fastapi\nSQLAlchemy==2.0.52  # orm\n",
                "alembic/env.py": "import sqlalchemy.ext.asyncio\n",
            },
        )

        findings = SqlalchemyAsyncioCheck().detect(context(root))

        assert findings[0].files == ("pyproject.toml", "requirements.txt")

    @pytest.mark.parametrize(
        "extra_files",
        [
            {"pyproject.toml": _sqlalchemy_pyproject('"SQLAlchemy[asyncio]>=2.0",')},
            {"requirements.txt": "greenlet==3.1\n"},
            {"src/db.py": "from sqlalchemy import create_engine\n"},
        ],
    )
    def test_safe_setups_pass(self, tmp_path: Path, extra_files: dict) -> None:
        files = {"pyproject.toml": _sqlalchemy_pyproject(), "src/db.py": ASYNC_SESSION}
        files.update(extra_files)
        root = make_project(tmp_path / "p", files)

        assert _messages(SqlalchemyAsyncioCheck(), root) == []

    def test_fix_edits_both_files_and_is_idempotent(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {
                "pyproject.toml": _sqlalchemy_pyproject(),
                "requirements.txt": b"fastapi\r\nSQLAlchemy==2.0.52  # orm\r\n",
                "src/db.py": ASYNC_SESSION,
            },
        )

        _fix_and_recheck(SqlalchemyAsyncioCheck(), root)

        assert b'"SQLAlchemy[asyncio]>=2.0.52",' in read_bytes(root, "pyproject.toml")
        assert read_bytes(root, "requirements.txt") == (
            b"fastapi\r\nSQLAlchemy[asyncio]==2.0.52  # orm\r\n"
        )

    def test_poetry_dependency_is_advisory(self, tmp_path: Path) -> None:
        pyproject = (
            '[tool.poetry.dependencies]\npython = "^3.12"\nsqlalchemy = "^2.0"\n'
            + DEFAULT_METADATA
        )
        root = make_project(
            tmp_path / "p", {"pyproject.toml": pyproject, "src/db.py": ASYNC_SESSION}
        )

        result = run_checks(context(root), [SqlalchemyAsyncioCheck()]).results[0]

        assert result.status is CheckStatus.PROBLEM
        assert result.edits == []
        assert result.note and "Poetry" in result.note

    def test_unsafe_pyproject_is_advisory(self, tmp_path: Path) -> None:
        pyproject = (
            'project.name = "x"\nproject.dependencies = ["sqlalchemy"]\n'
            + DEFAULT_METADATA
        )
        root = make_project(
            tmp_path / "p", {"pyproject.toml": pyproject, "src/db.py": ASYNC_SESSION}
        )

        result = run_checks(context(root), [SqlalchemyAsyncioCheck()]).results[0]

        assert result.status is CheckStatus.PROBLEM
        assert result.edits == []
        assert result.note and "cannot be edited safely" in result.note


# ----------------------------------------------------------------------
# 10. cors-credentials / 11. prometheus-lifespan
# ----------------------------------------------------------------------

OLD_CORS = """from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
)
"""


class TestCors:
    def test_detects_wildcard_with_credentials(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"src/main.py": OLD_CORS})

        assert _messages(CorsCredentialsCheck(), root) == [
            'src/main.py:5 combines allow_origins=["*"] with allow_credentials=True.'
        ]

    @pytest.mark.parametrize(
        "replacement",
        [
            ('allow_origins=["*"]', "allow_origins=settings.all_cors_origins"),
            ("allow_credentials=True", "allow_credentials=False"),
            ("allow_credentials=True", 'allow_credentials="*" not in origins'),
        ],
    )
    def test_safe_setups_pass(self, tmp_path: Path, replacement: tuple) -> None:
        code = OLD_CORS.replace(*replacement)
        root = make_project(tmp_path / "p", {"src/main.py": code})

        assert _messages(CorsCredentialsCheck(), root) == []

    def test_missing_app_module_is_skipped(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=("src/main.py",))

        with pytest.raises(CheckSkipped):
            CorsCredentialsCheck().detect(context(root))

    def test_unparseable_app_module_is_skipped(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"src/main.py": "app = (\n"})

        with pytest.raises(CheckSkipped, match="could not be parsed"):
            CorsCredentialsCheck().detect(context(root))


OLD_PROMETHEUS = """from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator


@asynccontextmanager
async def startup(app):
    Instrumentator().instrument(app).expose(app)
    yield


app = FastAPI(lifespan=startup)
"""


class TestPrometheus:
    def test_detects_lifespan_instrumentation(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"src/main.py": OLD_PROMETHEUS})

        assert _messages(PrometheusLifespanCheck(), root) == [
            "src/main.py:9 instruments the app inside startup()."
        ]

    def test_detects_startup_event(self, tmp_path: Path) -> None:
        code = (
            "from fastapi import FastAPI\n"
            "from prometheus_fastapi_instrumentator import Instrumentator\n"
            "app = FastAPI()\n"
            "@app.on_event('startup')\n"
            "def boot():\n"
            "    Instrumentator().instrument(app)\n"
        )
        root = make_project(tmp_path / "p", {"src/main.py": code})

        assert len(_messages(PrometheusLifespanCheck(), root)) == 1

    def test_module_level_instrumentation_passes(self, tmp_path: Path) -> None:
        code = (
            "from fastapi import FastAPI\n"
            "from prometheus_fastapi_instrumentator import Instrumentator\n"
            "async def lifespan(app):\n"
            "    yield\n"
            "app = FastAPI(lifespan=lifespan)\n"
            "Instrumentator().instrument(app).expose(app)\n"
            "@app.on_event('shutdown')\n"
            "def stop():\n"
            "    Instrumentator()\n"
        )
        root = make_project(tmp_path / "p", {"src/main.py": code})

        assert _messages(PrometheusLifespanCheck(), root) == []


# ----------------------------------------------------------------------
# 12. pre-commit-python
# ----------------------------------------------------------------------

OLD_PRE_COMMIT = (
    "# header\n"
    "default_language_version:\n"
    "  python: python3.12\n"
    "\n"
    "repos:\n"
    "  - repo: local\n"
)


class TestPreCommitPython:
    def test_detects_pin(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".pre-commit-config.yaml": OLD_PRE_COMMIT})

        assert len(_messages(PreCommitPythonCheck(), root)) == 1

    @pytest.mark.parametrize(
        "content",
        [
            "repos: []\n",
            "default_language_version:\n  node: system\nrepos: []\n",
            "repos:\n  - python: python3.12\n",
        ],
    )
    def test_unpinned_configs_pass(self, tmp_path: Path, content: str) -> None:
        root = make_project(tmp_path / "p", {".pre-commit-config.yaml": content})

        assert _messages(PreCommitPythonCheck(), root) == []

    def test_missing_config_is_skipped(self, tmp_path: Path) -> None:
        with pytest.raises(CheckSkipped):
            PreCommitPythonCheck().detect(context(make_project(tmp_path / "p")))

    def test_fix_removes_the_block(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".pre-commit-config.yaml": OLD_PRE_COMMIT})

        _fix_and_recheck(PreCommitPythonCheck(), root)

        assert read_bytes(root, ".pre-commit-config.yaml") == (
            b"# header\n\nrepos:\n  - repo: local\n"
        )

    def test_fix_keeps_other_languages_and_crlf(self, tmp_path: Path) -> None:
        content = (
            b"default_language_version:\r\n"
            b"  node: system\r\n"
            b"  python: 'python3.11'  # pinned\r\n"
            b"repos: []\r\n"
        )
        root = make_project(tmp_path / "p", {".pre-commit-config.yaml": content})

        _fix_and_recheck(PreCommitPythonCheck(), root)

        assert read_bytes(root, ".pre-commit-config.yaml") == (
            b"default_language_version:\r\n  node: system\r\nrepos: []\r\n"
        )

    def test_block_at_start_of_file(self, tmp_path: Path) -> None:
        content = "default_language_version:\n  python: python3.12\n\nrepos: []\n"
        root = make_project(tmp_path / "p", {".pre-commit-config.yaml": content})

        _fix_and_recheck(PreCommitPythonCheck(), root)

        assert read_bytes(root, ".pre-commit-config.yaml") == b"repos: []\n"


# ----------------------------------------------------------------------
# 13. session-secret
# ----------------------------------------------------------------------


class TestSessionSecret:
    def test_detects_old_session_module(self, tmp_path: Path) -> None:
        code = (
            "import os\n"
            "from starlette.middleware import Middleware\n"
            "from starlette.middleware.sessions import SessionMiddleware\n"
            'KEY = os.getenv("SESSION_SECRET_KEY", "change-me-in-production")\n'
            'OTHER = os.environ.get("SESSION_SECRET_KEY", default="x")\n'
            "class Settings:\n"
            '    SESSION_SECRET_KEY: str = "change-me-in-production"\n'
            'app.add_middleware(SessionMiddleware, secret_key="literal-secret")\n'
            'middleware = [Middleware(SessionMiddleware, secret_key="x")]\n'
        )
        root = make_project(tmp_path / "p", {"src/auth/session.py": code})

        assert _messages(SessionSecretCheck(), root) == [
            "src/auth/session.py:4 reads SESSION_SECRET_KEY with a default value.",
            "src/auth/session.py:5 reads SESSION_SECRET_KEY with a default value.",
            "src/auth/session.py:7 declares a SESSION_SECRET_KEY setting with a "
            "default value.",
            "src/auth/session.py:8 passes a hard-coded secret_key to SessionMiddleware.",
            "src/auth/session.py:9 passes a hard-coded secret_key to SessionMiddleware.",
        ]

    def test_required_separate_session_key_passes(self, tmp_path: Path) -> None:
        code = (
            "import os\n"
            "from pydantic import Field\n"
            "from starlette.middleware.sessions import SessionMiddleware\n"
            'KEY = os.environ["SESSION_SECRET_KEY"]\n'
            'MAYBE = os.getenv("SESSION_SECRET_KEY")\n'
            "class Settings:\n"
            "    SESSION_SECRET_KEY: str\n"
            "class Other:\n"
            "    SESSION_SECRET_KEY: str = Field(...)\n"
            "class Third:\n"
            '    SESSION_SECRET_KEY: str = Field(description="signing key")\n'
            "app.add_middleware(SessionMiddleware, secret_key=settings.SESSION_SECRET_KEY)\n"
        )
        root = make_project(tmp_path / "p", {"src/auth/session.py": code})

        assert _messages(SessionSecretCheck(), root) == []

    def test_field_with_default_is_reported(self, tmp_path: Path) -> None:
        code = (
            "from pydantic import Field\n"
            "class Settings:\n"
            '    SESSION_SECRET_KEY: str = Field("x")\n'
            "class Other:\n"
            '    SESSION_SECRET_KEY: str = Field(default_factory=lambda: "x")\n'
            "class Third:\n"
            '    SESSION_SECRET_KEY = "x"\n'
        )
        root = make_project(tmp_path / "p", {"src/auth/session.py": code})

        assert [m.split()[0] for m in _messages(SessionSecretCheck(), root)] == [
            "src/auth/session.py:3",
            "src/auth/session.py:5",
            "src/auth/session.py:7",
        ]

    def test_current_session_setup_passes(self, tmp_path: Path) -> None:
        code = (
            "from starlette.middleware.sessions import SessionMiddleware\n"
            "app.add_middleware(SessionMiddleware, secret_key=auth_settings.SECRET_KEY)\n"
            "app.add_middleware(SessionMiddleware, **options)\n"
        )
        root = make_project(tmp_path / "p", {"src/main.py": code})

        assert _messages(SessionSecretCheck(), root) == []


# ----------------------------------------------------------------------
# Known example secrets stay in sync with the templates
# ----------------------------------------------------------------------

_QUOTED = re.compile(r'"([^"]+)"')
#: ``SECRET_KEY=value`` / ``# MCP_API_KEY=value`` lines of env files.
_ENV_SECRET = re.compile(r"^(?:#\s*)?(?:SECRET_KEY|MCP_API_KEY)=(\S+)$")


def _template_example_keys() -> List[str]:
    keys: List[str] = []
    package_root = Path(TEMPLATE_ROOT).parent
    fragments = package_root / "fragments"
    sources = list(Path(TEMPLATE_ROOT).rglob("config.py-tpl"))
    sources += list(fragments.rglob("*.j2"))
    # The production guard fastkit adds to settings modules with auth.
    keys += list(PUBLIC_EXAMPLE_SECRET_KEYS)
    for source in sources:
        text = source.read_text(encoding="utf-8")
        match = re.search(
            r"KNOWN_EXAMPLE_SECRET_KEYS = frozenset\(\s*\{(.*?)\}", text, re.S
        )
        if match:
            keys += _QUOTED.findall(match.group(1))
    env_files = list(Path(TEMPLATE_ROOT).glob("*/.env*-tpl"))
    for env_example in env_files + list(fragments.rglob("*.j2")):
        for line in env_example.read_text(encoding="utf-8").splitlines():
            match = _ENV_SECRET.match(line)
            if match:
                keys.append(match.group(1))
    # The ``.env.example`` block ``fastkit init`` writes.
    with_auth = DynamicConfigGenerator({"authentication": "JWT"}, str(package_root))
    for variable, block in with_auth.env_example_blocks():
        if variable == "SECRET_KEY":
            keys += [line.split("=", 1)[1] for line in block if "=" in line]
    return keys


def test_known_example_secrets_cover_every_template_value() -> None:
    keys = _template_example_keys()

    assert keys, "no example keys found in the templates"
    assert set(keys) <= KNOWN_EXAMPLE_SECRETS


# ----------------------------------------------------------------------
# Edge cases: unreadable files, unusual syntax, files gone before fixing
# ----------------------------------------------------------------------


class TestEdgeCases:
    def test_unusual_assignment_targets(self, tmp_path: Path) -> None:
        code = (
            "class A:\n"
            "    def __init__(self):\n"
            "        self.SECRET_KEY = 'changethis'\n"
            "store = {}\n"
            "store['key'] = 'changethis'\n"
        )
        root = make_project(tmp_path / "p", {"src/a.py": code})

        assert _messages(ExampleSecretCheck(), root) == [
            "src/a.py:3 sets SECRET_KEY to an example value.",
            "src/a.py:5 sets <value> to an example value.",
        ]

    def test_unreadable_env_variant_is_ignored(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".env.local": b"\xff\xfe\x00"})

        assert _messages(ExampleSecretCheck(), root) == []

    def test_unreadable_script_is_ignored(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {"bin.sh": b"\xff\xfe\r\n"})

        assert _messages(CrlfScriptsCheck(), root) == []

    @pytest.mark.parametrize(
        "module",
        ["from fastapi_mcp import FastApiMCP\n", "import fastapi_mcp.server\n"],
    )
    def test_mcp_detected_from_any_import(self, tmp_path: Path, module: str) -> None:
        root = make_project(tmp_path / "p", {"src/m.py": module})

        assert McpAuthCheck().detect(context(root)) == []  # applies, no problem

    def test_cors_wildcard_string(self, tmp_path: Path) -> None:
        code = OLD_CORS.replace('allow_origins=["*"]', 'allow_origins="*"')
        root = make_project(tmp_path / "p", {"src/main.py": code})

        assert len(_messages(CorsCredentialsCheck(), root)) == 1

    def test_requirement_without_a_name(self) -> None:
        from fastapi_fastkit.backend.doctor.checks_files import is_plain_sqlalchemy

        assert is_plain_sqlalchemy("./vendor/pkg") is False
        assert with_asyncio_extra("./vendor/pkg") == "./vendor/pkg"

    def test_missing_pyproject(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=("pyproject.toml",))
        ctx = ProjectContext.load(str(root), force=True, template_root=TEMPLATE_ROOT)

        with pytest.raises(CheckSkipped):
            RequiresPythonCheck().detect(ctx)
        assert ctx.app_module_file() is None
        assert ctx.app_module_candidates() == []

    def test_fixers_refuse_when_files_vanished(self, tmp_path: Path) -> None:
        ctx = context(make_project(tmp_path / "p"))
        check = SqlalchemyAsyncioCheck()

        with pytest.raises(FixRefused):
            check._requirements_edit(ctx)
        with pytest.raises(FixRefused):
            PreCommitPythonCheck().plan_fix(ctx, [])

        empty = ProjectContext(str(tmp_path / "nothing"), {}, TEMPLATE_ROOT)
        with pytest.raises(FixRefused):
            check._pyproject_edit(empty)

    def test_pre_commit_fix_without_pin_changes_nothing(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", {".pre-commit-config.yaml": "repos: []\n"})

        assert PreCommitPythonCheck().plan_fix(context(root), []) == []

    def test_pyproject_dependencies_not_located(self, tmp_path: Path) -> None:
        root = make_project(
            tmp_path / "p",
            {"pyproject.toml": _sqlalchemy_pyproject(), "src/db.py": ASYNC_SESSION},
        )
        with patch(
            "fastapi_fastkit.backend.doctor.checks_files.replace_project_dependencies",
            return_value=None,
        ):
            with pytest.raises(FixRefused, match="could not be located"):
                SqlalchemyAsyncioCheck()._pyproject_edit(context(root))

    def test_gitattributes_template_lookup(self, tmp_path: Path) -> None:
        from fastapi_fastkit.backend.doctor.checks_files import template_gitattributes

        templates = tmp_path / "templates"
        (templates / "fastapi-empty").mkdir(parents=True)
        (templates / "fastapi-empty" / ".gitattributes-tpl").write_bytes(b"\xff\xfe")
        (templates / "fastapi-default").mkdir()
        (templates / "fastapi-default" / ".gitattributes-tpl").write_bytes(
            b"*.sh text eol=lf\r\n"
        )
        root = make_project(tmp_path / "p")

        assert template_gitattributes(ProjectContext(str(root), {}, None)) is None
        no_template = ProjectContext(str(root), {}, str(templates))
        assert template_gitattributes(no_template) == "*.sh text eol=lf\n"
        broken = ProjectContext(
            str(root), {"template": "fastapi-empty"}, str(templates)
        )
        assert template_gitattributes(broken) == "*.sh text eol=lf\n"
