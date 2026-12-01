# --------------------------------------------------------------------------
# Testcases for the OS-difference helpers in ``fastapi_fastkit.utils.platform``.
#
# Windows behaviour is simulated by patching ``platform.is_windows``; ``os.name``
# is never patched globally (Python 3.12's ``pathlib`` would then try to build
# ``WindowsPath`` objects on POSIX).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import io
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any, Iterator
from unittest.mock import MagicMock, patch

import pytest

from fastapi_fastkit.utils import platform

WINDOWS = "fastapi_fastkit.utils.platform.is_windows"


@pytest.fixture
def as_windows() -> Iterator[None]:
    with patch(WINDOWS, return_value=True):
        yield


@pytest.fixture
def as_posix() -> Iterator[None]:
    with patch(WINDOWS, return_value=False):
        yield


class TestVenvPaths:
    @pytest.mark.parametrize(
        ("windows", "expected"),
        [
            (True, os.path.join("proj", ".venv", "Scripts", "python.exe")),
            (False, os.path.join("proj", ".venv", "bin", "python")),
        ],
    )
    def test_venv_python(self, windows: bool, expected: str) -> None:
        with patch(WINDOWS, return_value=windows):
            assert platform.venv_python(os.path.join("proj", ".venv")) == expected

    @pytest.mark.parametrize(
        ("windows", "expected"),
        [
            (True, os.path.join("v", "Scripts", "pip.exe")),
            (False, os.path.join("v", "bin", "pip")),
        ],
    )
    def test_venv_executable(self, windows: bool, expected: str) -> None:
        with patch(WINDOWS, return_value=windows):
            assert platform.venv_executable("v", "pip") == expected

    def test_venv_executable_keeps_an_explicit_extension(
        self, as_windows: None
    ) -> None:
        assert platform.venv_executable("v", "activate.bat") == os.path.join(
            "v", "Scripts", "activate.bat"
        )

    def test_accepts_path_objects(self, as_posix: None) -> None:
        assert platform.venv_bin_dir(Path("v")) == os.path.join("v", "bin")

    def test_real_layout_matches_this_interpreter(self) -> None:
        # The running test venv itself must follow the layout the helper
        # predicts for this OS.
        if sys.prefix == sys.base_prefix:
            pytest.skip("tests are not running inside a virtual environment")
        assert os.path.exists(platform.venv_python(sys.prefix))


class TestResolveExecutable:
    def test_posix_never_resolves(self, as_posix: None) -> None:
        with patch.object(platform.shutil, "which") as which:
            assert platform.resolve_executable("uv") == "uv"
        which.assert_not_called()

    def test_windows_cmd_shim_is_resolved_to_its_path(self, as_windows: None) -> None:
        shim = r"C:\Users\me\AppData\Roaming\npm\pdm.CMD"
        with patch.object(platform.shutil, "which", return_value=shim):
            assert platform.resolve_executable("pdm") == shim

    def test_windows_exe_keeps_the_bare_name(self, as_windows: None) -> None:
        with patch.object(platform.shutil, "which", return_value=r"C:\tools\uv.exe"):
            assert platform.resolve_executable("uv") == "uv"

    def test_windows_missing_tool_keeps_the_bare_name(self, as_windows: None) -> None:
        with patch.object(platform.shutil, "which", return_value=None):
            assert platform.resolve_executable("poetry") == "poetry"

    def test_paths_are_not_looked_up(self, as_windows: None) -> None:
        explicit = os.path.join("tools", "uv")
        with patch.object(platform.shutil, "which") as which:
            assert platform.resolve_executable(explicit) == explicit
        which.assert_not_called()

    def test_resolve_command_only_touches_the_program(self, as_windows: None) -> None:
        with patch.object(platform.shutil, "which", return_value=r"C:\s\pdm.bat"):
            assert platform.resolve_command(["pdm", "install"]) == [
                r"C:\s\pdm.bat",
                "install",
            ]
        assert platform.resolve_command([]) == []


