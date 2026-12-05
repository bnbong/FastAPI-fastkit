# --------------------------------------------------------------------------
# addroute in a layered project keeps the repository dependency alias in
# ``api/deps.py``, next to the example ``ItemStoreDep``, and the generated
# route module uses it the way the template's own ``items`` routes do.
# Projects whose ``api/deps.py`` cannot take the alias (or that have none)
# keep it in the route module.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
from pathlib import Path
from typing import Set
from unittest.mock import patch

import isort
import pytest

from fastapi_fastkit.backend import route_plan
from fastapi_fastkit.backend.main import add_new_route, write_fastkit_metadata
from fastapi_fastkit.backend.route_generators import (
    RouteNames,
    _render,
    _with_repository_dependency,
    plan_new_route,
    resolve_route_names,
)
from fastapi_fastkit.backend.transducer import copy_and_convert_template
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import settings

TEMPLATE_ROOT = Path(settings.FASTKIT_TEMPLATE_ROOT)


def layered(root: Path, template: str = "fastapi-default") -> Path:
    project = root / "project"
    copy_and_convert_template(str(TEMPLATE_ROOT / template), str(project))
    write_fastkit_metadata(
        str(project), {"template": template, "app_module": "src.main:app"}
    )
    return project


def imported_modules(source: str) -> Set[str]:
    return {
        node.module or ""
        for node in ast.parse(source).body
        if isinstance(node, ast.ImportFrom)
    }


def assigned(source: str) -> Set[str]:
    return {
        target.id
        for node in ast.parse(source).body
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }


@pytest.mark.parametrize("template", ["fastapi-default", "fastapi-custom-response"])
def test_alias_is_added_to_api_deps(tmp_path: Path, template: str) -> None:
    project = layered(tmp_path, template)

    add_new_route(str(project), "orders")

    deps = (project / "src/api/deps.py").read_text(encoding="utf-8")
    route = (project / "src/api/routes/orders.py").read_text(encoding="utf-8")
    assert (
        "OrderRepositoryDep = Annotated[OrderRepository, Depends(get_order_repository)]"
        in deps
    )
    assert "from src.crud.orders import OrderRepository, get_order_repository" in deps
    assert "from src.api.deps import OrderRepositoryDep" in route
    assert "OrderRepositoryDep" not in assigned(route)
    assert "typing" not in imported_modules(route)
    assert "src.crud.orders" not in imported_modules(route)
    assert "Depends" not in route
    # The example dependency is still there, unchanged.
    assert "ItemStoreDep = Annotated[ItemStore, Depends(get_item_store)]" in deps


def test_a_long_alias_is_exploded(tmp_path: Path) -> None:
    project = layered(tmp_path)

    add_new_route(str(project), "stock_level_entries")

    deps = (project / "src/api/deps.py").read_text(encoding="utf-8")
    assert deps.endswith(
        "\n\n\nStockLevelEntryRepositoryDep = Annotated[\n"
        "    StockLevelEntryRepository,\n"
        "    Depends(get_stock_level_entry_repository),\n"
        "]\n"
    )


def test_dry_run_lists_api_deps_as_modified(tmp_path: Path) -> None:
    project = layered(tmp_path)
    before = (project / "src/api/deps.py").read_text(encoding="utf-8")

    plan = plan_new_route(str(project), "orders")

    assert "src/api/deps.py" in {plan.display(item.path) for item in plan.modified}
    assert (project / "src/api/deps.py").read_text(encoding="utf-8") == before
    assert not (project / "src/api/routes/orders.py").exists()


@pytest.mark.parametrize(
    "deps",
    [
        # No Depends import: the module is not the template's.
        "from typing import Annotated\n\nVALUE = 1\n",
        # Already binds the alias name.
        "from typing import Annotated\n\nfrom fastapi import Depends\n\n"
        "OrderRepositoryDep = object\n",
        # Already binds the getter name, with an annotation.
        "from typing import Annotated\n\nfrom fastapi import Depends\n\n"
        "get_order_repository: object = None\n",
        # Does not parse.
        "def broken(:\n",
        # No imports at all.
        "VALUE = 1\n",
    ],
)
def test_api_deps_that_cannot_take_the_alias_are_left_alone(
    tmp_path: Path, deps: str
) -> None:
    project = layered(tmp_path)
    (project / "src/api/deps.py").write_text(deps, encoding="utf-8")
    # The example items routes import from deps; this test only adds a route.
    plan = plan_new_route(str(project), "orders")

    assert "src/api/deps.py" not in {plan.display(item.path) for item in plan.modified}
    route = next(
        item.content
        for item in plan.created
        if plan.display(item.path) == "src/api/routes/orders.py"
    )
    assert "OrderRepositoryDep" in assigned(route)
    assert "src.crud.orders" in imported_modules(route)


def test_without_api_deps_the_alias_stays_in_the_route(tmp_path: Path) -> None:
    project = layered(tmp_path)
    (project / "src/api/deps.py").unlink()

    plan = plan_new_route(str(project), "orders")

    route = next(
        item.content
        for item in plan.created
        if plan.display(item.path) == "src/api/routes/orders.py"
    )
    assert "OrderRepositoryDep" in assigned(route)
    assert not any(item.path.endswith("deps.py") for item in plan.created)


def test_import_joins_the_last_import_block_sorted() -> None:
    deps = (
        "from typing import Annotated\n\nfrom fastapi import Depends\n\n"
        "from src.crud.items import ItemStore\n"
        "from src.crud.zebras import Zebra\n\n\nVALUE = 1\n"
    )

    updated = _with_repository_dependency(deps, resolve_route_names("orders"), "src")

    assert updated is not None
    assert (
        "from src.crud.items import ItemStore\n"
        "from src.crud.orders import OrderRepository, get_order_repository\n"
        "from src.crud.zebras import Zebra\n"
    ) in updated


