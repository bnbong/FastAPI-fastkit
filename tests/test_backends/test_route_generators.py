"""Tests for route generators."""

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.backend.main import add_new_route, write_fastkit_metadata
from fastapi_fastkit.backend.route_generators import (
    DomainRouteGenerator,
    RouteNames,
    get_route_generator,
    resolve_route_layout,
)
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.backend.transducer import copy_and_convert_template
from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import FastkitConfig, settings


def make_project(
    root: Path,
    nested: bool = True,
    preset: Optional[str] = "domain-starter",
    aggregator: bool = True,
    anchors: bool = True,
) -> Path:
    """Create a test project."""
    package = root / "src" / "app" if nested else root / "src"
    package.mkdir(parents=True)
    prefix = "src.app" if nested else "src"
    (root / "src" / "__init__.py").write_text("", encoding="utf-8")
    (package / "__init__.py").write_text("", encoding="utf-8")
    import_anchor = "# fastkit:imports\n" if anchors else ""
    route_anchor = "# fastkit:routes\n" if anchors else ""
    main = (
        f"from fastapi import FastAPI\n{import_anchor}\napp = FastAPI()\n{route_anchor}"
    )
    if aggregator:
        api = package / "api"
        api.mkdir()
        (api / "__init__.py").write_text("", encoding="utf-8")
        router_name = "router" if nested else "api"
        (api / f"{router_name}.py").write_text(
            f"from fastapi import APIRouter\n{import_anchor}\n"
            f"api_router = APIRouter()\n{route_anchor}",
            encoding="utf-8",
        )
        main = (
            "from fastapi import FastAPI\n"
            f"from {prefix}.api.{router_name} import api_router\n{import_anchor}\n"
            f"app = FastAPI()\n{route_anchor}"
            'app.include_router(api_router, prefix="/api/v1")\n'
        )
    (package / "main.py").write_text(main, encoding="utf-8")
    metadata = (
        '[project]\nname = "test-project"\nversion = "0.1.0"\n'
        "[tool.fastapi-fastkit]\nmanaged = true\n"
        f'app_module = "{prefix}.main:app"\n'
    )
    if preset is not None:
        metadata += f"preset = {json.dumps(preset)}\n"
    (root / "pyproject.toml").write_text(metadata, encoding="utf-8")
    return package


@pytest.mark.parametrize(
    "preset, expected",
    [
        ("domain-starter", "domain"),
        ("classic-layered", "classic-layer"),
        ("minimal", "classic-layer"),
        ("single-module", "classic-layer"),
        (None, "classic-layer"),
        ("", "classic-layer"),
    ],
)
def test_layout_from_preset(
    tmp_path: Path, preset: Optional[str], expected: str
) -> None:
    make_project(tmp_path, preset=preset)
    assert resolve_route_layout(str(tmp_path)) == expected


@pytest.mark.parametrize("layout", ["classic-layer", "domain"])
@pytest.mark.parametrize(
    "preset", ["domain-starter", "classic-layered", None, "unknown"]
)
def test_explicit_layout_overrides_preset(
    tmp_path: Path, layout: str, preset: Optional[str]
) -> None:
    make_project(tmp_path, preset=preset)
    with patch("fastapi_fastkit.backend.route_generators.print_warning") as warning:
        assert resolve_route_layout(str(tmp_path), layout) == layout
    warning.assert_not_called()


@pytest.mark.parametrize(
    "content", [None, "not valid [toml", "[project]\nname = 'legacy'\n"]
)
def test_missing_or_unreadable_metadata_falls_back(
    tmp_path: Path, content: Optional[str]
) -> None:
    if content is not None:
        (tmp_path / "pyproject.toml").write_text(content, encoding="utf-8")
    assert resolve_route_layout(str(tmp_path)) == "classic-layer"


def test_unknown_preset_warns(tmp_path: Path) -> None:
    make_project(tmp_path, preset="future-preset")
    with patch("fastapi_fastkit.backend.route_generators.print_warning") as warning:
        assert resolve_route_layout(str(tmp_path)) == "classic-layer"
    warning.assert_called_once()
    assert "future-preset" in warning.call_args.args[0]


def test_invalid_layout_does_not_write(tmp_path: Path) -> None:
    make_project(tmp_path)
    before = snapshot(tmp_path)
    with pytest.raises(BackendExceptions, match="Unknown route layout"):
        add_new_route(str(tmp_path), "users", layout="invalid")
    assert snapshot(tmp_path) == before


def snapshot(root: Path) -> dict[str, bytes]:
    """Read project files for comparison."""
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


SHARED_CORE = ("core/pagination.py", "core/responses.py")


