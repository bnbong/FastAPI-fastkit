# --------------------------------------------------------------------------
# Testcases of the CLI output a newcomer sees: internal generation steps only
# with --debug, the success message naming the project folder, one addroute
# success, package extras in --dry-run, startdemo -y taking the defaults,
# runserver failures (no locals, no secrets, the child's exit status), the
# project-name / dependency clash, list-features groups, doctor's help and
# its deleted-.gitattributes case.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import re
import subprocess
from pathlib import Path
from typing import List, Tuple
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner, Result

from fastapi_fastkit.backend.doctor import ProjectContext
from fastapi_fastkit.backend.doctor.checks_files import GitattributesMissingCheck
from fastapi_fastkit.backend.scaffolder import (
    is_internal_step,
    name_clash_message,
    replay_messages,
    spec_name_clash,
)
from fastapi_fastkit.cli import _exit_status, fastkit_cli
from fastapi_fastkit.utils.logging import get_logger, setup_logging
from fastapi_fastkit.utils.messages import Message
from fastapi_fastkit.utils.project_meta import read_project_name
from tests.test_backends.doctor_helpers import (
    TEMPLATE_ROOT,
    git_init_and_commit,
    make_project,
    requires_git,
)
from tests.test_cli_operations.init_helpers import flat, run_init

#: A secret-looking environment variable that must never be printed.
SECRET_NAME = "FASTKIT_TEST_API_TOKEN"
SECRET_VALUE = "tok-3f9a1c77e2b54d0a9e61-do-not-print"


def _invoke(workspace: Path, args: List[str], answers: str = "") -> Result:
    previous = os.getcwd()
    os.chdir(workspace)
    try:
        with patch(
            "fastapi_fastkit.core.settings.FastkitConfig.USER_WORKSPACE",
            str(workspace),
        ):
            return CliRunner().invoke(fastkit_cli, args, input=answers)
    finally:
        os.chdir(previous)


# ----------------------------------------------------------------------
# 1. init: internal steps only with --debug
# ----------------------------------------------------------------------


class TestInternalSteps:
    @pytest.mark.parametrize(
        "text",
        [
            "Injected metadata into pyproject.toml",
            "Injected project name into main.py",
            "Injected project name into config file",
            "Project metadata injected successfully",
            "Preserving template-shipped main.py for preset 'classic-layered'.",
            "Generated 12 configuration files for selected stack",
            "Generated dependency file with 9 packages",
            "Updated pyproject.toml with 4 dependencies",
            "Set package-mode = false in pyproject.toml for Poetry",
            "Generated Docker deployment files",
            "Wired generated features into src/main.py: auth",
        ],
    )
    def test_internal_step_messages(self, text: str) -> None:
        assert is_internal_step(Message("info", text, "Info"))
        assert is_internal_step(Message("success", text, "Success"))

    @pytest.mark.parametrize(
        "message",
        [
            Message("success", "Created .env from .env.example", "Success"),
            Message(
                "info", "Keeping the existing .env; it was not regenerated.", "Info"
            ),
            Message("info", "Authentication (JWT): generated in src/auth/.", "Info"),
            # A warning or an error is always shown, whatever it says.
            Message("warning", "Injected metadata into pyproject.toml", "Warning"),
            Message("error", "Generated Docker deployment files", "Error"),
        ],
    )
    def test_messages_that_stay(self, message: Message) -> None:
        assert not is_internal_step(message)

    def test_replay_hides_internal_steps_unless_verbose(self) -> None:
        messages = [
            Message("info", "Injected metadata into pyproject.toml", "Info"),
            Message("warning", "Preset note", "Preset compatibility"),
        ]
        printed: List[Tuple[str, str]] = []

        def recorder(level: str):  # type: ignore[no-untyped-def]
            return lambda text, title: printed.append((level, text))

        with (
            patch("fastapi_fastkit.backend.scaffolder.print_info", recorder("info")),
            patch(
                "fastapi_fastkit.backend.scaffolder.print_warning", recorder("warning")
            ),
        ):
            replay_messages(messages, verbose=False)
            assert printed == [("warning", "Preset note")]
            printed.clear()
            replay_messages(messages, verbose=True)
            assert [level for level, _ in printed] == ["info", "warning"]

    def test_default_run_shows_progress_not_internal_steps(
        self, tmp_path: Path
    ) -> None:
        result = run_init(
            tmp_path,
            ["--level", "layered", "--project-name", "shop", "--no-venv", "-y"],
        )

        assert result.exit_code == 0, result.output
        text = flat(result.output)
        for hidden in (
            "will deploy",
            "Injected",
            "metadata injected",
            "Preserving template-shipped",
            "configuration files for selected stack",
            "Skipping virtual environment creation",
        ):
            assert hidden not in text, hidden
        assert "project files in the new folder 'shop'." in text
        assert "Next steps" in text

    def test_features_run_hides_overlay_steps(self, tmp_path: Path) -> None:
        result = run_init(
            tmp_path,
            [
                "--level",
                "layered",
                "--project-name",
                "shop",
                "--database",
                "SQLite",
                "--feature",
                "authentication=JWT",
                "--feature",
                "deployment=Docker",
                "--no-venv",
                "-y",
            ],
        )

        assert result.exit_code == 0, result.output
        text = flat(result.output)
        assert "Preserving template-shipped" not in text
        assert "configuration files for selected stack" not in text
        assert "Generated Docker deployment files" not in text
        # The feature notes are kept: they tell the user something.
        assert "Authentication (JWT)" in text

    def test_debug_run_shows_internal_steps(self, tmp_path: Path) -> None:
        previous = os.getcwd()
        os.chdir(tmp_path)
        try:
            result = CliRunner().invoke(
                fastkit_cli,
                [
                    "--debug",
                    "init",
                    "--level",
                    "layered",
                    "--project-name",
                    "shop",
                    "--no-venv",
                    "-y",
                ],
            )
        finally:
            os.chdir(previous)

        assert result.exit_code == 0, result.output
        text = flat(result.output)
        assert "will deploy" in text
        assert "Injected metadata into pyproject.toml" in text
        assert "Skipping virtual environment creation" in text

    def test_install_output_only_with_debug(self, tmp_path: Path) -> None:
        from fastapi_fastkit.backend.package_managers.pip_manager import PipManager
        from fastapi_fastkit.core import settings as core_settings

        manager = PipManager(str(tmp_path))
        done = subprocess.CompletedProcess(
            ["pip"], 0, stdout="+ alpha==1\n+ beta==2\n", stderr=""
        )
        with (
            patch("subprocess.run", return_value=done),
            patch.object(PipManager, "_print_output_summary") as summary,
        ):
            core_settings.settings.set_debug_mode(False)
            manager._run_checked(["pip"], "Installing", "failed", summarize_output=True)
            summary.assert_not_called()
            try:
                core_settings.settings.set_debug_mode(True)
                manager._run_checked(
                    ["pip"], "Installing", "failed", summarize_output=True
                )
            finally:
                core_settings.settings.set_debug_mode(False)
            summary.assert_called_once_with(done, max_lines=None)

    def test_output_summary_prints_every_line_without_a_limit(self) -> None:
        from fastapi_fastkit.backend.package_managers.base import BasePackageManager

        done = subprocess.CompletedProcess(
            ["uv"], 0, stdout="".join(f"+ p{i}==1\n" for i in range(8)), stderr=""
        )
        with patch("fastapi_fastkit.utils.main.console.print") as printed:
            BasePackageManager._print_output_summary(done, max_lines=None)

        assert printed.call_count == 8


