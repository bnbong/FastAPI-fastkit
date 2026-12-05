# --------------------------------------------------------------------------
# Testcases of executable bits on generated files.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import stat
from pathlib import Path

import pytest

from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import GenerationSpec, ProjectInfo, generate
from fastapi_fastkit.utils.filemodes import is_executable_path, mark_executable
from fastapi_fastkit.utils.platform import is_windows

posix_only = pytest.mark.skipif(is_windows(), reason="POSIX file modes")


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


@pytest.mark.parametrize(
    ("relpath", "expected"),
    [
        ("scripts/test.sh", True),
        ("scripts\\lint.sh", True),
        ("run.sh", True),
        ("scripts/test.sh.bak", False),
        ("README.md", False),
        ("Makefile", False),
    ],
)
def test_is_executable_path(relpath: str, expected: bool) -> None:
    assert is_executable_path(relpath) is expected


@posix_only
@pytest.mark.parametrize(
    ("before", "after"),
    [(0o644, 0o755), (0o600, 0o700), (0o640, 0o750), (0o200, 0o200)],
)
def test_mark_executable_adds_x_only_where_r_is_set(
    tmp_path: Path, before: int, after: int
) -> None:
    # given
    target = tmp_path / "script.sh"
    target.write_text("echo hi\n")
    target.chmod(before)

    # when
    mark_executable(target)

    # then
    assert _mode(target) == after


def _templates_with_scripts() -> list[str]:
    root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
    return sorted(
        d.name for d in root.iterdir() if d.is_dir() and any(d.glob("scripts/*.sh-tpl"))
    )


def test_some_templates_ship_scripts() -> None:
    assert _templates_with_scripts()


@posix_only
@pytest.mark.parametrize("template", _templates_with_scripts())
def test_generated_template_scripts_are_executable(
    template: str, tmp_path: Path
) -> None:
    # when
    result = generate(
        GenerationSpec(project=ProjectInfo(name="modes"), template=template),
        tmp_path / "modes",
    )

    # then
    scripts = sorted((tmp_path / "modes" / "scripts").glob("*.sh"))
    assert scripts
    for script in scripts:
        assert os.access(script, os.X_OK), script
    assert not os.access(tmp_path / "modes" / "README.md", os.X_OK)
    assert "scripts/test.sh" in result.files


@posix_only
def test_overlay_migrate_script_is_executable(tmp_path: Path) -> None:
    # when
    generate(
        GenerationSpec(
            project=ProjectInfo(name="migrations"),
            template="fastapi-domain-starter",
            preset="domain-starter",
            features={"database": "PostgreSQL", "migrations": "Alembic"},
            dependency_files="generated",
        ),
        tmp_path / "migrations",
    )

    # then
    assert os.access(tmp_path / "migrations" / "scripts" / "migrate.sh", os.X_OK)


@posix_only
def test_template_file_mode_does_not_leak(tmp_path: Path) -> None:
    """A non-script file that is 0755 in the template is not executable."""
    # given
    root = tmp_path / "templates"
    template = root / "tiny"
    template.mkdir(parents=True)
    (template / "pyproject.toml-tpl").write_text(
        '[project]\nname = "<project_name>"\nversion = "0.1.0"\n'
        'dependencies = ["fastapi"]\n'
    )
    (template / "main.py-tpl").write_text("app = None\n")
    (template / "main.py-tpl").chmod(0o755)

    # when
    generate(
        GenerationSpec(project=ProjectInfo(name="tiny"), template="tiny"),
        tmp_path / "out",
        template_root=str(root),
    )

    # then
    assert not os.access(tmp_path / "out" / "main.py", os.X_OK)