def test_shipped_items_domain_is_preserved(tmp_path: Path) -> None:
    """Keep the starter items domain unchanged."""
    template = Path(settings.FASTKIT_TEMPLATE_ROOT) / "fastapi-domain-starter"
    copy_and_convert_template(str(template), str(tmp_path))
    write_fastkit_metadata(
        str(tmp_path),
        {"preset": "domain-starter", "app_module": "src.app.main:app"},
    )
    before = snapshot(tmp_path)
    add_new_route(str(tmp_path), "items")
    after = snapshot(tmp_path)
    # Only the shared core modules may be added (when the template predates
    # them); every shipped file stays byte-identical.
    added = set(after) - set(before)
    assert added <= {str(Path("src/app") / name) for name in SHARED_CORE}
    assert {name: after[name] for name in before} == before
    add_new_route(str(tmp_path), "users")
    for name, content in before.items():
        if name != str(Path("src/app/api/router.py")):
            assert (tmp_path / name).read_bytes() == content
    router = (tmp_path / "src/app/api/router.py").read_text(encoding="utf-8")
    assert router.count("api_router.include_router(items_router.router") == 1
    assert router.count("api_router.include_router(users_router.router)") == 1
    assert (tmp_path / "tests/test_users.py").exists()

    if all(importlib.util.find_spec(name) for name in ("fastapi", "httpx")):
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                """
from fastapi import FastAPI
from fastapi.testclient import TestClient
from src.app.api.router import api_router
app = FastAPI()
app.include_router(api_router, prefix="/api/v1")
client = TestClient(app)
assert client.get("/api/v1/items").status_code == 200
created = client.post("/api/v1/users", json={"name": "Ann"})
assert created.status_code == 201
assert client.get(created.headers["location"]).status_code == 200
paths = app.openapi()["paths"]
assert paths["/api/v1/users"]["get"]["tags"] == ["users"]
assert "/api/v1/users/users" not in paths
""",
            ],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("layout", ["classic-layer", "domain"])
def test_generation_preserves_edits_and_refuses_partial_routes(
    tmp_path: Path, nested: bool, layout: str
) -> None:
    package = make_project(tmp_path, nested=nested)
    metadata = (tmp_path / "pyproject.toml").read_bytes()
    add_new_route(str(tmp_path), "users", layout=layout)
    if layout == "domain":
        edited = package / "domains/users/service.py"
        missing = package / "domains/users/schemas.py"
        assert not (package / "crud").exists()
        assert not (package / "schemas").exists()
        assert not (package / "api/routes").exists()
    else:
        edited = package / "crud/users.py"
        missing = package / "schemas/users.py"
        assert not (package / "domains").exists()
    edited.write_text("# User-edited implementation\n", encoding="utf-8")
    before = snapshot(tmp_path)
    # A re-run that would change nothing is a no-op.
    add_new_route(str(tmp_path), "users", layout=layout)
    assert snapshot(tmp_path) == before
    # A partly present route is refused (nothing written), never re-wired
    # over the files that remain.
    missing.unlink()
    partial = snapshot(tmp_path)
    with pytest.raises(BackendExceptions, match="already exists"):
        add_new_route(str(tmp_path), "users", layout=layout)
    assert snapshot(tmp_path) == partial
    assert (tmp_path / "pyproject.toml").read_bytes() == metadata


@pytest.mark.parametrize(
    "first, second", [("domain", "classic-layer"), ("classic-layer", "domain")]
)
def test_same_name_layouts_can_coexist(tmp_path: Path, first: str, second: str) -> None:
    package = make_project(tmp_path)
    add_new_route(str(tmp_path), "users", layout=first)
    add_new_route(str(tmp_path), "users", layout=second)
    assert (package / "domains/users/router.py").exists()
    assert (package / "api/routes/users.py").exists()
    before = snapshot(tmp_path)
    add_new_route(str(tmp_path), "users", layout=first)
    add_new_route(str(tmp_path), "users", layout=second)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("directory", ["api/routes", "crud", "schemas"])
def test_partial_classic_module_allows_domain(tmp_path: Path, directory: str) -> None:
    package = make_project(tmp_path)
    target = package / directory / "users.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# Existing module\n", encoding="utf-8")
    add_new_route(str(tmp_path), "users", layout="domain")
    assert target.read_text() == "# Existing module\n"
    assert (package / "domains/users/router.py").exists()


@pytest.mark.parametrize(
    "name, class_name, snake",
    [
        ("checkups", "Checkup", "checkup"),
        ("health_checks", "HealthCheck", "health_check"),
    ],
)
def test_domain_uses_singular_entity_names(
    tmp_path: Path, name: str, class_name: str, snake: str
) -> None:
    package = make_project(tmp_path)
    add_new_route(str(tmp_path), name)
    assert f"class {class_name}:" in (package / f"domains/{name}/models.py").read_text()
    assert (
        f"class {class_name}Create"
        in (package / f"domains/{name}/schemas.py").read_text()
    )
    router = (package / f"domains/{name}/router.py").read_text()
    assert f"def get_{snake}_service" in router
    assert f"def list_{name}(" in router
    assert f'"/{{{snake}_id}}"' in router


def test_entity_option_overrides_the_derived_name(tmp_path: Path) -> None:
    package = make_project(tmp_path, preset="minimal")
    add_new_route(str(tmp_path), "people", entity="Member")
    assert "class Member:" in (package / "crud/people.py").read_text()
    assert "class MemberUpdate" in (package / "schemas/people.py").read_text()
    assert "def get_member(" in (package / "api/routes/people.py").read_text()


