# --------------------------------------------------------------------------
# Testcases of the message sink (print_* helpers captured as data).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from io import StringIO

import pytest
from rich.console import Console

from fastapi_fastkit.utils.main import (
    handle_exception,
    print_error,
    print_info,
    print_success,
    print_warning,
)
from fastapi_fastkit.utils.messages import (
    Message,
    capture_messages,
    emit,
    is_capturing,
)


def _console() -> Console:
    return Console(file=StringIO(), width=80)


def test_print_helpers_are_recorded_instead_of_printed() -> None:
    # given
    console = _console()

    # when
    with capture_messages() as messages:
        print_info("an info", console=console)
        print_success("done", title="Custom", console=console)
        print_warning("careful", console=console)
        print_error("broken", console=console)

    # then
    assert console.file.getvalue() == ""  # type: ignore[attr-defined]
    assert messages == [
        Message("info", "an info", "Info"),
        Message("success", "done", "Custom"),
        Message("warning", "careful", "Warning"),
        Message("error", "broken", "Error"),
    ]


def test_handle_exception_is_captured_through_print_error() -> None:
    with capture_messages() as messages:
        handle_exception(RuntimeError("x"), "Failed to do it")

    assert messages == [Message("error", "Failed to do it", "Error")]


def test_captures_nest_and_the_inner_one_wins() -> None:
    with capture_messages() as outer:
        print_info("outer 1")
        with capture_messages() as inner:
            print_info("inner")
        print_info("outer 2")

    assert [m.text for m in outer] == ["outer 1", "outer 2"]
    assert [m.text for m in inner] == ["inner"]


def test_outside_a_capture_the_console_is_used() -> None:
    # given
    console = _console()

    # when
    print_info("visible", console=console)

    # then
    assert "visible" in console.file.getvalue()  # type: ignore[attr-defined]
    assert emit("info", "nobody listens", "Info") is False
    assert is_capturing() is False


def test_capture_state_is_restored_after_an_exception() -> None:
    with pytest.raises(RuntimeError):
        with capture_messages():
            assert is_capturing() is True
            raise RuntimeError("boom")

    assert is_capturing() is False


def test_unknown_level_is_rejected() -> None:
    with capture_messages():
        with pytest.raises(ValueError, match="Unknown message level"):
            emit("debug", "text", "Title")
