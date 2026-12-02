# --------------------------------------------------------------------------
# Testcases of the fastapi-hello template and of the fastkit behaviour
# around a single-file project: doctor skips the checks about settings,
# secrets and line-ending policy it does not have, and addroute refuses
# with directions instead of scattering packages next to main.py.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import json
import os
import re
from pathlib import Path
from typing import Dict, List

import pytest
from click.testing import CliRunner

from fastapi_fastkit.backend import main as backend
from fastapi_fastkit.backend.doctor import CheckStatus, run_checks
from fastapi_fastkit.backend.doctor.checks_files import (
    GitattributesMissingCheck,
    needs_lf_line_endings,
)
from fastapi_fastkit.backend.doctor.checks_secrets import (
    NO_CONFIGURATION,
    ExampleSecretCheck,
)
from fastapi_fastkit.backend.route_generators import (
    SingleFileProjectError,
    is_single_file_project,
    plan_new_route,
)
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.utils.main import read_fastkit_metadata
from tests.test_backends.doctor_helpers import context, write_files

TEMPLATE = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT) / "fastapi-hello"

#: Checks that only make sense with settings, a secret or files whose line
#: endings matter; a hello project has none of them.
SKIPPED_ON_HELLO = {
    "example-secret",
    "session-secret",
    "settings-sprawl",
    "gitattributes-missing",
}


def _generate(tmp_path: Path, name: str = "hello-app") -> Path:
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(tmp_path)
    options = ScaffoldOptions(
        project_name=name,
        author="bnbong",
        author_email="bbbong9@gmail.com",
        description="hello testcase project",
        package_manager="pip",
        template="fastapi-hello",
        with_venv=False,
        with_install=False,
    )
    return Path(ProjectScaffolder(settings, options).run().project_dir)


def _snapshot(root: Path) -> Dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _flat(text: str) -> str:
    return " ".join(re.sub(r"[─-╿]", " ", text).split())


@pytest.fixture
def no_git_repo(monkeypatch: pytest.MonkeyPatch) -> None:
    """Doctor sees the project outside any git work tree."""
    from fastapi_fastkit.backend.doctor.context import GitUnavailable, ProjectContext

    def not_a_repository(self: ProjectContext) -> str:
        raise GitUnavailable("the project is not inside a git repository")

    monkeypatch.setattr(ProjectContext, "git_root", not_a_repository)


# ----------------------------------------------------------------------
# The template itself
# ----------------------------------------------------------------------


