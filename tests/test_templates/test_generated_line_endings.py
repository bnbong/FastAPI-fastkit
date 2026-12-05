# --------------------------------------------------------------------------
# Line endings of generated projects on a Windows-style checkout.
#
# Git for Windows and GUI clients (GitKraken, Sourcetree) default to
# ``core.autocrlf=true``. Without a ``.gitattributes`` in the generated
# project, a clone turns shell scripts, the Dockerfile and the Makefile into
# CRLF and the container dies with ``env: 'bash\r'``.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.core.settings import FastkitConfig

#: Glob patterns (relative to the project root) of files executed by a POSIX
#: shell or inside a Linux container. They must stay LF in the working tree.
LF_REQUIRED_GLOBS = (
    "scripts/*.sh",
    "**/*.sh",
    "Dockerfile*",
    "Makefile",
    "docker-compose*.yml",
    ".env.example",
)


def _templates() -> List[str]:
    root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
    return sorted(
        d.name
        for d in root.iterdir()
        if d.is_dir() and d.name not in {"__pycache__", "modules"}
    )


def _generate(template: str, workspace: Path) -> Path:
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(workspace)
    options: Dict[str, Any] = {
        "project_name": "eol-test",
        "author": "bnbong",
        "author_email": "bbbong9@gmail.com",
        "description": "line ending testcase project",
        "package_manager": "pip",
        "template": template,
        "with_venv": False,
        "with_install": False,
    }
    result = ProjectScaffolder(settings, ScaffoldOptions(**options)).run()
    return Path(result.project_dir)


def _isolated_git_env() -> Dict[str, str]:
    """Environment that ignores the developer's global/system git config."""
    return {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }


def _git(cwd: Path, *args: str) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=_isolated_git_env(),
        capture_output=True,
        text=True,
        check=True,
    )


def commit_and_clone_with_crlf(project: Path, work_dir: Path) -> Path:
    """
    Commit ``project`` with LF line endings, then clone it the way a Windows
    client would (``core.autocrlf=true``, ``core.eol=crlf``).

    :param project: Generated project directory
    :param work_dir: Scratch directory that receives the clone
    :return: Path of the clone's working tree
    """
    _git(project, "init", "-q")
    _git(project, "-c", "core.autocrlf=false", "add", "-A")
    _git(
        project,
        "-c",
        "core.autocrlf=false",
        "-c",
        "user.name=fastkit",
        "-c",
        "user.email=fastkit@example.com",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-q",
        "--no-verify",
        "-m",
        "initial",
    )

    clone = work_dir / "windows-clone"
    _git(
        work_dir,
        "clone",
        "-q",
        "-c",
        "core.autocrlf=true",
        "-c",
        "core.eol=crlf",
        str(project),
        str(clone),
    )
    return clone


def lf_required_files(clone: Path) -> List[Path]:
    """Files in ``clone`` that must keep LF line endings."""
    found = {
        path
        for pattern in LF_REQUIRED_GLOBS
        for path in clone.glob(pattern)
        if path.is_file() and ".git" not in path.relative_to(clone).parts
    }
    return sorted(found)


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
@pytest.mark.parametrize("template", _templates())
def test_crlf_checkout_keeps_container_files_lf(template: str, tmp_path: Path) -> None:
    # given
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    project = _generate(template, workspace)
    lf_files = lf_required_files(project)
    if not (project / ".gitattributes").is_file():
        # A template may go without a line-ending policy (fastapi-hello) only
        # while it ships nothing a CRLF checkout could break.
        assert lf_files == [], f"{template} has no .gitattributes for {lf_files}"
        assert not (project / ".env").exists()
        return

    # when
    clone = commit_and_clone_with_crlf(project, tmp_path)

    # then: the CRLF checkout really happened (otherwise the check is vacuous)
    readme = (clone / "README.md").read_bytes()
    assert b"\r\n" in readme, "clone was not checked out with CRLF"

    # ...yet every shell / container file stayed LF
    checked = lf_required_files(clone)
    assert checked
    assert [p.relative_to(clone) for p in checked] == [
        p.relative_to(project) for p in lf_files
    ]
    crlf = [str(p.relative_to(clone)) for p in checked if b"\r\n" in p.read_bytes()]
    assert crlf == [], f"CRLF in {template}: {crlf}"
