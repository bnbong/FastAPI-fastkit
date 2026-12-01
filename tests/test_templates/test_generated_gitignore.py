# --------------------------------------------------------------------------
# A generated project's .gitignore must not hide files the template ships.
#
# Broad rules copied from stock gitignore blocks (e.g. the virtualenv block's
# bare ``[Ss]cripts``) silently drop shipped files such as ``scripts/*.sh``
# from the user's first commit. Only ``.env`` is meant to stay ignored.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import shutil
import subprocess
from pathlib import Path
from typing import List

import pytest

from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.core.settings import FastkitConfig

#: Files a generated project is expected to keep out of version control.
EXPECTED_IGNORED = {".env"}


def _template_root() -> Path:
    return Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)


def _templates() -> List[str]:
    return sorted(
        d.name
        for d in _template_root().iterdir()
        if d.is_dir() and d.name not in {"__pycache__", "modules"}
    )


def _shipped_files(template: str) -> List[str]:
    """Project-relative paths of the files the template ships."""
    root = _template_root() / template
    shipped = []
    for path in root.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(root).as_posix()
        if rel.endswith("-tpl"):
            rel = rel[: -len("-tpl")]
        shipped.append(rel)
    return sorted(shipped)


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
@pytest.mark.parametrize("template", _templates())
def test_generated_project_does_not_ignore_shipped_files(
    template: str, tmp_path: Path
) -> None:
    # given
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(tmp_path)
    options = ScaffoldOptions(
        project_name="gitignore-test",
        author="bnbong",
        author_email="bbbong9@gmail.com",
        description="gitignore testcase project",
        package_manager="pip",
        template=template,
        with_venv=False,
        with_install=False,
    )
    project = Path(ProjectScaffolder(settings, options).run().project_dir)

    # Isolate from the developer's global/system git config and excludes
    # file so only the generated project's .gitignore is evaluated.
    empty_excludes = tmp_path / "empty-excludes"
    empty_excludes.write_text("", encoding="utf-8")
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }

    def git(*args: str, stdin: str = "") -> "subprocess.CompletedProcess[str]":
        return subprocess.run(
            ["git", "-c", f"core.excludesFile={empty_excludes}", *args],
            cwd=project,
            env=env,
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def paths(output: str) -> "set[str]":
        # ``-z`` output is NUL-terminated and never quoted.
        return {path for path in output.split("\0") if path}

    assert git("init", "-q").returncode == 0

    shipped = [rel for rel in _shipped_files(template) if (project / rel).is_file()]
    assert shipped, f"{template}: no shipped files found in the generated project"

    # when: paths go through stdin NUL-separated (``-z``). A text-mode pipe
    # turns "\n" into "\r\n" on Windows, which would make git check the
    # literal path ".env.example\r" instead of ".env.example".
    checked = git(
        "check-ignore", "--no-index", "--stdin", "-z", stdin="\0".join(shipped)
    )
    assert checked.returncode in (0, 1), checked.stderr  # 1 = nothing ignored
    ignored_shipped = paths(checked.stdout) - EXPECTED_IGNORED
    ignored_anywhere = (
        paths(
            git("ls-files", "-z", "--others", "--ignored", "--exclude-standard").stdout
        )
        - EXPECTED_IGNORED
    )

    # then
    assert (
        not ignored_shipped
    ), f"{template}: .gitignore hides shipped files {sorted(ignored_shipped)}"
    assert (
        not ignored_anywhere
    ), f"{template}: generated files are git-ignored {sorted(ignored_anywhere)}"
    assert git("check-ignore", "-q", ".env").returncode == 0
