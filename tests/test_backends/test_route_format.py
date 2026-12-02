# --------------------------------------------------------------------------
# Import ordering and wrapping for the code addroute writes.
#
# isort (black profile, the generated projects' settings) and black are the
# oracles: what route_format produces must be what they produce, or a form
# they keep unchanged.
# --------------------------------------------------------------------------
import black
import isort
import pytest

from fastapi_fastkit.backend.route_format import (
    natural_key,
    sort_imports,
    wrap_call,
    wrap_import,
    wrap_imports,
)

ISORT = isort.Config(profile="black", line_length=88, known_first_party=["src"])
MODE = black.Mode(line_length=88, target_versions={black.TargetVersion.PY312})

W = "w" * 40


def test_natural_key_orders_numbers_by_value_and_ignores_case() -> None:
    names = ["item10", "Item9", "item_a", "item", "items", "item9b", "item2_x"]
    source = "".join(
        f"from src.{name} import value_{index}\n" for index, name in enumerate(names)
    )
    isort_order = [
        line.split()[1].removeprefix("src.")
        for line in isort.code(source, config=ISORT).splitlines()
    ]

    assert sorted(names, key=natural_key) == isort_order
    assert natural_key("orders9") < natural_key("orders10")


@pytest.mark.parametrize(
    "source",
    [
        # Numbers by value, case-insensitive, ``import x`` before ``from``.
        "import sys\n"
        "import os\n"
        "\n"
        "from src.schemas.base import ResponseSchema\n"
        "from src.schemas.archived_orders import (\n"
        "    OrderCreate,\n"
        "    OrderRead,\n"
        ")\n"
        "from src.api.routes.item10 import router as item10_router\n"
        "import src.legacy\n"
        "from src.api.routes.Item9 import router as item9_router\n"
        "\n"
        "VALUE = 1\n",
        # Relative imports below a docstring.
        '"""Module."""\n'
        "from .routes import b\n"
        "from . import a\n"
        "\n"
        "VALUE = 1\n",
    ],
)
def test_sort_imports_matches_isort(source: str) -> None:
    formatted = sort_imports(source)

    assert formatted == isort.code(source, config=ISORT)


def test_sort_imports_keeps_runs_apart_and_leaves_nested_imports() -> None:
    source = (
        "from src.b import b\n"
        "\n"
        "from src.a import a\n"
        "\n"
        "if a:\n"
        "    from src.d import d\n"
        "    from src.c import c\n"
    )

    assert sort_imports(source) == source


@pytest.mark.parametrize(
    "source",
    [
        "import abc\nfrom __future__ import annotations\n\nVALUE = 1\n",
        "from src.a import a\nfrom __future__ import annotations\nimport os\n",
        '"""Doc."""\nfrom . import a\nfrom __future__ import annotations\n',
    ],
)
def test_sort_imports_keeps_future_imports_first(source: str) -> None:
    lines = sort_imports(source).splitlines()

    first_import = next(line for line in lines if "import" in line)
    assert first_import == "from __future__ import annotations"
    compile(sort_imports(source), "<generated>", "exec")


def test_sort_imports_leaves_a_module_that_does_not_parse() -> None:
    assert sort_imports("from b import b\nfrom a import (\n") == (
        "from b import b\nfrom a import (\n"
    )


@pytest.mark.parametrize(
    "statement",
    [
        f"from src.api.routes.{W} import router as {W}_router",
        f"from src.app.domains.{W}.repository import {W}Other, {W}Repository",
        "from src.api.routes.orders import router as orders_router",
    ],
)
def test_wrap_import_matches_isort(statement: str) -> None:
    expected = isort.code(statement + "\n", config=ISORT)

    assert wrap_import(statement) + "\n" == expected


@pytest.mark.parametrize(
    "statement",
    [
        f"import src.{W}.{W}.module",
        f"from src.{W} import (  # noqa: F401\n    {W},\n)",
        f"from src.{W}.{W} import {W}  # noqa: F401",
    ],
)
def test_wrap_import_leaves_other_imports_alone(statement: str) -> None:
    assert wrap_import(statement) == statement


def test_wrap_imports_wraps_long_top_level_imports_like_isort() -> None:
    source = (
        "from src.app.domains.orders.models import Order\n"
        f"from src.app.domains.{W}.repository import {W}Repository\n"
        "\n"
        f"VALUE = '{W} {W} {W}'\n"
    )

    assert wrap_imports(source) == isort.code(source, config=ISORT)


@pytest.mark.parametrize(
    "statement",
    [
        "api_router.include_router(orders_router)",
        f"api_router.include_router({W}_router)",
        f"api_router.include_router({W}{W}_router.router)",
        f"api_router.include_router({W}{W}{W}_router.router)",
    ],
)
def test_wrap_call_is_kept_by_black(statement: str) -> None:
    wrapped = wrap_call(statement) + "\n"

    assert black.format_str(wrapped, mode=MODE) == wrapped


def test_wrap_call_explodes_only_past_the_limit() -> None:
    short = "api_router.include_router(orders_router)"
    long = f"api_router.include_router({W}{W}_router.router)"

    assert wrap_call(short) == short
    assert wrap_call(long) == (
        f"api_router.include_router(\n    {W}{W}_router.router,\n)"
    )


@pytest.mark.parametrize(
    "statement",
    [
        f"api_router.include_router({W}{W}_router, prefix='/x')",
        f"api_router.include_router(\n    {W}{W}_router,\n)",
        f"value = function({W}{W}_argument_that_is_long)",
    ],
)
def test_wrap_call_leaves_other_statements_alone(statement: str) -> None:
    assert wrap_call(statement) == statement