class TestStdinIsInteractive:
    def test_none_stdin(self) -> None:
        with patch.object(platform.sys, "stdin", None):
            assert platform.stdin_is_interactive() is False

    def test_non_tty(self) -> None:
        with patch.object(platform.sys, "stdin", io.StringIO("")):
            assert platform.stdin_is_interactive() is False

    def test_closed_stream(self) -> None:
        stream = io.StringIO("")
        stream.close()
        with patch.object(platform.sys, "stdin", stream):
            assert platform.stdin_is_interactive() is False

    def test_tty_on_posix(self, as_posix: None) -> None:
        stream = MagicMock()
        stream.isatty.return_value = True
        with patch.object(platform.sys, "stdin", stream):
            assert platform.stdin_is_interactive() is True

    def test_windows_asks_the_console_check(self, as_windows: None) -> None:
        stream = MagicMock()
        stream.isatty.return_value = True
        with (
            patch.object(platform.sys, "stdin", stream),
            patch.object(
                platform, "_windows_console_attached", return_value=False
            ) as attached,
        ):
            assert platform.stdin_is_interactive() is False
        attached.assert_called_once_with(stream)

    @pytest.mark.skipif(sys.platform == "win32", reason="POSIX-only fallback")
    def test_console_check_falls_back_to_isatty_off_windows(self) -> None:
        assert platform._windows_console_attached(MagicMock()) is True


def _fake_win32_console(console_mode: int) -> "dict[str, Any]":
    """Stand-ins for the ``ctypes`` / ``msvcrt`` pieces the console check uses."""
    kernel32 = MagicMock()
    kernel32.GetConsoleMode.return_value = console_mode
    ctypes = MagicMock()
    ctypes.windll.kernel32 = kernel32
    msvcrt = MagicMock()
    msvcrt.get_osfhandle.return_value = 1234
    return {"ctypes": ctypes, "msvcrt": msvcrt}


class TestWindowsConsoleAttached:
    """The Win32 branch, driven through fake ``ctypes`` / ``msvcrt`` modules."""

    @pytest.mark.parametrize(("console_mode", "expected"), [(1, True), (0, False)])
    def test_console_mode_decides(self, console_mode: int, expected: bool) -> None:
        # given: GetConsoleMode succeeds on a console and fails on ``NUL``
        modules = _fake_win32_console(console_mode)
        stream = MagicMock()
        stream.fileno.return_value = 0

        # when
        with (
            patch.object(platform.sys, "platform", "win32"),
            patch.dict(sys.modules, modules),
        ):
            attached = platform._windows_console_attached(stream)

        # then: the OS handle of stdin's descriptor was asked
        assert attached is expected
        modules["msvcrt"].get_osfhandle.assert_called_once_with(0)
        kernel32 = modules["ctypes"].windll.kernel32
        assert kernel32.GetConsoleMode.call_args.args[0] == 1234

    def test_failure_to_ask_keeps_the_isatty_verdict(self) -> None:
        # given: a stream without a usable descriptor
        modules = _fake_win32_console(0)
        stream = MagicMock()
        stream.fileno.side_effect = io.UnsupportedOperation("fileno")

        # when
        with (
            patch.object(platform.sys, "platform", "win32"),
            patch.dict(sys.modules, modules),
        ):
            attached = platform._windows_console_attached(stream)

        # then
        assert attached is True
        modules["ctypes"].windll.kernel32.GetConsoleMode.assert_not_called()


def _wrapper(encoding: str) -> "tuple[io.BytesIO, io.TextIOWrapper]":
    raw = io.BytesIO()
    return raw, io.TextIOWrapper(raw, encoding=encoding, errors="strict")


