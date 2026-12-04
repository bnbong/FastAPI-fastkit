# --------------------------------------------------------------------------
# addroute plans every file before writing: the plan itself, preview /
# real-run equality, CRLF projects, idempotency, shared core modules,
# generated tests and the shape of the generated routers.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import importlib.util
import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.main import (
    _package_of_router_module,
    _update_main_app,
    add_new_route,
    resolve_project_layout,
)
from fastapi_fastkit.backend.route_generators import (
    SHARED_CORE_MODULES,
    ClassicLayeredRouteGenerator,
    get_route_generator,
    plan_new_route,
    shared_core_source,
)
from fastapi_fastkit.backend.route_plan import RoutePlan
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import settings
from tests.test_backends.test_route_generators import make_project, snapshot

# ------------------------------------------------------------
# RoutePlan
# ------------------------------------------------------------


def test_plan_reads_through_to_disk_and_tracks_changes(tmp_path: Path) -> None:
    existing = tmp_path / "a.py"
    existing.write_bytes(b"one\r\ntwo\r\n")
    plan = RoutePlan(str(tmp_path))

    assert plan.read(str(existing)) == "one\ntwo\n"
    assert plan.read(str(tmp_path / "missing.py")) is None
    assert not plan.exists(str(tmp_path / "missing.py"))

    plan.write(str(existing), "one\ntwo\n")
    assert plan.is_empty  # identical content is not a change
    plan.write(str(existing), "one\nTWO\n")
    plan.write(str(existing), "one\ntwo\n")
    assert plan.is_empty  # reverting drops the change again

    plan.write(str(existing), "one\nthree\n")
    assert plan.create(str(tmp_path / "pkg" / "new.py"), "new\n")
    assert not plan.create(str(tmp_path / "pkg" / "new.py"), "other\n")
    assert not plan.create(str(existing), "x")
    assert [plan.display(f.path) for f in plan.created] == ["pkg/new.py"]
    assert [plan.display(f.path) for f in plan.modified] == ["a.py"]
    assert ("info", "File a.py already exists, skipping...") in plan.notes

    plan.write(str(tmp_path / "pkg" / "new.py"), "newer\n")
    written = plan.apply()

    assert written == [str(tmp_path / "pkg" / "new.py"), str(existing)]
    assert (tmp_path / "pkg" / "new.py").read_bytes() == b"newer\n"
    assert existing.read_bytes() == b"one\r\nthree\r\n"
    assert plan.is_empty
    assert plan.read(str(existing)) == "one\nthree\n"


def test_plan_diff_ignores_crlf(tmp_path: Path) -> None:
    target = tmp_path / "api.py"
    target.write_bytes(b"a\r\nb\r\nc\r\n")
    plan = RoutePlan(str(tmp_path))
    plan.write(str(target), "a\nb\nnew\nc\n")

    diff = plan.diff(plan.modified[0])

    assert "\r" not in diff
    assert diff.splitlines()[:2] == ["--- a/api.py", "+++ b/api.py"]
    changed = [line for line in diff.splitlines()[2:] if line[:1] in "+-"]
    assert changed == ["+new"]


def test_plan_render(tmp_path: Path) -> None:
    lines: List[str] = []
    plan = RoutePlan(str(tmp_path))
    plan.render(lines.append)
    assert lines == [
        "Nothing to change: every file this route needs is already in place."
    ]

    (tmp_path / "old.py").write_text("x\n", encoding="utf-8")
    plan.write(str(tmp_path / "old.py"), "x\ny\n")
    plan.create(str(tmp_path / "new.py"), "first\nsecond\n")
    plan.create(str(tmp_path / "empty.py"), "")
    plan.note("kept something")
    lines.clear()
    plan.render(lines.append)
    assert "Files to create (2):" in lines and "  + new.py" in lines
    assert "Files to modify (1):" in lines and "  ~ old.py" in lines
    assert "Note: kept something" in lines
    assert not any(line.startswith("@@") for line in lines)

    lines.clear()
    plan.render(lines.append, show_diff=True)
    text = "\n".join(lines)
    assert "+++ b/old.py" in text and "+y" in text
    assert "--- /dev/null\n+++ b/new.py\n@@ -0,0 +1,2 @@\n+first\n+second" in text
    assert "+++ b/empty.py\n@@ -0,0 +0,0 @@" in text


def test_plan_display_outside_project(tmp_path: Path) -> None:
    plan = RoutePlan()
    assert plan.display(os.path.join("a", "b.py")) == "a/b.py"


