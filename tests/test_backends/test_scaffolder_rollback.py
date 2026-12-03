# --------------------------------------------------------------------------
# Testcases of what a failed or refused scaffold leaves behind: symlinks in
# the target are never written through, files overwritten in an existing
# directory are restored, and only directories this run created are removed.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import shutil
import stat
import tempfile
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.rollback import TargetSnapshot, make_directories
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import GenerationError

_FAIL_LATE = "fastapi_fastkit.generation.pipeline.write_fastkit_metadata"


def _settings(workspace: str) -> FastkitConfig:
    settings = FastkitConfig()
    settings.USER_WORKSPACE = workspace
    return settings


def _options(**overrides: Any) -> ScaffoldOptions:
    base: Dict[str, Any] = {
        "project_name": "demo",
        "author": "bnbong",
        "author_email": "bbbong9@gmail.com",
        "description": "rollback testcase project",
        "package_manager": "pip",
        "template": "fastapi-default",
        "with_venv": False,
        "with_install": False,
        "create_project_folder": False,
        "assume_yes": True,
    }
    base.update(overrides)
    return ScaffoldOptions(**base)


def _tree(root: Path) -> Dict[str, bytes]:
    """Every file and directory under ``root`` (directories map to b"<dir>")."""
    found: Dict[str, bytes] = {}
    for path in root.rglob("*"):
        key = path.relative_to(root).as_posix()
        if path.is_symlink():
            found[key] = b"<link>" + os.readlink(path).encode()
        elif path.is_dir():
            found[key] = b"<dir>"
        else:
            found[key] = path.read_bytes()
    return found


def _symlink(target: Path, link: Path, *, directory: bool = False) -> None:
    try:
        os.symlink(target, link, target_is_directory=directory)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available")


@pytest.fixture
def backups(tmp_path: Path) -> List[str]:
    """Temporary backup directories the run created (all under tmp_path)."""
    made: List[str] = []
    real_mkdtemp = tempfile.mkdtemp
    holder = tmp_path / "backups"
    holder.mkdir()

    def recording_mkdtemp(*args: Any, **kwargs: Any) -> str:
        kwargs["dir"] = str(holder)
        path = real_mkdtemp(*args, **kwargs)
        made.append(path)
        return path

    with patch(
        "fastapi_fastkit.backend.rollback.tempfile.mkdtemp",
        side_effect=recording_mkdtemp,
    ):
        yield made


class TestSymlinksInTheTarget:
    def test_in_place_run_refuses_a_symlinked_file_before_writing(
        self, tmp_path: Path
    ) -> None:
        # given: README.md in the workspace links to a file outside it
        workspace = tmp_path / "ws"
        workspace.mkdir()
        outside = tmp_path / "outside.md"
        outside.write_text("not yours\n")
        _symlink(outside, workspace / "README.md")
        before = _tree(workspace)

        # when
        with pytest.raises(BackendExceptions, match="README.md") as excinfo:
            ProjectScaffolder(_settings(str(workspace)), _options()).run()

        # then
        assert "symbolic link" in str(excinfo.value)
        assert outside.read_text() == "not yours\n"
        assert _tree(workspace) == before

    def test_in_place_run_refuses_a_directory_link_leading_outside(
        self, tmp_path: Path
    ) -> None:
        # given: the template writes src/..., and src points outside
        workspace = tmp_path / "ws"
        workspace.mkdir()
        outside = tmp_path / "elsewhere"
        outside.mkdir()
        _symlink(outside, workspace / "src", directory=True)

        # when
        with pytest.raises(BackendExceptions, match="src"):
            ProjectScaffolder(_settings(str(workspace)), _options()).run()

        # then
        assert list(outside.iterdir()) == []
        assert [p.name for p in workspace.iterdir()] == ["src"]

    def test_a_symlinked_env_is_left_alone(self, tmp_path: Path) -> None:
        # given: an existing .env is never written, so its link is harmless
        workspace = tmp_path / "ws"
        workspace.mkdir()
        outside = tmp_path / "secrets.env"
        outside.write_text("SECRET_KEY=mine\n")
        _symlink(outside, workspace / ".env")

        # when
        ProjectScaffolder(_settings(str(workspace)), _options()).run()

        # then
        assert outside.read_text() == "SECRET_KEY=mine\n"
        assert os.path.islink(workspace / ".env")