@pytest.mark.parametrize("layout", ["classic-layer", "domain"])
@pytest.mark.parametrize("nested", [False, True])
@pytest.mark.parametrize("anchors", [False, True])
@pytest.mark.parametrize("aggregator", [False, True])
def test_generated_crud(
    tmp_path: Path, layout: str, nested: bool, anchors: bool, aggregator: bool
) -> None:
    """Run CRUD checks in a separate process to avoid src import collisions."""
    if any(importlib.util.find_spec(name) is None for name in ("fastapi", "httpx")):
        pytest.skip("Generated application runtime requires fastapi and httpx")
    make_project(tmp_path, nested=nested, aggregator=aggregator, anchors=anchors)
    add_new_route(str(tmp_path), "users", layout=layout)
    add_new_route(str(tmp_path), "groups", layout=layout)
    add_new_route(str(tmp_path), "users", layout=layout)
    prefix = "src.app" if nested else "src"
    api_prefix = "/api/v1" if aggregator else ""
    script = (
        f"PACKAGE = {prefix!r}\nAPI = {api_prefix!r}\nLAYOUT = {layout!r}\n"
        + CRUD_CHECK
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


CRUD_CHECK = """
import importlib
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient

app = importlib.import_module(PACKAGE + ".main").app
client = TestClient(app)
users = API + "/users"
groups = API + "/groups"


def page(items, total, limit=20, offset=0):
    return {"items": items, "total": total, "limit": limit, "offset": offset}


assert client.get(users).json() == page([], 0)
created = client.post(users, json={"name": "Alice"})
assert created.status_code == 201
assert created.json() == {"id": 1, "name": "Alice", "description": None}
assert created.headers["location"] == "http://testserver" + users + "/1"
assert client.get(created.headers["location"]).json() == created.json()
assert client.get(users).json() == page([created.json()], 1)
for payload in ({}, {"name": ""}, {"name": "a" * 121}, {"name": None}):
    assert client.post(users, json=payload).status_code == 422
    assert client.put(users + "/1", json=payload).status_code == 422
assert client.patch(users + "/1", json={"name": None}).status_code == 422
assert client.patch(users + "/1", json={"name": ""}).status_code == 422
assert client.post(users, json={"name": "a" * 120}).status_code == 201
assert client.post(users, json={"name": "a"}).json()["id"] == 3
listing = client.get(users, params={"limit": 2, "offset": 1}).json()
assert [user["id"] for user in listing["items"]] == [2, 3]
assert (listing["total"], listing["limit"], listing["offset"]) == (3, 2, 1)
for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
    assert client.get(users, params=params).status_code == 422
assert client.get(users, params={"offset": 10}).json() == page([], 3, offset=10)
patched = client.patch(users + "/1", json={"description": "x"})
assert patched.json() == {"id": 1, "name": "Alice", "description": "x"}
updated = client.put(users + "/1", json={"name": "Bob"})
assert updated.status_code == 200
assert updated.json() == {"id": 1, "name": "Bob", "description": None}
assert client.get(groups).json() == page([], 0)
assert client.post(groups, json={"name": "Team"}).json()["id"] == 1
deleted = client.delete(users + "/1")
assert deleted.status_code == 204 and deleted.content == b""
for method in ("GET", "PUT", "PATCH", "DELETE"):
    missing = client.request(method, users + "/1", json={"name": "Missing"})
    assert missing.status_code == 404
    assert missing.json() == {"detail": "User not found"}
assert client.get(groups + "/1").status_code == 200
assert client.post(users, json={"name": "Next"}).json()["id"] == 4
assert client.get(users, follow_redirects=False).status_code == 200
schema = client.get("/openapi.json").json()
assert set(schema["paths"][users]) == {"get", "post"}
item = schema["paths"][users + "/{user_id}"]
assert set(item) == {"get", "put", "patch", "delete"}
assert "404" in item["get"]["responses"]
assert schema["paths"][users]["post"]["responses"].keys() >= {"201", "422"}
operations = [op["operationId"] for path in schema["paths"].values() for op in path.values()]
assert len(set(operations)) == len(operations)
assert schema["paths"][users]["get"]["tags"] == ["users"]

if LAYOUT == "domain":
    repository = importlib.import_module(PACKAGE + ".domains.users.repository")
    service = importlib.import_module(PACKAGE + ".domains.users.service")
    router = importlib.import_module(PACKAGE + ".domains.users.router")
    Repository = repository.UserRepository
    dependency = router.get_user_service
    factory = lambda store: (lambda: service.UserService(store))
else:
    crud = importlib.import_module(PACKAGE + ".crud.users")
    Repository = crud.UserRepository
    dependency = crud.get_user_repository
    factory = lambda store: (lambda: store)

isolated = Repository()
assert isolated.list_page(0, 20) == ([], 0)
assert isolated.add({"name": "Isolated"}).id == 1
assert Repository().list_page(0, 20) == ([], 0)
app.dependency_overrides[dependency] = factory(isolated)
assert client.get(users).json()["items"] == [
    {"id": 1, "name": "Isolated", "description": None}
]
app.dependency_overrides.clear()
assert client.get(users).json()["total"] == 3
parallel = Repository()
with ThreadPoolExecutor(max_workers=8) as pool:
    entities = list(pool.map(lambda i: parallel.add({"name": str(i)}), range(100)))
assert {entity.id for entity in entities} == set(range(1, 101))
assert parallel.list_page(0, 200)[1] == 100
"""


@pytest.mark.parametrize("nested", [False, True])
def test_classic_without_aggregator_imports(tmp_path: Path, nested: bool) -> None:
    if importlib.util.find_spec("fastapi") is None:
        pytest.skip("Generated application runtime requires fastapi")
    make_project(tmp_path, nested=nested, preset="minimal", aggregator=False)
    add_new_route(str(tmp_path), "users")
    prefix = "src.app" if nested else "src"
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            f"from {prefix}.main import app; assert app.openapi()['paths']",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "preset, option, expected",
    [
        ("domain-starter", [], "domain"),
        ("domain-starter", ["--layout=classic-layer"], "classic-layer"),
        ("minimal", ["--layout=domain"], "domain"),
        ("single-module", [], "classic-layer"),
    ],
)
def test_cli_selects_and_displays_layout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    preset: str,
    option: list[str],
    expected: str,
) -> None:
    package = make_project(tmp_path, preset=preset)
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(
        fastkit_cli, ["addroute", "users", ".", *option], input="Y\n"
    )
    assert result.exit_code == 0, result.output
    assert "Layout" in result.output and expected in result.output
    assert (package / "domains/users/router.py").exists() == (expected == "domain")
    assert (package / "api/routes/users.py").exists() == (expected == "classic-layer")


