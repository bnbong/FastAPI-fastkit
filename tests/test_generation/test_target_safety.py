# --------------------------------------------------------------------------
# Testcases of generate() in a directory that already has content: symlinks
# are never written through and an existing .env is never replaced.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from fastapi_fastkit.core.settings import settings
from fastapi_fastkit.generation import (
    GenerationError,
    GenerationSpec,
    ProjectInfo,
    generate,
    plan,
)
from fastapi_fastkit.generation.pipeline import symlinked_targets


def _symlink(target: Path, link: Path, *, directory: bool = False) -> None:
    try:
        os.symlink(target, link, target_is_directory=directory)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available")


def _hello() -> GenerationSpec:
    return GenerationSpec(ProjectInfo("hello"), "fastapi-hello")


def test_a_symlinked_destination_file_is_refused(tmp_path: Path) -> None:
    # given
    target = tmp_path / "p"
    target.mkdir()
    outside = tmp_path / "outside.md"
    outside.write_text("keep\n")
    _symlink(outside, target / "README.md")

    # when
    with pytest.raises(GenerationError, match="README.md"):
        generate(_hello(), target)

    # then: refused before anything was written
    assert outside.read_text() == "keep\n"
    assert [p.name for p in target.iterdir()] == ["README.md"]


def test_a_dangling_symlink_is_refused(tmp_path: Path) -> None:
    target = tmp_path / "p"
    target.mkdir()
    _symlink(tmp_path / "nowhere.py", target / "main.py")

    with pytest.raises(GenerationError, match="main.py"):
        generate(_hello(), target)

    assert not (tmp_path / "nowhere.py").exists()


def test_a_directory_link_leading_outside_is_refused(tmp_path: Path) -> None:
    target = tmp_path / "p"
    target.mkdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    _symlink(outside, target / "tests", directory=True)

    with pytest.raises(GenerationError, match="tests"):
        generate(_hello(), target)

    assert list(outside.iterdir()) == []


def test_a_directory_link_staying_inside_is_allowed(tmp_path: Path) -> None:
    # given
    target = tmp_path / "p"
    (target / "real-tests").mkdir(parents=True)
    _symlink(target / "real-tests", target / "tests", directory=True)

    # when
    generate(_hello(), target)

    # then
    assert any((target / "real-tests").iterdir())


def test_symlinked_targets_lists_project_relative_paths(tmp_path: Path) -> None:
    (tmp_path / "plain.txt").write_text("x")
    _symlink(tmp_path / "plain.txt", tmp_path / "link.txt")

    found = symlinked_targets(str(tmp_path), ["plain.txt", "link.txt", "a/b.py"])

    assert found == ["link.txt"]


def _template_root_with_env(tmp_path: Path) -> str:
    root = tmp_path / "templates"
    shutil.copytree(
        os.path.join(settings.FASTKIT_TEMPLATE_ROOT, "fastapi-hello"),
        root / "custom-env",
    )
    (root / "custom-env" / ".env-tpl").write_text("SECRET_KEY=from-template\n")
    return str(root)


def test_a_template_env_never_replaces_an_existing_env(tmp_path: Path) -> None:
    # given
    root = _template_root_with_env(tmp_path)
    target = tmp_path / "p"
    target.mkdir()
    (target / ".env").write_text("SECRET_KEY=mine\n")
    spec = GenerationSpec(ProjectInfo("p"), "custom-env")

    # when
    planned = plan(spec, target, template_root=root)
    result = generate(spec, target, template_root=root)

    # then
    assert (target / ".env").read_text() == "SECRET_KEY=mine\n"
    assert ".env" not in planned.files
    assert ".env" not in result.files
    kept = [m.text for m in result.messages if "Keeping the existing .env" in m.text]
    assert len(kept) == 1


def test_a_template_env_is_copied_into_a_fresh_directory(tmp_path: Path) -> None:
    root = _template_root_with_env(tmp_path)
    target = tmp_path / "p"

    result = generate(
        GenerationSpec(ProjectInfo("p"), "custom-env"), target, template_root=root
    )

    assert (target / ".env").read_text() == "SECRET_KEY=from-template\n"
    assert ".env" in result.files


def test_a_linked_core_module_the_template_does_not_ship_is_refused(
    tmp_path: Path,
) -> None:
    # given: generation rewrites an existing src/main.py even when the
    # template ships main.py at the root
    target = tmp_path / "p"
    (target / "src").mkdir(parents=True)
    outside = tmp_path / "main.py"
    outside.write_text("app = None\n")
    _symlink(outside, target / "src" / "main.py")

    # when
    with pytest.raises(GenerationError, match="src/main.py"):
        generate(_hello(), target)

    # then
    assert outside.read_text() == "app = None\n"


def test_an_unrelated_directory_link_is_allowed(tmp_path: Path) -> None:
    # given: nothing generation writes lives under ``src`` for this template
    target = tmp_path / "p"
    target.mkdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    _symlink(outside, target / "src", directory=True)

    # when
    generate(_hello(), target)

    # then
    assert list(outside.iterdir()) == []
    assert (target / "main.py").is_file()


@pytest.mark.parametrize("name", [".ENV-tpl", ".Env"])
def test_a_differently_cased_template_env_never_replaces_the_env(
    tmp_path: Path, name: str
) -> None:
    # given: on a case-insensitive file system ``.ENV`` is the user's ``.env``
    root = tmp_path / "templates"
    shutil.copytree(
        os.path.join(settings.FASTKIT_TEMPLATE_ROOT, "fastapi-hello"),
        root / "custom-env",
    )
    (root / "custom-env" / name).write_text("SECRET_KEY=from-template\n")
    target = tmp_path / "p"
    target.mkdir()
    (target / ".env").write_text("SECRET_KEY=mine\n")
    spec = GenerationSpec(ProjectInfo("p"), "custom-env")

    # when
    generate(spec, target, template_root=str(root))

    # then
    assert (target / ".env").read_text() == "SECRET_KEY=mine\n"


def _junction(target: Path, link: Path) -> None:
    try:
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    except (ImportError, AttributeError, OSError):
        pytest.skip("directory junctions are not available")


def test_a_junction_leading_outside_is_refused(tmp_path: Path) -> None:
    target = tmp_path / "p"
    target.mkdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    _junction(outside, target / "tests")

    with pytest.raises(GenerationError, match="tests"):
        generate(_hello(), target)

    assert list(outside.iterdir()) == []


def test_symlinked_targets_treats_a_junction_like_a_directory_link(
    tmp_path: Path,
) -> None:
    # Junctions exist only on Windows; elsewhere the check is simulated.
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    project = tmp_path / "p"
    (project / "tests").mkdir(parents=True)
    real_realpath = os.path.realpath

    def realpath(path: object, *args: object, **kwargs: object) -> str:
        if os.fspath(path) == str(project / "tests"):  # type: ignore[arg-type]
            return str(outside)
        return real_realpath(path, *args, **kwargs)  # type: ignore[arg-type]

    with (
        patch(
            "fastapi_fastkit.generation.pipeline.os.path.isjunction",
            side_effect=lambda path: os.fspath(path) == str(project / "tests"),
        ),
        patch("os.path.realpath", side_effect=realpath),
    ):
        found = symlinked_targets(str(project), ["tests/test_main.py", "main.py"])

    assert found == ["tests"]
