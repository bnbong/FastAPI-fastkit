"""Tests for router registration."""

from pathlib import Path
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.route_wiring import register_router, router_alias


@pytest.mark.parametrize("keyword", [False, True])
@pytest.mark.parametrize("custom", [False, True])
def test_existing_registration(tmp_path: Path, keyword: bool, custom: bool) -> None:
    target = tmp_path / "api.py"
    argument = "router=users.router" if keyword else "users.router"
    prefix = "/custom" if custom else "/users"
    source = f'from .routes import users\napi_router.include_router({argument}, prefix="{prefix}", tags=["users"])\n'
    target.write_text(source)
    with patch("fastapi_fastkit.backend.route_wiring.print_info") as info:
        register_router(
            {"api_dir": str(tmp_path), "api_router_file": str(target)},
            "from .routes import users",
            'api_router.include_router(users.router, prefix="/users", tags=["users"])',
        )
    assert target.read_text() == source
    assert info.call_count == int(custom)


def test_syntax_error_falls_back_to_text_insertion(tmp_path: Path) -> None:
    target = tmp_path / "api.py"
    source = "from .routes import users\n# fastkit:imports\napi_router = APIRouter(\n# fastkit:routes\n"
    target.write_text(source)
    assert router_alias(str(target), "routes", "users", "users") == "users"
    register_router(
        {"api_dir": str(tmp_path), "api_router_file": str(target)},
        "from .routes import groups",
        'api_router.include_router(groups.router, prefix="/groups")',
    )
    result = target.read_text()
    assert "api_router = APIRouter(" in result
    assert result.count("from .routes import groups") == 1
    assert result.count("include_router(groups.router") == 1


def test_alias_avoids_all_top_level_bindings(tmp_path: Path) -> None:
    target = tmp_path / "api.py"
    target.write_text(
        "import package as users\nfrom package import module as users_2\nusers_3 = None\nusers_4: int = 1\ndef users_5(): pass\nclass users_6: pass\n"
    )
    assert router_alias(str(target), "routes", "users", "users") == "users_7"


def _api_module(guard: str, branch: str) -> str:
    return (
        "import typing\n"
        "from typing import TYPE_CHECKING\n"
        "\n"
        "from fastapi import APIRouter\n"
        "\n"
        f"if {guard}:\n"
        f"{branch}"
        "\n"
        "# fastkit:imports\n"
        "\n"
        "api_router = APIRouter()\n"
        "# fastkit:routes\n"
    )


def _runtime_imports(source: str) -> list[str]:
    import ast

    return [
        alias.name
        for node in ast.parse(source).body
        if isinstance(node, ast.ImportFrom) and node.module == "routes"
        for alias in node.names
    ]


@pytest.mark.parametrize("guard", ["TYPE_CHECKING", "typing.TYPE_CHECKING"])
def test_type_checking_import_does_not_count_as_imported(
    tmp_path: Path, guard: str
) -> None:
    target = tmp_path / "api.py"
    target.write_text(_api_module(guard, "    from .routes import users\n"))

    register_router(
        {"api_dir": str(tmp_path), "api_router_file": str(target)},
        "from .routes import users",
        'api_router.include_router(users.router, prefix="/users")',
    )

    result = target.read_text()
    assert _runtime_imports(result) == ["users"]
    assert "include_router(users.router" in result


def test_import_in_the_else_branch_of_type_checking_counts(tmp_path: Path) -> None:
    target = tmp_path / "api.py"
    source = _api_module(
        "TYPE_CHECKING",
        "    from .routes import users\nelse:\n    from .routes import users\n",
    )
    target.write_text(source)

    register_router(
        {"api_dir": str(tmp_path), "api_router_file": str(target)},
        "from .routes import users",
        'api_router.include_router(users.router, prefix="/users")',
    )

    result = target.read_text()
    assert result.count("from .routes import users") == 2
    assert "include_router(users.router" in result


