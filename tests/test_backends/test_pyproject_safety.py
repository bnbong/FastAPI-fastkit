# --------------------------------------------------------------------------
# pyproject.toml edits never lose or corrupt content fastkit does not own.
#
# Regression tests for the string/comment-blind dependency scanner, the
# splitter's false headers, the over-broad Poetry ownership, the silent
# overwrite of files the merge could not handle, and the semantic
# post-condition that backs all of them.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import copy
import tomllib
from pathlib import Path
from typing import Any, Dict, List, Tuple
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.main import _update_pyproject_dependencies
from fastapi_fastkit.backend.package_managers import pyproject as pyproject_module
from fastapi_fastkit.backend.package_managers.base import BasePackageManager
from fastapi_fastkit.backend.package_managers.pdm_manager import PdmManager
from fastapi_fastkit.backend.package_managers.poetry_manager import (
    PoetryManager,
    _poetry_tables,
)
from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    ensure_requires_python,
    merge_pyproject_tables,
    replace_project_dependencies,
    split_toml_tables,
)
from fastapi_fastkit.backend.package_managers.uv_manager import UvManager
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import DEFAULT_REQUIRES_PYTHON, FastkitConfig

DEPS = ["fastapi", "uvicorn[standard]"]

COMMENT_CLOSE = (
    '[project]\nname="mine"\ndependencies = [\n  "a", # drop ] later\n]\n\n'
    "[tool.black]\nline-length=120\n"
)
COMMENT_OPEN = (
    'dependencies = [\n  "a", # see [extras\n]\nrequires-python=">=3.12"\n'
    'keywords = ["k"] # ]'
)
BASIC_ML_DESCRIPTION = (
    'description = """\ndependencies = [ "evil" ]\n"""\ndependencies = ["real"]'
)
LITERAL_ML_DESCRIPTION = (
    "description = '''\ndependencies = [ 'evil' ]\n'''\ndependencies = ['real']"
)


def _write(project: Path, text: str) -> Path:
    path = project / "pyproject.toml"
    path.write_bytes(text.encode("utf-8"))
    return path


def _generate(manager_cls: type, project: Path) -> None:
    manager: BasePackageManager = manager_cls(str(project))
    manager.generate_dependency_file(DEPS, "proj", "a", "a@b", "desc")


# ------------------------------------------------------------------
# A. Unmergeable vs invalid existing files
# ------------------------------------------------------------------


@pytest.mark.parametrize("manager_cls", [UvManager, PdmManager])
class TestValidFilesAreNeverClobbered:
    def test_comment_with_bracket_in_dependencies(
        self, manager_cls: type, tmp_path: Path
    ) -> None:
        path = _write(tmp_path, COMMENT_CLOSE)

        _generate(manager_cls, tmp_path)

        data = tomllib.loads(path.read_text(encoding="utf-8"))
        assert data["project"]["name"] == "mine"
        assert data["project"]["dependencies"] == DEPS
        assert data["tool"]["black"] == {"line-length": 120}
        assert not (tmp_path / "pyproject.toml.bak").exists()

    def test_utf8_bom_is_dropped_and_content_kept(
        self, manager_cls: type, tmp_path: Path
    ) -> None:
        path = _write(
            tmp_path,
            '\ufeff[project]\nname="mine"\nversion="9"\ndependencies=["x"]\n\n'
            "[tool.black]\nline-length=120\n",
        )

        _generate(manager_cls, tmp_path)

        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf")
        data = tomllib.loads(raw.decode("utf-8"))
        assert data["project"]["name"] == "mine"
        assert data["project"]["version"] == "9"
        assert data["project"]["dependencies"] == DEPS
        assert data["tool"]["black"] == {"line-length": 120}

    def test_unsupported_project_shape_raises_and_leaves_file_untouched(
        self, manager_cls: type, tmp_path: Path
    ) -> None:
        original = 'project = {name="a", dependencies=["x"]}\n'
        path = _write(tmp_path, original)

        with pytest.raises(BackendExceptions, match="left unchanged"):
            _generate(manager_cls, tmp_path)

        assert path.read_text(encoding="utf-8") == original
        assert not (tmp_path / "pyproject.toml.bak").exists()


def test_poetry_unsupported_dotted_table_raises_and_leaves_file_untouched(
    tmp_path: Path,
) -> None:
    original = 'tool.poetry.name="a"\n[tool.black]\nx=1\n'
    path = _write(tmp_path, original)

    with pytest.raises(BackendExceptions, match="dotted keys or inline tables"):
        _generate(PoetryManager, tmp_path)

    assert path.read_text(encoding="utf-8") == original


