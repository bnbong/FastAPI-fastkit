# --------------------------------------------------------------------------
# Message helpers for code that also runs without a terminal.
#
# Same signatures as the ``print_*`` helpers in ``fastapi_fastkit.utils.main``
# (minus the ``console`` argument). Each one hands its message to
# :func:`~fastapi_fastkit.utils.messages.emit` first; while generation
# captures messages it is recorded there and nothing else is imported.
# Otherwise the rich renderer in ``utils.main`` draws it, imported on first
# use, so importing this module never loads click or rich (the generation
# path and the browser build depend on that).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from typing import Optional

from fastapi_fastkit.utils.logging import debug_log
from fastapi_fastkit.utils.messages import emit


def print_info(message: str, title: str = "Info") -> None:
    """
    Show an info message, or record it while messages are captured.

    :param message: Info message to display
    :param title: Title for the info panel
    """
    if emit("info", message, title):
        return
    from fastapi_fastkit.utils import main

    main.print_info(message, title)


def print_success(message: str, title: str = "Success") -> None:
    """
    Show a success message, or record it while messages are captured.

    :param message: Success message to display
    :param title: Title for the success panel
    """
    if emit("success", message, title):
        return
    from fastapi_fastkit.utils import main

    main.print_success(message, title)


def print_warning(message: str, title: str = "Warning") -> None:
    """
    Show a warning message, or record it while messages are captured.

    :param message: Warning message to display
    :param title: Title for the warning panel
    """
    if emit("warning", message, title):
        return
    from fastapi_fastkit.utils import main

    main.print_warning(message, title)


def print_error(
    message: str, title: str = "Error", show_traceback: bool = False
) -> None:
    """
    Show an error message, or record it while messages are captured.

    :param message: Error message to display
    :param title: Title for the error panel
    :param show_traceback: Whether to show the stack trace in debug mode
    """
    if emit("error", message, title):
        return
    from fastapi_fastkit.utils import main

    main.print_error(message, title, show_traceback=show_traceback)


def handle_exception(e: Exception, message: Optional[str] = None) -> None:
    """
    Report an exception the way ``utils.main.handle_exception`` does.

    The message goes through :func:`print_error` (with the stack trace in
    debug mode), so a captured run records it instead of drawing a panel.

    :param e: The exception that occurred
    :param message: Optional custom error message
    """
    error_msg = message or f"Error: {str(e)}"

    # Log exception for debugging purposes (internal logging)
    debug_log(f"Exception occurred: {error_msg}", "error")

    print_error(error_msg, show_traceback=True)


__all__ = [
    "handle_exception",
    "print_error",
    "print_info",
    "print_success",
    "print_warning",
]