@pytest.mark.parametrize("new_import", ["import abc", "from . import routes"])
def test_sorted_insertion_keeps_future_imports_first(new_import: str) -> None:
    from fastapi_fastkit.backend.main import insert_import_line

    source = (
        "from __future__ import annotations\n"
        "\n"
        "import os\n"
        "# fastkit:imports\n"
        "\n"
        "VALUE = 1\n"
    )

    result = insert_import_line(source, new_import)

    assert result.splitlines()[0] == "from __future__ import annotations"
    assert new_import in result
    compile(result, "<api>", "exec")


@pytest.mark.parametrize(
    "guard",
    ["False", "0", "TYPE_CHECKING", "typing.TYPE_CHECKING"],
)
def test_registration_in_a_branch_that_never_runs_does_not_count(
    tmp_path: Path, guard: str
) -> None:
    target = tmp_path / "api.py"
    target.write_text(
        _api_module(
            guard,
            "    from .routes import users\n"
            '    api_router.include_router(users.router, prefix="/users")\n',
        )
    )

    register_router(
        {"api_dir": str(tmp_path), "api_router_file": str(target)},
        "from .routes import users",
        'api_router.include_router(users.router, prefix="/users")',
    )

    result = target.read_text()
    assert _runtime_imports(result) == ["users"]
    assert result.count("include_router(users.router") == 2
    # The new registration is the module-level one under the routes anchor.
    assert 'api_router.include_router(users.router, prefix="/users")\n' in (
        result.split("# fastkit:routes", 1)[1]
    )


def test_registration_in_the_else_of_if_true_does_not_count(tmp_path: Path) -> None:
    target = tmp_path / "api.py"
    target.write_text(
        _api_module(
            "True",
            "    pass\nelse:\n"
            "    from .routes import users\n"
            '    api_router.include_router(users.router, prefix="/users")\n',
        )
    )

    register_router(
        {"api_dir": str(tmp_path), "api_router_file": str(target)},
        "from .routes import users",
        'api_router.include_router(users.router, prefix="/users")',
    )

    result = target.read_text()
    assert _runtime_imports(result) == ["users"]
    assert result.count("include_router(users.router") == 2


@pytest.mark.parametrize(
    "branch",
    [
        # The body of ``if True`` runs.
        ("True", ""),
        # The ``else`` of ``if TYPE_CHECKING`` runs.
        ("TYPE_CHECKING", "    pass\nelse:\n"),
    ],
)
def test_registration_in_a_branch_that_runs_counts(
    tmp_path: Path, branch: tuple[str, str]
) -> None:
    guard, prefix = branch
    target = tmp_path / "api.py"
    source = _api_module(
        guard,
        prefix + "    from .routes import users\n"
        '    api_router.include_router(users.router, prefix="/users")\n',
    )
    target.write_text(source)

    register_router(
        {"api_dir": str(tmp_path), "api_router_file": str(target)},
        "from .routes import users",
        'api_router.include_router(users.router, prefix="/users")',
    )

    assert target.read_text() == source


def test_registration_inside_an_app_factory_counts(tmp_path: Path) -> None:
    target = tmp_path / "api.py"
    source = (
        "from fastapi import APIRouter\n"
        "\n"
        "from .routes import users\n"
        "\n"
        "# fastkit:imports\n"
        "\n"
        "\n"
        "def build() -> APIRouter:\n"
        "    api_router = APIRouter()\n"
        '    api_router.include_router(users.router, prefix="/users")\n'
        "    return api_router\n"
        "# fastkit:routes\n"
    )
    target.write_text(source)

    register_router(
        {"api_dir": str(tmp_path), "api_router_file": str(target)},
        "from .routes import users",
        'api_router.include_router(users.router, prefix="/users")',
    )

    assert target.read_text() == source


def test_import_anchor_above_a_future_import_inserts_after_it() -> None:
    from fastapi_fastkit.backend.main import insert_import_line

    source = (
        '"""API router."""\n'
        "# fastkit:imports\n"
        "from __future__ import annotations\n"
        "from __future__ import generator_stop\n"
        "\n"
        "VALUE = 1\n"
    )

    result = insert_import_line(source, "from .routes import users")

    compile(result, "<api>", "exec")
    lines = result.splitlines()
    assert lines.index("from .routes import users") == (
        lines.index("from __future__ import generator_stop") + 1
    )


