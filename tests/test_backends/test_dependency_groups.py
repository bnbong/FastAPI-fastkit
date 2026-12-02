# --------------------------------------------------------------------------
# [dependency-groups] editing (PEP 735): replace_dependency_group keeps every
# byte it does not own, and declared_dependency_group reads the group back.
# replace_declared_optional_dependencies keeps a template's ``dev`` extra
# equal to the group.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import tomllib
from pathlib import Path
from typing import List

import pytest

from fastapi_fastkit.backend.package_managers.pyproject import (
    PyprojectMergeError,
    declared_dependency_group,
    replace_declared_optional_dependencies,
    replace_dependency_group,
)
from fastapi_fastkit.core.settings import FastkitConfig

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)

BEFORE_GROUPS = """\
# A template pyproject: comments and layout must survive.
[project]
name = "demo"
version = "0.1.0"
dependencies = [
    "fastapi>=0.141.1",  # the web framework
]

"""

AFTER_GROUPS = """
[tool.black]
line-length = 88
extend-exclude = '''
[dependency-groups]
dev = ["not-a-table"]
'''
"""

DEV_GROUP = """\
[dependency-groups]
# Tools for tests and linting.
dev = [
    "pytest>=9.1.1",  # tests
    "httpx>=0.28.1",
]
docs = ["mkdocs"]
"""

DOCUMENT = BEFORE_GROUPS + DEV_GROUP + AFTER_GROUPS


def _group(content: str, group: str = "dev") -> List[str]:
    return list(tomllib.loads(content)["dependency-groups"][group])