class TestRestoreAfterAFailedInPlaceRun:
    def _workspace(self, tmp_path: Path) -> Path:
        workspace = tmp_path / "ws"
        (workspace / "src").mkdir(parents=True)
        (workspace / "README.md").write_text("my readme\r\n")
        (workspace / "src" / "main.py").write_text("print('mine')\n")
        (workspace / ".env").write_text("SECRET_KEY=mine\n")
        (workspace / "notes.txt").write_text("unrelated\n")
        return workspace

    @pytest.mark.parametrize(
        "error", [OSError("disk full"), KeyboardInterrupt()], ids=["error", "ctrl-c"]
    )
    def test_overwritten_files_come_back_and_new_files_go(
        self, tmp_path: Path, backups: List[str], error: BaseException
    ) -> None:
        # given
        workspace = self._workspace(tmp_path)
        before = _tree(workspace)

        # when
        with patch(_FAIL_LATE, side_effect=error):
            with pytest.raises((GenerationError, KeyboardInterrupt)):
                ProjectScaffolder(_settings(str(workspace)), _options()).run()

        # then
        assert _tree(workspace) == before
        assert backups and not any(os.path.exists(path) for path in backups)

    @pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
    def test_the_original_mode_is_restored(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        # given
        workspace = self._workspace(tmp_path)
        readme = workspace / "README.md"
        readme.chmod(0o640)

        # when
        with patch(_FAIL_LATE, side_effect=OSError("disk full")):
            with pytest.raises(GenerationError):
                ProjectScaffolder(_settings(str(workspace)), _options()).run()

        # then
        assert stat.S_IMODE(readme.stat().st_mode) == 0o640
        assert readme.read_bytes() == b"my readme\r\n"

    def test_feature_runs_are_restored_too(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        # given: ``init`` with a preset and features
        workspace = self._workspace(tmp_path)
        before = _tree(workspace)
        options = _options(
            template="fastapi-domain-starter",
            preset_id="domain-starter",
            config={"database": {"type": "SQLite"}, "testing": "Basic"},
            dependencies=["fastapi", "uvicorn"],
        )

        # when
        with patch(_FAIL_LATE, side_effect=OSError("disk full")):
            with pytest.raises(GenerationError):
                ProjectScaffolder(_settings(str(workspace)), options).run()

        # then
        assert _tree(workspace) == before

    def test_a_failed_environment_setup_restores_and_removes_the_venv(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        # given
        workspace = self._workspace(tmp_path)
        before = _tree(workspace)

        def install(project_dir: str, venv_path: str, manager: str) -> None:
            # A lock file appears before the install fails.
            Path(project_dir, "uv.lock").write_text("lock\n")
            raise RuntimeError("install failed")

        def create_venv(project_dir: str, manager: str) -> str:
            venv = os.path.join(project_dir, ".venv")
            os.makedirs(os.path.join(venv, "bin"))
            return venv

        # when
        with (
            patch(
                "fastapi_fastkit.backend.scaffolder.PackageManagerFactory.detect_manager",
                return_value="pip",
            ),
            patch("fastapi_fastkit.backend.scaffolder.check_package_manager_supported"),
            patch(
                "fastapi_fastkit.backend.scaffolder.create_venv_with_manager",
                side_effect=create_venv,
            ),
            patch(
                "fastapi_fastkit.backend.scaffolder.install_dependencies_with_manager",
                side_effect=install,
            ),
        ):
            with pytest.raises(RuntimeError, match="install failed"):
                ProjectScaffolder(
                    _settings(str(workspace)),
                    _options(with_venv=True, with_install=True),
                ).run()

        # then
        assert _tree(workspace) == before

    def test_success_keeps_the_new_files_and_drops_the_backup(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        # given
        workspace = self._workspace(tmp_path)

        # when
        ProjectScaffolder(_settings(str(workspace)), _options()).run()

        # then
        assert (workspace / "README.md").read_bytes() != b"my readme\r\n"
        assert (workspace / ".env").read_text() == "SECRET_KEY=mine\n"
        assert (workspace / "notes.txt").read_text() == "unrelated\n"
        assert backups and not any(os.path.exists(path) for path in backups)

    @pytest.mark.parametrize(
        "error", [RuntimeError("boom"), KeyboardInterrupt()], ids=["error", "ctrl-c"]
    )
    def test_a_failure_while_building_the_result_still_restores(
        self,
        tmp_path: Path,
        backups: List[str],
        error: BaseException,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # given: everything is written, then the result cannot be built
        workspace = self._workspace(tmp_path)
        before = _tree(workspace)

        # when
        with patch.object(ProjectScaffolder, "_environment", side_effect=error):
            with pytest.raises(type(error)):
                ProjectScaffolder(_settings(str(workspace)), _options()).run()

        # then: the copies were still there to restore from
        assert _tree(workspace) == before
        assert backups and not any(os.path.exists(path) for path in backups)
        assert "kept in None" not in capsys.readouterr().out

    def test_a_pre_existing_project_folder_is_kept_and_emptied_again(
        self, tmp_path: Path
    ) -> None:
        # given: the template inspector creates the folder before the run
        project = tmp_path / "demo"
        project.mkdir()

        # when
        with patch(_FAIL_LATE, side_effect=OSError("disk full")):
            with pytest.raises(GenerationError):
                ProjectScaffolder(
                    _settings(str(tmp_path)), _options(create_project_folder=True)
                ).run()

        # then
        assert project.is_dir()
        assert list(project.iterdir()) == []


class TestOnlyDirectoriesThisRunCreatedAreRemoved:
    def test_a_folder_created_by_someone_else_after_the_check_is_kept(
        self, tmp_path: Path
    ) -> None:
        # given: the folder appears between the existence check and the run
        project = tmp_path / "demo"
        project.mkdir()
        (project / "theirs.txt").write_text("theirs\n")
        real_isdir = os.path.isdir

        def isdir(path: Any) -> bool:
            if os.fspath(path) == str(project):
                return False
            return real_isdir(path)

        # when
        with (
            patch("os.path.isdir", side_effect=isdir),
            patch(_FAIL_LATE, side_effect=OSError("disk full")),
        ):
            with pytest.raises(GenerationError):
                ProjectScaffolder(
                    _settings(str(tmp_path)), _options(create_project_folder=True)
                ).run()

        # then
        assert (project / "theirs.txt").read_text() == "theirs\n"

    def test_created_folder_and_parents_are_removed(self, tmp_path: Path) -> None:
        # given: neither the workspace nor the project folder exists yet
        workspace = tmp_path / "missing" / "ws"

        # when
        with patch(_FAIL_LATE, side_effect=OSError("disk full")):
            with pytest.raises(GenerationError):
                ProjectScaffolder(
                    _settings(str(workspace)), _options(create_project_folder=True)
                ).run()

        # then
        assert list(tmp_path.iterdir()) == []


class TestMakeDirectories:
    def test_reports_each_directory_it_created(self, tmp_path: Path) -> None:
        target = tmp_path / "a" / "b"

        created = make_directories(str(target))

        assert created == [str(tmp_path / "a"), str(target)]
        assert target.is_dir()

    def test_an_existing_directory_is_not_reported(self, tmp_path: Path) -> None:
        assert make_directories(str(tmp_path)) == []

    def test_losing_the_race_counts_as_pre_existing(self, tmp_path: Path) -> None:
        target = tmp_path / "late"
        real_mkdir = os.mkdir

        def someone_else_first(path: Any, *args: Any) -> None:
            real_mkdir(path, *args)
            raise FileExistsError(path)

        with patch(
            "fastapi_fastkit.backend.rollback.os.mkdir", side_effect=someone_else_first
        ):
            assert make_directories(str(target)) == []
        assert target.is_dir()


class TestTargetSnapshot:
    def test_restore_is_best_effort_and_reports_what_failed(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        # given
        (tmp_path / "a.txt").write_text("a\n")
        snapshot = TargetSnapshot.take(str(tmp_path), ["a.txt", "new.txt"])
        (tmp_path / "a.txt").write_text("changed\n")
        (tmp_path / "new.txt").write_text("new\n")

        # when
        with patch(
            "fastapi_fastkit.backend.rollback.shutil.copy2",
            side_effect=OSError("read-only"),
        ):
            failed = snapshot.restore()

        # then: the copy that could not be put back is kept
        assert failed == ["a.txt"]
        assert not (tmp_path / "new.txt").exists()
        assert snapshot.backup_dir == backups[0]
        assert Path(backups[0], "a.txt").read_text() == "a\n"

    def test_an_interrupted_restore_keeps_the_backup(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        # given
        (tmp_path / "a.txt").write_text("a\n")
        (tmp_path / "b.txt").write_text("b\n")
        snapshot = TargetSnapshot.take(str(tmp_path), ["a.txt", "b.txt"])

        # when: a second Ctrl+C during the restore
        with patch(
            "fastapi_fastkit.backend.rollback.shutil.copy2",
            side_effect=KeyboardInterrupt(),
        ):
            with pytest.raises(KeyboardInterrupt):
                snapshot.restore()

        # then
        assert Path(backups[0], "a.txt").read_text() == "a\n"
        assert Path(backups[0], "b.txt").read_text() == "b\n"

    def test_a_complete_restore_drops_the_backup(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        (tmp_path / "sub").mkdir()
        (tmp_path / "sub" / "a.txt").write_text("a\n")
        snapshot = TargetSnapshot.take(
            str(tmp_path), ["sub/a.txt"], directories=["empty", "sub"]
        )
        (tmp_path / "sub" / "a.txt").write_text("changed\n")
        (tmp_path / "empty").mkdir()

        assert snapshot.restore() == []

        assert (tmp_path / "sub" / "a.txt").read_text() == "a\n"
        assert not (tmp_path / "empty").exists()
        assert not any(os.path.exists(path) for path in backups)

    def test_a_discarded_snapshot_restores_nothing(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        (tmp_path / "a.txt").write_text("a\n")
        snapshot = TargetSnapshot.take(str(tmp_path), ["a.txt", "new.txt"])
        (tmp_path / "a.txt").write_text("generated\n")
        (tmp_path / "new.txt").write_text("generated\n")

        snapshot.discard()

        assert snapshot.restore() == []
        assert (tmp_path / "a.txt").read_text() == "generated\n"
        assert (tmp_path / "new.txt").read_text() == "generated\n"
        assert snapshot.backup_dir is None
        assert not any(os.path.exists(path) for path in backups)

    def test_nothing_to_back_up_needs_no_temporary_directory(
        self, tmp_path: Path, backups: List[str]
    ) -> None:
        snapshot = TargetSnapshot.take(str(tmp_path), ["new.txt"])
        snapshot.discard()

        assert backups == []


def _flat(output: str) -> str:
    """Console output without the panel borders and line wrapping."""
    return "".join(output.replace("│", "").split())


def test_a_file_that_cannot_be_restored_is_reported_with_its_backup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], backups: List[str]
) -> None:
    # given
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "README.md").write_text("mine\n")
    real_copy2 = shutil.copy2

    def copy_back_fails(src: str, dst: str) -> str:
        if src.startswith(str(tmp_path / "backups")):
            raise PermissionError(dst)
        return real_copy2(src, dst)

    # when
    with (
        patch(_FAIL_LATE, side_effect=OSError("disk full")),
        patch(
            "fastapi_fastkit.backend.rollback.shutil.copy2",
            side_effect=copy_back_fails,
        ),
    ):
        with pytest.raises(GenerationError):
            ProjectScaffolder(_settings(str(workspace)), _options()).run()

    # then
    output = _flat(capsys.readouterr().out)
    assert "Couldnotrestore1existingfile(s):README.md" in output
    assert _flat(backups[0]) in output
    assert Path(backups[0], "README.md").read_text() == "mine\n"


def test_an_interrupted_restore_prints_where_the_backup_is(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], backups: List[str]
) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "README.md").write_text("mine\n")

    with (
        patch(_FAIL_LATE, side_effect=KeyboardInterrupt()),
        patch.object(TargetSnapshot, "restore", side_effect=KeyboardInterrupt()),
    ):
        with pytest.raises(KeyboardInterrupt):
            ProjectScaffolder(_settings(str(workspace)), _options()).run()

    output = _flat(capsys.readouterr().out)
    assert "Restoringtheexistingfileswasinterrupted" in output
    assert _flat(backups[0]) in output


def test_make_directories_undoes_itself_when_it_fails(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b"
    real_mkdir = os.mkdir

    def fail_on_the_inner_one(path: Any, *args: Any) -> None:
        if os.fspath(path) == str(target):
            raise PermissionError(path)
        real_mkdir(path, *args)

    with patch(
        "fastapi_fastkit.backend.rollback.os.mkdir", side_effect=fail_on_the_inner_one
    ):
        with pytest.raises(PermissionError):
            make_directories(str(target))

    assert list(tmp_path.iterdir()) == []


def test_a_failed_backup_drops_the_partial_copy(
    tmp_path: Path, backups: List[str]
) -> None:
    (tmp_path / "a.txt").write_text("a\n")
    (tmp_path / "b.txt").write_text("b\n")
    real_copy2 = __import__("shutil").copy2
    calls: List[str] = []

    def copy_once(src: str, dst: str) -> str:
        calls.append(src)
        if len(calls) > 1:
            raise OSError("disk full")
        return real_copy2(src, dst)

    with patch("fastapi_fastkit.backend.rollback.shutil.copy2", side_effect=copy_once):
        with pytest.raises(OSError, match="disk full"):
            TargetSnapshot.take(str(tmp_path), ["a.txt", "b.txt"])

    assert backups and not any(os.path.exists(path) for path in backups)


def test_a_created_file_that_cannot_be_removed_is_skipped(tmp_path: Path) -> None:
    snapshot = TargetSnapshot.take(str(tmp_path), ["new.txt"])
    (tmp_path / "new.txt").write_text("new\n")

    with patch(
        "fastapi_fastkit.backend.rollback.os.remove", side_effect=OSError("busy")
    ):
        assert snapshot.restore() == []

    assert (tmp_path / "new.txt").exists()


class TestOverwriteConfirmationListsEveryWrite:
    def test_an_existing_core_module_the_template_does_not_ship_is_listed(
        self, tmp_path: Path
    ) -> None:
        # given: generation rewrites src/core/config.py when it finds one
        workspace = tmp_path / "ws"
        (workspace / "src" / "core").mkdir(parents=True)
        (workspace / "src" / "core" / "config.py").write_text("NAME = 'x'\n")
        scaffolder = ProjectScaffolder(
            _settings(str(workspace)), _options(template="fastapi-hello")
        )

        # then
        assert "src/core/config.py" in scaffolder.existing_targets()

    def test_an_existing_project_folder_is_confirmed_too(self, tmp_path: Path) -> None:
        # given: the project folder is already there with a README
        project = tmp_path / "demo"
        project.mkdir()
        (project / "README.md").write_text("mine\n")

        # when: no terminal and no --yes
        with patch(
            "fastapi_fastkit.backend.scaffolder.stdin_is_interactive",
            return_value=False,
        ):
            with pytest.raises(BackendExceptions, match="existing folder"):
                ProjectScaffolder(
                    _settings(str(tmp_path)),
                    _options(create_project_folder=True, assume_yes=False),
                ).run()

        # then
        assert [p.name for p in project.iterdir()] == ["README.md"]
        assert (project / "README.md").read_text() == "mine\n"


class TestExistingVirtualenv:
    def test_a_linked_venv_is_refused_when_one_will_be_created(
        self, tmp_path: Path
    ) -> None:
        workspace = tmp_path / "ws"
        workspace.mkdir()
        outside = tmp_path / "shared-venv"
        outside.mkdir()
        _symlink(outside, workspace / ".venv", directory=True)

        with (
            patch(
                "fastapi_fastkit.backend.scaffolder.PackageManagerFactory.detect_manager",
                return_value="pip",
            ),
            patch("fastapi_fastkit.backend.scaffolder.check_package_manager_supported"),
        ):
            with pytest.raises(BackendExceptions, match=r"symbolic links: \.venv"):
                ProjectScaffolder(
                    _settings(str(workspace)), _options(with_venv=True)
                ).run()

        assert [p.name for p in workspace.iterdir()] == [".venv"]

    def test_a_linked_venv_is_fine_without_an_environment(self, tmp_path: Path) -> None:
        workspace = tmp_path / "ws"
        workspace.mkdir()
        outside = tmp_path / "shared-venv"
        outside.mkdir()
        _symlink(outside, workspace / ".venv", directory=True)

        ProjectScaffolder(_settings(str(workspace)), _options()).run()

        assert list(outside.iterdir()) == []

    def test_a_failed_run_says_the_existing_venv_was_left_as_is(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        workspace = tmp_path / "ws"
        (workspace / ".venv").mkdir(parents=True)

        with (
            patch(
                "fastapi_fastkit.backend.scaffolder.PackageManagerFactory.detect_manager",
                return_value="pip",
            ),
            patch("fastapi_fastkit.backend.scaffolder.check_package_manager_supported"),
            patch(
                "fastapi_fastkit.backend.scaffolder.create_venv_with_manager",
                side_effect=RuntimeError("venv failed"),
            ),
        ):
            with pytest.raises(RuntimeError):
                ProjectScaffolder(
                    _settings(str(workspace)), _options(with_venv=True)
                ).run()

        assert "Theexisting.venvwasnotrestored" in _flat(capsys.readouterr().out)
        assert (workspace / ".venv").is_dir()