@pytest.mark.parametrize(
    ("prelude", "guard", "dead"),
    [
        ("", "config.TYPE_CHECKING", False),
        ("import typing as t\n", "t.TYPE_CHECKING", True),
        ("import typing_extensions\n", "typing_extensions.TYPE_CHECKING", True),
        ("import typing_extensions as te\n", "te.TYPE_CHECKING", True),
    ],
)
def test_only_typing_type_checking_counts_as_dead(
    tmp_path: Path, prelude: str, guard: str, dead: bool
) -> None:
    target = tmp_path / "api.py"
    source = prelude + _api_module(
        guard,
        "    from .routes import users\n"
        '    api_router.include_router(users.router, prefix="/users")\n',
    )
    target.write_text(source)

    register_router(
        {"api_dir": str(tmp_path), "api_router_file": str(target)},
        "from .routes import users",
        'api_router.include_router(users.router, prefix="/users")',
    )

    result = target.read_text()
    expected = 2 if dead else 1
    assert result.count("include_router(users.router") == expected
    assert result.count("from .routes import users") == expected


@pytest.mark.parametrize(
    "block",
    [
        "try:\n    pass\nexcept ImportError:\n    pass\nelse:\n    {stmt}\n",
        "try:\n    pass\nfinally:\n    {stmt}\n",
        "try:\n    pass\nexcept ImportError:\n    {stmt}\n",
        "for _ in ():\n    pass\nelse:\n    {stmt}\n",
        "while False:\n    pass\nelse:\n    {stmt}\n",
    ],
    ids=["try-else", "finally", "except", "for-else", "while-else"],
)
def test_statement_in_any_executable_block_counts(block: str) -> None:
    from fastapi_fastkit.backend.main import insert_statement_line

    statement = 'api_router.include_router(users.router, prefix="/users")'
    source = "api_router = None\n" + block.format(stmt=statement) + "# fastkit:routes\n"

    assert insert_statement_line(source, statement) == source


def test_main_app_wiring_ignores_a_dead_import_and_registration(
    tmp_path: Path,
) -> None:
    from fastapi_fastkit.backend.main import _update_main_app

    src = tmp_path / "src"
    src.mkdir()
    main = src / "main.py"
    main.write_text(
        "from typing import TYPE_CHECKING\n"
        "\n"
        "from fastapi import FastAPI\n"
        "\n"
        "if TYPE_CHECKING:\n"
        "    from src.api.api import api_router\n"
        "\n"
        "# fastkit:imports\n"
        "\n"
        "app = FastAPI()\n"
        "if TYPE_CHECKING:\n"
        "    app.include_router(api_router)\n"
        "# fastkit:routes\n",
        encoding="utf-8",
    )

    _update_main_app(str(src), "orders")

    import ast

    tree = ast.parse(main.read_text(encoding="utf-8"))
    top_imports = [
        alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and node.module == "src.api.api"
        for alias in node.names
    ]
    top_includes = [
        node
        for node in tree.body
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and ast.unparse(node.value.func) == "app.include_router"
    ]
    assert top_imports == ["api_router"]
    assert len(top_includes) == 1


def test_main_app_wiring_keeps_a_live_registration(tmp_path: Path) -> None:
    from fastapi_fastkit.backend.main import _update_main_app

    src = tmp_path / "src"
    src.mkdir()
    main = src / "main.py"
    source = (
        "from fastapi import FastAPI\n"
        "\n"
        "from src.api.api import api_router\n"
        "\n"
        "# fastkit:imports\n"
        "\n"
        "app = FastAPI()\n"
        "app.include_router(\n"
        "    api_router,\n"
        ")\n"
        "# fastkit:routes\n"
    )
    main.write_text(source, encoding="utf-8")

    _update_main_app(str(src), "orders")

    assert main.read_text(encoding="utf-8") == source