class TestConfigureStdio:
    def test_legacy_code_page_degrades_emoji_instead_of_raising(self) -> None:
        raw, stream = _wrapper("cp1252")
        with patch.object(platform.sys, "stdout", stream):
            platform.configure_stdio()
            stream.write("\u274c done")
            stream.flush()
        assert stream.errors == "replace"
        assert raw.getvalue() == b"? done"

    def test_utf8_stream_is_left_alone(self) -> None:
        _raw, stream = _wrapper("utf-8")
        with patch.object(platform.sys, "stdout", stream):
            platform.configure_stdio()
        assert stream.errors == "strict"

    def test_missing_and_odd_streams_are_ignored(self) -> None:
        # given: no stdout at all (pythonw), and a legacy-encoded stderr that
        # cannot be reconfigured (a test runner's capture object)
        odd = MagicMock(spec=["write", "encoding"])
        odd.encoding = "cp949"

        # when
        with (
            patch.object(platform.sys, "stdout", None),
            patch.object(platform.sys, "stderr", odd),
        ):
            platform.configure_stdio()

            # then: nothing raised, and neither stream was replaced
            assert platform.sys.stdout is None
            assert platform.sys.stderr is odd
        # ...nor altered: no reconfigure attribute appeared, the encoding is
        # untouched and nothing was written to it
        assert not hasattr(odd, "reconfigure")
        assert odd.encoding == "cp949"
        odd.write.assert_not_called()
        assert odd.method_calls == []

    @pytest.mark.parametrize("encoding", [None, "", "no-such-codec"])
    def test_unknown_encoding_is_treated_as_not_utf8(
        self, encoding: "str | None"
    ) -> None:
        # given: a stream whose encoding is missing or unknown to ``codecs``
        stream = MagicMock()
        stream.encoding = encoding

        # when
        with patch.object(platform.sys, "stdout", stream):
            platform.configure_stdio()

        # then: it is made safe like any other non-UTF-8 stream
        stream.reconfigure.assert_called_once_with(errors="replace")

    @pytest.mark.parametrize("encoding", ["utf-8", "UTF8", "utf_8"])
    def test_utf8_aliases_are_recognised(self, encoding: str) -> None:
        stream = MagicMock()
        stream.encoding = encoding
        with patch.object(platform.sys, "stdout", stream):
            platform.configure_stdio()
        stream.reconfigure.assert_not_called()

    def test_reconfigure_failure_is_swallowed(self) -> None:
        stream = MagicMock()
        stream.encoding = "ascii"
        stream.reconfigure.side_effect = ValueError("detached")
        with patch.object(platform.sys, "stderr", stream):
            platform.configure_stdio()
        stream.reconfigure.assert_called_once_with(errors="replace")


def _make_read_only_tree(root: Path) -> Path:
    """A tree shaped like ``.git/objects``: read-only files in a subdir."""
    objects = root / ".git" / "objects" / "ab"
    objects.mkdir(parents=True)
    blob = objects / "cdef"
    blob.write_bytes(b"blob")
    os.chmod(blob, stat.S_IREAD)
    return blob


def _hard_link_or_skip(source: Path, link: Path) -> None:
    try:
        os.link(source, link)
    except (OSError, AttributeError, NotImplementedError):
        pytest.skip("hard links are not available on this file system")