# ------------------------------------------------------------
# Preview and real run produce the same bytes
# ------------------------------------------------------------


def _expected_bytes(plan: RoutePlan) -> Dict[str, bytes]:
    expected: Dict[str, bytes] = {}
    for planned in plan.created + plan.modified:
        newline = planned.newline or "\n"
        content = planned.content
        if planned.newline == "\r\n":
            content = content.replace("\n", "\r\n")
        assert newline in ("\n", "\r\n")
        relative = str(Path(planned.path).relative_to(plan.project_dir))
        expected[relative] = content.encode("utf-8")
    return expected


def _crlf_tree(root: Path) -> None:
    for path in root.rglob("*.py"):
        path.write_bytes(
            path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        )


@pytest.mark.parametrize("layout", ["classic-layer", "domain"])
@pytest.mark.parametrize("crlf", [False, True])
@pytest.mark.parametrize("aggregator", [False, True])
def test_plan_matches_the_real_run_byte_for_byte(
    tmp_path: Path, layout: str, crlf: bool, aggregator: bool
) -> None:
    preview = tmp_path / "preview"
    real = tmp_path / "real"
    make_project(preview, aggregator=aggregator)
    (preview / "tests").mkdir()
    if crlf:
        _crlf_tree(preview)
    shutil.copytree(preview, real)
    before = snapshot(preview)

    plan = plan_new_route(str(preview), "orders", layout=layout)
    expected = _expected_bytes(plan)
    assert snapshot(preview) == before  # planning writes nothing

    add_new_route(str(real), "orders", layout=layout)
    after = snapshot(real)
    changed = {name: data for name, data in after.items() if before.get(name) != data}
    assert changed == expected
    if crlf:
        for planned in plan.modified:
            data = after[str(Path(planned.path).relative_to(preview))]
            assert data.count(b"\r\n") == data.count(b"\n")
        for planned in plan.created:
            assert b"\r" not in after[str(Path(planned.path).relative_to(preview))]

    # A second run has nothing left to do.
    again = plan_new_route(str(real), "orders", layout=layout)
    assert again.is_empty
    assert any("already exists" in message for _, message in again.notes)


def test_crlf_router_diff_shows_only_the_new_lines(tmp_path: Path) -> None:
    make_project(tmp_path, nested=False, preset="minimal")
    _crlf_tree(tmp_path)

    plan = plan_new_route(str(tmp_path), "orders")
    (router,) = plan.modified
    diff = plan.diff(router)

    assert "\r" not in diff
    changed = [
        line
        for line in diff.splitlines()
        if line[:1] in "+-" and not line.startswith(("+++", "---"))
    ]
    assert changed == [
        "+from src.api.routes.orders import router as orders_router",
        "+api_router.include_router(orders_router)",
    ]


# ------------------------------------------------------------
# What the plan contains
# ------------------------------------------------------------


@pytest.mark.parametrize("layout", ["classic-layer", "domain"])
def test_missing_shared_core_modules_are_created(tmp_path: Path, layout: str) -> None:
    package = make_project(tmp_path)
    add_new_route(str(tmp_path), "orders", layout=layout)
    for filename in SHARED_CORE_MODULES:
        assert (package / "core" / filename).read_text(
            encoding="utf-8"
        ) == shared_core_source(filename)
    assert (package / "core" / "__init__.py").read_text(encoding="utf-8") == ""


def test_existing_shared_core_modules_are_kept(tmp_path: Path) -> None:
    package = make_project(tmp_path)
    core = package / "core"
    core.mkdir()
    for filename in SHARED_CORE_MODULES:
        (core / filename).write_text("# project's own\n", encoding="utf-8")
    plan = plan_new_route(str(tmp_path), "orders")
    paths = {Path(planned.path) for planned in plan.created + plan.modified}
    assert not any(path.parent == core for path in paths)


#: Templates known to ship each shared core module; the scan below must find
#: at least these, so a moved or renamed copy cannot silently drop out.
_EXPECTED_CORE_COPIES = {
    "pagination.py": {
        "fastapi-auth-jwt",
        "fastapi-custom-response",
        "fastapi-default",
        "fastapi-domain-starter",
        "fastapi-mcp",
        "fastapi-sqlmodel",
    },
    "responses.py": {
        "fastapi-auth-jwt",
        "fastapi-default",
        "fastapi-domain-starter",
        "fastapi-llm-agent",
        "fastapi-mcp",
        "fastapi-sqlmodel",
    },
}