def test_cli_invalid_layout_and_cancellation_do_not_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_project(tmp_path)
    monkeypatch.chdir(tmp_path)
    before = snapshot(tmp_path)
    runner = CliRunner()
    invalid = runner.invoke(fastkit_cli, ["addroute", "users", "--layout=invalid"])
    assert invalid.exit_code == 2 and "Invalid value" in invalid.output
    cancelled = runner.invoke(
        fastkit_cli, ["addroute", "users", "--layout=domain"], input="N\n"
    )
    assert "cancelled" in cancelled.output.lower()
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("domain_first", [False, True])
def test_router_alias_collisions(tmp_path: Path, domain_first: bool) -> None:
    make_project(tmp_path)
    routes = [("users", "domain"), ("users_router", "classic-layer")]
    if not domain_first:
        routes.reverse()
    for name, layout in routes:
        add_new_route(str(tmp_path), name, layout)
    before = snapshot(tmp_path)
    for name, layout in routes:
        add_new_route(str(tmp_path), name, layout)
    assert snapshot(tmp_path) == before
    if importlib.util.find_spec("fastapi") is None:
        pytest.skip("Generated application runtime requires fastapi")
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from src.app.main import app; paths = app.openapi()['paths']; assert '/api/v1/users' in paths; assert '/api/v1/users_router' in paths",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("legacy", [False, True])
def test_existing_domain_registration_is_preserved(
    tmp_path: Path, legacy: bool
) -> None:
    package = make_project(tmp_path)
    add_new_route(str(tmp_path), "users")
    aggregator = package / "api/router.py"
    # A registration fastkit < 1.6 wrote, or one the user customised.
    options = 'prefix="/users", tags=["users"]' if legacy else 'prefix="/custom"'
    aggregator.write_text(
        aggregator.read_text().replace(
            "include_router(users_router.router)",
            f"include_router(users_router.router, {options})",
        )
    )
    before = snapshot(tmp_path)
    with patch("fastapi_fastkit.backend.route_wiring.print_info") as info:
        add_new_route(str(tmp_path), "users")
    assert snapshot(tmp_path) == before
    assert any(
        "Keeping existing router registration" in str(c) for c in info.call_args_list
    )


@pytest.mark.parametrize(
    "template, expected",
    [
        ("fastapi-domain-starter", "domain"),
        ("fastapi-default", "classic-layer"),
        ("fastapi-empty", "classic-layer"),
        ("fastapi-single-module", "classic-layer"),
        ("unknown", "classic-layer"),
    ],
)
def test_layout_from_template(tmp_path: Path, template: str, expected: str) -> None:
    make_project(tmp_path, preset=None)
    metadata = tmp_path / "pyproject.toml"
    metadata.write_text(metadata.read_text() + f'template = "{template}"\n')
    assert resolve_route_layout(str(tmp_path)) == expected


@pytest.mark.parametrize("preset", ["minimal", "domain-starter", "unknown"])
def test_preset_takes_priority_over_template(tmp_path: Path, preset: str) -> None:
    make_project(tmp_path, preset=preset)
    metadata = tmp_path / "pyproject.toml"
    metadata.write_text(metadata.read_text() + 'template = "fastapi-domain-starter"\n')
    assert resolve_route_layout(str(tmp_path)) == (
        "domain" if preset == "domain-starter" else "classic-layer"
    )
    assert resolve_route_layout(str(tmp_path), "classic-layer") == "classic-layer"