class TestRmtreeForce:
    def test_removes_read_only_files(self, tmp_path: Path) -> None:
        # given
        target = tmp_path / "proj"
        _make_read_only_tree(target)

        # when
        platform.rmtree_force(target)

        # then
        assert not target.exists()

    @pytest.mark.skipif(os.name == "nt", reason="POSIX directory permissions")
    def test_removes_entries_of_a_read_only_directory(self, tmp_path: Path) -> None:
        # given
        target = tmp_path / "proj"
        locked = target / "locked"
        locked.mkdir(parents=True)
        (locked / "file").write_text("x")
        os.chmod(locked, stat.S_IREAD | stat.S_IEXEC)

        # when
        platform.rmtree_force(target)

        # then
        assert not target.exists()

    @pytest.mark.skipif(os.name == "nt", reason="POSIX directory permissions")
    def test_never_changes_permissions_outside_the_tree(self, tmp_path: Path) -> None:
        # given
        parent_mode = stat.S_IMODE(os.stat(tmp_path).st_mode)
        target = tmp_path / "proj"
        _make_read_only_tree(target)

        # when
        platform.rmtree_force(target)

        # then
        assert stat.S_IMODE(os.stat(tmp_path).st_mode) == parent_mode

    def test_missing_path_raises_unless_ignored(self, tmp_path: Path) -> None:
        missing = tmp_path / "nope"
        platform.rmtree_force(missing, ignore_errors=True)
        with pytest.raises(FileNotFoundError):
            shutil.rmtree(missing)  # reference behaviour
        # A vanished entry is not an error for rmtree_force either.
        platform.rmtree_force(missing)

    def test_unrecoverable_error_propagates(self, tmp_path: Path) -> None:
        # given
        target = tmp_path / "proj"
        target.mkdir()
        (target / "f").write_text("x")

        def always_fail(path: Any, *args: Any, **kwargs: Any) -> None:
            raise PermissionError(13, "in use", str(path))

        # when / then: the retry fails too, so the original error surfaces
        with patch.object(platform.os, "unlink", side_effect=always_fail):
            with pytest.raises(PermissionError):
                platform.rmtree_force(target)
            platform.rmtree_force(target, ignore_errors=True)

    def test_handler_makes_entry_writable_and_retries(self, tmp_path: Path) -> None:
        # given
        blob = _make_read_only_tree(tmp_path / "proj")
        handler = platform._rmtree_onexc(str(tmp_path / "proj"), False)

        # when
        handler(os.unlink, str(blob), PermissionError(13, "denied"))

        # then: made writable, then removed by the retry
        assert not blob.exists()

    def test_handler_does_not_retry_non_removal_calls(self, tmp_path: Path) -> None:
        # ``rmtree`` reports a failed scandir/open with the same handler;
        # repeating that call would succeed without deleting anything.
        handler = platform._rmtree_onexc(str(tmp_path), False)
        error = PermissionError(13, "denied")
        with patch.object(platform.os, "chmod") as chmod:
            with pytest.raises(PermissionError) as raised:
                handler(os.scandir, str(tmp_path), error)
        assert raised.value is error
        chmod.assert_not_called()

    def test_handler_does_not_retry_non_permission_errors(self, tmp_path: Path) -> None:
        handler = platform._rmtree_onexc(str(tmp_path), False)
        error = OSError(39, "not empty")
        with patch.object(platform.os, "rmdir") as rmdir:
            with pytest.raises(OSError) as raised:
                handler(rmdir, str(tmp_path), error)
            rmdir.assert_not_called()
        assert raised.value is error

    @pytest.mark.skipif(os.name == "nt", reason="POSIX directory permissions")
    def test_hard_link_never_widens_a_file_outside_the_tree(
        self, tmp_path: Path
    ) -> None:
        # given: a private file outside the tree, hard-linked into a
        # read-only directory inside it (same inode, so same mode)
        outside = tmp_path / "outside"
        outside.mkdir()
        secret = outside / "secret"
        secret.write_text("s")
        os.chmod(secret, stat.S_IRUSR)
        target = tmp_path / "tree"
        sub = target / "sub"
        sub.mkdir(parents=True)
        _hard_link_or_skip(secret, sub / "secret")
        os.chmod(sub, stat.S_IRUSR | stat.S_IXUSR)

        # when
        platform.rmtree_force(target)

        # then: the tree is gone and the outside file kept its 0400 mode
        assert not target.exists()
        assert secret.read_text() == "s"
        assert stat.S_IMODE(os.stat(secret).st_mode) == stat.S_IRUSR

    @pytest.mark.skipif(
        os.name == "nt",
        reason="POSIX unlink semantics: Windows cannot delete a read-only file "
        "by making only its parent writable",
    )
    def test_posix_handler_only_touches_the_parent(
        self, tmp_path: Path, as_posix: None
    ) -> None:
        # given
        blob = _make_read_only_tree(tmp_path / "proj")
        handler = platform._rmtree_onexc(str(tmp_path / "proj"), False)
        real_chmod = os.chmod

        # when
        with patch.object(platform.os, "chmod", side_effect=real_chmod) as chmod:
            handler(os.unlink, str(blob), PermissionError(13, "denied"))

        # then
        assert not blob.exists()
        assert [Path(c.args[0]) for c in chmod.call_args_list] == [blob.parent]

    def test_windows_handler_adds_only_the_write_bit(
        self, tmp_path: Path, as_windows: None
    ) -> None:
        # given
        blob = _make_read_only_tree(tmp_path / "proj")
        handler = platform._rmtree_onexc(str(tmp_path / "proj"), False)
        real_chmod = os.chmod
        expected_mode = stat.S_IMODE(os.lstat(blob).st_mode) | stat.S_IWRITE

        # when
        with patch.object(platform.os, "chmod", side_effect=real_chmod) as chmod:
            handler(os.unlink, str(blob), PermissionError(13, "denied"))

        # then: the entry itself got S_IWRITE (no other bits), then went away
        assert not blob.exists()
        chmod.assert_called_once_with(str(blob), expected_mode)

    def test_windows_handler_skips_hard_linked_files(
        self, tmp_path: Path, as_windows: None
    ) -> None:
        # given: a read-only file also linked from outside the tree
        outside = tmp_path / "outside"
        outside.mkdir()
        secret = outside / "secret"
        secret.write_text("s")
        os.chmod(secret, stat.S_IREAD)
        target = tmp_path / "tree"
        target.mkdir()
        linked = target / "secret"
        _hard_link_or_skip(secret, linked)
        handler = platform._rmtree_onexc(str(target), False)
        error = PermissionError(13, "denied")

        # when: the read-only attribute is shared, so it is left alone and
        # the original error surfaces
        with (
            patch.object(platform.os, "chmod") as chmod,
            patch.object(platform.os, "unlink", side_effect=error) as unlink,
        ):
            with pytest.raises(PermissionError) as raised:
                handler(unlink, str(linked), error)

        # then
        assert raised.value is error
        chmod.assert_not_called()
        assert not os.stat(secret).st_mode & stat.S_IWRITE
        os.chmod(secret, stat.S_IREAD | stat.S_IWRITE)  # let tmp_path clean up

    def test_windows_handler_never_touches_entries_outside_the_root(
        self, tmp_path: Path, as_windows: None
    ) -> None:
        # given: a read-only file that is not below the tree being removed
        root = tmp_path / "tree"
        root.mkdir()
        outside = tmp_path / "outside"
        outside.write_text("s")
        os.chmod(outside, stat.S_IREAD)
        handler = platform._rmtree_onexc(str(root), False)
        error = PermissionError(13, "denied")

        # when
        with (
            patch.object(platform.os, "chmod") as chmod,
            patch.object(platform.os, "unlink", side_effect=error) as unlink,
        ):
            with pytest.raises(PermissionError) as raised:
                handler(unlink, str(outside), error)

        # then: no attribute changed, and the original error surfaces
        assert raised.value is error
        chmod.assert_not_called()
        os.chmod(outside, stat.S_IREAD | stat.S_IWRITE)  # let tmp_path clean up

    def test_paths_that_cannot_be_compared_are_not_within(self) -> None:
        # ``commonpath`` raises ValueError for paths on different Windows
        # drives; mixing absolute and relative paths does the same on POSIX.
        assert platform._is_within(os.path.abspath("a"), "relative") is False
        assert platform._is_within(os.path.abspath("a"), os.path.abspath("")) is True

    def test_symlink_root_is_still_refused(self, tmp_path: Path) -> None:
        real = tmp_path / "real"
        real.mkdir()
        link = tmp_path / "link"
        try:
            link.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError):
            pytest.skip("creating symlinks needs a privilege on this system")
        with pytest.raises(OSError):
            platform.rmtree_force(link)
        assert real.exists()