@pytest.mark.parametrize("filename", sorted(SHARED_CORE_MODULES))
def test_canonical_core_modules_match_the_templates(filename: str) -> None:
    """Every template copy of a shared ``core/`` module is the canonical file.

    Content is compared with line endings normalised, because a working copy
    checked out with ``core.autocrlf=true`` holds CRLF files.
    """
    root = Path(settings.FASTKIT_TEMPLATE_ROOT)
    canonical = shared_core_source(filename).replace("\r\n", "\n")
    assert "<" not in canonical.split("\n", 1)[0]
    compile(canonical, filename, "exec")

    found = set()
    for template in sorted(p for p in root.iterdir() if p.is_dir()):
        if template.name == "modules":
            continue
        for shipped in template.rglob(f"{filename}-tpl"):
            if shipped.parent.name != "core":
                continue
            found.add(template.name)
            text = shipped.read_bytes().decode("utf-8").replace("\r\n", "\n")
            assert text == canonical, shipped
    assert found >= _EXPECTED_CORE_COPIES[filename]


def test_canonical_responses_document_www_authenticate_on_401() -> None:
    """``error_responses(401)`` documents the header every 401 carries."""
    if importlib.util.find_spec("pydantic") is None:
        pytest.skip("Generated application runtime requires pydantic")
    namespace: Dict[str, object] = {}
    exec(compile(shared_core_source("responses.py"), "responses.py", "exec"), namespace)
    error_responses = namespace["error_responses"]
    assert callable(error_responses)
    documented = error_responses(401, 404)
    assert set(documented) == {401, 404}
    assert "WWW-Authenticate" in documented[401]["headers"]
    assert "headers" not in documented[404]
    assert documented[404]["description"] == "Not Found"


@pytest.mark.parametrize("layout", ["classic-layer", "domain"])
def test_test_module_is_generated_when_the_project_has_tests(
    tmp_path: Path, layout: str
) -> None:
    package = make_project(tmp_path)
    store = (
        "src.app.crud.orders"
        if layout == "classic-layer"
        else ("src.app.domains.orders.service")
    )
    plan = plan_new_route(str(tmp_path), "orders", layout=layout)
    assert not any(Path(p.path).name == "test_orders.py" for p in plan.created)

    (tmp_path / "tests").mkdir()
    add_new_route(str(tmp_path), "orders", layout=layout)
    source = (tmp_path / "tests" / "test_orders.py").read_text(encoding="utf-8")
    assert f"from {store} import reset_store" in source
    assert "from src.app.main import app" in source
    assert 'COLLECTION = app.url_path_for("list_orders")' in source
    assert 'assert error_message(response) == "Order not found"' in source
    assert 'return response.json()["detail"]' in source
    imports = [line for line in source.splitlines() if line.startswith("from src")]
    assert imports == sorted(imports, key=lambda line: line.split()[1].lower())
    compile(source, "test_orders.py", "exec")
    assert package.is_dir()


def test_test_module_imports_a_differently_named_app(tmp_path: Path) -> None:
    make_project(tmp_path, nested=False)
    metadata = tmp_path / "pyproject.toml"
    metadata.write_text(
        metadata.read_text(encoding="utf-8").replace(
            'app_module = "src.main:app"', 'app_module = "src.main:application"'
        ),
        encoding="utf-8",
    )
    main = tmp_path / "src" / "main.py"
    main.write_text(main.read_text(encoding="utf-8") + "application = app\n")
    (tmp_path / "tests").mkdir()
    add_new_route(str(tmp_path), "orders")
    source = (tmp_path / "tests" / "test_orders.py").read_text(encoding="utf-8")
    assert "from src.main import application as app" in source


def test_template_module_import_is_reused(tmp_path: Path) -> None:
    """``addroute items`` on fastapi-default must not register items twice."""
    package = make_project(tmp_path, nested=False, preset="classic-layered")
    api = package / "api" / "api.py"
    api.write_text(
        "from fastapi import APIRouter\n\nfrom src.api.routes import items\n\n"
        "# fastkit:imports\n\napi_router = APIRouter()\n"
        "api_router.include_router(items.router)\n# fastkit:routes\n",
        encoding="utf-8",
    )
    before = api.read_bytes()
    add_new_route(str(tmp_path), "items")
    assert api.read_bytes() == before


