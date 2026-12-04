# --------------------------------------------------------------------------
# The Module defines custom console logging operations.
#
# Will be added later versions of FastAPI-fastkit,
#   when log collection is implemented.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import logging
import os
import re
import sys
from datetime import datetime
from functools import lru_cache
from typing import Dict, Optional

from fastapi_fastkit.core.settings import FastkitConfig


class DebugFileHandler(logging.Handler):
    """Custom logging handler for debug mode that captures all output."""

    def __init__(self, log_file_path: str):
        super().__init__()
        self.log_file_path = log_file_path
        # Ensure log directory exists
        os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            # Plain text, like the copied stdout / stderr: a message can carry
            # a tool's output with colour codes or carriage returns. A
            # carriage return becomes a line break here, so the record's
            # level and message before it are kept.
            log_entry = (
                _ESCAPE_SEQUENCE.sub("", self.format(record))
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )
            with open(self.log_file_path, "a", encoding="utf-8") as f:
                f.write(f"{log_entry}\n")
        except (OSError, PermissionError, UnicodeError) as e:
            # More specific exception handling
            self.handleError(record)
            # Optionally log the error to stderr if it's critical
            print(f"Logging error: {e}", file=sys.stderr)


#: Terminal escape sequences: CSI (colours, cursor moves, erase), OSC
#: (hyperlinks, titles) and the remaining two-byte ESC sequences.
_ESCAPE_SEQUENCE = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]"  # CSI
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC, ended by BEL or ST
    r"|\x1b[@-Z\\-_]"  # other ESC sequences
)


#: An escape sequence cut off at the end of a write (its rest comes next).
_INCOMPLETE_ESCAPE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*|\][^\x07\x1b]*\x1b?)?$")

#: Text a tee keeps waiting for its newline before it is written anyway.
_MAX_PENDING = 64 * 1024


def plain_log_text(text: str) -> str:
    """
    Terminal output as plain text for the debug log file.

    Escape sequences are removed, and of a line a carriage return rewrote
    (a spinner frame, a progress bar) only the last version is kept.

    :param text: What was written to stdout / stderr
    :return: The text without escape sequences or carriage returns
    """
    text = _ESCAPE_SEQUENCE.sub("", text)
    lines = text.split("\n")
    return "\n".join(line.rstrip("\r").rsplit("\r", 1)[-1] for line in lines)


class DebugOutputCapture:
    """Captures stdout and stderr to log file in debug mode."""

    def __init__(self, log_file_path: str):
        self.log_file_path = log_file_path
        self.original_stdout = sys.stdout
        self.original_stderr = sys.stderr

    def __enter__(self) -> "DebugOutputCapture":
        # Create a custom writer that writes to both original output and log file
        class TeeWriter:
            """Writes through to the stream; logs complete lines as plain text.

            Text is logged line by line, so an escape sequence split across
            two writes is cleaned as a whole and of a line that carriage
            returns rewrite (a spinner) only the last version is kept. The
            unfinished line waits until its newline, :meth:`flush_log` or
            :data:`_MAX_PENDING` characters.
            """

            def __init__(
                self, original: object, log_file: str, stream_type: str
            ) -> None:
                self.original = original
                self.log_file = log_file
                self.stream_type = stream_type
                self.pending = ""

            def write(self, text: str) -> None:
                # Write to original stream
                if hasattr(self.original, "write") and hasattr(self.original, "flush"):
                    try:
                        self.original.write(text)
                        self.original.flush()
                    except (OSError, UnicodeError):
                        pass  # Fail silently for original stream errors

                pending = self.pending + text
                end = pending.rfind("\n") + 1
                complete, rest = pending[:end], pending[end:]
                # Of the unfinished line only the version after its last
                # carriage return can still be logged; a trailing "\r" is
                # kept, it may be the first half of "\r\n".
                cut = rest.rfind("\r", 0, len(rest) - 1)
                if cut != -1:
                    rest = rest[cut + 1 :]
                if len(rest) > _MAX_PENDING:
                    complete, rest = complete + rest, ""
                self.pending = rest
                self._log(complete)

            def flush_log(self) -> None:
                """Log the unfinished line, without a cut-off escape sequence."""
                rest, self.pending = self.pending, ""
                self._log(_INCOMPLETE_ESCAPE.sub("", rest))

            def _log(self, text: str) -> None:
                # Log file entries have a timestamp and the stream type, as
                # plain text: no colour codes, no spinner frames.
                text = plain_log_text(text)
                if not text.strip():  # Only log non-empty lines
                    return
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                try:
                    with open(self.log_file, "a", encoding="utf-8") as f:
                        f.write(f"[{timestamp}] [{self.stream_type}] {text}")
                        if not text.endswith("\n"):
                            f.write("\n")
                except (OSError, PermissionError, UnicodeError):
                    pass  # Fail silently if logging fails

            def flush(self) -> None:
                if hasattr(self.original, "flush"):
                    try:
                        self.original.flush()
                    except (OSError, UnicodeError):
                        pass  # Fail silently

        self._tees = (
            TeeWriter(self.original_stdout, self.log_file_path, "STDOUT"),
            TeeWriter(self.original_stderr, self.log_file_path, "STDERR"),
        )
        sys.stdout, sys.stderr = self._tees
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        # The tees themselves: sys.stdout may have been swapped since.
        for tee in getattr(self, "_tees", ()):
            tee.flush_log()
        sys.stdout = self.original_stdout
        sys.stderr = self.original_stderr