class TestReplaceDependencyGroup:
    def test_replaces_the_group_and_keeps_everything_else(self) -> None:
        updated = replace_dependency_group(
            DOCUMENT, "dev", ["pytest>=9.1.1", "httpx>=0.28.1", "ruff"]
        )

        assert _group(updated) == ["pytest>=9.1.1", "httpx>=0.28.1", "ruff"]
        assert updated.startswith(BEFORE_GROUPS)
        assert updated.endswith('docs = ["mkdocs"]\n' + AFTER_GROUPS)
        assert "# Tools for tests and linting.\n" in updated
        assert _group(updated, "docs") == ["mkdocs"]

    def test_renders_one_entry_per_line_like_the_templates(self) -> None:
        updated = replace_dependency_group(DOCUMENT, "dev", ["pytest", "ruff"])

        assert 'dev = [\n    "pytest",\n    "ruff",\n]' in updated

    def test_equal_group_returns_the_text_unchanged(self) -> None:
        assert (
            replace_dependency_group(
                DOCUMENT, "dev", ["pytest>=9.1.1", "httpx>=0.28.1"]
            )
            is DOCUMENT
        )

    def test_adds_a_missing_group_to_the_existing_table(self) -> None:
        updated = replace_dependency_group(DOCUMENT, "lint", ["ruff"])

        assert _group(updated, "lint") == ["ruff"]
        assert _group(updated) == ["pytest>=9.1.1", "httpx>=0.28.1"]
        assert updated.startswith(BEFORE_GROUPS + DEV_GROUP)

    def test_creates_the_table_at_the_end_when_missing(self) -> None:
        content = BEFORE_GROUPS + AFTER_GROUPS.lstrip("\n")
        updated = replace_dependency_group(content, "dev", ["pytest"])

        assert updated.startswith(content.rstrip("\n") + "\n\n")
        assert updated.endswith('[dependency-groups]\ndev = [\n    "pytest",\n]\n')
        assert _group(updated) == ["pytest"]

    def test_creates_the_table_in_a_file_without_trailing_newline(self) -> None:
        updated = replace_dependency_group('[project]\nname = "x"', "dev", ["pytest"])

        assert updated == (
            '[project]\nname = "x"\n\n[dependency-groups]\ndev = [\n    "pytest",\n]\n'
        )

    def test_creates_the_table_in_an_empty_file(self) -> None:
        assert replace_dependency_group("", "dev", ["pytest"]) == (
            '[dependency-groups]\ndev = [\n    "pytest",\n]\n'
        )

    def test_missing_group_with_no_entries_is_left_out(self) -> None:
        content = BEFORE_GROUPS
        assert replace_dependency_group(content, "dev", []) is content

    def test_existing_group_can_be_emptied(self) -> None:
        updated = replace_dependency_group(DOCUMENT, "dev", [])

        assert _group(updated) == []
        assert "dev = []\n" in updated

    def test_keeps_crlf_line_endings(self) -> None:
        content = DOCUMENT.replace("\n", "\r\n")
        updated = replace_dependency_group(content, "dev", ["pytest", "ruff"])

        assert updated.count("\r\n") == updated.count("\n")
        assert _group(updated) == ["pytest", "ruff"]

    def test_quoted_table_header_is_found(self) -> None:
        content = '["dependency-groups"]\ndev = ["pytest"]\n'
        updated = replace_dependency_group(content, "dev", ["pytest", "ruff"])

        assert updated.startswith('["dependency-groups"]\n')
        assert _group(updated) == ["pytest", "ruff"]

    def test_group_name_that_needs_quoting(self) -> None:
        updated = replace_dependency_group(BEFORE_GROUPS, "dev tools", ["pytest"])

        assert '"dev tools" = [' in updated
        assert _group(updated, "dev tools") == ["pytest"]

    def test_include_group_entries_are_kept_in_place(self) -> None:
        content = '[dependency-groups]\ndev = [{include-group = "test"}]\n'
        updated = replace_dependency_group(content, "dev", ["pytest"])

        assert _group(updated) == [{"include-group": "test"}, "pytest"]

    @pytest.mark.parametrize(
        ("entries", "expected"),
        [
            (
                ["black", "ruff", "mypy"],
                ["black", {"include-group": "lint"}, "ruff", "mypy"],
            ),
            (["black"], ["black", {"include-group": "lint"}]),
            ([], [{"include-group": "lint"}]),
        ],
    )
    def test_strings_are_replaced_around_include_group_entries(
        self, entries: List[str], expected: List[object]
    ) -> None:
        content = (
            "[dependency-groups]\n"
            'lint = ["ruff"]\n'
            'dev = ["pytest", {include-group = "lint"}, "httpx"]\n'
        )

        updated = replace_dependency_group(content, "dev", entries)

        assert _group(updated) == expected
        assert _group(updated, "lint") == ["ruff"]

    def test_group_equal_up_to_include_entries_is_unchanged(self) -> None:
        content = '[dependency-groups]\ndev = ["pytest", {include-group = "lint"}]\n'

        assert replace_dependency_group(content, "dev", ["pytest"]) is content

    def test_refuses_a_table_entry_it_cannot_render(self) -> None:
        content = '[dependency-groups]\ndev = ["pytest", {include-group = 3}]\n'

        with pytest.raises(PyprojectMergeError, match="cannot be rewritten"):
            replace_dependency_group(content, "dev", ["ruff"])

    @pytest.mark.parametrize(
        "content",
        [
            'dependency-groups.dev = ["pytest"]\n',
            'dependency-groups = {dev = ["pytest"]}\n',
            '[dependency-groups]\n[dependency-groups.dev]\nx = ["pytest"]\n',
            'dependency-groups = "nonsense"\n',
        ],
        ids=["dotted-keys", "inline-table", "group-sub-table", "not-a-table"],
    )
    def test_refuses_a_layout_it_cannot_edit_safely(self, content: str) -> None:
        with pytest.raises(PyprojectMergeError):
            replace_dependency_group(content, "dev", ["ruff"])

    def test_refuses_invalid_toml(self) -> None:
        with pytest.raises(PyprojectMergeError):
            replace_dependency_group("[project\n", "dev", ["ruff"])

    @pytest.mark.parametrize(
        "template", ["fastapi-sqlmodel", "fastapi-auth-jwt", "fastapi-llm-agent"]
    )
    def test_template_file_is_byte_identical_when_the_group_is_kept(
        self, template: str
    ) -> None:
        content = (TEMPLATE_ROOT / template / "pyproject.toml-tpl").read_text(
            encoding="utf-8"
        )
        dev = declared_dependency_group(content, "dev")

        assert dev
        assert replace_dependency_group(content, "dev", dev) is content
        extended = replace_dependency_group(content, "dev", [*dev, "ruff"])
        assert declared_dependency_group(extended, "dev") == [*dev, "ruff"]
        # Only the group's own lines changed.
        assert extended.replace('    "ruff",\n', "", 1) == content


