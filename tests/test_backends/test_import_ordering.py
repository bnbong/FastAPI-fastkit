# --------------------------------------------------------------------------
# Generated imports keep the module's import block isort / ruff sorted.
#
# ``# fastkit:imports`` sits inside the template's import block, so ruff's
# ``I`` rule sorts the imports below it together with the ones above it.
# Appending each generated import under the anchor in wiring order left a
# third-party ``from fastapi_pagination import add_pagination`` among the
# first-party routers (I001 in classic-layered / domain-starter projects).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
from pathlib import Path

from fastapi_fastkit.backend.main import _update_api_router, insert_import_line
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
)

TEMPLATE_MAIN = """\
# --------------------------------------------------------------------------
# Main server application module
# --------------------------------------------------------------------------

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from src.api.api import api_router
from src.core.config import settings

# fastkit:imports

app = FastAPI(
    title=settings.PROJECT_NAME,
)

# fastkit:routes
app.include_router(api_router)
"""

SORTED_IMPORTS = """\
from fastapi import FastAPI
from fastapi_pagination import add_pagination
from starlette.middleware.cors import CORSMiddleware

from src.api.api import api_router
from src.core.config import settings

# fastkit:imports
from src.features.pagination import router as pagination_router
from src.features.tasks import router as tasks_router
from src.features.websocket import router as websocket_router

app = FastAPI(
"""

WIRING_ORDER = [
    "from src.features.websocket import router as websocket_router",
    "from fastapi_pagination import add_pagination",
    "from src.features.pagination import router as pagination_router",
    "from src.features.tasks import router as tasks_router",
]


def test_wired_imports_come_out_sorted_whatever_the_order() -> None:
    for order in (WIRING_ORDER, list(reversed(WIRING_ORDER))):
        content = TEMPLATE_MAIN
        for line in order:
            content = insert_import_line(content, line)

        assert SORTED_IMPORTS in content, content


def test_insertion_is_idempotent() -> None:
    content = TEMPLATE_MAIN
    for line in WIRING_ORDER:
        content = insert_import_line(content, line)

    again = content
    for line in WIRING_ORDER:
        again = insert_import_line(again, line)

    assert again == content


def test_first_party_import_sorting_before_the_anchor_joins_its_section() -> None:
    content = insert_import_line(TEMPLATE_MAIN, "from src.api.deps import get_db")

    assert (
        "from src.api.api import api_router\n"
        "from src.api.deps import get_db\n"
        "from src.core.config import settings\n\n"
        "# fastkit:imports\n"
    ) in content


def test_new_section_gets_its_own_group() -> None:
    content = insert_import_line(TEMPLATE_MAIN, "import os")

    assert content.startswith(TEMPLATE_MAIN.split("from fastapi")[0])
    assert "\nimport os\n\nfrom fastapi import FastAPI\n" in content


def test_anchor_outside_the_import_block_keeps_anchor_behaviour() -> None:
    content = (
        "from fastapi import APIRouter\n\nrouter = APIRouter()\n# fastkit:imports\n"
    )

    updated = insert_import_line(content, "from src.x import y")

    assert updated.endswith("# fastkit:imports\nfrom src.x import y\n")


def test_preset_wiring_produces_a_sorted_block(tmp_path: Path) -> None:
    # given
    main_py = tmp_path / "src" / "main.py"
    main_py.parent.mkdir()
    main_py.write_text(TEMPLATE_MAIN, encoding="utf-8", newline="\n")
    config = {
        "project_name": "p",
        "async_tasks": "Celery",
        "utilities": ["WebSocket", "Pagination"],
    }

    # when
    wired = PresetLayoutStrategist("classic-layered").wire_generated_routers(
        str(tmp_path), config
    )

    # then: Pagination is built into list endpoints and wires nothing; the
    # generated routers land sorted below the anchor
    content = main_py.read_text(encoding="utf-8")
    assert wired == ["Background tasks", "WebSocket"]
    assert (
        "from src.core.config import settings\n"
        "\n"
        "# fastkit:imports\n"
        "from src.features import websocket\n"
        "from src.features.tasks import router as tasks_router\n"
    ) in content
    assert "pagination" not in content


# ------------------------------------------------------------------
# Deduplication by whole import, and section-aware placement
# ------------------------------------------------------------------


def test_existing_import_with_a_longer_name_does_not_hide_the_new_one() -> None:
    content = (
        "from fastapi import FastAPI\n\n# fastkit:imports\n"
        "from src.api.routes import users_admin\n\napp = FastAPI()\n"
    )

    updated = insert_import_line(content, "from src.api.routes import users")

    assert "from src.api.routes import users\n" in updated
    assert insert_import_line(updated, "from src.api.routes import users") == updated


def test_repeated_import_is_still_skipped() -> None:
    content = "from fastapi import FastAPI\n\nfrom .routes import user\n\napp = 1\n"

    assert insert_import_line(content, "from .routes import user") == content
    assert insert_import_line(content, "from .routes import user as u") != content


