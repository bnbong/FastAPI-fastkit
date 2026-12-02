# --------------------------------------------------------------------------
# Regression tests for the ``fastkit addroute`` review findings: routes
# whose files already exist, unusable names, a hostile ``app_module``,
# commented-out registrations, partial writes, plain CLI errors, help
# formatting and ``startdemo --yes``.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import os
from pathlib import Path
from typing import List
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.backend import route_plan as route_plan_module
from fastapi_fastkit.backend.main import (
    _plan_main_app,
    add_new_route,
    code_without_comments,
    insert_statement_line,
    recorded_app_module_path,
    resolve_project_layout,
    statement_present,
    valid_app_module,
)
from fastapi_fastkit.backend.route_generators import (
    plan_new_route,
    project_top_level_names,
    resolve_route_names,
    validate_route_name,
)
from fastapi_fastkit.backend.route_plan import RoutePlan
from fastapi_fastkit.backend.route_wiring import plan_router_registration
from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.exceptions import BackendExceptions
from tests.test_backends.test_route_generators import make_project, snapshot


def _flat(text: str) -> str:
    return " ".join(
        "".join(" " if 0x2500 <= ord(c) <= 0x257F else c for c in text).split()
    )


# ----------------------------------------------------------------------
# 5. Names
# ----------------------------------------------------------------------


class TestNames:
    @pytest.mark.parametrize(
        "name",
        [
            "café",
            "Orders",
            "orderItems",
            "__init__",
            "_private",
            "__orders__",
            "1orders",
            "bad-name",
            "orders\n",
            "",
        ],
    )
    def test_invalid_route_names(self, name: str) -> None:
        with pytest.raises(BackendExceptions, match="not a valid Python identifier"):
            validate_route_name(name)

    @pytest.mark.parametrize("name", ["class", "import", "match", "case", "type"])
    def test_keywords_and_soft_keywords(self, name: str) -> None:
        with pytest.raises(BackendExceptions, match="keyword"):
            validate_route_name(name)

    @pytest.mark.parametrize("name", ["orders", "order_items", "v2", "a1_b2_"])
    def test_valid_route_names(self, name: str) -> None:
        validate_route_name(name)

    @pytest.mark.parametrize("entity", ["Order\n", "Ördér", "Match", "None"])
    def test_invalid_entities(self, entity: str) -> None:
        with pytest.raises(BackendExceptions):
            resolve_route_names("orders", entity)

    def test_derived_identifier_must_not_be_a_soft_keyword(self) -> None:
        # ``matches`` -> ``Match`` -> ``match``: refused, with a pointer to
        # --entity, which fixes it.
        with pytest.raises(BackendExceptions, match="--entity"):
            resolve_route_names("matches")
        assert resolve_route_names("matches", "Fixture").snake == "fixture"

    def test_cafe_project_is_untouched(self, tmp_path: Path) -> None:
        make_project(tmp_path, preset="minimal")
        before = snapshot(tmp_path)

        with pytest.raises(BackendExceptions):
            add_new_route(str(tmp_path), "café")

        assert snapshot(tmp_path) == before


# ----------------------------------------------------------------------
# 4. Existing routes and name collisions
# ----------------------------------------------------------------------