_logger_cache: Dict[str, logging.Logger] = {}


def setup_logging(
    settings: FastkitConfig, terminal_width: Optional[int] = None
) -> Optional[DebugOutputCapture]:
    """
    Setup logging for fastapi-fastkit.

    :param settings: FastkitConfig instance
    :param terminal_width: Optional terminal width for Rich console
    :return: DebugOutputCapture instance if debug mode is enabled, None otherwise
    """
    # Imported here: the generation path imports this module and must not
    # load rich.
    from rich.console import Console
    from rich.logging import RichHandler

    logger = logging.getLogger("fastapi-fastkit")
    console = Console(width=terminal_width) if terminal_width else None
    formatter = logging.Formatter("%(message)s")

    rich_handler = RichHandler(
        show_time=False,
        rich_tracebacks=True,
        # Never show locals: a frame's variables can hold the environment
        # (tokens, passwords) or other secrets, also under --debug.
        tracebacks_show_locals=False,
        markup=True,
        show_path=False,
        console=console,
    )
    rich_handler.setFormatter(formatter)

    logger.setLevel(settings.LOGGING_LEVEL)
    logger.propagate = False

    # Clear existing handlers to avoid duplicates
    logger.handlers.clear()
    logger.addHandler(rich_handler)

    # If debug mode is enabled, add file logging
    debug_capture = None
    if settings.DEBUG_MODE:
        file_handler = DebugFileHandler(settings.LOG_FILE_PATH)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        )
        logger.addHandler(file_handler)

        # Create debug capture for stdout/stderr
        debug_capture = DebugOutputCapture(settings.LOG_FILE_PATH)

    return debug_capture


@lru_cache(maxsize=128)
def get_logger(name: str = "fastapi-fastkit") -> logging.Logger:
    """
    Get a logger instance with caching for better performance.

    :param name: Logger name
    :return: Logger instance
    """
    # Double-check with cache dictionary for additional caching layer
    if name not in _logger_cache:
        _logger_cache[name] = logging.getLogger(name)
    return _logger_cache[name]


def debug_log(
    message: str, level: str = "info", logger_name: str = "fastapi-fastkit"
) -> None:
    """
    Centralized debug logging function to reduce code duplication.

    :param message: Message to log
    :param level: Log level (info, warning, error, debug)
    :param logger_name: Logger name to use
    """
    from fastapi_fastkit.core.settings import settings

    if settings.DEBUG_MODE:
        logger = get_logger(logger_name)
        log_method = getattr(logger, level.lower(), logger.info)
        log_method(message)


def clear_logger_cache() -> None:
    """Clear the logger cache (useful for testing)."""
    global _logger_cache
    _logger_cache.clear()
    # Also clear LRU cache
    get_logger.cache_clear()
