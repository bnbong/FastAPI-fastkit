# --------------------------------------------------------------------------
# Click/rich-free helpers used by the generation path: the message facade
# (utils/output.py), the moved validators, project metadata and known
# example values, and the re-exports that keep the old import paths.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path
from typing import Callable, Optional
from unittest.mock import patch

import pytest

from fastapi_fastkit.utils import output
from fastapi_fastkit.utils.messages import Message, capture_messages
from fastapi_fastkit.utils.validation import (
    EMAIL_REGEX,
    project_name_problem,
    validate_project_name,
)

HELPERS = [
    ("info", output.print_info, "Info"),
    ("success", output.print_success, "Success"),
    ("warning", output.print_warning, "Warning"),
    ("error", output.print_error, "Error"),
]


class TestOutputHelpers:
    @pytest.mark.parametrize("level,helper,title", HELPERS)
    def test_captured_message_is_recorded_not_printed(
        self, level: str, helper: Callable[..., None], title: str
    ) -> None:
        with patch("fastapi_fastkit.utils.main.console.print") as printed:
            with capture_messages() as messages:
                helper("hello")
                helper("custom", title="T")

        printed.assert_not_called()
        assert messages == [
            Message(level, "hello", title),  # type: ignore[arg-type]
            Message(level, "custom", "T"),  # type: ignore[arg-type]
        ]

    @pytest.mark.parametrize("level,helper,title", HELPERS)
    def test_uncaptured_message_goes_to_the_rich_renderer(
        self, level: str, helper: Callable[..., None], title: str
    ) -> None:
        target = f"fastapi_fastkit.utils.main.print_{level}"
        with patch(target) as renderer:
            helper("hello")

        args, kwargs = renderer.call_args
        assert args == ("hello", title)
        if level == "error":
            assert kwargs == {"show_traceback": False}

    @pytest.mark.parametrize("level,helper,title", HELPERS)
    def test_uncaptured_message_draws_a_panel(
        self, level: str, helper: Callable[..., None], title: str
    ) -> None:
        with patch("fastapi_fastkit.utils.main.console.print") as printed:
            helper("visible message")

        printed.assert_called_once()
        panel = printed.call_args.args[0]
        assert panel.title == title
        assert "visible message" in str(panel.renderable)

    def test_print_error_passes_show_traceback(self) -> None:
        with patch("fastapi_fastkit.utils.main.print_error") as renderer:
            output.print_error("boom", "Oops", show_traceback=True)

        renderer.assert_called_once_with("boom", "Oops", show_traceback=True)


class TestHandleException:
    def test_custom_message_is_rendered_with_traceback(self) -> None:
        with patch("fastapi_fastkit.utils.main.print_error") as renderer:
            output.handle_exception(ValueError("bad"), "Custom failure")

        renderer.assert_called_once_with("Custom failure", "Error", show_traceback=True)

    def test_default_message_names_the_exception(self) -> None:
        with patch("fastapi_fastkit.utils.main.print_error") as renderer:
            output.handle_exception(ValueError("bad"))

        renderer.assert_called_once_with("Error: bad", "Error", show_traceback=True)

    def test_captured_exception_is_recorded(self) -> None:
        with patch("fastapi_fastkit.utils.main.console.print") as printed:
            with capture_messages() as messages:
                output.handle_exception(RuntimeError("down"))

        printed.assert_not_called()
        assert messages == [Message("error", "Error: down", "Error")]

    def test_matches_the_rich_helper(self) -> None:
        from fastapi_fastkit.utils import main

        with capture_messages() as facade:
            output.handle_exception(KeyError("k"), None)
        with capture_messages() as original:
            main.handle_exception(KeyError("k"), None)

        assert facade == original

    def test_logs_the_exception(self) -> None:
        with patch("fastapi_fastkit.utils.output.debug_log") as logged:
            with capture_messages():
                output.handle_exception(ValueError("bad"), "Custom failure")

        logged.assert_called_once_with("Exception occurred: Custom failure", "error")


class TestProjectNameProblem:
    @pytest.mark.parametrize(
        "name,expected",
        [
            ("", "empty"),
            ("my project", "characters"),
            ("my.project", "characters"),
            ("a/b", "characters"),
            (" padded", "characters"),
            ("-", "characters"),
            ("1project", "digit"),
            ("class", "keyword"),
            ("None", "keyword"),
            ("my_project", None),
            ("my-project", None),
            ("Project2", None),
            ("café_api", None),
        ],
    )
    def test_codes(self, name: str, expected: Optional[str]) -> None:
        assert project_name_problem(name) == expected

    @pytest.mark.parametrize(
        "name,message",
        [
            ("", "Project name cannot be empty"),
            (
                "bad name",
                "Project name must contain only letters, numbers, hyphens, "
                "and underscores",
            ),
            ("9lives", "Project name cannot start with a number"),
            ("import", "Project name 'import' is a Python keyword"),
        ],
    )
    def test_validate_project_name_keeps_its_messages(
        self, name: str, message: str
    ) -> None:
        assert validate_project_name(name) == (False, message)

    def test_validate_project_name_accepts_valid_names(self) -> None:
        assert validate_project_name("good_name") == (True, None)