class TestExistingRoutes:
    @pytest.mark.parametrize(
        "existing",
        ["api/routes/orders.py", "crud/orders.py", "schemas/orders.py"],
    )
    def test_classic_route_with_an_existing_module_is_refused(
        self, tmp_path: Path, existing: str
    ) -> None:
        package = make_project(tmp_path, preset="minimal")
        target = package / existing
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# mine\n", encoding="utf-8")
        before = snapshot(tmp_path)

        with pytest.raises(BackendExceptions, match="already exists") as info:
            plan_new_route(str(tmp_path), "orders")

        assert existing in str(info.value)
        assert snapshot(tmp_path) == before

    def test_existing_module_is_found_case_insensitively(self, tmp_path: Path) -> None:
        package = make_project(tmp_path, preset="minimal")
        routes = package / "api" / "routes"
        routes.mkdir(parents=True)
        (routes / "Orders.py").write_text("# left by an old run\n", encoding="utf-8")

        with pytest.raises(BackendExceptions, match="Orders.py"):
            plan_new_route(str(tmp_path), "orders")

    def test_existing_domain_is_refused(self, tmp_path: Path) -> None:
        package = make_project(tmp_path)
        (package / "domains" / "auth").mkdir(parents=True)
        (package / "domains" / "auth" / "router.py").write_text(
            "router = None\n", encoding="utf-8"
        )

        with pytest.raises(BackendExceptions, match="domains/auth"):
            plan_new_route(str(tmp_path), "auth")

    @pytest.mark.parametrize("layout", ["classic-layer", "domain"])
    def test_existing_test_module_is_refused(self, tmp_path: Path, layout: str) -> None:
        make_project(tmp_path)
        (tmp_path / "tests").mkdir()
        (tmp_path / "tests" / "test_orders.py").write_text(
            "def test_x():\n    pass\n", encoding="utf-8"
        )

        with pytest.raises(BackendExceptions, match="tests/test_orders.py"):
            plan_new_route(str(tmp_path), "orders", layout=layout)

    @pytest.mark.parametrize("layout", ["classic-layer", "domain"])
    def test_complete_rerun_is_a_no_op(self, tmp_path: Path, layout: str) -> None:
        make_project(tmp_path)
        (tmp_path / "tests").mkdir()
        add_new_route(str(tmp_path), "orders", layout=layout)
        before = snapshot(tmp_path)

        plan = plan_new_route(str(tmp_path), "orders", layout=layout)

        assert plan.is_empty
        add_new_route(str(tmp_path), "orders", layout=layout)
        assert snapshot(tmp_path) == before

    @pytest.mark.parametrize("name", ["main", "core", "api", "domains", "billing"])
    def test_names_of_project_modules_are_refused(
        self, tmp_path: Path, name: str
    ) -> None:
        package = make_project(tmp_path)
        (package / "core").mkdir()
        (package / "billing.py").write_text("", encoding="utf-8")
        (package / "domains").mkdir()

        with pytest.raises(BackendExceptions, match="collides with"):
            plan_new_route(str(tmp_path), name)

    def test_top_level_names_come_from_the_tree(self, tmp_path: Path) -> None:
        package = make_project(tmp_path)
        (package / "health").mkdir()
        (package / "Auth.py").write_text("", encoding="utf-8")
        (package / "_private.py").write_text("", encoding="utf-8")
        (package / "notes.txt").write_text("", encoding="utf-8")

        names = set(project_top_level_names(str(package)))

        assert names == {"main", "api", "health", "auth"}

    def test_route_named_like_an_imported_module_is_refused(
        self, tmp_path: Path
    ) -> None:
        make_project(tmp_path)

        with pytest.raises(BackendExceptions, match="shadow"):
            plan_new_route(str(tmp_path), "typing")

    @pytest.mark.parametrize("layout", ["classic-layer", "domain"])
    def test_entity_shadowing_an_import_is_refused(
        self, tmp_path: Path, layout: str
    ) -> None:
        # ``Any`` is imported from typing next to the entity class.
        make_project(tmp_path)

        with pytest.raises(BackendExceptions, match="defined twice"):
            plan_new_route(str(tmp_path), "things", layout=layout, entity="Any")


# ----------------------------------------------------------------------
# 6. A hostile app_module never redirects writes
# ----------------------------------------------------------------------