def test_render_refuses_a_template_without_the_edited_text(tmp_path: Path) -> None:
    template = tmp_path / "module.py-tpl"
    template.write_text("VALUE = 1\n", encoding="utf-8")

    with pytest.raises(BackendExceptions, match="expected text 'MISSING'"):
        _render(template, {}, [("MISSING\n", "")])


# ------------------------------------------------ review follow-ups (B1)

DEPS_HEAD = "from typing import Annotated\n\nfrom fastapi import Depends\n\n"


def orders() -> RouteNames:
    return resolve_route_names("orders")


@pytest.mark.parametrize(
    "deps",
    [
        # Bound inside a module-level block.
        DEPS_HEAD + "if True:\n    OrderRepositoryDep = object\n",
        DEPS_HEAD + "try:\n    import os\nexcept ImportError:\n"
        "    get_order_repository = None\n",
        # Tuple and starred targets.
        DEPS_HEAD + "OrderRepositoryDep, other = object, object\n",
        DEPS_HEAD + "first, *OrderRepository = [1, 2]\n",
        DEPS_HEAD + "for OrderRepositoryDep in ():\n    pass\n",
        DEPS_HEAD + "with open(__file__) as OrderRepositoryDep:\n    pass\n",
        DEPS_HEAD + "class OrderRepository:\n    pass\n",
        DEPS_HEAD + "try:\n    pass\nexcept ImportError as OrderRepositoryDep:\n"
        "    pass\n",
        DEPS_HEAD + "OrderRepository += 1\n",
        DEPS_HEAD + "OrderRepositoryDep: object = None\n",
        DEPS_HEAD + "if (OrderRepositoryDep := 1):\n    pass\n",
        # Annotated / Depends assigned, not imported, or rebound.
        "import os\n\nAnnotated = object\nDepends = object\n",
        DEPS_HEAD + "Depends = object\n",
        # Imported only inside a block: no top-level import to join.
        "try:\n    from typing import Annotated\n    from fastapi import Depends\n"
        "except ImportError:\n    pass\n",
    ],
)
def test_names_bound_anywhere_at_module_level_are_respected(deps: str) -> None:
    assert _with_repository_dependency(deps, orders(), "src") is None


def test_existing_imports_are_never_reordered() -> None:
    deps = (
        DEPS_HEAD + "import z_setup  # must run first\n"
        "from src.crud.zebras import Zebra\n"
        "from src.crud.items import ItemStore\n"
    )

    updated = _with_repository_dependency(deps, orders(), "src")

    assert updated is not None
    assert updated.startswith(
        DEPS_HEAD + "import z_setup  # must run first\n"
        "from src.crud.orders import OrderRepository, get_order_repository\n"
        "from src.crud.zebras import Zebra\n"
        "from src.crud.items import ItemStore\n"
    )


def test_an_isort_clean_deps_stays_isort_clean(tmp_path: Path) -> None:
    project = layered(tmp_path)
    for route in ("zebras", "accounts", "orders"):
        add_new_route(str(project), route)

    deps = (project / "src/api/deps.py").read_text(encoding="utf-8")
    config = isort.Config(settings_path=str(project))
    assert isort.code(deps, config=config) == deps


def test_a_deps_without_final_newline(tmp_path: Path) -> None:
    project = layered(tmp_path)
    path = project / "src/api/deps.py"
    path.write_bytes(path.read_bytes().rstrip(b"\n"))

    add_new_route(str(project), "orders")

    content = path.read_text(encoding="utf-8")
    assert (
        "ItemStoreDep = Annotated[ItemStore, Depends(get_item_store)]\n\n\n" in content
    )
    assert content.endswith(
        "OrderRepositoryDep = Annotated[OrderRepository, Depends(get_order_repository)]\n"
    )


def test_a_crlf_deps_keeps_crlf(tmp_path: Path) -> None:
    project = layered(tmp_path)
    path = project / "src/api/deps.py"
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))

    add_new_route(str(project), "orders")

    raw = path.read_bytes()
    assert b"OrderRepositoryDep" in raw
    assert raw.count(b"\r\n") == raw.count(b"\n")


def test_deps_is_restored_byte_for_byte_when_a_later_write_fails(
    tmp_path: Path,
) -> None:
    project = layered(tmp_path)
    path = project / "src/api/deps.py"
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    before = path.read_bytes()
    real_write = route_plan.write_text_preserving_newlines

    def failing_write(target: str, content: str, newline: str) -> None:
        if str(target).endswith("api.py"):
            raise OSError("disk full")
        real_write(target, content, newline)

    with patch.object(route_plan, "write_text_preserving_newlines", failing_write):
        with pytest.raises(BackendExceptions, match="disk full"):
            add_new_route(str(project), "orders")

    assert path.read_bytes() == before
    assert not (project / "src/api/routes/orders.py").exists()


def test_adding_the_same_route_twice_changes_nothing(tmp_path: Path) -> None:
    project = layered(tmp_path)
    add_new_route(str(project), "orders")
    deps = (project / "src/api/deps.py").read_bytes()

    plan = plan_new_route(str(project), "orders")

    assert plan.is_empty
    assert (project / "src/api/deps.py").read_bytes() == deps


def test_rerunning_the_shipped_items_route_changes_nothing(tmp_path: Path) -> None:
    """``items`` exists with its own ItemStoreDep: no alias is planned for it."""
    project = layered(tmp_path)

    plan = plan_new_route(str(project), "items")

    assert plan.is_empty
