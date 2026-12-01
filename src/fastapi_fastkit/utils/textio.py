# --------------------------------------------------------------------------
# Text file I/O with explicit encodings and line endings.
#
# Python's text mode defaults to the locale encoding (cp1252, cp949, ...) and
# translates "\n" to os.linesep on write. On Windows both defaults corrupt
# generated projects: non-ASCII content fails to round-trip and shell
# scripts, Dockerfiles and pyproject.toml come out as CRLF. Every write of
# generated content goes through ``write_generated_text`` (UTF-8, LF), and
# every in-place rewrite of an existing file through the
# ``*_preserving_newlines`` pair, which keeps the file's own line endings.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from typing import Tuple, Union

PathLike = Union[str, "os.PathLike[str]"]

#: Line-ending mode returned for a file whose every newline is ``\r\n``.
CRLF = "\r\n"

#: Line-ending mode meaning "write the text exactly as given".
UNTRANSLATED = ""


def write_generated_text(path: PathLike, content: str) -> None:
    """
    Write content fastkit generated as UTF-8 with LF line endings on every OS.

    :param path: Destination file
    :param content: Text using ``\\n`` line endings
    """
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def read_text_preserving_newlines(path: PathLike) -> Tuple[str, str]:
    """
    Read a UTF-8 file for an in-place rewrite without losing its line endings.

    A file whose every newline is ``\\r\\n`` is returned with ``\\n`` line
    endings, so callers' line-oriented logic (regexes with ``$``, ``"\\n"``
    joins) works unchanged, together with the mode that restores ``\\r\\n``
    on write. Any other file (LF only, or mixed) is returned untranslated.

    :param path: File to read
    :return: ``(text, newline)``; pass ``newline`` to
        :func:`write_text_preserving_newlines`
    :raises OSError: If the file cannot be read
    :raises UnicodeDecodeError: If the file is not valid UTF-8
    """
    with open(path, "r", encoding="utf-8", newline="") as f:
        raw = f.read()

    crlf_count = raw.count(CRLF)
    if crlf_count and crlf_count == raw.count("\n"):
        return raw.replace(CRLF, "\n"), CRLF
    return raw, UNTRANSLATED


def write_text_preserving_newlines(path: PathLike, content: str, newline: str) -> None:
    """
    Write back text obtained from :func:`read_text_preserving_newlines`.

    Unchanged regions of the file keep their original bytes.

    :param path: File to write
    :param content: Text as returned by the read (possibly edited)
    :param newline: The ``newline`` value the read returned
    """
    with open(path, "w", encoding="utf-8", newline=newline) as f:
        f.write(content)


__all__ = [
    "CRLF",
    "UNTRANSLATED",
    "read_text_preserving_newlines",
    "write_generated_text",
    "write_text_preserving_newlines",
]