class TestAppModule:
    def _set_app_module(self, root: Path, value: str) -> None:
        pyproject = root / "pyproject.toml"
        text = pyproject.read_text(encoding="utf-8")
        start = text.index("app_module = ")
        end = text.index("\n", start)
        pyproject.write_text(
            text[:start] + f'app_module = "{value}"' + text[end:], encoding="utf-8"
        )

    def test_leading_dot_does_not_escape(self, tmp_path: Path) -> None:
        project = tmp_path / "p"
        project.mkdir()
        make_project(project, nested=False, preset="minimal")
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "main.py").write_text(
            "from fastapi import FastAPI\napp = FastAPI()\n", encoding="utf-8"
        )
        dotted = ".".join(part for part in outside.parts if part not in ("/", "\\"))
        self._set_app_module(project, f".{dotted}.main:app")

        layout = resolve_project_layout(str(project))
        plan_new_route(str(project), "orders").apply()

        assert os.path.commonpath(
            [os.path.realpath(layout["main"]), os.path.realpath(project)]
        ) == os.path.realpath(project)
        assert sorted(p.name for p in outside.iterdir()) == ["main.py"]

    @pytest.mark.parametrize(
        "value", [".src.main:app", "src..main", "src/main:app", "src.main:a b"]
    )
    def test_invalid_values_are_ignored(self, tmp_path: Path, value: str) -> None:
        make_project(tmp_path, nested=False)

        assert not valid_app_module(value)
        assert recorded_app_module_path(str(tmp_path), value) == ""

    def test_symlink_out_of_the_project_is_ignored(self, tmp_path: Path) -> None:
        project = tmp_path / "p"
        project.mkdir()
        make_project(project, nested=False)
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "app.py").write_text("app = None\n", encoding="utf-8")
        try:
            os.symlink(outside / "app.py", project / "src" / "entry.py")
        except (OSError, NotImplementedError):
            pytest.skip("symlinks are not available")

        assert recorded_app_module_path(str(project), "src.entry:app") == ""
        assert recorded_app_module_path(str(project), "src.main:app").endswith(
            "main.py"
        )

    def test_hostile_app_module_never_reaches_the_test_import(
        self, tmp_path: Path
    ) -> None:
        make_project(tmp_path)
        (tmp_path / "tests").mkdir()
        self._set_app_module(tmp_path, "os; import evil:app")

        plan = plan_new_route(str(tmp_path), "orders")
        test_file = next(p for p in plan.created if p.path.endswith("test_orders.py"))

        assert "evil" not in test_file.content
        ast.parse(test_file.content)

    def test_plan_refuses_paths_outside_the_project(self, tmp_path: Path) -> None:
        project = tmp_path / "p"
        project.mkdir()
        plan = RoutePlan(str(project))

        with pytest.raises(BackendExceptions, match="outside the project"):
            plan.write(str(tmp_path / "escape.py"), "x")
        with pytest.raises(BackendExceptions, match="outside the project"):
            plan.create(str(project / ".." / "escape.py"), "x")

    def test_plan_refuses_a_symlinked_directory_leading_out(
        self, tmp_path: Path
    ) -> None:
        project = tmp_path / "p"
        project.mkdir()
        outside = tmp_path / "outside"
        outside.mkdir()
        try:
            os.symlink(outside, project / "linked")
        except (OSError, NotImplementedError):
            pytest.skip("symlinks are not available")

        with pytest.raises(BackendExceptions, match="outside the project"):
            RoutePlan(str(project)).create(str(project / "linked" / "x.py"), "x")


# ----------------------------------------------------------------------
# 9. A commented-out registration does not count
# ----------------------------------------------------------------------


class TestRegistrationDetection:
    @pytest.mark.parametrize(
        "content,present",
        [
            ("api_router.include_router(orders_router)\n", True),
            ("api_router.include_router( orders_router )  # ok\n", True),
            ("# api_router.include_router(orders_router)\n", False),
            ('NOTE = "api_router.include_router(orders_router)"\n', False),
            ("if True:\n    api_router.include_router(orders_router)\n", True),
            ("broken (\n# api_router.include_router(orders_router)\n", False),
            ("broken (\napi_router.include_router(orders_router)\n", True),
        ],
    )
    def test_statement_present(self, content: str, present: bool) -> None:
        statement = "api_router.include_router(orders_router)"

        assert statement_present(content, statement) is present

    def test_commented_registration_gets_a_real_one(self) -> None:
        content = (
            "from fastapi import APIRouter\n\napi_router = APIRouter()\n"
            "# api_router.include_router(orders_router)\n# fastkit:routes\n"
        )

        updated = insert_statement_line(
            content, "api_router.include_router(orders_router)"
        )

        assert "\napi_router.include_router(orders_router)" in updated

    def test_addroute_registers_despite_a_commented_copy(self, tmp_path: Path) -> None:
        package = make_project(tmp_path, nested=False, preset="minimal")
        api = package / "api" / "api.py"
        api.write_text(
            api.read_text(encoding="utf-8").replace(
                "# fastkit:routes",
                "# api_router.include_router(orders_router)\n# fastkit:routes",
            ),
            encoding="utf-8",
        )

        add_new_route(str(tmp_path), "orders")

        code = code_without_comments(api.read_text(encoding="utf-8"))
        assert "api_router.include_router(orders_router)" in code

    def test_commented_main_include_is_not_enough(self, tmp_path: Path) -> None:
        main = (
            "from fastapi import FastAPI\n\napp = FastAPI()\n"
            "# app.include_router(api_router)\n"
        )
        plan = RoutePlan(str(tmp_path))
        main_path = str(tmp_path / "main.py")

        _plan_main_app(plan, str(tmp_path), main_path, main, "api.api")

        written = plan.read(main_path) or ""
        assert "from api.api import api_router" in written
        assert "app.include_router(api_router)" in code_without_comments(written)

    def test_equal_extra_arguments_do_not_trigger_the_note(
        self, tmp_path: Path
    ) -> None:
        router = tmp_path / "api" / "api.py"
        router.parent.mkdir()
        router.write_text(
            "from fastapi import APIRouter\napi_router = APIRouter()\n"
            'api_router.include_router(orders_router, "/x")\n',
            encoding="utf-8",
        )
        layout = {"api_dir": str(router.parent), "api_router_file": str(router)}

        same = RoutePlan(str(tmp_path))
        plan_router_registration(
            same,
            layout,
            "from x import router as orders_router",
            'api_router.include_router(orders_router, "/x")',
        )
        other = RoutePlan(str(tmp_path))
        plan_router_registration(
            other,
            layout,
            "from x import router as orders_router",
            'api_router.include_router(orders_router, "/y")',
        )

        assert not any("Keeping existing" in note for _, note in same.notes)
        assert any("Keeping existing" in note for _, note in other.notes)


