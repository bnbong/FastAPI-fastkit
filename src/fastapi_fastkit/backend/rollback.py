# --------------------------------------------------------------------------
# Undoing a failed scaffold.
#
# ``generate`` never deletes anything; the scaffolder decides what a failed
# run leaves behind. Two facts make that safe: ``make_directories`` reports
# exactly the directories this run created (``os.mkdir`` fails on an
# existing one, so a directory somebody else made in the meantime is never
# claimed), and ``TargetSnapshot`` copies the files a run is about to
# overwrite in a directory that already existed, so they can be put back.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Tuple

from fastapi_fastkit.utils.logging import debug_log
from fastapi_fastkit.utils.platform import rmtree_force


def make_directories(path: str) -> List[str]:
    """
    ``os.makedirs(path, exist_ok=True)`` that reports what it created.

    Each missing directory is made with ``os.mkdir``, which fails when the
    directory exists; one that appears between the check and the call is
    counted as pre-existing, so it is never removed by a rollback.

    :return: The directories created, outermost first
    """
    missing: List[str] = []
    current = os.path.abspath(path)
    while not os.path.isdir(current):
        missing.append(current)
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent

    created: List[str] = []
    try:
        for directory in reversed(missing):
            try:
                os.mkdir(directory)
            except FileExistsError:
                continue
            created.append(directory)
    except BaseException:
        remove_created_directories(created)
        raise
    return created


def remove_created_directories(created: Iterable[str]) -> None:
    """Remove directories :func:`make_directories` created, innermost first.

    Only empty ones go: whatever is still inside was not this run's to
    delete.
    """
    for directory in sorted(created, key=len, reverse=True):
        try:
            os.rmdir(directory)
        except OSError:
            pass


@dataclass
class TargetSnapshot:
    """
    The state of the paths a run may write in an existing directory.

    Existing files are copied (bytes, mode and times) to a temporary
    directory, under their project-relative paths; missing ones are
    remembered so that :meth:`restore` can remove what the run created.
    Only regular files are copied: the run refuses symlinks up front. The
    copies are deleted only after a complete restore (or a successful run),
    so the user can recover what a failed restore left behind.
    """

    project_dir: str
    #: ``(relative path, backup copy)`` of the files that existed.
    saved: List[Tuple[str, str]] = field(default_factory=list)
    #: Relative paths of files that did not exist.
    absent: List[str] = field(default_factory=list)
    #: Directories (absolute) that did not exist, to remove when empty.
    absent_dirs: List[str] = field(default_factory=list)
    #: Directories (absolute) that did not exist and are removed whole.
    absent_trees: List[str] = field(default_factory=list)
    backup_dir: Optional[str] = None

    @classmethod
    def take(
        cls,
        project_dir: str,
        relpaths: Iterable[str],
        trees: Iterable[str] = (),
        directories: Iterable[str] = (),
    ) -> "TargetSnapshot":
        """
        Record ``relpaths`` (project-relative, ``/``-separated) before a run.

        :param trees: Project-relative directories the run creates whole
            when missing (the virtualenv); removed entirely on restore
        :param directories: Project-relative directories the run creates
            when missing, empty ones included; removed on restore when empty
        """
        snapshot = cls(project_dir)
        try:
            for relpath in sorted(set(relpaths)):
                path = snapshot._path(relpath)
                if os.path.isfile(path):
                    snapshot._save(relpath, path)
                elif not os.path.lexists(path):
                    snapshot.absent.append(relpath)
                    snapshot._remember_missing_parents(path)
            for relpath in trees:
                path = snapshot._path(relpath)
                if not os.path.lexists(path):
                    snapshot.absent_trees.append(path)
            for relpath in directories:
                path = snapshot._path(relpath)
                if not os.path.lexists(path):
                    if path not in snapshot.absent_dirs:
                        snapshot.absent_dirs.append(path)
                    snapshot._remember_missing_parents(path)
        except BaseException:
            snapshot.discard()
            raise
        return snapshot

    def _path(self, relpath: str) -> str:
        return os.path.join(self.project_dir, *relpath.split("/"))

    def _save(self, relpath: str, path: str) -> None:
        if self.backup_dir is None:
            self.backup_dir = tempfile.mkdtemp(prefix="fastkit-backup-")
        backup = os.path.join(self.backup_dir, *relpath.split("/"))
        os.makedirs(os.path.dirname(backup), exist_ok=True)
        shutil.copy2(path, backup)
        self.saved.append((relpath, backup))

    def _remember_missing_parents(self, path: str) -> None:
        parent = os.path.dirname(path)
        root = os.path.abspath(self.project_dir)
        while (
            os.path.abspath(parent) != root
            and parent not in self.absent_dirs
            and not os.path.lexists(parent)
        ):
            self.absent_dirs.append(parent)
            parent = os.path.dirname(parent)

    def restore(self) -> List[str]:
        """
        Put every recorded path back the way it was.

        Best effort: a file that cannot be restored is reported, not raised.
        The backup is dropped only when every file came back; after a failure
        or an interruption it stays in :attr:`backup_dir`.

        :return: Relative paths whose original content could not be restored
        """
        failed: List[str] = []
        complete = False
        try:
            for relpath, backup in self.saved:
                try:
                    shutil.copy2(backup, self._path(relpath))
                except OSError as e:
                    debug_log(f"Could not restore {relpath}: {e}", "warning")
                    failed.append(relpath)
            for relpath in self.absent:
                path = self._path(relpath)
                if os.path.isfile(path) or os.path.islink(path):
                    try:
                        os.remove(path)
                    except OSError as e:
                        debug_log(f"Could not remove {relpath}: {e}", "warning")
            for tree in self.absent_trees:
                if os.path.isdir(tree) and not os.path.islink(tree):
                    rmtree_force(tree, ignore_errors=True)
            remove_created_directories(self.absent_dirs)
            complete = not failed
        finally:
            if complete:
                self.discard()
        return failed

    def discard(self) -> None:
        """Delete the backup copies (after success, or once restored).

        The snapshot records nothing afterwards, so a later :meth:`restore`
        (a rollback interrupted after a successful run) changes nothing.
        """
        self.saved, self.absent = [], []
        self.absent_dirs, self.absent_trees = [], []
        if self.backup_dir is not None:
            rmtree_force(self.backup_dir, ignore_errors=True)
            self.backup_dir = None


__all__ = ["TargetSnapshot", "make_directories", "remove_created_directories"]