# ------------------------------------------------------------
# main.py mounts the API router under API_V1_PREFIX
# ------------------------------------------------------------

_MAIN = "from fastapi import FastAPI\n\n# fastkit:imports\n\napp = FastAPI()\n# fastkit:routes\n"


def _main_project(
    root: Path, main: str, config: Optional[str] = None
) -> Tuple[Path, Path]:
    src = root / "src"
    src.mkdir()
    (src / "main.py").write_text(main, encoding="utf-8")
    if config is not None:
        (src / "core").mkdir()
        (src / "core" / "config.py").write_text(config, encoding="utf-8")
    return src, src / "main.py"


def test_main_mounts_under_the_config_prefix(tmp_path: Path) -> None:
    src, main = _main_project(
        tmp_path, _MAIN, 'class S:\n    API_V1_PREFIX = "/api/v1"\nsettings = S()\n'
    )
    _update_main_app(str(src), "orders")
    content = main.read_text(encoding="utf-8")
    assert "from src.core.config import settings" in content
    assert "app.include_router(api_router, prefix=settings.API_V1_PREFIX)" in content


def test_main_that_already_imports_settings_is_not_reimported(tmp_path: Path) -> None:
    main_source = _MAIN.replace(
        "# fastkit:imports",
        "from src.core.config import settings as settings\n# fastkit:imports",
    )
    src, main = _main_project(tmp_path, main_source, "API_V1_PREFIX = '/v1'\n")
    _update_main_app(str(src), "orders")
    content = main.read_text(encoding="utf-8")
    assert content.count("import settings") == 1
    assert "prefix=settings.API_V1_PREFIX" in content


def test_single_module_settings_in_main(tmp_path: Path) -> None:
    """``fastapi-single-module`` keeps ``Settings`` inside ``src/main.py``."""
    main_source = _MAIN.replace(
        "app = FastAPI()",
        'class Settings:\n    API_V1_PREFIX: str = "/api/v1"\n\n\n'
        "settings: Settings = Settings()\napp = FastAPI()",
    )
    src, main = _main_project(tmp_path, main_source)
    _update_main_app(str(src), "orders")
    content = main.read_text(encoding="utf-8")
    assert "core.config" not in content
    assert "app.include_router(api_router, prefix=settings.API_V1_PREFIX)" in content


def test_project_without_a_prefix_setting_mounts_at_the_root(tmp_path: Path) -> None:
    src, main = _main_project(tmp_path, _MAIN, "PROJECT_NAME = 'x'\n")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.fastapi-fastkit]\napp_module = "src.main:app"\npreset = "minimal"\n',
        encoding="utf-8",
    )
    plan = plan_new_route(str(tmp_path), "orders")
    lines: List[str] = []
    plan.render(lines.append)
    assert any("define no API_V1_PREFIX" in line for line in lines)
    plan.apply()
    content = main.read_text(encoding="utf-8")
    assert "app.include_router(api_router)\n" in content
    assert "settings" not in content


def test_unparsable_main_is_treated_as_not_binding_settings(tmp_path: Path) -> None:
    broken = "app = FastAPI(\n# fastkit:routes\n"
    src, main = _main_project(tmp_path, broken, "API_V1_PREFIX = '/v1'\n")
    _update_main_app(str(src), "orders")
    content = main.read_text(encoding="utf-8")
    assert "from src.core.config import settings" in content


# ------------------------------------------------------------
# Generated router shape (no runtime dependencies needed)
# ------------------------------------------------------------


def _decorated_routes(source: str) -> Dict[str, Dict[str, object]]:
    routes: Dict[str, Dict[str, object]] = {}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.FunctionDef):
            continue
        for decorator in node.decorator_list:
            if not (
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and isinstance(decorator.func.value, ast.Name)
                and decorator.func.value.id == "router"
            ):
                continue
            keywords = {k.arg: ast.unparse(k.value) for k in decorator.keywords}
            routes[node.name] = {
                "method": decorator.func.attr,
                "path": ast.literal_eval(decorator.args[0]),
                "status": keywords.get("status_code"),
                "response_model": keywords.get("response_model"),
                "responses": keywords.get("responses"),
                "returns": ast.unparse(node.returns) if node.returns else None,
                "params": [arg.arg for arg in node.args.args],
            }
    return routes