# ------------------------------------------------------------------
# B. String- and comment-aware dependency replacement
# ------------------------------------------------------------------


class TestReplaceProjectDependencies:
    def test_bracket_in_comments_does_not_swallow_following_keys(self) -> None:
        content = f'[project]\nname="a"\n{COMMENT_OPEN}\n\n[tool.black]\nx=1\n'

        updated = replace_project_dependencies(content, DEPS)

        assert updated is not None
        project = tomllib.loads(updated)["project"]
        assert project["dependencies"] == DEPS
        assert project["requires-python"] == ">=3.12"
        assert project["keywords"] == ["k"]
        assert updated.endswith('keywords = ["k"] # ]\n\n[tool.black]\nx=1\n')

    @pytest.mark.parametrize(
        "body", [BASIC_ML_DESCRIPTION, LITERAL_ML_DESCRIPTION], ids=["basic", "literal"]
    )
    def test_key_inside_multiline_string_is_not_touched(self, body: str) -> None:
        content = f'[project]\nname="a"\n{body}\n'
        before = tomllib.loads(content)["project"]["description"]

        updated = replace_project_dependencies(content, DEPS)

        assert updated is not None
        project = tomllib.loads(updated)["project"]
        assert project["description"] == before
        assert project["dependencies"] == DEPS

    def test_key_in_another_table_is_not_touched(self) -> None:
        content = (
            '[tool.x]\ndependencies = ["other"]\n\n[project]\nname="a"\n'
            'dependencies = ["real"]\n'
        )

        updated = replace_project_dependencies(content, DEPS)

        assert updated is not None
        data = tomllib.loads(updated)
        assert data["tool"]["x"]["dependencies"] == ["other"]
        assert data["project"]["dependencies"] == DEPS

    def test_quoted_key_and_brackets_in_strings(self) -> None:
        content = (
            '[project]\nname="a"\n"dependencies"=["a; extra==\'[\'", "b"]\n'
            'version="1"\n'
        )

        updated = replace_project_dependencies(content, DEPS)

        assert updated is not None
        assert tomllib.loads(updated)["project"] == {
            "name": "a",
            "dependencies": DEPS,
            "version": "1",
        }

    def test_update_pyproject_dependencies_writes_valid_toml(
        self, tmp_path: Path
    ) -> None:
        path = _write(
            tmp_path,
            '[project]\nname="mine"\ndependencies = [\n  "a", # drop ] later\n'
            '  "b",\n]\n\n[tool.black]\nline-length=120\n',
        )

        assert _update_pyproject_dependencies(str(path), ["fastapi"]) is True

        data = tomllib.loads(path.read_text(encoding="utf-8"))
        assert data["project"] == {"name": "mine", "dependencies": ["fastapi"]}
        assert data["tool"]["black"] == {"line-length": 120}

    def test_update_pyproject_dependencies_leaves_unsupported_file_alone(
        self, tmp_path: Path
    ) -> None:
        original = 'project = {name="a", dependencies=["x"]}\n'
        path = _write(tmp_path, original)

        assert _update_pyproject_dependencies(str(path), ["fastapi"]) is False
        assert path.read_text(encoding="utf-8") == original


# ------------------------------------------------------------------
# C. The semantic post-condition catches scanner mistakes
# ------------------------------------------------------------------


class TestPostCondition:
    def test_replace_rejects_an_edit_that_loses_other_keys(self) -> None:
        content = '[project]\nname="a"\ndependencies = ["x"]\nversion = "1"\n'
        real = pyproject_module._statements

        def overreaching(block_text: str, has_header: bool) -> List[Any]:
            statements = real(block_text, has_header)
            for statement in statements:
                if statement.key == "dependencies":
                    # Pretend the array ran to the end of the table.
                    statement.value_end = len(block_text.rstrip("\n"))
            return statements

        with patch.object(pyproject_module, "_statements", overreaching):
            with pytest.raises(PyprojectMergeError, match="does not own"):
                replace_project_dependencies(content, DEPS)

    def test_merge_rejects_an_edit_that_loses_unowned_tables(self) -> None:
        existing = '[tool.poetry]\nname="a"\n\n[tool.black]\nx=1\n'
        real = pyproject_module._split_blocks

        def blind(content: str) -> List[Any]:
            blocks = real(content)
            # Pretend [tool.black] was part of the [tool.poetry] block.
            if len(blocks) == 3 and blocks[2].name == "tool.black":
                blocks[1].text += blocks[2].text
                del blocks[2]
            return blocks

        with patch.object(pyproject_module, "_split_blocks", blind):
            with pytest.raises(PyprojectMergeError, match="does not own"):
                merge_pyproject_tables(existing, '[tool.poetry]\nname = "b"\n')

    def test_invalid_result_is_rejected(self) -> None:
        with patch.object(
            pyproject_module, "render_dependency_array", lambda *_: "[ broken"
        ):
            with pytest.raises(PyprojectMergeError, match="invalid TOML"):
                replace_project_dependencies('[project]\ndependencies=["x"]\n', DEPS)


