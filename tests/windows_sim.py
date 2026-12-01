# --------------------------------------------------------------------------
# Simulation of Windows text-mode defaults for tests running on any OS.
#
# On Windows, ``open(path, "w")`` without ``newline=`` translates every
# "\n" to "\r\n". CPython fixes that default at build time, so POSIX runs can
# not see it. ``windows_newline_default`` swaps ``open`` for a wrapper that
# applies the same translation whenever the caller left ``newline`` unset,
# which makes a forgotten ``newline="\n"`` visible as CRLF bytes on disk.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import io
from contextlib import contextmanager
from typing import Any, Iterator
from unittest.mock import patch

_real_open = io.open


def _windows_default_open(
    file: Any,
    mode: str = "r",
    buffering: int = -1,
    encoding: Any = None,
    errors: Any = None,
    newline: Any = None,
    closefd: bool = True,
    opener: Any = None,
) -> Any:
    if "b" not in mode and newline is None and any(flag in mode for flag in "wax+"):
        newline = "\r\n"
    return _real_open(file, mode, buffering, encoding, errors, newline, closefd, opener)


@contextmanager
def windows_newline_default() -> Iterator[None]:
    """Make text-mode writes without ``newline=`` emit CRLF, as on Windows.

    Both ``builtins.open`` and ``io.open`` are patched: ``pathlib.Path``
    (``write_text``/``open``) goes through ``io.open``.
    """
    with (
        patch("builtins.open", _windows_default_open),
        patch("io.open", _windows_default_open),
    ):
        yield


def crlf_files(root: Any) -> list:
    """Project-relative paths of files under ``root`` containing ``\\r\\n``."""
    from pathlib import Path

    base = Path(root)
    return sorted(
        str(path.relative_to(base))
        for path in base.rglob("*")
        if path.is_file()
        and ".git" not in path.relative_to(base).parts
        and b"\r\n" in path.read_bytes()
    )