class TestTemplate:
    def test_ships_only_the_files_a_newcomer_needs(self) -> None:
        shipped = sorted(
            path.relative_to(TEMPLATE).as_posix()
            for path in TEMPLATE.rglob("*")
            if path.is_file()
        )

        assert shipped == [
            ".gitignore-tpl",
            "README.md-tpl",
            "main.py-tpl",
            "pyproject.toml-tpl",
            "requirements-dev.txt-tpl",
            "requirements.txt-tpl",
            "tests/test_main.py-tpl",
        ]

    def test_main_has_no_settings_secret_or_version_prefix(self) -> None:
        source = (TEMPLATE / "main.py-tpl").read_text(encoding="utf-8")

        for absent in ("SECRET_KEY", "BaseSettings", "getenv", "/api/v1", "/health"):
            assert absent not in source
        assert len(source.splitlines()) <= 55

    def test_main_declares_the_three_endpoints(self) -> None:
        tree = ast.parse((TEMPLATE / "main.py-tpl").read_text(encoding="utf-8"))
        routes = {
            (decorator.func.attr, ast.literal_eval(decorator.args[0]))
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            for decorator in node.decorator_list
            if isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Attribute)
        }

        assert routes == {
            ("get", "/"),
            ("get", "/items/{item_id}"),
            ("post", "/items"),
        }

    def test_items_are_stored_in_one_module_level_dict(self) -> None:
        """POST /items stores what it returns, so 201 Created means created."""
        tree = ast.parse((TEMPLATE / "main.py-tpl").read_text(encoding="utf-8"))
        stores = [
            node.target.id
            for node in tree.body
            if isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and isinstance(node.value, ast.Dict)
        ]

        assert stores == ["items"]

    def test_handlers_never_run_in_the_threadpool(self) -> None:
        """The in-memory store needs no lock because every handler is async."""
        tree = ast.parse((TEMPLATE / "main.py-tpl").read_text(encoding="utf-8"))

        assert not [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        assert len([n for n in tree.body if isinstance(n, ast.AsyncFunctionDef)]) == 3

    @pytest.mark.parametrize("name", ["main.py-tpl", "tests/test_main.py-tpl"])
    def test_concept_comments_are_short_and_end_with_a_docs_link(
        self, name: str
    ) -> None:
        blocks: List[List[str]] = []
        previous_was_comment = False
        for line in (TEMPLATE / name).read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                if previous_was_comment:
                    blocks[-1].append(stripped)
                else:
                    blocks.append([stripped])
            previous_was_comment = stripped.startswith("#")

        assert blocks
        for block in blocks:
            assert len(block) <= 2, block
            assert re.fullmatch(
                r"# https://fastapi\.tiangolo\.com/tutorial/[a-z-]+/", block[-1]
            ), block

    def test_concept_links_are_not_repeated(self) -> None:
        links = re.findall(
            r"https://fastapi\.tiangolo\.com/\S+",
            (TEMPLATE / "main.py-tpl").read_text(encoding="utf-8")
            + (TEMPLATE / "tests" / "test_main.py-tpl").read_text(encoding="utf-8"),
        )

        assert len(links) == len(set(links)) == 8


# ----------------------------------------------------------------------
# Generation
# ----------------------------------------------------------------------


def test_generated_project_records_a_root_level_app_module(tmp_path: Path) -> None:
    project = _generate(tmp_path)

    metadata = read_fastkit_metadata(str(project))
    assert metadata["template"] == "fastapi-hello"
    assert metadata["app_module"] == "main:app"
    assert 'FastAPI(title="hello-app")' in (project / "main.py").read_text(
        encoding="utf-8"
    )
    for absent in (".env", ".env.example", ".gitattributes", "src"):
        assert not (project / absent).exists(), absent


# ----------------------------------------------------------------------
# doctor
# ----------------------------------------------------------------------


class TestDoctor:
    def test_hello_project_has_no_problems_and_no_claims_about_settings(
        self, tmp_path: Path, no_git_repo: None
    ) -> None:
        project = _generate(tmp_path)

        result = CliRunner().invoke(
            fastkit_cli, ["doctor", str(project), "--format", "json"]
        )

        assert result.exit_code == 0, result.output
        document = json.loads(result.stdout)
        assert document["findings"] == []
        statuses = {check["id"]: check["status"] for check in document["checks"]}
        assert {
            check_id for check_id in SKIPPED_ON_HELLO if statuses[check_id] == "skipped"
        } == SKIPPED_ON_HELLO
        assert statuses["app-module-missing"] == "ok"
        assert statuses["gitignore-env"] == "ok"

    def test_secret_checks_say_why_they_skip(self, tmp_path: Path) -> None:
        project = _generate(tmp_path)

        report = run_checks(context(project), [ExampleSecretCheck()])

        assert report.results[0].status is CheckStatus.SKIPPED
        assert report.results[0].note == NO_CONFIGURATION

    @pytest.mark.parametrize(
        "files",
        [
            {".env": "DEBUG=true\n"},
            {".env.example": "DEBUG=true\n"},
            {"config.py": "class Settings(BaseSettings):\n    DEBUG: bool = False\n"},
            {"config.py": "import os\nDEBUG = os.getenv('DEBUG')\n"},
            {"config.py": "import os\nDEBUG = os.environ['DEBUG']\n"},
        ],
    )
    def test_secret_checks_run_once_the_project_has_configuration(
        self, tmp_path: Path, files: Dict[str, str]
    ) -> None:
        project = _generate(tmp_path)
        write_files(project, files)

        ctx = context(project)

        assert ctx.has_configuration()
        assert ExampleSecretCheck().detect(ctx) == []

    def test_a_finding_is_never_hidden_by_the_skip(self, tmp_path: Path) -> None:
        project = _generate(tmp_path)
        write_files(project, {"auth.py": "SECRET_KEY = 'changethis'\n"})

        ctx = context(project)

        assert not ctx.has_configuration()
        assert [f.message for f in ExampleSecretCheck().detect(ctx)] == [
            "auth.py:1 sets SECRET_KEY to an example value."
        ]

    def test_test_modules_do_not_count_as_configuration(self, tmp_path: Path) -> None:
        project = _generate(tmp_path)
        write_files(project, {"tests/conftest.py": "import os\nos.getenv('X')\n"})

        assert not context(project).has_configuration()

    def test_gitattributes_is_asked_for_once_a_dockerfile_appears(
        self, tmp_path: Path, no_git_repo: None
    ) -> None:
        project = _generate(tmp_path)
        report = run_checks(context(project), [GitattributesMissingCheck()])
        assert report.results[0].status is CheckStatus.SKIPPED

        write_files(project, {"Dockerfile": "FROM python:3.12-slim\n"})
        report = run_checks(context(project), [GitattributesMissingCheck()])

        assert report.results[0].status is CheckStatus.PROBLEM
        # The fix falls back to the .gitattributes the other templates ship.
        assert report.edits and "eol=lf" in report.edits[0].content


@pytest.mark.parametrize(
    "path, expected",
    [
        ("scripts/run.sh", True),
        ("Dockerfile", True),
        ("Dockerfile.dev", True),
        ("docker-compose.yml", True),
        ("compose.yaml", True),
        ("Makefile", True),
        (".env", True),
        (".env.example", True),
        ("deploy/prod.env", True),
        ("main.py", False),
        ("README.md", False),
        (".gitignore", False),
    ],
)
def test_needs_lf_line_endings(path: str, expected: bool) -> None:
    assert needs_lf_line_endings(path) is expected


# ----------------------------------------------------------------------
# addroute
# ----------------------------------------------------------------------


class TestAddroute:
    @pytest.mark.parametrize(
        "extra", [[], ["--dry-run"], ["--diff"], ["--layout", "domain"]]
    )
    def test_is_refused_with_directions(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: List[str]
    ) -> None:
        project = _generate(tmp_path)
        before = _snapshot(project)
        monkeypatch.chdir(project)

        result = CliRunner().invoke(
            fastkit_cli, ["addroute", "users", ".", *extra], input="y\n"
        )

        assert result.exit_code == 1, result.output
        output = _flat(result.output)
        assert "This project keeps its whole application in main.py" in output
        assert "Error during route addition" not in output
        assert "Add the endpoint to main.py by hand" in output
        assert "fastkit list-templates" in output
        assert _snapshot(project) == before

    def test_plan_new_route_raises(self, tmp_path: Path) -> None:
        project = _generate(tmp_path)

        with pytest.raises(SingleFileProjectError) as raised:
            plan_new_route(str(project), "users")

        # a backend error the generic handlers still catch, worded as a sentence
        assert isinstance(raised.value, BackendExceptions)
        assert str(raised.value).startswith("This project keeps its whole")
        assert "no package to add route" in str(raised.value)

    def test_root_level_main_with_an_api_package_is_layered(
        self, tmp_path: Path
    ) -> None:
        project = _generate(tmp_path)
        (project / "api").mkdir()

        layout = backend.resolve_project_layout(str(project))

        assert not is_single_file_project(str(project), layout)

    def test_src_layout_is_not_single_file(self, tmp_path: Path) -> None:
        settings = FastkitConfig()
        settings.USER_WORKSPACE = str(tmp_path)
        options = ScaffoldOptions(
            project_name="single",
            author="bnbong",
            author_email="bbbong9@gmail.com",
            description="single module",
            package_manager="pip",
            template="fastapi-single-module",
            with_venv=False,
            with_install=False,
        )
        project = ProjectScaffolder(settings, options).run().project_dir

        layout = backend.resolve_project_layout(project)

        assert not is_single_file_project(project, layout)

    def test_project_without_a_main_module_is_not_single_file(
        self, tmp_path: Path
    ) -> None:
        layout = {"main": "", "package_dir": os.fspath(tmp_path)}

        assert not is_single_file_project(os.fspath(tmp_path), layout)