class TestDeclaredDependencyGroup:
    def test_reads_the_string_entries(self) -> None:
        assert declared_dependency_group(DOCUMENT, "dev") == [
            "pytest>=9.1.1",
            "httpx>=0.28.1",
        ]
        assert declared_dependency_group(DOCUMENT, "docs") == ["mkdocs"]

    def test_skips_include_group_tables(self) -> None:
        content = '[dependency-groups]\ndev = ["pytest", {include-group = "docs"}]\n'
        assert declared_dependency_group(content, "dev") == ["pytest"]

    @pytest.mark.parametrize(
        "content",
        [
            BEFORE_GROUPS,
            '[dependency-groups]\ndocs = ["mkdocs"]\n',
            'dependency-groups = "nonsense"\n',
            '[dependency-groups]\ndev = "pytest"\n',
        ],
        ids=["no-table", "no-group", "table-not-a-table", "group-not-a-list"],
    )
    def test_missing_or_malformed_group_is_empty(self, content: str) -> None:
        assert declared_dependency_group(content, "dev") == []

    def test_invalid_toml_raises(self) -> None:
        with pytest.raises(PyprojectMergeError):
            declared_dependency_group("[project\n", "dev")


EXTRAS = """\
[project]
name = "demo"
dependencies = ["fastapi"]

[project.optional-dependencies]
# Drivers, then the tools.
postgresql = ["asyncpg>=0.31.0"]
dev = [
    "pytest>=9.1.1",  # tests
    "httpx>=0.28.1",
]

[dependency-groups]
dev = ["pytest>=9.1.1", "httpx>=0.28.1"]
"""


class TestReplaceDeclaredOptionalDependencies:
    def test_replaces_the_extra_and_keeps_everything_else(self) -> None:
        # when
        updated = replace_declared_optional_dependencies(
            EXTRAS, "dev", ["pytest>=9.1.1", "httpx>=0.28.1", "ruff"]
        )

        # then
        data = tomllib.loads(updated)
        assert data["project"]["optional-dependencies"]["dev"] == [
            "pytest>=9.1.1",
            "httpx>=0.28.1",
            "ruff",
        ]
        assert data["project"]["optional-dependencies"]["postgresql"] == [
            "asyncpg>=0.31.0"
        ]
        assert "# Drivers, then the tools." in updated
        before, _, after = EXTRAS.partition("dev = [\n")
        assert updated.startswith(before)
        assert updated.endswith(after.partition("]\n")[2])

    @pytest.mark.parametrize(
        "content",
        [
            BEFORE_GROUPS,
            '[project]\nname = "x"\n\n[project.optional-dependencies]\n'
            'docs = ["mkdocs"]\n',
            'name = "not a project"\n',
        ],
        ids=["no-extras", "other-extra-only", "no-project"],
    )
    def test_a_missing_extra_is_not_added(self, content: str) -> None:
        assert replace_declared_optional_dependencies(content, "dev", ["ruff"]) is (
            content
        )

    def test_an_equal_extra_leaves_the_text_untouched(self) -> None:
        assert (
            replace_declared_optional_dependencies(
                EXTRAS, "dev", ["pytest>=9.1.1", "httpx>=0.28.1"]
            )
            is EXTRAS
        )

    def test_keeps_crlf_line_endings(self) -> None:
        content = EXTRAS.replace("\n", "\r\n")

        updated = replace_declared_optional_dependencies(content, "dev", ["ruff"])

        assert updated.count("\r\n") == updated.count("\n")
        assert tomllib.loads(updated)["project"]["optional-dependencies"]["dev"] == [
            "ruff"
        ]

    @pytest.mark.parametrize(
        "content",
        [
            '[project]\nname = "x"\noptional-dependencies = {dev = ["pytest"]}\n',
            '[project]\nname = "x"\noptional-dependencies.dev = ["pytest"]\n',
            '[project]\nname = "x"\n\n[project.optional-dependencies.dev]\n'
            'x = "pytest"\n',
        ],
        ids=["inline-table", "dotted-key", "extra-sub-table"],
    )
    def test_refuses_a_layout_it_cannot_edit_safely(self, content: str) -> None:
        with pytest.raises(PyprojectMergeError):
            replace_declared_optional_dependencies(content, "dev", ["ruff"])

    def test_refuses_invalid_toml(self) -> None:
        with pytest.raises(PyprojectMergeError):
            replace_declared_optional_dependencies("[project\n", "dev", ["ruff"])

    @pytest.mark.parametrize(
        "template",
        sorted(
            path.parent.name
            for path in TEMPLATE_ROOT.glob("*/pyproject.toml-tpl")
            if "optional-dependencies" in path.read_text(encoding="utf-8")
        ),
    )
    def test_template_extra_follows_the_dev_list(self, template: str) -> None:
        content = (TEMPLATE_ROOT / template / "pyproject.toml-tpl").read_text(
            encoding="utf-8"
        )
        dev = declared_dependency_group(content, "dev")

        extended = replace_declared_optional_dependencies(
            content, "dev", [*dev, "ruff"]
        )

        extras = tomllib.loads(extended)["project"]["optional-dependencies"]
        assert extras["dev"] == [*dev, "ruff"]
        assert declared_dependency_group(extended, "dev") == dev