# ----------------------------------------------------------------------
# 10. A failed write is rolled back; changes after planning stop the run
# ----------------------------------------------------------------------


class TestRollback:
    def test_failure_removes_created_files_and_restores_modified(
        self, tmp_path: Path
    ) -> None:
        first = tmp_path / "first.py"
        second = tmp_path / "second.py"
        first.write_text("one\n", encoding="utf-8")
        second.write_bytes(b"two\r\n")
        plan = RoutePlan(str(tmp_path))
        plan.create(str(tmp_path / "pkg" / "sub" / "new.py"), "new\n")
        plan.create(str(tmp_path / "other.py"), "other\n")
        plan.write(str(first), "ONE\n")
        plan.write(str(second), "TWO\n")
        real_write = route_plan_module.write_text_preserving_newlines
        calls: List[str] = []

        def failing_write(path: str, content: str, newline: str) -> None:
            calls.append(path)
            if path == str(second) and content == "TWO\n":
                raise PermissionError(13, "Permission denied", path)
            real_write(path, content, newline)

        with patch.object(
            route_plan_module, "write_text_preserving_newlines", failing_write
        ):
            with pytest.raises(PermissionError):
                plan.apply()

        assert sorted(p.name for p in tmp_path.iterdir()) == ["first.py", "second.py"]
        assert first.read_text(encoding="utf-8") == "one\n"
        assert second.read_bytes() == b"two\r\n"

    def test_partially_written_new_file_is_removed(self, tmp_path: Path) -> None:
        """A write that fails after creating the file (disk full) leaves nothing."""
        existing = tmp_path / "existing.py"
        existing.write_bytes(b"keep\r\n")
        plan = RoutePlan(str(tmp_path))
        written_first = tmp_path / "pkg" / "first.py"
        partial = tmp_path / "pkg" / "sub" / "deep" / "partial.py"
        plan.create(str(written_first), "first\n")
        plan.create(str(partial), "partial\n")
        plan.write(str(existing), "changed\n")
        real_write = route_plan_module.write_generated_text

        def disk_full(path: str, content: str) -> None:
            if path == str(partial):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content[:3])
                raise OSError(28, "No space left on device", path)
            real_write(path, content)

        with patch.object(route_plan_module, "write_generated_text", disk_full):
            with pytest.raises(OSError, match="No space left"):
                plan.apply()

        assert [p.name for p in tmp_path.iterdir()] == ["existing.py"]
        assert existing.read_bytes() == b"keep\r\n"

    def test_partial_route_file_does_not_block_the_next_run(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        package = make_project(tmp_path, nested=False, preset="minimal")
        before = snapshot(tmp_path)
        monkeypatch.chdir(tmp_path)
        real_write = route_plan_module.write_generated_text
        router = os.path.join("api", "routes", "orders.py")

        def disk_full(path: str, content: str) -> None:
            if path.endswith(router):
                with open(path, "w", encoding="utf-8") as f:
                    f.write("# trunc")
                raise OSError(28, "No space left on device", path)
            real_write(path, content)

        with patch.object(route_plan_module, "write_generated_text", disk_full):
            failed = CliRunner().invoke(
                fastkit_cli, ["addroute", "orders", "."], input="Y\n"
            )

        assert failed.exit_code == 1, failed.output
        assert "Traceback" not in failed.output
        assert snapshot(tmp_path) == before
        assert not (package / "api" / "routes").exists()

        retried = CliRunner().invoke(
            fastkit_cli, ["addroute", "orders", "."], input="Y\n"
        )

        assert retried.exit_code == 0, retried.output
        assert "def get_order(" in (package / "api/routes/orders.py").read_text(
            encoding="utf-8"
        )

    def test_cli_permission_error_leaves_no_new_files(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        package = make_project(tmp_path, nested=False, preset="minimal")
        (tmp_path / "tests").mkdir()
        before = snapshot(tmp_path)
        monkeypatch.chdir(tmp_path)
        real_write = route_plan_module.write_text_preserving_newlines

        def failing_write(path: str, content: str, newline: str) -> None:
            if path.endswith("api.py"):
                raise PermissionError(13, "Permission denied", path)
            real_write(path, content, newline)

        with patch.object(
            route_plan_module, "write_text_preserving_newlines", failing_write
        ):
            result = CliRunner().invoke(
                fastkit_cli, ["addroute", "orders", "."], input="Y\n"
            )

        assert result.exit_code == 1, result.output
        assert "Permission denied" in _flat(result.output)
        assert "Traceback" not in result.output
        assert snapshot(tmp_path) == before
        assert not (package / "crud").exists()

    def test_file_changed_after_planning_stops_the_run(self, tmp_path: Path) -> None:
        target = tmp_path / "a.py"
        target.write_text("a\n", encoding="utf-8")
        plan = RoutePlan(str(tmp_path))
        plan.write(str(target), "b\n")
        plan.create(str(tmp_path / "new.py"), "n\n")
        target.write_text("edited meanwhile\n", encoding="utf-8")

        with pytest.raises(BackendExceptions, match="changed after the route"):
            plan.apply()

        assert target.read_text(encoding="utf-8") == "edited meanwhile\n"
        assert not (tmp_path / "new.py").exists()

    def test_file_created_after_planning_stops_the_run(self, tmp_path: Path) -> None:
        plan = RoutePlan(str(tmp_path))
        plan.create(str(tmp_path / "new.py"), "n\n")
        (tmp_path / "new.py").write_text("theirs\n", encoding="utf-8")

        with pytest.raises(BackendExceptions, match="new.py"):
            plan.apply()

        assert (tmp_path / "new.py").read_text(encoding="utf-8") == "theirs\n"


# ----------------------------------------------------------------------
# 8, 15, 16. CLI: plain errors, help text, startdemo --yes
# ----------------------------------------------------------------------


class TestCli:
    def test_entity_is_validated_before_any_work(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Not even a project: the --entity error still comes first.
        monkeypatch.chdir(tmp_path)

        result = CliRunner().invoke(
            fastkit_cli, ["addroute", "orders", ".", "--entity", "order", "--dry-run"]
        )

        assert result.exit_code == 1
        assert "PascalCase" in _flat(result.output)
        assert "Traceback" not in result.output
        assert "not a FastAPI-fastkit project" not in _flat(result.output)

    @pytest.mark.parametrize("name", ["café", "Orders", "__init__"])
    def test_invalid_names_exit_1_plainly(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
    ) -> None:
        make_project(tmp_path, preset="minimal")
        monkeypatch.chdir(tmp_path)
        before = snapshot(tmp_path)

        result = CliRunner().invoke(fastkit_cli, ["addroute", name, "."], input="Y\n")

        assert result.exit_code == 1
        assert "Traceback" not in result.output
        assert snapshot(tmp_path) == before

    def test_existing_route_exits_1_with_the_file_names(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        package = make_project(tmp_path, preset="minimal")
        (package / "crud").mkdir()
        (package / "crud" / "orders.py").write_text("# mine\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)
        before = snapshot(tmp_path)

        result = CliRunner().invoke(
            fastkit_cli, ["addroute", "orders", "."], input="Y\n"
        )

        assert result.exit_code == 1
        assert "crud/orders.py" in _flat(result.output)
        assert "Do you want to add route" not in result.output
        assert "Traceback" not in result.output
        assert snapshot(tmp_path) == before

    def test_help_examples_keep_their_lines(self) -> None:
        result = CliRunner().invoke(fastkit_cli, ["addroute", "--help"])

        lines = [line.strip() for line in result.output.splitlines()]
        assert any(line.startswith("fastkit addroute orders .  ") for line in lines)
        assert any(
            line.startswith("fastkit addroute orders my_project") for line in lines
        )
        assert any(
            line.startswith("fastkit addroute orders . --diff") for line in lines
        )

    def test_startdemo_help_documents_yes(self) -> None:
        result = CliRunner().invoke(fastkit_cli, ["startdemo", "--help"])

        flat = _flat(result.output)
        assert "create the project without asking" in flat
        assert "-y </dev/null" in result.output


STARTDEMO = [
    "startdemo",
    "fastapi-default",
    "--project-name",
    "demo",
    "--author",
    "me",
    "--author-email",
    "me@example.com",
    "--description",
    "demo",
    "--package-manager",
    "pip",
    "--no-venv",
]


class TestStartdemoYes:
    @pytest.fixture(autouse=True)
    def _workspace(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(tmp_path)
        self.workspace = tmp_path

    def test_yes_needs_no_answers(self) -> None:
        result = CliRunner().invoke(fastkit_cli, [*STARTDEMO, "-y"], input="")

        assert result.exit_code == 0, result.output
        assert (self.workspace / "demo" / "pyproject.toml").is_file()
        assert "proceed with project creation" not in result.output

    def test_yes_with_a_piped_folder_answer_deploys_in_place(self) -> None:
        (self.workspace / "README.md").write_text("mine\n", encoding="utf-8")

        result = CliRunner().invoke(fastkit_cli, [*STARTDEMO, "-y"], input="n\n")

        assert result.exit_code == 0, result.output
        assert (self.workspace / "pyproject.toml").is_file()
        assert (self.workspace / "README.md").read_text(encoding="utf-8") != "mine\n"

    def test_existing_project_directory_is_still_refused(self) -> None:
        (self.workspace / "demo").mkdir()
        (self.workspace / "demo" / "keep.txt").write_text("x", encoding="utf-8")

        result = CliRunner().invoke(fastkit_cli, [*STARTDEMO, "-y"], input="")

        assert result.exit_code == 1
        assert "already exists" in _flat(result.output)
        assert sorted(p.name for p in (self.workspace / "demo").iterdir()) == [
            "keep.txt"
        ]

    def test_without_yes_the_creation_prompt_is_asked(self) -> None:
        result = CliRunner().invoke(fastkit_cli, STARTDEMO, input="n\n")

        assert result.exit_code == 0
        assert "proceed with project creation" in result.output
        assert not (self.workspace / "demo").exists()


class TestRemainingPaths:
    def test_generated_module_that_does_not_parse_is_refused(
        self, tmp_path: Path
    ) -> None:
        from fastapi_fastkit.backend.route_generators import _check_generated_modules

        plan = RoutePlan(str(tmp_path))
        plan.create(str(tmp_path / "broken.py"), "def (:\n")

        with pytest.raises(BackendExceptions, match="not valid Python"):
            _check_generated_modules(plan, resolve_route_names("orders"))

    def test_unexpected_error_is_one_line(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        make_project(tmp_path, preset="minimal")
        monkeypatch.chdir(tmp_path)

        with patch(
            "fastapi_fastkit.cli.create_info_table", side_effect=RuntimeError("boom")
        ):
            result = CliRunner().invoke(fastkit_cli, ["addroute", "orders", "."])

        assert result.exit_code == 1
        assert "Error during route addition: boom" in _flat(result.output)
        assert "Traceback" not in result.output

    def test_debug_mode_logs_the_failure_without_a_traceback_on_screen(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from fastapi_fastkit.core.settings import FastkitConfig

        monkeypatch.setattr(
            FastkitConfig,
            "_writable_log_file_path",
            staticmethod(lambda preferred: str(tmp_path / "fastkit.log")),
        )
        package = make_project(tmp_path, preset="minimal")
        (package / "crud").mkdir()
        (package / "crud" / "orders.py").write_text("# mine\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)

        result = CliRunner().invoke(fastkit_cli, ["--debug", "addroute", "orders", "."])

        assert result.exit_code == 1
        assert "already exists" in _flat(result.output)
        assert "Traceback (most recent call last)" not in result.stdout