def scaffold_starter(root: Path) -> Path:
    config = FastkitConfig()
    config.USER_WORKSPACE = str(root)
    options = ScaffoldOptions(
        project_name="starter",
        author="Test",
        author_email="test@example.com",
        description="Test",
        package_manager="pip",
        template="fastapi-domain-starter",
        with_venv=False,
        with_install=False,
        assume_yes=True,
    )
    result = ProjectScaffolder(config, options).run()
    assert "preset" not in result.metadata
    return Path(result.project_dir)


def test_scaffold_without_preset_generates_domain(tmp_path: Path) -> None:
    project = scaffold_starter(tmp_path)
    assert resolve_route_layout(str(project)) == "domain"
    add_new_route(str(project), "users")
    assert (project / "src/app/domains/users/router.py").exists()
    assert not (project / "src/app/api/routes").exists()


def test_generated_domains_reset_between_tests(tmp_path: Path) -> None:
    if any(
        importlib.util.find_spec(name) is None
        for name in ("fastapi", "httpx", "pydantic_settings")
    ):
        pytest.skip("Starter runtime dependencies are required")
    project = scaffold_starter(tmp_path)
    add_new_route(str(project), "users")
    test_file = project / "tests/test_generated_users_reset.py"
    test_file.write_text(
        """
from src.app.domains.users import models, repository, router, schemas, service

def test_first(client):
    assert client.get('/api/v1/users').json()['items'] == []
    assert client.post('/api/v1/users', json={'name': 'first'}).json()['id'] == 1
    isolated = repository.UserRepository()
    isolated.add({'name': 'isolated'})
    isolated.reset()
    assert isolated.list_page(0, 20) == ([], 0)
    assert isolated.add({'name': 'fresh'}).id == 1
    assert client.get('/api/v1/users').json()['total'] == 1

def test_second(client):
    assert client.get('/api/v1/users').json()['items'] == []
    assert client.post('/api/v1/users', json={'name': 'second'}).json()['id'] == 1
""",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--override-ini", "addopts="],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("layout", ["classic-layer", "domain"])
def test_empty_aggregator(tmp_path: Path, layout: str) -> None:
    package = make_project(tmp_path, nested=False)
    aggregator = package / "api/api.py"
    aggregator.write_text("", encoding="utf-8")
    add_new_route(str(tmp_path), "users", layout=layout)
    source = aggregator.read_text()
    assert "api_router = APIRouter()" in source
    assert source.count("include_router") == 1


@pytest.mark.parametrize("name", ["bad-name", "class"])
def test_invalid_route_name_preserves_project(tmp_path: Path, name: str) -> None:
    make_project(tmp_path)
    before = snapshot(tmp_path)
    with pytest.raises(BackendExceptions, match="Python identifier"):
        add_new_route(str(tmp_path), name)
    assert snapshot(tmp_path) == before


def test_missing_source_directory(tmp_path: Path) -> None:
    with pytest.raises(BackendExceptions, match="Source directory not found"):
        DomainRouteGenerator().add_new_route(
            str(tmp_path), "users", {"package_dir": str(tmp_path / "absent")}
        )


def test_missing_domain_templates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_project(tmp_path)
    before = snapshot(tmp_path)
    monkeypatch.setattr(settings, "FASTKIT_TEMPLATE_ROOT", str(tmp_path / "absent"))
    with pytest.raises(BackendExceptions, match="Missing domain template"):
        add_new_route(str(tmp_path), "users")
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize(
    "layout, missing, message",
    [
        ("domain", "domain/router.py-tpl", "Missing domain template"),
        ("classic-layer", "crud/new_route.py-tpl", "Missing route template"),
        ("domain", "core/pagination.py-tpl", "Missing route template"),
        ("classic-layer", "tests/test_new_route.py-tpl", "Missing route template"),
    ],
)
def test_missing_module_template_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    layout: str,
    missing: str,
    message: str,
) -> None:
    project = tmp_path / "project"
    make_project(project)
    (project / "tests").mkdir()
    (project / "src/app/core").mkdir()
    root = tmp_path / "templates"
    shutil.copytree(Path(settings.FASTKIT_TEMPLATE_ROOT) / "modules", root / "modules")
    (root / "modules" / missing).unlink()
    monkeypatch.setattr(settings, "FASTKIT_TEMPLATE_ROOT", str(root))
    before = snapshot(project)
    with pytest.raises(BackendExceptions, match=message):
        add_new_route(str(project), "users", layout=layout)
    assert snapshot(project) == before


@pytest.mark.parametrize("name", ["none", "v2", "data"])
def test_unusual_domain_names_compile(tmp_path: Path, name: str) -> None:
    package = make_project(tmp_path)
    add_new_route(str(tmp_path), name)
    for file in (package / "domains" / name).glob("*.py"):
        compile(file.read_text(), str(file), "exec")


def test_invalid_generator_layout() -> None:
    with pytest.raises(BackendExceptions, match="Unknown route layout"):
        get_route_generator("invalid")