TEMPLATE_DEV_DECLARATIONS = """\
[project]
name = "demo"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["fastapi"]

[project.optional-dependencies]
dev = ["pytest"]

[dependency-groups]
dev = ["pytest", {include-group = "lint"}]
lint = ["ruff"]
"""


class TestManagersKeepDevDeclarationsEqual:
    """Every manager, called directly, keeps the ``dev`` extra equal to the
    final dev list (PDM installs the extra and ignores the group otherwise)."""

    @pytest.mark.parametrize("manager", ["pip", "uv", "pdm", "poetry"])
    def test_existing_dev_extra_follows_the_dev_list(
        self, tmp_path: Path, manager: str
    ) -> None:
        from fastapi_fastkit.backend.main import generate_dependency_file_with_manager

        # given
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(TEMPLATE_DEV_DECLARATIONS, encoding="utf-8")

        # when
        generate_dependency_file_with_manager(
            str(tmp_path), ["fastapi"], manager, dev_dependencies=["pytest", "mypy"]
        )

        # then
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        assert data["project"]["optional-dependencies"]["dev"] == ["pytest", "mypy"]
        assert data["dependency-groups"]["dev"] == [
            "pytest",
            {"include-group": "lint"},
            "mypy",
        ]
        assert data["dependency-groups"]["lint"] == ["ruff"]

    @pytest.mark.parametrize("manager", ["pip", "uv", "pdm", "poetry"])
    def test_without_a_dev_list_nothing_is_rewritten(
        self, tmp_path: Path, manager: str
    ) -> None:
        from fastapi_fastkit.backend.main import generate_dependency_file_with_manager

        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(TEMPLATE_DEV_DECLARATIONS, encoding="utf-8")

        generate_dependency_file_with_manager(str(tmp_path), ["fastapi"], manager)

        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        assert data["project"]["optional-dependencies"]["dev"] == ["pytest"]

    def test_pip_does_not_add_a_dev_group(self, tmp_path: Path) -> None:
        from fastapi_fastkit.backend.main import generate_dependency_file_with_manager

        pyproject = tmp_path / "pyproject.toml"
        content = TEMPLATE_DEV_DECLARATIONS.split("[dependency-groups]")[0]
        pyproject.write_text(content, encoding="utf-8")

        generate_dependency_file_with_manager(
            str(tmp_path), ["fastapi"], "pip", dev_dependencies=["pytest", "mypy"]
        )

        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        assert "dependency-groups" not in data
        assert data["project"]["optional-dependencies"]["dev"] == ["pytest", "mypy"]

    def test_extra_that_cannot_be_edited_warns_and_keeps_the_group(
        self, tmp_path: Path
    ) -> None:
        from fastapi_fastkit.backend.main import generate_dependency_file_with_manager
        from fastapi_fastkit.utils.messages import capture_messages

        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            TEMPLATE_DEV_DECLARATIONS.replace(
                '[project.optional-dependencies]\ndev = ["pytest"]\n', ""
            ).replace(
                'dependencies = ["fastapi"]\n',
                'dependencies = ["fastapi"]\noptional-dependencies = {dev = ["x"]}\n',
            ),
            encoding="utf-8",
        )

        with capture_messages() as messages:
            generate_dependency_file_with_manager(
                str(tmp_path), ["fastapi"], "uv", dev_dependencies=["pytest", "mypy"]
            )

        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        assert data["project"]["optional-dependencies"]["dev"] == ["x"]
        assert data["dependency-groups"]["dev"][-1] == "mypy"
        assert any("optional-dependencies" in m.text for m in messages)