# ----------------------------------------------------------------------
# 2. The success message names the project folder
# ----------------------------------------------------------------------


def test_success_message_names_the_project_folder(tmp_path: Path) -> None:
    result = run_init(tmp_path, ["--project-name", "shop", "--no-venv", "-y"])

    assert result.exit_code == 0, result.output
    text = flat(result.output).replace(" ", "")
    expected = str(tmp_path / "shop") + "!"
    assert f"savedto{expected.replace(' ', '')}" in text


# ----------------------------------------------------------------------
# 3. addroute: one success, padded table, the recorded project name
# ----------------------------------------------------------------------


class TestAddroute:
    @pytest.fixture
    def project(self, tmp_path: Path) -> Path:
        result = run_init(
            tmp_path,
            ["--level", "layered", "--project-name", "shop", "--no-venv", "-y"],
        )
        assert result.exit_code == 0, result.output
        renamed = tmp_path / "work-copy"
        (tmp_path / "shop").rename(renamed)
        return renamed

    def test_one_success_and_the_recorded_name(self, project: Path) -> None:
        result = _invoke(project, ["addroute", "users", "."], answers="y\n")

        assert result.exit_code == 0, result.output
        assert len(re.findall(r"\bSuccess\b", result.output)) == 1
        assert "has been added successfully" not in result.output
        assert "Successfully added new route 'users'" in flat(result.output)
        project_rows = [
            line for line in result.output.splitlines() if "Project " in line
        ]
        assert project_rows, result.output
        # Padded like every other table, with the name pyproject.toml records.
        assert project_rows[0][1:].startswith(" Project")
        assert "shop" in project_rows[0]
        assert "work-copy" not in project_rows[0]

    def test_folder_name_without_a_recorded_name(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        assert read_project_name(str(tmp_path)) == ""
        assert read_project_name(str(tmp_path / "missing")) == ""
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = " demo "\n', encoding="utf-8"
        )
        assert read_project_name(str(tmp_path)) == "demo"
        (tmp_path / "pyproject.toml").write_text("project = 1\n", encoding="utf-8")
        assert read_project_name(str(tmp_path)) == ""


# ----------------------------------------------------------------------
# 4. --debug has help text
# ----------------------------------------------------------------------


def test_debug_option_has_help() -> None:
    result = CliRunner().invoke(fastkit_cli, ["--help"])

    assert result.exit_code == 0
    line = next(
        line for line in result.output.splitlines() if "--debug / --no-debug" in line
    )
    assert line.split("--debug / --no-debug", 1)[1].strip()
    assert "fastkit --debug init" in flat(result.output)


# ----------------------------------------------------------------------
# 5. --dry-run lists packages with their extras
# ----------------------------------------------------------------------