def test_envelope_project_gets_enveloped_routes_and_tests(tmp_path: Path) -> None:
    """A route added to fastapi-custom-response answers with its envelope."""
    template = Path(settings.FASTKIT_TEMPLATE_ROOT) / "fastapi-custom-response"
    copy_and_convert_template(str(template), str(tmp_path))
    write_fastkit_metadata(
        str(tmp_path),
        {"template": "fastapi-custom-response", "app_module": "src.main:app"},
    )

    add_new_route(str(tmp_path), "orders")

    route = (tmp_path / "src/api/routes/orders.py").read_text(encoding="utf-8")
    assert "from src.helper.exceptions import error_responses" in route
    assert "from src.helper.responses import success_response" in route
    assert "from src.schemas.base import ResponseSchema" in route
    assert "responses=error_responses(422, 500)," in route
    assert "-> ResponseSchema[Page[OrderRead]]:" in route
    assert "return success_response(request, created, status_code=201)" in route
    # The project's own error_responses() is used, not a second helper.
    assert not (tmp_path / "src/core/responses.py").exists()
    tests = (tmp_path / "tests/test_orders.py").read_text(encoding="utf-8")
    assert 'return response.json()["message"]' in tests
    assert '"detail"' not in tests
    for source in (route, tests):
        compile(source, "generated", "exec")


def test_plain_project_reads_detail_in_generated_tests(tmp_path: Path) -> None:
    template = Path(settings.FASTKIT_TEMPLATE_ROOT) / "fastapi-default"
    copy_and_convert_template(str(template), str(tmp_path))
    write_fastkit_metadata(
        str(tmp_path), {"template": "fastapi-default", "app_module": "src.main:app"}
    )

    add_new_route(str(tmp_path), "orders")

    route = (tmp_path / "src/api/routes/orders.py").read_text(encoding="utf-8")
    tests = (tmp_path / "tests/test_orders.py").read_text(encoding="utf-8")
    assert "from src.core.responses import error_responses" in route
    assert "success_response" not in route
    assert "    return response.json()\n" in tests
    assert 'return response.json()["detail"]' in tests


def test_incomplete_envelope_modules_fall_back_to_plain_routes(tmp_path: Path) -> None:
    package = make_project(tmp_path, nested=False, preset="classic-layered")
    helper = package / "helper"
    helper.mkdir()
    (helper / "exceptions.py").write_text(
        "def error_responses(*codes): ...\n", encoding="utf-8"
    )

    add_new_route(str(tmp_path), "orders")

    route = (package / "api/routes/orders.py").read_text(encoding="utf-8")
    assert "from src.core.responses import error_responses" in route


def test_envelope_helpers_without_their_definitions_are_ignored(
    tmp_path: Path,
) -> None:
    package = make_project(tmp_path, nested=False, preset="classic-layered")
    helper = package / "helper"
    helper.mkdir()
    (helper / "exceptions.py").write_text(
        "def error_responses(*codes): ...\n", encoding="utf-8"
    )
    (helper / "responses.py").write_text("# no success_response here\n", "utf-8")

    add_new_route(str(tmp_path), "orders")

    route = (package / "api/routes/orders.py").read_text(encoding="utf-8")
    assert "success_response" not in route


#: ``schemas/base.py`` and ``helper/responses.py`` as fastkit 1.x generated
#: them (``Generic[T]`` instead of the Python 3.12 type-parameter syntax).
LEGACY_ENVELOPE_BASE = """from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


def utc_timestamp() -> str:
    return "2024-02-15T09:30:00.000Z"


class EnvelopeBase(BaseModel):
    timestamp: str
    status: int
    code: str
    path: str


class ResponseSchema(EnvelopeBase, Generic[T]):
    message: T = Field(..., description="Requested data.")


class ErrorResponse(EnvelopeBase):
    message: str


class FieldError(BaseModel):
    loc: list[str | int]
    msg: str
    type: str


class ValidationErrorResponse(EnvelopeBase):
    message: list[FieldError]
"""

LEGACY_SUCCESS_RESPONSE = """from typing import TypeVar

from fastapi import Request

from src.schemas.base import ResponseSchema, utc_timestamp

T = TypeVar("T")


def success_response(
    request: Request, message: T, status_code: int = 200
) -> ResponseSchema[T]:
    return ResponseSchema[T](
        timestamp=utc_timestamp(),
        status=status_code,
        code=f"HTTP-{status_code}",
        path=request.url.path,
        message=message,
    )
"""


def test_custom_response_template_uses_type_parameter_syntax() -> None:
    template = Path(settings.FASTKIT_TEMPLATE_ROOT) / "fastapi-custom-response"
    base = (template / "src/schemas/base.py-tpl").read_text(encoding="utf-8")
    helper = (template / "src/helper/responses.py-tpl").read_text(encoding="utf-8")

    assert "class ResponseSchema[T](EnvelopeBase):" in base
    assert "def success_response[T](" in helper
    for source in (base, helper):
        assert "TypeVar" not in source
        assert "Generic" not in source


