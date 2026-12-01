# --------------------------------------------------------------------------
# Operating-system differences in one place.
#
# Virtual environment layouts (``bin/python`` vs ``Scripts\python.exe``),
# console encodings that cannot print emoji, read-only files that stop
# ``shutil.rmtree`` on Windows, ``.cmd`` shims that CreateProcess cannot
# find, and a ``sys.stdin`` that may be ``None`` used to be handled (or not)
# separately in every module that ran into them. Callers use these helpers
# instead, and tests patch :func:`is_windows` rather than ``os.name``.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import codecs
import os
import shutil
import stat
import sys
from typing import Any, Callable, List, Sequence, Union

PathLike = Union[str, "os.PathLike[str]"]

#: Extensions of Windows launchers that ``CreateProcess`` does not try on its
#: own when it is given a bare command name.
_WINDOWS_SHIM_EXTENSIONS = (".cmd", ".bat")


def is_windows() -> bool:
    """Return True when running on Windows."""
    return os.name == "nt"


# ----------------------------------------------------------------
# Virtual environments
# ----------------------------------------------------------------


def venv_bin_dir(venv: PathLike) -> str:
    """Directory holding a virtual environment's executables."""
    return os.path.join(os.fspath(venv), "Scripts" if is_windows() else "bin")


def venv_executable(venv: PathLike, name: str) -> str:
    """
    Path to an executable inside a virtual environment.

    :param venv: Virtual environment directory
    :param name: Executable name without extension (``pip``, ``uvicorn``)
    :return: ``<venv>/bin/<name>`` or ``<venv>\\Scripts\\<name>.exe``
    """
    if is_windows() and not os.path.splitext(name)[1]:
        name = f"{name}.exe"
    return os.path.join(venv_bin_dir(venv), name)


def venv_python(venv: PathLike) -> str:
    """Path to a virtual environment's Python interpreter."""
    return venv_executable(venv, "python")


# ----------------------------------------------------------------
# Executables
# ----------------------------------------------------------------


def resolve_executable(name: str) -> str:
    """
    Return a form of ``name`` that ``subprocess`` can start on this OS.

    On Windows, tools installed as ``.cmd`` / ``.bat`` shims (npm-style
    launchers, some pipx / scoop setups) are not found when only the bare
    name is passed, so those are replaced with their full path. Everything
    else, including every POSIX lookup and ordinary ``.exe`` files, is left
    as the bare name so that ``PATH`` resolution and the command lines shown
    to users stay unchanged.

    :param name: Command name such as ``uv`` or ``poetry``
    :return: The full path of a Windows shim, otherwise ``name`` itself
    """
    if not is_windows() or os.path.dirname(name):
        return name
    found = shutil.which(name)
    if found and os.path.splitext(found)[1].lower() in _WINDOWS_SHIM_EXTENSIONS:
        return found
    return name


def resolve_command(command: Sequence[str]) -> List[str]:
    """Return ``command`` with its program name passed through
    :func:`resolve_executable`."""
    resolved = list(command)
    if resolved:
        resolved[0] = resolve_executable(resolved[0])
    return resolved


# ----------------------------------------------------------------
# Console streams
# ----------------------------------------------------------------


def _is_utf8(encoding: Any) -> bool:
    if not isinstance(encoding, str) or not encoding:
        return False
    try:
        return codecs.lookup(encoding).name == "utf-8"
    except LookupError:
        return False


def configure_stdio() -> None:
    """
    Keep console output from crashing on encodings that lack emoji.

    A Windows console code page (cp1252, cp949, ...) or a redirected stream
    using one raises ``UnicodeEncodeError`` on the first emoji the CLI
    prints. Such streams are switched to ``errors="replace"``, so the
    character degrades to ``?`` instead. UTF-8 streams, and streams that
    cannot be reconfigured (test runners, ``None`` under ``pythonw``), are
    left alone. Safe to call more than once.
    """
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name, None)
        if stream is None or _is_utf8(getattr(stream, "encoding", None)):
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(errors="replace")
        except (AttributeError, OSError, ValueError, TypeError):
            continue


def _windows_console_attached(stream: Any) -> bool:
    """
    Whether ``stream`` is a real Windows console.

    ``NUL`` reports ``isatty() == True`` on Windows, but it is a character
    device, not a console, so ``GetConsoleMode`` fails on it. This is only
    exercised on Windows; any failure to ask keeps the ``isatty()`` verdict.
    """
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        import msvcrt

        handle = msvcrt.get_osfhandle(stream.fileno())
        mode = ctypes.c_ulong()
        return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))
    except Exception:
        return True