def test_dry_run_keeps_package_extras(tmp_path: Path) -> None:
    result = run_init(
        tmp_path,
        ["--level", "production", "--project-name", "shop", "--dry-run", "-y"],
    )

    assert result.exit_code == 0, result.output
    assert "uvicorn[standard]" in result.output
    assert "pyjwt[crypto]" in result.output


def test_info_table_prints_values_verbatim(tmp_path: Path) -> None:
    result = _invoke(
        tmp_path,
        ["startdemo", "fastapi-hello", "--dry-run"],
        answers="demo\nAnn\nann@example.com\nd\nuv\ny\n",
    )

    assert result.exit_code == 0, result.output
    assert "uvicorn[standard]" in result.output


def test_summary_prints_user_and_package_text_verbatim(tmp_path: Path) -> None:
    result = run_init(
        tmp_path,
        [
            "--template",
            "fastapi-auth-jwt",
            "--project-name",
            "demo",
            "--author",
            "Ann [red]Lee",
            "--dry-run",
            "-y",
        ],
    )

    assert result.exit_code == 0, result.output
    summary = result.output.split("Project summary", 1)[1]
    assert "uvicorn[standard]" in summary
    assert "Ann [red]Lee" in summary


def test_startdemo_table_prints_the_description_verbatim(tmp_path: Path) -> None:
    result = _invoke(
        tmp_path,
        [
            "startdemo",
            "fastapi-hello",
            "--project-name",
            "demo",
            "--author",
            "Ann",
            "--author-email",
            "ann@example.com",
            "--description",
            "my [bold] api",
            "--package-manager",
            "pip",
            "--dry-run",
            "-y",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "my [bold] api" in result.output


def test_overwrite_list_prints_paths_verbatim(tmp_path: Path) -> None:
    from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
    from fastapi_fastkit.core.settings import FastkitConfig

    options = ScaffoldOptions(
        project_name="p",
        author="",
        author_email="",
        description="",
        package_manager="pip",
        template="fastapi-hello",
        create_project_folder=False,
        assume_yes=True,
        with_venv=False,
        with_install=False,
    )
    with (
        patch.object(FastkitConfig, "USER_WORKSPACE", str(tmp_path)),
        patch.object(
            ProjectScaffolder, "existing_targets", return_value=["[id]/main.py"]
        ),
        patch("fastapi_fastkit.backend.scaffolder.console.print") as printed,
    ):
        assert ProjectScaffolder(FastkitConfig(), options)._confirm_overwrites([])

    texts = [str(call.args[0]) for call in printed.call_args_list]
    assert "  [id]/main.py" in texts


# ----------------------------------------------------------------------
# 6. startdemo -y takes the defaults
# ----------------------------------------------------------------------


class TestStartdemoYes:
    def test_terminal_asks_only_the_project_name(self, tmp_path: Path) -> None:
        with (
            patch(
                "fastapi_fastkit.commands.startdemo.stdin_is_interactive",
                return_value=True,
            ),
            patch(
                "fastapi_fastkit.commands.defaults.git_identity",
                return_value=("Git Author", "git@example.com"),
            ),
            patch(
                "fastapi_fastkit.commands.defaults.default_package_manager",
                return_value=("pip", ""),
            ),
        ):
            result = _invoke(
                tmp_path,
                ["startdemo", "fastapi-hello", "-y", "--no-venv"],
                answers="demo\n",
            )

        assert result.exit_code == 0, result.output
        for question in (
            "Enter the author name",
            "Enter the author email",
            "Enter the project description",
            "Select package manager",
            "Create a new project folder",
        ):
            assert question not in result.output, question
        pyproject = (tmp_path / "demo" / "pyproject.toml").read_text(encoding="utf-8")
        assert "Git Author" in pyproject
        assert "git@example.com" in pyproject

    def test_flags_win_over_the_defaults(self, tmp_path: Path) -> None:
        with (
            patch(
                "fastapi_fastkit.commands.startdemo.stdin_is_interactive",
                return_value=True,
            ),
            patch(
                "fastapi_fastkit.commands.defaults.git_identity",
                return_value=("Git Author", "git@example.com"),
            ),
        ):
            result = _invoke(
                tmp_path,
                [
                    "startdemo",
                    "fastapi-hello",
                    "--project-name",
                    "demo",
                    "--author",
                    "Ann",
                    "--author-email",
                    "ann@example.com",
                    "--package-manager",
                    "pip",
                    "-y",
                    "--no-venv",
                ],
            )

        assert result.exit_code == 0, result.output
        pyproject = (tmp_path / "demo" / "pyproject.toml").read_text(encoding="utf-8")
        assert "Ann" in pyproject
        assert "Git Author" not in pyproject

    def test_without_terminal_piped_answers_are_read_in_order(
        self, tmp_path: Path
    ) -> None:
        # 1.x scripts pipe: name, author, email, description, manager, folder.
        result = _invoke(
            tmp_path,
            ["startdemo", "fastapi-hello", "-y", "--no-venv"],
            answers="demo\nAnn\nann@example.com\nmy app\npip\ny\n",
        )

        assert result.exit_code == 0, result.output
        pyproject = (tmp_path / "demo" / "pyproject.toml").read_text(encoding="utf-8")
        assert "Ann" in pyproject
        assert "my app" in pyproject

    def test_without_terminal_unanswered_questions_take_the_defaults(
        self, tmp_path: Path
    ) -> None:
        with (
            patch(
                "fastapi_fastkit.commands.defaults.git_identity",
                return_value=("Git Author", ""),
            ),
            patch(
                "fastapi_fastkit.commands.defaults.default_package_manager",
                return_value=("pip", ""),
            ),
        ):
            result = _invoke(
                tmp_path,
                ["startdemo", "fastapi-hello", "-y", "--no-venv"],
                answers="demo\n",
            )

        assert result.exit_code == 0, result.output
        assert (tmp_path / "demo" / "pyproject.toml").is_file()
        assert "(not set)" in result.output

    def test_without_yes_end_of_input_still_aborts(self, tmp_path: Path) -> None:
        result = _invoke(tmp_path, ["startdemo", "fastapi-hello"], answers="demo\n")

        assert result.exit_code == 1
        assert not (tmp_path / "demo").exists()

    def test_without_yes_end_of_input_at_the_manager_aborts(
        self, tmp_path: Path
    ) -> None:
        result = _invoke(
            tmp_path,
            ["startdemo", "fastapi-hello", "--no-venv"],
            answers="demo\nAnn\nann@example.com\nd\n",
        )

        assert result.exit_code == 1
        assert not (tmp_path / "demo").exists()

    def test_invalid_email_is_asked_again(self, tmp_path: Path) -> None:
        result = _invoke(
            tmp_path,
            ["startdemo", "fastapi-hello", "--no-venv", "--author-email", "bad"],
            answers="demo\nAnn\nann@example.com\nd\npip\ny\ny\n",
        )

        assert result.exit_code == 0, result.output
        assert "Incorrect email address given: bad" in flat(result.output)
        pyproject = (tmp_path / "demo" / "pyproject.toml").read_text(encoding="utf-8")
        assert "ann@example.com" in pyproject

    def test_yes_with_unanswered_email_takes_the_git_default(
        self, tmp_path: Path
    ) -> None:
        with patch(
            "fastapi_fastkit.commands.defaults.git_identity",
            return_value=("", "git@example.com"),
        ):
            result = _invoke(
                tmp_path,
                [
                    "startdemo",
                    "fastapi-hello",
                    "-y",
                    "--no-venv",
                    "--package-manager",
                    "pip",
                ],
                answers="demo\nAnn\n",
            )

        assert result.exit_code == 0, result.output
        pyproject = (tmp_path / "demo" / "pyproject.toml").read_text(encoding="utf-8")
        assert "git@example.com" in pyproject


# ----------------------------------------------------------------------
# 8. runserver: no locals, no secrets, the child's exit status
# ----------------------------------------------------------------------


def _runserver_project(root: Path) -> None:
    (root / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n\n'
        "[tool.fastapi-fastkit]\nmanaged = true\n"
        'package_manager = "uv"\napp_module = "main:app"\n',
        encoding="utf-8",
    )
    (root / "main.py").write_text("app = None\n", encoding="utf-8")


class TestRunserverFailure:
    @pytest.fixture(autouse=True)
    def secret(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(SECRET_NAME, SECRET_VALUE)

    def _run(self, tmp_path: Path, run_patch: object, *global_args: str) -> Result:
        _runserver_project(tmp_path)
        with (
            patch("fastapi_fastkit.cli.subprocess.run", run_patch),
            patch("fastapi_fastkit.cli._current_python_has_uvicorn", return_value=True),
        ):
            return _invoke(tmp_path, [*global_args, "runserver"], answers="y\n")

    @pytest.mark.parametrize("global_args", [(), ("--debug",)])
    def test_failing_server_prints_no_environment(
        self, tmp_path: Path, global_args: Tuple[str, ...]
    ) -> None:
        def failing(command: List[str], **kwargs: object) -> object:
            assert kwargs["env"][SECRET_NAME] == SECRET_VALUE  # type: ignore[index]
            return subprocess.CompletedProcess(command, 1)

        result = self._run(tmp_path, failing, *global_args)

        assert result.exit_code == 1, result.output
        assert SECRET_VALUE not in result.output
        assert SECRET_NAME not in result.output
        assert "Traceback" not in result.output
        assert "exit status 1" in flat(result.output)

    @pytest.mark.parametrize("global_args", [(), ("--debug",)])
    def test_called_process_error_prints_no_environment(
        self, tmp_path: Path, global_args: Tuple[str, ...]
    ) -> None:
        error = subprocess.CalledProcessError(3, ["uvicorn"])
        with patch.object(
            get_logger(), "exception", wraps=get_logger().exception
        ) as logged:
            result = self._run(tmp_path, MagicMock(side_effect=error), *global_args)

        assert result.exit_code == 3, result.output
        assert SECRET_VALUE not in result.output
        assert "Traceback" not in result.output
        logged.assert_not_called()

    def test_file_not_found_exits_with_status_1(self, tmp_path: Path) -> None:
        result = self._run(tmp_path, MagicMock(side_effect=FileNotFoundError()))

        assert result.exit_code == 1, result.output
        assert SECRET_VALUE not in result.output

    def test_clean_exit_keeps_status_0(self, tmp_path: Path) -> None:
        result = self._run(
            tmp_path,
            lambda command, **kwargs: subprocess.CompletedProcess(command, 0),
        )

        assert result.exit_code == 0, result.output
        assert "stopped with exit status" not in flat(result.output)

    @pytest.mark.parametrize(
        "returncode,expected", [(1, 1), (3, 3), (-15, 143), (-2, 130)]
    )
    def test_exit_status(self, returncode: int, expected: int) -> None:
        assert _exit_status(returncode) == expected

    def test_exit_status_never_reports_success(self) -> None:
        assert _exit_status(0) == 1


def test_log_tracebacks_never_show_locals() -> None:
    from rich.logging import RichHandler

    from fastapi_fastkit.core.settings import FastkitConfig

    setup_logging(FastkitConfig())
    handlers = [h for h in get_logger().handlers if isinstance(h, RichHandler)]

    assert handlers
    assert all(not handler.tracebacks_show_locals for handler in handlers)


def test_logged_exception_does_not_print_locals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from io import StringIO

    from rich.console import Console

    from fastapi_fastkit.core.settings import FastkitConfig

    setup_logging(FastkitConfig())
    buffer = StringIO()
    for handler in get_logger().handlers:
        handler.console = Console(file=buffer, width=120)  # type: ignore[attr-defined]

    def fail(env: dict) -> None:
        raise RuntimeError("boom")

    try:
        fail(dict(os.environ, **{SECRET_NAME: SECRET_VALUE}))
    except RuntimeError:
        get_logger().exception("failed")

    assert "boom" in buffer.getvalue()
    assert SECRET_VALUE not in buffer.getvalue()


# ----------------------------------------------------------------------
# 9. A project named like one of its dependencies is refused
# ----------------------------------------------------------------------


class TestDependencyNameClash:
    def test_message(self) -> None:
        message = name_clash_message("sqlmodel", "sqlmodel>=0.0.42")

        assert message.startswith(
            "The project name 'sqlmodel' is also the name of one of its "
            "dependencies (sqlmodel>=0.0.42)"
        )
        assert message.endswith("Choose another project name.")

    @pytest.mark.parametrize(
        "name,clash",
        [
            ("fastapi", True),
            ("FastAPI", True),
            ("fast_api", False),
            ("uvicorn", True),
            ("shop", False),
        ],
    )
    def test_spec_uses_the_generation_rule(self, name: str, clash: bool) -> None:
        from fastapi_fastkit.core.settings import FastkitConfig
        from fastapi_fastkit.generation import (
            GenerationSpec,
            ProjectInfo,
            dependency_name_conflict,
        )

        root = FastkitConfig().FASTKIT_TEMPLATE_ROOT
        spec = GenerationSpec(project=ProjectInfo(name=name), template="fastapi-hello")

        message = spec_name_clash(spec, root)

        assert (message is not None) is clash
        requirement = dependency_name_conflict(spec, root)
        if clash:
            assert message == name_clash_message(name, str(requirement))
        else:
            assert requirement is None

    def test_init_template_refuses_before_writing(self, tmp_path: Path) -> None:
        result = run_init(
            tmp_path,
            [
                "--template",
                "fastapi-sqlmodel",
                "--project-name",
                "sqlmodel",
                "--no-venv",
                "-y",
            ],
        )

        assert result.exit_code == 1, result.output
        assert "is also the name of one of its dependencies" in flat(result.output)
        assert "Project summary" not in result.output
        assert not (tmp_path / "sqlmodel").exists()

    def test_init_level_refuses(self, tmp_path: Path) -> None:
        result = run_init(
            tmp_path, ["--project-name", "fastapi", "--no-venv", "-y", "--dry-run"]
        )

        assert result.exit_code == 1, result.output
        assert "dependencies (fastapi" in flat(result.output)

    def test_init_config_refuses(self, tmp_path: Path) -> None:
        config = tmp_path / "project.json"
        config.write_text(
            '{"project_name": "httpx", "level": "hello"}', encoding="utf-8"
        )

        result = run_init(tmp_path, ["--config", str(config), "--no-venv"])

        assert result.exit_code == 1, result.output
        assert "dependencies (httpx" in flat(result.output)
        assert not (tmp_path / "httpx").exists()

    def test_startdemo_refuses(self, tmp_path: Path) -> None:
        result = _invoke(
            tmp_path,
            ["startdemo", "fastapi-hello", "--no-venv"],
            answers="fastapi\nAnn\nann@example.com\nd\npip\ny\ny\n",
        )

        assert result.exit_code == 1, result.output
        assert "dependencies (fastapi" in flat(result.output)
        assert not (tmp_path / "fastapi").exists()

    def test_scaffolder_refuses_run_and_preview(self, tmp_path: Path) -> None:
        from fastapi_fastkit.backend.scaffolder import (
            ProjectScaffolder,
            ScaffoldOptions,
        )
        from fastapi_fastkit.core.exceptions import BackendExceptions
        from fastapi_fastkit.core.settings import FastkitConfig

        settings = FastkitConfig()
        with patch.object(FastkitConfig, "USER_WORKSPACE", str(tmp_path)):
            for dry_run in (False, True):
                options = ScaffoldOptions(
                    project_name="fastapi",
                    author="",
                    author_email="",
                    description="",
                    package_manager="pip",
                    template="fastapi-hello",
                    dry_run=dry_run,
                    with_venv=False,
                    with_install=False,
                )
                with pytest.raises(BackendExceptions, match="dependencies"):
                    ProjectScaffolder(settings, options).run()
        assert not (tmp_path / "fastapi").exists()


# ----------------------------------------------------------------------
# 10. list-features: a Deployment group, the built-in line last
# ----------------------------------------------------------------------


def test_list_features_deployment_and_built_in_last() -> None:
    result = CliRunner().invoke(fastkit_cli, ["list-features"])

    assert result.exit_code == 0, result.output
    output = result.output
    assert "Container deployment files" in output
    assert "docker-compose" in output
    assert "pyjwt[crypto]" in output
    built_in = output.index("Built into every project")
    assert built_in > output.index("Container deployment files")
    assert built_in > output.rindex("(No additional packages)")
    assert not output[built_in:].splitlines()[1:] or all(
        not line.strip() for line in output[built_in:].splitlines()[1:]
    )


# ----------------------------------------------------------------------
# 11. doctor: help names `unreadable`; a deleted .gitattributes is missing
# ----------------------------------------------------------------------


def test_doctor_help_lists_every_json_key() -> None:
    result = CliRunner().invoke(fastkit_cli, ["doctor", "--help"])

    assert result.exit_code == 0
    for key in (
        "schema_version",
        "fastkit_version",
        "project",
        "summary",
        "checks",
        "findings",
        "fix",
        "unreadable",
        "exit_code",
    ):
        assert key in result.output, key


@requires_git
def test_gitattributes_deleted_from_disk_is_missing(tmp_path: Path) -> None:
    root = make_project(tmp_path / "p")
    git_init_and_commit(root, ".")
    (root / ".gitattributes").unlink()

    ctx = ProjectContext.load(str(root), template_root=TEMPLATE_ROOT)
    messages = [f.message for f in GitattributesMissingCheck().detect(ctx)]

    assert messages == [
        "The project's .gitattributes was deleted; git only reads the "
        "committed copy until the deletion is committed."
    ]


@requires_git
def test_gitattributes_committed_and_present_passes(tmp_path: Path) -> None:
    root = make_project(tmp_path / "p")
    git_init_and_commit(root, ".")

    ctx = ProjectContext.load(str(root), template_root=TEMPLATE_ROOT)

    assert GitattributesMissingCheck().detect(ctx) == []


# ----------------------------------------------------------------------
# 12. Grammar of the --template / level-flag refusal
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "flags,expected",
    [
        (["--database", "SQLite"], "--database applies to levels."),
        (
            ["--database", "SQLite", "--extra-package", "rich"],
            "--database and --extra-package apply to levels.",
        ),
    ],
)
def test_template_with_level_flags_grammar(
    tmp_path: Path, flags: List[str], expected: str
) -> None:
    result = run_init(
        tmp_path,
        ["--template", "fastapi-hello", "--project-name", "x", *flags],
    )

    assert result.exit_code == 1
    assert expected in flat(result.output)


# ----------------------------------------------------------------------
# --debug log file: plain text
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw,plain",
    [
        ("\x1b[1;32m✨ done\x1b[0m\n", "✨ done\n"),
        ("\x1b[?25l⠋ Installing\r\x1b[2K⠙ Installing\r\n", "⠙ Installing\n"),
        ("\x1b]8;id=1;https://x.example\x1b\\link\x1b]8;;\x1b\\", "link"),
        ("\x1b]0;title\x07text", "text"),
        ("a\r\nb\n", "a\nb\n"),
        ("plain [bold] text", "plain [bold] text"),
    ],
)
def test_plain_log_text(raw: str, plain: str) -> None:
    from fastapi_fastkit.utils.logging import plain_log_text

    assert plain_log_text(raw) == plain


def test_debug_capture_writes_plain_text(tmp_path: Path) -> None:
    import io
    import sys

    from fastapi_fastkit.utils.logging import DebugOutputCapture

    log_file = tmp_path / "fastkit.log"
    terminal = io.StringIO()
    previous = sys.stdout
    sys.stdout = terminal
    try:
        with DebugOutputCapture(str(log_file)):
            sys.stdout.write("\x1b[32m╭─ Success ─╮\x1b[0m\n")
            sys.stdout.write("\x1b[2K\r")  # a spinner clearing its line
    finally:
        sys.stdout = previous

    # The terminal still gets the styled output; the file gets plain text.
    assert "\x1b[32m" in terminal.getvalue()
    content = log_file.read_text(encoding="utf-8")
    assert "\x1b" not in content and "\r" not in content
    assert content.count("[STDOUT]") == 1
    assert content.endswith("[STDOUT] ╭─ Success ─╮\n")


def test_debug_init_log_file_is_plain_text(tmp_path: Path) -> None:
    from fastapi_fastkit.core.settings import FastkitConfig

    log_file = tmp_path / "logs" / "fastkit.log"
    workspace = tmp_path / "ws"
    workspace.mkdir()
    with patch.object(
        FastkitConfig,
        "_writable_log_file_path",
        staticmethod(lambda preferred: str(log_file)),
    ):
        log_file.parent.mkdir()
        result = _invoke(
            workspace,
            ["--debug", "init", "--project-name", "shop", "--no-venv", "-y"],
        )

    assert result.exit_code == 0, result.output
    content = log_file.read_text(encoding="utf-8")
    assert "Project summary" in content
    assert "\x1b" not in content


# ----------------------------------------------------------------------
# The customise dialogue: deliberate styling renders, catalog and package
# text prints as it is
# ----------------------------------------------------------------------

#: Rich style tags that must never reach the screen as text.
RAW_TAGS = re.compile(
    r"\[/?(bold|dim|green|yellow|cyan|red|magenta|italic)\b[^\]]*\]|\[/\]"
)

_PRESET_LEVELS = ["single-file", "layered", "domain", "production"]
_DATABASES = ["None", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis"]


def _customise_session(tmp_path: Path, level: str, database: str) -> Result:
    with patch("fastapi_fastkit.commands.init.stdin_is_interactive", return_value=True):
        # "y" to customise, then Enter (the default) for every question.
        return run_init(
            tmp_path,
            [
                "--project-name",
                "shop",
                "--level",
                level,
                "--database",
                database,
                "--dry-run",
            ],
            answers=["y"] + [""] * 40,
        )


@pytest.mark.parametrize("level", _PRESET_LEVELS)
@pytest.mark.parametrize("database", _DATABASES)
def test_customise_dialogue_has_no_raw_markup(
    tmp_path: Path, level: str, database: str
) -> None:
    result = _customise_session(tmp_path, level, database)

    if result.exit_code != 0:
        # A combination the level refuses (production needs PostgreSQL's
        # bundle, ...) shows no dialogue; nothing to check.
        assert "Customise" not in result.output, result.output
        pytest.skip("combination refused before the dialogue")
    output = result.output
    assert "Authentication Options" in output  # the dialogue ran
    assert "Migration Options" in output or database in ("MongoDB", "Redis", "None")
    assert not RAW_TAGS.search(output), RAW_TAGS.search(output)
    # Package extras survive (the dry-run list and the summary).
    assert "uvicorn[standard]" in output
    if "Migration Options" in output:
        hint = (
            "(recommended for SQL databases)"
            if database in ("PostgreSQL", "MySQL", "SQLite")
            else "(needs a relational database)"
        )
        assert hint in flat(output)


def test_selection_table_keeps_styled_and_literal_parts_apart() -> None:
    from io import StringIO

    from rich.console import Console
    from rich.text import Text

    from fastapi_fastkit.backend.interactive import selectors

    buffer = StringIO()
    recording = Console(file=buffer, width=120, force_terminal=True)
    with patch.object(selectors, "console", recording):
        selectors.render_selection_table(
            "Options",
            {
                "a": "Packages: uvicorn[standard], pyjwt[crypto]",
                "b": Text("plain [bold] text").append(" (hint)", style="bold green"),
            },
        )

    rendered = buffer.getvalue()
    assert "uvicorn[standard]" in rendered and "pyjwt[crypto]" in rendered
    assert "plain [bold] text" in rendered
    # The hint is styled (an escape sequence before it), not printed as tags.
    assert "\x1b[" in rendered.split("(hint)")[0].rsplit("text", 1)[1]
    assert "[bold green]" not in rendered


# ----------------------------------------------------------------------
# Review follow-ups: every log write is plain text, runserver OSError,
# redacted command line, gitattributes in a monorepo
# ----------------------------------------------------------------------


def _tee_log(tmp_path: Path, writes: List[str]) -> str:
    import io
    import sys

    from fastapi_fastkit.utils.logging import DebugOutputCapture

    log_file = tmp_path / "fastkit.log"
    previous = sys.stdout
    sys.stdout = io.StringIO()
    try:
        with DebugOutputCapture(str(log_file)):
            for text in writes:
                sys.stdout.write(text)
    finally:
        sys.stdout = previous
    content = log_file.read_text(encoding="utf-8") if log_file.exists() else ""
    return "".join(
        line.split("] [STDOUT] ", 1)[1] + "\n" for line in content.splitlines()
    )


@pytest.mark.parametrize(
    "writes,logged",
    [
        # an escape sequence split across writes
        (["\x1b[3", "2mgreen\x1b", "[0m\n"], "green\n"),
        (["\x1b]8;id=1;https://x", ".example\x1b\\link\x1b]8;;\x1b\\\n"], "link\n"),
        # spinner frames ending in "\r", then the final line
        (["⠋ Installing\r", "\x1b[2K⠙ Installing\r", "\x1b[2K", "done\n"], "done\n"),
        # "\r\n" split across two writes keeps the line
        (["done\r", "\n"], "done\n"),
        # an unfinished line is written at exit, without a cut-off sequence
        (["tail \x1b[1"], "tail \n"),
        (["⠋ spin\r", "\x1b[2K"], ""),
    ],
)
def test_tee_cleans_across_write_boundaries(
    tmp_path: Path, writes: List[str], logged: str
) -> None:
    content = _tee_log(tmp_path, writes)

    assert content == logged
    assert "\x1b" not in content and "\r" not in content


def test_tee_writes_a_long_unfinished_line(tmp_path: Path) -> None:
    from fastapi_fastkit.utils import logging as fastkit_logging

    with patch.object(fastkit_logging, "_MAX_PENDING", 10):
        content = _tee_log(tmp_path, ["x" * 25, "\x1b[0m"])

    assert content.replace("\n", "") == "x" * 25


def test_file_handler_writes_plain_text(tmp_path: Path) -> None:
    import logging

    from fastapi_fastkit.utils.logging import DebugFileHandler

    log_file = tmp_path / "logs" / "fastkit.log"
    handler = DebugFileHandler(str(log_file))
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    record = logging.LogRecord(
        "fastapi-fastkit",
        logging.ERROR,
        __file__,
        1,
        "uv failed: \x1b[31merror\x1b[0m 10%\r50%\r100%",
        None,
        None,
    )

    handler.emit(record)

    content = log_file.read_text(encoding="utf-8")
    assert content == "ERROR uv failed: error 10%\n50%\n100%\n"
    assert "\x1b" not in content and "\r" not in content


@pytest.mark.parametrize(
    "argument,expected",
    [
        (
            "postgresql+asyncpg://app:s3cr%40t@db:5432/app",
            "postgresql+asyncpg://app:***@db:5432/app",
        ),
        ("--url=redis://:pw@cache:6379/0", "--url=redis://:***@cache:6379/0"),
        ("https://example.com/path", "https://example.com/path"),
        ("http://user@host", "http://user@host"),
        ("user:pass@host", "user:pass@host"),
    ],
)
def test_redacted_argv(argument: str, expected: str) -> None:
    from fastapi_fastkit.cli import redacted_argv

    assert redacted_argv(["fastkit", argument]) == ["fastkit", expected]


def test_debug_log_redacts_url_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    from fastapi_fastkit.core.settings import FastkitConfig

    log_file = tmp_path / "logs" / "fastkit.log"
    monkeypatch.setattr(
        FastkitConfig,
        "_writable_log_file_path",
        staticmethod(lambda preferred: str(log_file)),
    )
    monkeypatch.setattr(
        sys, "argv", ["fastkit", "--debug", "echo", "postgres://u:hunter2@db/x"]
    )

    result = CliRunner().invoke(fastkit_cli, ["--debug", "echo"])

    assert result.exit_code == 0, result.output
    assert "hunter2" not in result.output
    content = log_file.read_text(encoding="utf-8")
    assert "postgres://u:***@db/x" in content
    assert "hunter2" not in content


class TestRunserverOSError:
    def test_permission_error_is_one_line_and_status_1(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(SECRET_NAME, SECRET_VALUE)
        _runserver_project(tmp_path)
        error = PermissionError(13, "Permission denied")
        with (
            patch("fastapi_fastkit.cli.subprocess.run", side_effect=error),
            patch("fastapi_fastkit.cli._current_python_has_uvicorn", return_value=True),
        ):
            result = _invoke(tmp_path, ["runserver"], answers="y\n")

        assert result.exit_code == 1, result.output
        assert "Could not start the server with" in flat(result.output)
        assert "Permission denied" in flat(result.output)
        assert "Traceback" not in result.output
        assert SECRET_VALUE not in result.output


@requires_git
class TestGitattributesMonorepo:
    COMMITTED = "# the project's own rules\n* text=auto\n*.sh text eol=lf\n"

    @pytest.fixture
    def project(self, tmp_path: Path) -> Path:
        from tests.test_backends.doctor_helpers import git

        repo = tmp_path / "repo"
        repo.mkdir()
        (repo / ".gitattributes").write_text(
            "* text=auto\n*.sh text eol=lf\nDockerfile text eol=lf\n",
            encoding="utf-8",
        )
        project = make_project(repo / "services" / "api")
        (project / ".gitattributes").write_bytes(self.COMMITTED.encode("utf-8"))
        git(repo, "init", "-q")
        git(repo, "add", "-f", "--", ".")
        git(repo, "commit", "-q", "-m", "init")
        (project / ".gitattributes").unlink()
        return project

    def test_deleted_project_file_is_reported(self, project: Path) -> None:
        ctx = ProjectContext.load(str(project), template_root=TEMPLATE_ROOT)

        messages = [f.message for f in GitattributesMissingCheck().detect(ctx)]

        assert messages == [
            "The project's .gitattributes was deleted; git only reads the "
            "committed copy until the deletion is committed."
        ]

    def test_fix_restores_the_committed_rules(self, project: Path) -> None:
        ctx = ProjectContext.load(str(project), template_root=TEMPLATE_ROOT)

        edits = GitattributesMissingCheck().plan_fix(ctx, [])

        assert [e.path for e in edits] == [".gitattributes"]
        assert edits[0].content == self.COMMITTED
        assert edits[0].summary == "restore the committed .gitattributes"

    def test_untracked_missing_file_gets_the_template(self, tmp_path: Path) -> None:
        root = make_project(tmp_path / "p", remove=(".gitattributes",))
        git_init_and_commit(root, "pyproject.toml")
        ctx = ProjectContext.load(str(root), template_root=TEMPLATE_ROOT)

        edits = GitattributesMissingCheck().plan_fix(ctx, [])

        assert "*.sh text eol=lf" in edits[0].content
        assert edits[0].summary == "create .gitattributes from the fastkit templates"