def test_legacy_envelope_project_gets_enveloped_routes(tmp_path: Path) -> None:
    """A 1.x fastapi-custom-response project (``Generic[T]``) is still found."""
    template = Path(settings.FASTKIT_TEMPLATE_ROOT) / "fastapi-custom-response"
    copy_and_convert_template(str(template), str(tmp_path))
    write_fastkit_metadata(
        str(tmp_path),
        {"template": "fastapi-custom-response", "app_module": "src.main:app"},
    )
    (tmp_path / "src/schemas/base.py").write_text(LEGACY_ENVELOPE_BASE, "utf-8")
    (tmp_path / "src/helper/responses.py").write_text(LEGACY_SUCCESS_RESPONSE, "utf-8")

    add_new_route(str(tmp_path), "orders")

    route = (tmp_path / "src/api/routes/orders.py").read_text(encoding="utf-8")
    assert "from src.helper.responses import success_response" in route
    assert "-> ResponseSchema[Page[OrderRead]]:" in route
    tests = (tmp_path / "tests/test_orders.py").read_text(encoding="utf-8")
    assert 'return response.json()["message"]' in tests


@pytest.mark.parametrize(
    "source, expected",
    [
        ("class ResponseSchema(BaseModel, Generic[T]):\n    message: T\n", True),
        ("class ResponseSchema[T](EnvelopeBase):\n    message: T\n", True),
        ("def ResponseSchema[T](value: T) -> T:\n    return value\n", True),
        ("async def ResponseSchema():\n    pass\n", True),
        ("# class ResponseSchema[T](EnvelopeBase):\n", False),
        ('NOTE = "class ResponseSchema(BaseModel): ..."\n', False),
        ("ResponseSchema = dict\n", False),
        ("if True:\n    class ResponseSchema:\n        pass\n", False),
        ("class Envelope:\n    class ResponseSchema:\n        pass\n", False),
        ("class ResponseSchema(\n", False),
    ],
    ids=[
        "generic-base",
        "type-parameters",
        "function",
        "async-function",
        "comment",
        "string",
        "assignment",
        "nested-in-if",
        "nested-in-class",
        "syntax-error",
    ],
)
def test_envelope_definition_is_read_from_the_syntax_tree(
    tmp_path: Path, source: str, expected: bool
) -> None:
    from fastapi_fastkit.backend.route_generators import _defines_top_level

    module = tmp_path / "base.py"
    module.write_text(source, encoding="utf-8")

    assert _defines_top_level(str(module), "ResponseSchema") is expected


def test_envelope_definition_of_an_unreadable_module(tmp_path: Path) -> None:
    from fastapi_fastkit.backend.route_generators import _defines_top_level

    undecodable = tmp_path / "latin1.py"
    undecodable.write_bytes(b"# \xff\xfe\nclass ResponseSchema: ...\n")

    assert not _defines_top_level(str(tmp_path / "missing.py"), "ResponseSchema")
    assert not _defines_top_level(str(undecodable), "ResponseSchema")


def test_envelope_schema_named_only_in_a_comment_is_not_an_envelope(
    tmp_path: Path,
) -> None:
    package = make_project(tmp_path, nested=False, preset="classic-layered")
    helper = package / "helper"
    helper.mkdir()
    (helper / "exceptions.py").write_text(
        "def error_responses(*codes): ...\n", encoding="utf-8"
    )
    (helper / "responses.py").write_text(
        "def success_response(request, message): ...\n", encoding="utf-8"
    )
    schemas = package / "schemas"
    schemas.mkdir()
    (schemas / "base.py").write_text(
        "# class ResponseSchema[T](EnvelopeBase): moved elsewhere\n", "utf-8"
    )

    add_new_route(str(tmp_path), "orders")

    route = (package / "api/routes/orders.py").read_text(encoding="utf-8")
    assert "success_response" not in route
    assert "from src.core.responses import error_responses" in route


def test_legacy_fastapi_empty_project_gets_the_classic_layout(tmp_path: Path) -> None:
    """A project 1.x generated from the removed ``fastapi-empty`` template."""
    package = make_project(tmp_path, nested=False, preset="minimal", aggregator=False)
    metadata = tmp_path / "pyproject.toml"
    metadata.write_text(metadata.read_text() + 'template = "fastapi-empty"\n')

    add_new_route(str(tmp_path), "orders")

    for relative in ("api/routes/orders.py", "crud/orders.py", "schemas/orders.py"):
        source = (package / relative).read_text(encoding="utf-8")
        compile(source, relative, "exec")
    assert "api_router" in (package / "main.py").read_text(encoding="utf-8")
    assert not (package / "domains").exists()


# ------------------------------------------------------------
# Routes sharing an entity: each Location points into its own collection
# ------------------------------------------------------------