@pytest.mark.parametrize(
    "layout, router_file",
    [
        ("classic-layer", "api/routes/health_checks.py"),
        ("domain", "domains/health_checks/router.py"),
    ],
)
def test_generated_router_declares_the_rest_contract(
    tmp_path: Path, layout: str, router_file: str
) -> None:
    package = make_project(tmp_path)
    add_new_route(str(tmp_path), "health_checks", layout=layout)
    source = (package / router_file).read_text(encoding="utf-8")
    tree = ast.parse(source)

    assert "import *" not in source
    router_call = next(
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "router"
    )
    assert ast.unparse(router_call) == (
        "APIRouter(prefix='/health_checks', tags=['health_checks'])"
    )
    not_found = "error_responses(404)"
    expected = {
        "list_health_checks": ("get", "", None, "Page[HealthCheckRead]", None),
        "create_health_check": (
            "post",
            "",
            "status.HTTP_201_CREATED",
            "HealthCheckRead",
            None,
        ),
        "get_health_check": (
            "get",
            "/{health_check_id}",
            None,
            "HealthCheckRead",
            not_found,
        ),
        "replace_health_check": (
            "put",
            "/{health_check_id}",
            None,
            "HealthCheckRead",
            not_found,
        ),
        "update_health_check": (
            "patch",
            "/{health_check_id}",
            None,
            "HealthCheckRead",
            not_found,
        ),
        "delete_health_check": (
            "delete",
            "/{health_check_id}",
            "status.HTTP_204_NO_CONTENT",
            None,
            not_found,
        ),
    }
    routes = _decorated_routes(source)
    assert set(routes) == set(expected)
    for name, (method, path, status, model, responses) in expected.items():
        route = routes[name]
        assert (route["method"], route["path"], route["status"]) == (
            method,
            path,
            status,
        )
        # The return annotation is the response model, as in the templates'
        # own items routes: no response_model= in the decorator.
        assert route["response_model"] is None
        assert route["responses"] == responses
        assert route["returns"] == (model or "None")
    assert routes["list_health_checks"]["params"][-2:] == ["limit", "offset"]
    assert {"request", "response"} <= set(routes["create_health_check"]["params"])
    assert "Annotated[" in source and "= Depends(" not in source
    assert 'response.headers["Location"]' in source
    assert "exclude_unset=True" in (
        source
        if layout == "classic-layer"
        else (package / "domains/health_checks/service.py").read_text(encoding="utf-8")
    )
    schemas = (
        package
        / (
            "schemas/health_checks.py"
            if layout == "classic-layer"
            else "domains/health_checks/schemas.py"
        )
    ).read_text(encoding="utf-8")
    classes = {n.name for n in ast.parse(schemas).body if isinstance(n, ast.ClassDef)}
    assert classes == {"HealthCheckCreate", "HealthCheckUpdate", "HealthCheckRead"}


# ------------------------------------------------------------
# Smaller paths
# ------------------------------------------------------------


def test_planned_content_is_read_back(tmp_path: Path) -> None:
    plan = RoutePlan(str(tmp_path))
    plan.create(str(tmp_path / "a.py"), "planned\n")
    assert plan.read(str(tmp_path / "a.py")) == "planned\n"


def test_display_falls_back_when_relpath_fails(tmp_path: Path) -> None:
    plan = RoutePlan(str(tmp_path))
    with patch("os.path.relpath", side_effect=ValueError("other drive")):
        assert plan.display(str(tmp_path / "a.py")).endswith("/a.py")


@pytest.mark.parametrize(
    "router_module, package",
    [("src.app.api.router", "src.app"), ("src.api", "src"), ("api.api", "")],
)
def test_package_of_router_module(router_module: str, package: str) -> None:
    assert _package_of_router_module(router_module) == package


@pytest.mark.parametrize("layout", ["classic-layer", "domain"])
def test_generator_add_new_route_plans_and_writes(tmp_path: Path, layout: str) -> None:
    package = make_project(tmp_path)
    generator = get_route_generator(layout)
    plan = generator.add_new_route(
        str(tmp_path),
        "orders",
        resolve_project_layout(str(tmp_path)),
        entity="Purchase",
    )
    assert plan.is_empty
    assert (package / "core" / "pagination.py").exists()


def test_classic_generator_requires_the_source_directory(tmp_path: Path) -> None:
    with pytest.raises(BackendExceptions, match="Source directory not found"):
        ClassicLayeredRouteGenerator().add_new_route(
            str(tmp_path), "orders", {"package_dir": str(tmp_path / "absent")}
        )