def test_addroute_singular_next_to_plural_imports_the_router(tmp_path: Path) -> None:
    api = tmp_path / "api.py"
    api.write_text(
        "from fastapi import APIRouter\n\nfrom .routes import users\n\n"
        "api_router = APIRouter()\n"
        'api_router.include_router(users.router, prefix="/users", tags=["users"])\n',
        encoding="utf-8",
    )

    _update_api_router(str(api), "user", package_module="src")
    first = api.read_text(encoding="utf-8")
    _update_api_router(str(api), "user", package_module="src")

    assert "from src.api.routes.user import router as user_router\n" in first
    assert "include_router(user_router)" in first
    assert api.read_text(encoding="utf-8") == first
    # The module must bind every router it registers.
    tree = ast.parse(first)
    bound = {
        alias.asname or alias.name
        for node in tree.body
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    registered = {
        ast.unparse(node.args[0]).split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "include_router"
    }
    assert registered == {"users", "user_router"}
    assert registered <= bound


def test_addroute_imports_stay_sorted_in_a_template_router(tmp_path: Path) -> None:
    """Route imports join the template's block in isort order, one per line."""
    api = tmp_path / "api.py"
    api.write_text(
        "from fastapi import APIRouter\n\nfrom src.api.routes import items\n\n"
        "# fastkit:imports\n\napi_router = APIRouter()\n"
        "api_router.include_router(items.router)\n# fastkit:routes\n",
        encoding="utf-8",
    )

    for name in ("users", "user", "accounts", "items"):
        _update_api_router(str(api), name, package_module="src")

    content = api.read_text(encoding="utf-8")
    imports = [line for line in content.splitlines() if line.startswith("from src")]
    assert imports == [
        "from src.api.routes import items",
        "from src.api.routes.accounts import router as accounts_router",
        "from src.api.routes.user import router as user_router",
        "from src.api.routes.users import router as users_router",
    ]
    assert content.count("include_router(items.router)") == 1
    assert content.count("include_router(") == 4


def test_import_joins_its_section_below_the_anchor() -> None:
    content = (
        "from fastapi import FastAPI\n\n# fastkit:imports\nfrom src.api.a import x\n"
        "\nfrom .local import y\n\napp = FastAPI()\n"
    )

    updated = insert_import_line(content, "from src.api.b import z")

    assert (
        "# fastkit:imports\nfrom src.api.a import x\nfrom src.api.b import z\n"
        "\nfrom .local import y\n"
    ) in updated


def test_import_goes_above_the_comment_attached_to_its_successor() -> None:
    content = (
        "from fastapi import FastAPI\n\n# fastkit:imports\n# comment for c\n"
        "from src.api.c import x\n\napp = FastAPI()\n"
    )

    updated = insert_import_line(content, "from src.api.b import z")

    assert (
        "# fastkit:imports\nfrom src.api.b import z\n# comment for c\n"
        "from src.api.c import x\n"
    ) in updated


def test_new_section_between_two_sections_below_the_anchor() -> None:
    content = (
        "import os\n\n# fastkit:imports\nimport sys\n\nfrom .local import y\n\nx = 1\n"
    )

    updated = insert_import_line(content, "from src.api.b import z")

    assert (
        "import sys\n\nfrom src.api.b import z\n\nfrom .local import y\n"
    ) in updated


def test_new_section_next_to_an_adjacent_one_gets_blank_lines() -> None:
    # given: two sections below the anchor with no blank line between them
    content = (
        "import re\n# fastkit:imports\nimport os\nfrom src.api.a import x\n"
        "\napp = 1\n"
    )

    # when: a third-party import falls between them
    updated = insert_import_line(content, "import httpx")

    # then: it opens its own section, separated from both neighbours
    assert updated == (
        "import re\n# fastkit:imports\nimport os\n\nimport httpx\n\n"
        "from src.api.a import x\n\napp = 1\n"
    )


def test_import_joins_the_end_of_its_section_above_the_anchor() -> None:
    # given: a first-party import above the anchor sorts after the new one
    content = "import os\n\nfrom src.api.a import x\n\n# fastkit:imports\n\napp = 1\n"

    # when
    updated = insert_import_line(content, "import sys")

    # then: it is appended to the stdlib section, not placed under the anchor
    assert updated == (
        "import os\nimport sys\n\nfrom src.api.a import x\n\n# fastkit:imports\n"
        "\napp = 1\n"
    )


def test_import_block_running_to_the_end_of_the_module() -> None:
    # given: a module that is nothing but imports
    content = "import os\n# fastkit:imports\nimport sys\n"

    # when
    updated = insert_import_line(content, "import pathlib")

    # then
    assert updated == "import os\n# fastkit:imports\nimport pathlib\nimport sys\n"


def test_module_without_imports_falls_back_to_the_anchor() -> None:
    # given: only a docstring and the anchor, so there is no block to sort into
    content = '"""Module docstring."""\n# fastkit:imports\n'

    # when
    updated = insert_import_line(content, "import os")

    # then
    assert updated == '"""Module docstring."""\n# fastkit:imports\nimport os\n'


def test_compound_or_non_import_lines_fall_back_to_the_anchor() -> None:
    # given
    content = "import os\n\n# fastkit:imports\n\napp = 1\n"

    # when: lines that are not a single import statement cannot be sorted
    compound = insert_import_line(content, "import json; import sys")
    statement = insert_import_line(content, "router = None")

    # then: they still land right below the anchor
    assert "# fastkit:imports\nimport json; import sys\n" in compound
    assert "# fastkit:imports\nrouter = None\n" in statement
    for updated in (compound, statement):
        ast.parse(updated)


def test_import_bound_in_an_except_handler_counts_as_present() -> None:
    # given: ``json`` is bound at module level by the ImportError fallback
    content = (
        "try:\n    import ujson as json\nexcept ImportError:\n    import json\n"
        "\n# fastkit:imports\n"
    )

    # when / then
    assert insert_import_line(content, "import json") == content