SHARED_ENTITY_CHECK = """
import importlib
from fastapi.testclient import TestClient

app = importlib.import_module(MODULE).app
client = TestClient(app)
schema = client.get("/openapi.json").json()
operations = [
    op["operationId"] for path in schema["paths"].values() for op in path.values()
]
assert len(set(operations)) == len(operations), operations

for collection, entity in COLLECTIONS:
    path = "/api/v1/" + collection
    created = client.post(path, json={"name": collection})
    assert created.status_code == 201, created.text
    record = created.json()
    if ENVELOPE:
        record = record["message"]
    location = created.headers["location"]
    assert location == f"http://testserver{path}/{record['id']}", location
    fetched = client.get(location)
    assert fetched.status_code == 200, fetched.text
    assert (fetched.json()["message"] if ENVELOPE else fetched.json()) == record
    get_by_id = schema["paths"][path + "/{" + entity + "_id}"]["get"]
    assert get_by_id["summary"] == "Get " + entity.title(), get_by_id["summary"]

# The template's own items route still resolves to itself.
assert app.url_path_for("get_item", item_id=7) == "/api/v1/items/7"
"""


@pytest.mark.parametrize(
    "template, module, router, envelope, runtime",
    [
        (
            "fastapi-default",
            "src.main",
            "src/api/routes/{}.py",
            False,
            ("fastapi", "httpx", "pydantic_settings"),
        ),
        (
            "fastapi-custom-response",
            "src.main",
            "src/api/routes/{}.py",
            True,
            ("fastapi", "httpx", "pydantic_settings", "aiofiles"),
        ),
        (
            "fastapi-domain-starter",
            "src.app.main",
            "src/app/domains/{}/router.py",
            False,
            ("fastapi", "httpx", "pydantic_settings"),
        ),
    ],
    ids=["classic", "envelope", "domain"],
)
def test_routes_sharing_an_entity_have_their_own_location(
    tmp_path: Path,
    template: str,
    module: str,
    router: str,
    envelope: bool,
    runtime: tuple[str, ...],
) -> None:
    """Two routes for one entity, and one sharing the template's ``Item``.

    Every route gets a ``get_<entity>`` handler, so the reverse-route name
    must be unique per module or ``url_for`` returns the first route's URL.
    """
    copy_and_convert_template(
        str(Path(settings.FASTKIT_TEMPLATE_ROOT) / template), str(tmp_path)
    )
    write_fastkit_metadata(
        str(tmp_path), {"template": template, "app_module": f"{module}:app"}
    )
    add_new_route(str(tmp_path), "orders")
    add_new_route(str(tmp_path), "archived_orders", entity="Order")
    add_new_route(str(tmp_path), "products", entity="Item")

    archived = (tmp_path / router.format("archived_orders")).read_text("utf-8")
    assert 'GET_ROUTE_NAME = "archived_orders:get_order"' in archived
    assert "    name=GET_ROUTE_NAME,\n" in archived
    assert "request.url_for(GET_ROUTE_NAME, order_id=" in archived
    assert "def get_order(" in archived

    if any(importlib.util.find_spec(name) is None for name in runtime):
        pytest.skip("Generated application runtime is not installed")
    collections = [
        ("orders", "order"),
        ("archived_orders", "order"),
        ("products", "item"),
    ]
    script = (
        f"MODULE = {module!r}\nENVELOPE = {envelope!r}\n"
        f"COLLECTIONS = {collections!r}\n" + SHARED_ENTITY_CHECK
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_summary_heading_matches_the_function_derived_summary() -> None:
    """``summary=`` keeps the text FastAPI derived from ``get_<entity>``."""
    for entity in ("Order", "HealthCheck", "HTTPRequest", "Item2x"):
        names = RouteNames("things", entity)
        derived = f"get_{names.snake}".replace("_", " ").title()
        assert f"Get {names.heading}" == derived


@pytest.mark.parametrize(
    "template, app_module, runtime",
    [
        ("fastapi-default", "src.main:app", ("fastapi", "httpx", "pydantic_settings")),
        (
            "fastapi-custom-response",
            "src.main:app",
            ("fastapi", "httpx", "pydantic_settings", "aiofiles"),
        ),
        (
            "fastapi-domain-starter",
            "src.app.main:app",
            ("fastapi", "httpx", "pydantic_settings"),
        ),
    ],
    ids=["classic", "envelope", "domain"],
)
def test_long_names_give_working_routes(
    tmp_path: Path, template: str, app_module: str, runtime: tuple[str, ...]
) -> None:
    """Names past the black-formatted range still give routes that work.

    The generated tests of a 50-character route and of a 60-character
    ``--entity`` pass (test_route_generated_format.py covers the format).
    """
    if any(importlib.util.find_spec(name) is None for name in runtime):
        pytest.skip("Generated application runtime is not installed")
    copy_and_convert_template(
        str(Path(settings.FASTKIT_TEMPLATE_ROOT) / template), str(tmp_path)
    )
    write_fastkit_metadata(
        str(tmp_path), {"template": template, "app_module": app_module}
    )
    route = "customer_order_line_item_adjustment_history_records"
    assert len(route) > 50
    add_new_route(str(tmp_path), route)
    add_new_route(str(tmp_path), "things", entity="Audit" + "Entry" * 11)

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            f"tests/test_{route}.py",
            "tests/test_things.py",
            "-q",
            "-p",
            "no:cacheprovider",
            "--override-ini",
            "addopts=",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )

    assert result.returncode == 0, result.stdout + result.stderr
