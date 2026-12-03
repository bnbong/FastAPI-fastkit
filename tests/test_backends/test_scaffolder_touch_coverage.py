# --------------------------------------------------------------------------
# Every file a run changes in an existing directory is one the scaffolder
# link-checks and snapshots, and a failed run restores all of it.
#
# For each template, stack and preset (with a feature-rich config) and each
# package manager, a run into an empty directory shows which paths a run
# touches. A second directory is pre-filled with a sentinel at each of
# those paths (and at the README / .env.example a project may already have);
# a successful run there may change only paths the scaffolder lists, and a
# run that fails at the very end must leave the directory exactly as it was.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import shutil
import stat
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig, settings

_SENTINEL = b"# fastkit sentinel\n"
#: A settings module a single module's main.py can import from: an in-place
#: run refuses one that binds no ``settings`` (see
#: test_single_file_wiring.py), which is not what this test is about.
_SETTINGS_MODULE = "src/core/config.py"
_SETTINGS_SENTINEL = _SENTINEL + b"settings = None\n"

#: Files a user's directory commonly has that generation may also touch.
_USER_FILES = ("README.md", ".env.example")

_RICH_CONFIG: Dict[str, Any] = {
    "database": "PostgreSQL",
    "authentication": "JWT",
    "async_tasks": "Celery",
    "testing": "Coverage",
    "caching": "Redis",
    "monitoring": "Prometheus",
    "migrations": "Alembic",
    "logging": "structured",
    "utilities": ["Rate-Limiting", "WebSocket"],
    "tooling": ["ruff", "pre-commit", "github-actions", "makefile", "devcontainer"],
    "deployment": ["Docker", "docker-compose"],
}

_MANAGERS = sorted(settings.SUPPORTED_PACKAGE_MANAGERS)

#: fastkit 1.x's stack lists (stack mode stays in the generation API).
_STACKS: Dict[str, List[str]] = {
    "minimal": ["fastapi", "uvicorn", "pydantic", "pydantic-settings"],
    "standard": [
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "alembic",
        "pytest",
        "pydantic",
        "pydantic-settings",
    ],
}


def _cases() -> List[Tuple[str, Dict[str, Any]]]:
    catalog = load_catalog()
    cases: List[Tuple[str, Dict[str, Any]]] = []
    for template in catalog.templates:
        cases.append((f"template-{template.id}", {"template": template.id}))
    for stack, deps in _STACKS.items():
        cases.append(
            (
                f"stack-{stack}",
                {"template": "fastapi-single-module", "dependencies": list(deps)},
            )
        )
    for preset in catalog.presets:
        cases.append(
            (
                f"preset-{preset.id}",
                {
                    "template": preset.template,
                    "preset_id": preset.id,
                    "config": dict(_RICH_CONFIG, architecture_preset=preset.id),
                    "dependencies": ["fastapi", "uvicorn"],
                },
            )
        )
        # A custom template without README.md and with an empty directory.
        cases.append(
            (
                f"custom-{preset.id}",
                {
                    "template": "custom",
                    "custom_base": preset.template,
                    "preset_id": preset.id,
                    "config": dict(_RICH_CONFIG, architecture_preset=preset.id),
                    "dependencies": ["fastapi", "uvicorn"],
                },
            )
        )
    return cases


_CASES = _cases()


def _custom_root(base: str) -> str:
    root = Path(os.environ["FASTKIT_TOUCH_ROOT"]) / f"templates-{base}"
    if not root.exists():
        template = root / "custom"
        shutil.copytree(os.path.join(settings.FASTKIT_TEMPLATE_ROOT, base), template)
        for readme in template.glob("README.md*"):
            readme.unlink()
        (template / "static" / "empty").mkdir(parents=True)
    return str(root)


def _scaffolder(workspace: Path, manager: str, case: Dict[str, Any]) -> Any:
    case = dict(case)
    config = FastkitConfig()
    config.USER_WORKSPACE = str(workspace)
    base = case.pop("custom_base", None)
    if base is not None:
        config.FASTKIT_TEMPLATE_ROOT = _custom_root(base)
    options = ScaffoldOptions(
        project_name="demo",
        author="me",
        author_email="me@example.com",
        description="touch coverage",
        package_manager=manager,
        create_project_folder=False,
        assume_yes=True,
        with_venv=False,
        with_install=False,
        **case,
    )
    return ProjectScaffolder(config, options)


def _tree(root: Path) -> Dict[str, Optional[Tuple[bytes, int]]]:
    """Path -> (bytes, mode) for files, None for directories."""
    found: Dict[str, Optional[Tuple[bytes, int]]] = {}
    for path in root.rglob("*"):
        key = path.relative_to(root).as_posix()
        if path.is_dir() and not path.is_symlink():
            found[key] = None
        else:
            found[key] = (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
    return found


def _prefill(root: Path, touched: Dict[str, Optional[Tuple[bytes, int]]]) -> None:
    root.mkdir()
    for relpath, entry in sorted(touched.items()):
        path = root / relpath
        if entry is None:
            path.mkdir(parents=True, exist_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(
                _SETTINGS_SENTINEL if relpath == _SETTINGS_MODULE else _SENTINEL
            )
    for relpath in _USER_FILES:
        if not (root / relpath).exists():
            (root / relpath).write_bytes(_SENTINEL)


def _fail_at_the_end(*args: Any, **kwargs: Any) -> str:
    raise RuntimeError("forced failure after generation")


@pytest.mark.parametrize("manager", _MANAGERS)
@pytest.mark.parametrize(
    "case", [case for _, case in _CASES], ids=[i for i, _ in _CASES]
)
def test_every_changed_file_is_listed_and_restored(
    tmp_path: Path, manager: str, case: Dict[str, Any], monkeypatch: Any
) -> None:
    monkeypatch.setenv("FASTKIT_TOUCH_ROOT", str(tmp_path))
    # given: the paths a run touches
    empty = tmp_path / "empty"
    empty.mkdir()
    _scaffolder(empty, manager, case).run()
    touched = _tree(empty)

    # when: a successful run over sentinels
    filled = tmp_path / "filled"
    _prefill(filled, touched)
    before = _tree(filled)
    scaffolder = _scaffolder(filled, manager, case)
    listed = set(scaffolder._writable_paths(manager))
    scaffolder.run()
    after = _tree(filled)

    # then: whatever changed was listed
    changed = sorted(
        relpath
        for relpath in set(before) | set(after)
        if before.get(relpath, "missing") != after.get(relpath, "missing")
        and after.get(relpath, ()) is not None
    )
    assert [relpath for relpath in changed if relpath not in listed] == []

    # when: the same run fails at the very end
    failing = tmp_path / "failing"
    _prefill(failing, touched)
    with patch.object(ProjectScaffolder, "_setup_environment", _fail_at_the_end):
        with pytest.raises(RuntimeError, match="forced failure"):
            _scaffolder(failing, manager, case).run()

    # then: everything is as it was
    assert _tree(failing) == before

    # and a pre-existing empty directory is empty again
    bare = tmp_path / "bare"
    bare.mkdir()
    with patch.object(ProjectScaffolder, "_setup_environment", _fail_at_the_end):
        with pytest.raises(RuntimeError, match="forced failure"):
            _scaffolder(bare, manager, case).run()
    assert sorted(os.listdir(bare)) == []
