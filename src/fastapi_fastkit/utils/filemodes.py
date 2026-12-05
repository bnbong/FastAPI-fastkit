# --------------------------------------------------------------------------
# Executable bits for generated files.
#
# Template files are copied by content only, so the mode a wheel or a
# checkout happened to carry never reaches a generated project. The files
# that must be executable are chosen by name here and marked explicitly.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import stat
from typing import Union

#: File name suffixes of generated files that get execute permission.
EXECUTABLE_SUFFIXES: tuple[str, ...] = (".sh",)


def is_executable_path(relpath: str) -> bool:
    """
    Return True when a generated file should be executable.

    :param relpath: Project-relative path, POSIX or native separators
    """
    name = relpath.replace("\\", "/").rsplit("/", 1)[-1]
    return name.endswith(EXECUTABLE_SUFFIXES)


def mark_executable(path: Union[str, "os.PathLike[str]"]) -> None:
    """
    Add execute permission wherever read permission is set.

    ``0o644`` becomes ``0o755`` and ``0o600`` becomes ``0o700``, so the
    umask the file was created with is respected. On Windows ``chmod`` only
    touches the read-only flag, which this leaves as it is.

    :param path: File to mark
    """
    mode = stat.S_IMODE(os.stat(path).st_mode)
    os.chmod(path, mode | ((mode & 0o444) >> 2))


__all__ = ["EXECUTABLE_SUFFIXES", "is_executable_path", "mark_executable"]