# ------------------------------------------------------------------
# D. Splitter false positives
# ------------------------------------------------------------------


class TestSplitter:
    def test_inline_array_on_its_own_line_is_not_a_header(self) -> None:
        content = '[tool.poetry]\nname="a"\nmatrix = [\n  ["x"]\n]\n[tool.black]\nx=1\n'

        names = [name for name, _ in split_toml_tables(content)]

        assert names == [None, "tool.poetry", "tool.black"]

    def test_quoted_header_parts_are_normalised(self) -> None:
        content = '[tool."poetry"]\nname="a"\n[ tool . "black" ]\nx=1\n'

        names = [name for name, _ in split_toml_tables(content)]

        assert names == [None, "tool.poetry", "tool.black"]

    def test_quoted_table_is_replaced_not_duplicated(self) -> None:
        merged = merge_pyproject_tables(
            '[tool."poetry"]\nname="a"\n[tool.black]\nx=1\n',
            '[tool.poetry]\nname = "b"\n',
        )

        assert tomllib.loads(merged) == {
            "tool": {"poetry": {"name": "b"}, "black": {"x": 1}}
        }

    def test_dotted_key_preamble_fails_closed(self) -> None:
        with pytest.raises(PyprojectMergeError, match="dotted keys"):
            merge_pyproject_tables(
                'tool.poetry.name="a"\n[tool.black]\nx=1\n',
                '[tool.poetry]\nname = "b"\n',
            )

    def test_inline_table_project_fails_closed(self) -> None:
        with pytest.raises(PyprojectMergeError, match="inline table"):
            replace_project_dependencies(
                'project = {name="a", dependencies=["x"]}\n', DEPS
            )


# ------------------------------------------------------------------
# E. Poetry only owns what it writes
# ------------------------------------------------------------------


def test_poetry_keeps_sources_scripts_other_groups_and_extra_keys(
    tmp_path: Path,
) -> None:
    path = _write(
        tmp_path,
        '[tool.poetry]\nname="a"\nhomepage = "https://example.com"\n'
        'matrix = [\n  ["x"]\n]\n\n'
        '[[tool.poetry.source]]\nname="private"\nurl="https://x"\n'
        'priority="primary"\n\n'
        '[tool.poetry.dependencies]\npython = "^3.12"\nold = "*"\n\n'
        '[tool.poetry.dependencies.pinned]\nversion = "1"\n\n'
        '[tool.poetry.group.docs.dependencies]\nmkdocs="*"\n\n'
        '[tool.poetry.scripts]\nserve="a:b"\n\n[tool.black]\nx=1\n',
    )

    _generate(PoetryManager, tmp_path)
    first = path.read_text(encoding="utf-8")
    _generate(PoetryManager, tmp_path)

    assert path.read_text(encoding="utf-8") == first
    poetry = tomllib.loads(first)["tool"]["poetry"]
    assert poetry["name"] == "proj"
    assert poetry["homepage"] == "https://example.com"
    assert poetry["matrix"] == [["x"]]
    assert poetry["source"] == [
        {"name": "private", "url": "https://x", "priority": "primary"}
    ]
    assert poetry["group"]["docs"]["dependencies"] == {"mkdocs": "*"}
    assert poetry["scripts"] == {"serve": "a:b"}
    # The dependency tables (sub-tables included) are regenerated.
    assert poetry["dependencies"] == {
        "python": "^3.12",
        "fastapi": "*",
        "uvicorn": {"version": "*", "extras": ["standard"]},
    }


# ------------------------------------------------------------------
# F. dynamic metadata
# ------------------------------------------------------------------


