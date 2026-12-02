# --------------------------------------------------------------------------
# In-memory file plan for ``fastkit addroute``.
#
# Route generation computes every resulting file first and writes nothing
# until the plan is complete. The same plan is either rendered (``--dry-run``
# / ``--diff``) or applied, so a preview cannot diverge from what a real run
# writes, and a failure while planning (missing template, invalid name)
# leaves the project untouched. Every planned path must resolve inside the
# project directory, and a write that fails partway is rolled back.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import difflib
import os
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_generated_text,
    write_text_preserving_newlines,
)


@dataclass
class PlannedFile:
    """One file the plan creates or rewrites.

    ``original`` is None for a new file. Existing files are held the way
    :func:`read_text_preserving_newlines` returns them (a CRLF file as LF
    text plus ``newline="\\r\\n"``), so edits and diffs never see the
    carriage returns and the write restores them.
    """

    path: str
    content: str
    original: Optional[str]
    newline: str = "\n"

    @property
    def is_new(self) -> bool:
        return self.original is None


def _key(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _is_within(path: str, directory: str) -> bool:
    """Whether ``path`` resolves (symlinks followed) inside ``directory``."""
    real_path = os.path.realpath(path)
    real_dir = os.path.realpath(directory)
    try:
        return os.path.commonpath([real_path, real_dir]) == real_dir
    except ValueError:  # different drives on Windows
        return False


class RoutePlan:
    """Files ``addroute`` would create or modify, held in memory."""

    def __init__(self, project_dir: str = "") -> None:
        self.project_dir = project_dir
        self._files: Dict[str, PlannedFile] = {}
        self._disk: Dict[str, Optional[Tuple[str, str]]] = {}
        #: ``(level, message)`` pairs: ``"info"`` or ``"warning"``.
        self.notes: List[Tuple[str, str]] = []
        #: Resolved names and layout, filled in by the route generators.
        self.details: Dict[str, str] = {}

    # -- reading --------------------------------------------------------
    def _read_disk(self, path: str) -> Optional[Tuple[str, str]]:
        key = _key(path)
        if key not in self._disk:
            self._disk[key] = (
                read_text_preserving_newlines(path) if os.path.isfile(path) else None
            )
        return self._disk[key]

    def exists(self, path: str) -> bool:
        """Whether the file exists on disk or is created by the plan."""
        return _key(path) in self._files or self._read_disk(path) is not None

    def read(self, path: str) -> Optional[str]:
        """Planned content of ``path``, else its content on disk, else None."""
        planned = self._files.get(_key(path))
        if planned is not None:
            return planned.content
        disk = self._read_disk(path)
        return disk[0] if disk is not None else None

    # -- recording ------------------------------------------------------
    def _check_inside(self, path: str) -> None:
        """Refuse a path that resolves outside the project directory."""
        if self.project_dir and not _is_within(path, self.project_dir):
            raise BackendExceptions(
                f"Refusing to write {path}: it resolves outside the project "
                f"directory {self.project_dir}."
            )

    def note(self, message: str, level: str = "info") -> None:
        if (level, message) not in self.notes:
            self.notes.append((level, message))

    def create(self, path: str, content: str) -> bool:
        """Plan a new file; an existing file is kept and noted instead.

        :return: True when the file is part of the plan
        """
        if self.exists(path):
            self.note(f"File {self.display(path)} already exists, skipping...")
            return False
        self._check_inside(path)
        self._files[_key(path)] = PlannedFile(path=path, content=content, original=None)
        return True

    def write(self, path: str, content: str) -> None:
        """Plan new content for a file, creating it when it does not exist."""
        self._check_inside(path)
        key = _key(path)
        planned = self._files.get(key)
        if planned is not None:
            planned.content = content
            if planned.original is not None and planned.content == planned.original:
                del self._files[key]
            return
        disk = self._read_disk(path)
        if disk is None:
            self._files[key] = PlannedFile(path=path, content=content, original=None)
        elif content != disk[0]:
            self._files[key] = PlannedFile(
                path=path, content=content, original=disk[0], newline=disk[1]
            )

    # -- inspecting -----------------------------------------------------
    @property
    def created(self) -> List[PlannedFile]:
        return [item for item in self._files.values() if item.is_new]

    @property
    def modified(self) -> List[PlannedFile]:
        return [item for item in self._files.values() if not item.is_new]

    @property
    def is_empty(self) -> bool:
        return not self._files

    def display(self, path: str) -> str:
        """Path relative to the project, with ``/`` separators."""
        shown = path
        if self.project_dir:
            try:
                shown = os.path.relpath(path, self.project_dir)
            except ValueError:
                shown = path
        return shown.replace(os.sep, "/")

    def diff(self, planned: PlannedFile) -> str:
        """Unified diff of a modified file, line endings normalised."""
        before = (planned.original or "").replace("\r\n", "\n").splitlines()
        after = planned.content.replace("\r\n", "\n").splitlines()
        name = self.display(planned.path)
        return "\n".join(
            difflib.unified_diff(
                before, after, fromfile=f"a/{name}", tofile=f"b/{name}", lineterm=""
            )
        )

    # -- output ---------------------------------------------------------
    def _changed_since_planning(self) -> List[str]:
        """Planned paths whose disk state differs from what planning read."""
        changed: List[str] = []
        for planned in self._files.values():
            if planned.is_new:
                if os.path.lexists(planned.path):
                    changed.append(planned.path)
                continue
            try:
                current = read_text_preserving_newlines(planned.path)
            except (OSError, UnicodeDecodeError):
                changed.append(planned.path)
                continue
            if current != (planned.original, planned.newline):
                changed.append(planned.path)
        return changed

    def apply(self) -> List[str]:
        """Write the plan: new files first, then the rewritten ones.

        Before writing, every path is checked against what planning read; a
        file created or edited in the meantime (while the confirmation
        prompt was open) stops the run with nothing written. When a write
        fails partway, the files and directories created so far are removed
        and the files already rewritten get their original content back,
        then the error is raised.

        :return: Paths written
        :raises BackendExceptions: when a file changed since planning
        :raises OSError: when writing fails (after the rollback)
        """
        changed = self._changed_since_planning()
        if changed:
            raise BackendExceptions(
                "These files changed after the route was planned; nothing was "
                "written: " + ", ".join(self.display(path) for path in changed)
            )
        for planned in self._files.values():
            self._check_inside(planned.path)

        written: List[str] = []
        created_dirs: List[str] = []
        created_files: List[str] = []
        rewritten: List[PlannedFile] = []
        try:
            for planned in self.created:
                self._make_parents(os.path.dirname(planned.path), created_dirs)
                # Recorded before writing: a write that fails after opening
                # the file (disk full) must not leave a partial file behind.
                # The path did not exist when the run started, so removing it
                # never touches the user's file.
                created_files.append(planned.path)
                write_generated_text(planned.path, planned.content)
                written.append(planned.path)
            for planned in self.modified:
                rewritten.append(planned)
                write_text_preserving_newlines(
                    planned.path, planned.content, planned.newline
                )
                written.append(planned.path)
        except BaseException:
            self._roll_back(created_files, created_dirs, rewritten)
            raise
        for planned in list(self._files.values()):
            self._disk[_key(planned.path)] = (planned.content, planned.newline)
        self._files.clear()
        return written

    @staticmethod
    def _make_parents(directory: str, created: List[str]) -> None:
        """``os.makedirs`` that records each directory it creates."""
        missing: List[str] = []
        current = directory
        while current and not os.path.isdir(current):
            missing.append(current)
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
        for path in reversed(missing):
            os.mkdir(path)
            created.append(path)

    @staticmethod
    def _roll_back(
        created_files: List[str],
        created_dirs: List[str],
        rewritten: List[PlannedFile],
    ) -> None:
        """Undo a partial :meth:`apply` as far as possible (best effort)."""
        for planned in reversed(rewritten):
            if planned.original is None:
                continue
            try:
                write_text_preserving_newlines(
                    planned.path, planned.original, planned.newline
                )
            except OSError:
                pass
        for path in reversed(created_files):
            try:
                os.remove(path)
            except OSError:
                pass
        for path in reversed(created_dirs):
            try:
                os.rmdir(path)
            except OSError:
                pass

    def render(self, echo: Callable[[str], None], show_diff: bool = False) -> None:
        """Describe the plan (and, with ``show_diff``, its content)."""
        if self.is_empty:
            echo("Nothing to change: every file this route needs is already in place.")
            for _, message in self.notes:
                echo(f"Note: {message}")
            return
        if self.created:
            echo(f"Files to create ({len(self.created)}):")
            for planned in self.created:
                echo(f"  + {self.display(planned.path)}")
        if self.modified:
            echo(f"Files to modify ({len(self.modified)}):")
            for planned in self.modified:
                echo(f"  ~ {self.display(planned.path)}")
        for _, message in self.notes:
            echo(f"Note: {message}")
        if not show_diff:
            return
        for planned in self.modified:
            echo("")
            echo(self.diff(planned))
        for planned in self.created:
            name = self.display(planned.path)
            echo("")
            echo(f"--- /dev/null\n+++ b/{name}")
            lines = planned.content.splitlines()
            echo(f"@@ -0,0 +1,{len(lines)} @@" if lines else "@@ -0,0 +0,0 @@")
            for line in lines:
                echo(f"+{line}")


__all__ = ["PlannedFile", "RoutePlan"]