def stdin_is_interactive() -> bool:
    """
    Whether a human can answer a prompt on stdin.

    False when ``sys.stdin`` is ``None`` (``pythonw``, some service
    runners), closed, redirected from a file or pipe, or ``NUL`` on Windows.
    """
    stream = sys.stdin
    if stream is None:
        return False
    try:
        if not stream.isatty():
            return False
    except (AttributeError, OSError, ValueError):
        return False
    if is_windows():
        return _windows_console_attached(stream)
    return True


# ----------------------------------------------------------------
# Filesystem
# ----------------------------------------------------------------


def _is_within(path: str, root: str) -> bool:
    """Whether absolute ``path`` is ``root`` or lies below it."""
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:  # different drives on Windows
        return False


def _add_owner_permissions(path: str) -> None:
    """Give the owner read, write and search permission on ``path``."""
    os.chmod(path, stat.S_IMODE(os.lstat(path).st_mode) | stat.S_IRWXU)


def _make_removable(path: str, root: str) -> None:
    """Change the least that lets ``path`` be removed on a retry.

    Permissions are only ever changed inside ``root``, and never through an
    entry that may be shared with a file outside it.

    * POSIX: unlinking or ``rmdir``-ing an entry needs write and search
      permission on its parent directory; the entry's own mode is
      irrelevant. Only the parent is touched, never the entry: a hard link
      shares its inode (and so its mode) with a file outside the tree, and
      chmod-ing it would widen that file's permissions.
    * Windows: the parent's attributes do not matter; a file with the
      read-only attribute (git's ``.git/objects``) cannot be deleted. Only
      the write bit is added, and not on a hard-linked file, whose
      attribute is shared with its other links.
    """
    if is_windows():
        if os.path.islink(path) or not _is_within(os.path.abspath(path), root):
            return
        st = os.lstat(path)
        if st.st_nlink > 1 and not stat.S_ISDIR(st.st_mode):
            return
        os.chmod(path, stat.S_IMODE(st.st_mode) | stat.S_IWRITE)
        return

    parent = os.path.dirname(os.path.abspath(path))
    if _is_within(parent, root):
        _add_owner_permissions(parent)


def _rmtree_onexc(
    root: str, ignore_errors: bool
) -> Callable[[Any, str, BaseException], None]:
    """Build the ``onexc`` handler used by :func:`rmtree_force`.

    Permissions are only ever changed inside ``root``, the tree being
    removed: never on its parent directory or anything outside it.
    """

    def handler(func: Any, path: str, exc: BaseException) -> None:
        if isinstance(exc, FileNotFoundError):
            # Already gone (removed concurrently): nothing left to do.
            return
        # Only a failed removal is retried. ``rmtree`` also reports errors
        # from ``lstat`` / ``open`` / ``scandir`` (and refuses a symlink
        # root through ``os.path.islink``); calling those again would
        # "succeed" without deleting anything and hide the error.
        if isinstance(exc, PermissionError) and func in (
            os.unlink,
            os.remove,
            os.rmdir,
        ):
            try:
                _make_removable(path, root)
                func(path)
                return
            except OSError:
                pass
        if ignore_errors:
            return
        raise exc

    return handler


def rmtree_force(path: PathLike, ignore_errors: bool = False) -> None:
    """
    ``shutil.rmtree`` that also removes read-only files.

    Git marks the files under ``.git/objects`` read-only, and on Windows
    plain ``rmtree`` fails on them with ``PermissionError``. The handler makes
    the entry removable (see :func:`_make_removable`) and retries once.

    :param path: Directory to remove
    :param ignore_errors: Swallow failures (missing path, entries that stay
        undeletable) like ``shutil.rmtree(ignore_errors=True)``
    """
    # ``onexc`` replaced ``onerror`` in Python 3.12, the oldest supported
    # version (``requires-python = ">=3.12"``).
    root = os.path.abspath(os.fspath(path))
    shutil.rmtree(path, onexc=_rmtree_onexc(root, ignore_errors))


__all__ = [
    "configure_stdio",
    "is_windows",
    "resolve_command",
    "resolve_executable",
    "rmtree_force",
    "stdin_is_interactive",
    "venv_bin_dir",
    "venv_executable",
    "venv_python",
]