class TestDynamic:
    def test_dynamic_dependencies_are_not_added(self) -> None:
        content = '[project]\nname="a"\ndynamic = ["dependencies"]\n'

        assert (
            replace_project_dependencies(content, DEPS, insert_missing=True) == content
        )

    def test_dynamic_requires_python_is_not_added(self) -> None:
        content = '[project]\nname="a"\ndynamic = ["requires-python"]\n'

        assert ensure_requires_python(content) == content

    def test_manager_respects_dynamic(self, tmp_path: Path) -> None:
        original = (
            '[project]\nname="a"\ndynamic = ["dependencies", "requires-python"]\n'
        )
        path = _write(tmp_path, original)

        _generate(UvManager, tmp_path)

        assert path.read_text(encoding="utf-8") == original


# ------------------------------------------------------------------
# Property: every template, every manager, every encoding variant
# ------------------------------------------------------------------

_TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
_TEMPLATES = sorted(
    d.name for d in _TEMPLATE_ROOT.iterdir() if (d / "pyproject.toml-tpl").is_file()
)
_POETRY_REGENERATED_KEYS = (
    "name",
    "version",
    "description",
    "authors",
    "readme",
    "license",
    "packages",
    # Written instead of ``packages`` for a template without [build-system].
    "package-mode",
)


def _remove(doc: Dict[str, Any], path: Tuple[str, ...]) -> None:
    node: Any = doc
    for part in path[:-1]:
        node = node.get(part, {}) if isinstance(node, dict) else {}
    if isinstance(node, dict):
        node.pop(path[-1], None)


def _without_owned(
    data: Dict[str, Any], manager_cls: type, before: Dict[str, Any]
) -> Dict[str, Any]:
    doc = copy.deepcopy(data)
    if manager_cls is PoetryManager:
        for key in _POETRY_REGENERATED_KEYS:
            _remove(doc, ("tool", "poetry", key))
        _remove(doc, ("tool", "poetry", "dependencies"))
        _remove(doc, ("tool", "poetry", "group", "dev", "dependencies"))
        _remove(doc, ("build-system",))
        for path in (
            ("tool", "poetry", "group", "dev"),
            ("tool", "poetry", "group"),
            ("tool", "poetry"),
        ):
            node: Any = doc
            for part in path:
                node = node.get(part) if isinstance(node, dict) else None
            if node == {}:
                _remove(doc, path)
    else:
        _remove(doc, ("project", "dependencies"))
        if "requires-python" not in before.get("project", {}):
            _remove(doc, ("project", "requires-python"))
    return doc


def test_every_template_is_covered() -> None:
    assert len(_TEMPLATES) == 10


@pytest.mark.parametrize("bom", [False, True], ids=["nobom", "bom"])
@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["lf", "crlf"])
@pytest.mark.parametrize(
    "manager_cls", [UvManager, PdmManager, PoetryManager], ids=["uv", "pdm", "poetry"]
)
@pytest.mark.parametrize("template", _TEMPLATES)
def test_template_pyproject_keeps_everything_but_owned_parts(
    template: str, manager_cls: type, eol: str, bom: bool, tmp_path: Path
) -> None:
    raw = (_TEMPLATE_ROOT / template / "pyproject.toml-tpl").read_bytes()
    text = raw.decode("utf-8").replace("\r\n", "\n")
    before = tomllib.loads(text)
    path = _write(tmp_path, ("\ufeff" if bom else "") + text.replace("\n", eol))

    _generate(manager_cls, tmp_path)
    first = path.read_bytes()
    _generate(manager_cls, tmp_path)

    assert path.read_bytes() == first, "second run must be a no-op"
    assert not first.startswith(b"\xef\xbb\xbf")
    if eol == "\r\n":
        assert first.count(b"\n") == first.count(b"\r\n")
    else:
        assert b"\r\n" not in first
    after = tomllib.loads(first.decode("utf-8"))
    assert _without_owned(after, manager_cls, before) == _without_owned(
        before, manager_cls, before
    )
    if manager_cls is PoetryManager:
        deps = after["tool"]["poetry"]["dependencies"]
        assert sorted(name for name in deps if name != "python") == [
            "fastapi",
            "uvicorn",
        ]
    else:
        assert after["project"]["dependencies"] == DEPS
        assert after["project"]["requires-python"] == before["project"].get(
            "requires-python", DEFAULT_REQUIRES_PYTHON
        )