class TestReExports:
    @pytest.mark.parametrize(
        "name",
        [
            "EMAIL_REGEX",
            "project_name_problem",
            "sanitize_custom_packages",
            "validate_email_format",
            "validate_feature_compatibility",
            "validate_package_name",
            "validate_project_name",
        ],
    )
    def test_interactive_validators(self, name: str) -> None:
        from fastapi_fastkit.backend.interactive import validators
        from fastapi_fastkit.utils import validation

        assert getattr(validators, name) is getattr(validation, name)
        assert name in validators.__all__

    @pytest.mark.parametrize(
        "name",
        [
            "ENV_EXAMPLE_NAMES",
            "KNOWN_EXAMPLE_SECRETS",
            "MCP_DEMO_PASSWORDS",
            "NON_SECRET_ENV_NAMES",
        ],
    )
    def test_doctor_known(self, name: str) -> None:
        from fastapi_fastkit.backend.doctor import known as doctor_known
        from fastapi_fastkit.core import known

        assert getattr(doctor_known, name) is getattr(known, name)
        assert doctor_known.__all__ == known.__all__

    @pytest.mark.parametrize(
        "name",
        [
            "FASTKIT_DESCRIPTION_MARKER",
            "FASTKIT_TOOL_SECTION",
            "is_fastkit_project",
            "read_fastkit_metadata",
            "_pyproject_marks_fastkit",
            "_pyproject_text_marks_fastkit",
        ],
    )
    def test_utils_main_project_meta(self, name: str) -> None:
        from fastapi_fastkit.utils import main, project_meta

        assert getattr(main, name) is getattr(project_meta, name)

    def test_utils_main_email_regex(self) -> None:
        from fastapi_fastkit.utils import main

        assert main.REGEX == EMAIL_REGEX


class TestProjectMeta:
    def test_reads_the_tool_block(self, tmp_path: Path) -> None:
        from fastapi_fastkit.utils.project_meta import (
            is_fastkit_project,
            read_fastkit_metadata,
        )

        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "x"\n\n'
            '[tool.fastapi-fastkit]\nmanaged = true\napp_module = "main:app"\n',
            encoding="utf-8",
            newline="\n",
        )

        assert is_fastkit_project(str(tmp_path))
        assert read_fastkit_metadata(str(tmp_path)) == {
            "managed": True,
            "app_module": "main:app",
        }

    def test_malformed_pyproject_gives_empty_metadata(self, tmp_path: Path) -> None:
        from fastapi_fastkit.utils.project_meta import read_fastkit_metadata

        (tmp_path / "pyproject.toml").write_text(
            "[tool.fastapi-fastkit\n", encoding="utf-8", newline="\n"
        )

        assert read_fastkit_metadata(str(tmp_path)) == {}


class TestProjectMetaTextScans:
    """The text scans read through ``utils.textio``; line endings and bad
    bytes behave as before."""

    @pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
    def test_setup_py_marker_with_any_line_ending(
        self, tmp_path: Path, newline: str
    ) -> None:
        from fastapi_fastkit.utils.project_meta import is_fastkit_project

        text = newline.join(["from setuptools import setup", "# FastAPI-fastkit", ""])
        (tmp_path / "setup.py").write_bytes(text.encode("utf-8"))

        assert is_fastkit_project(str(tmp_path))

    def test_undecodable_setup_py_is_not_a_project(self, tmp_path: Path) -> None:
        from fastapi_fastkit.utils.project_meta import is_fastkit_project

        (tmp_path / "setup.py").write_bytes(b"\xff\xfe fastapi-fastkit")

        assert not is_fastkit_project(str(tmp_path))

    @pytest.mark.parametrize("newline", ["\n", "\r\n"])
    def test_malformed_pyproject_text_marker(
        self, tmp_path: Path, newline: str
    ) -> None:
        from fastapi_fastkit.utils.project_meta import is_fastkit_project

        text = newline.join(
            ["[project", "[tool.fastapi-fastkit]", "managed = true", ""]
        )
        (tmp_path / "pyproject.toml").write_bytes(text.encode("utf-8"))

        assert is_fastkit_project(str(tmp_path))

    def test_undecodable_malformed_pyproject(self, tmp_path: Path) -> None:
        from fastapi_fastkit.utils.project_meta import _pyproject_text_marks_fastkit

        path = tmp_path / "pyproject.toml"
        path.write_bytes(b"[tool.fastapi-fastkit\xff")

        assert not _pyproject_text_marks_fastkit(str(path))


def test_core_known_holds_the_example_secrets() -> None:
    from fastapi_fastkit.core import known

    assert isinstance(known.KNOWN_EXAMPLE_SECRETS, frozenset)
    assert "changethis" in known.KNOWN_EXAMPLE_SECRETS
