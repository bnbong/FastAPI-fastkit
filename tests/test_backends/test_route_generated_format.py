# --------------------------------------------------------------------------
# Code written by ``fastkit addroute`` is in black / isort form.
#
# Routes are added to real projects generated from the templates of each
# route layout, and every file addroute creates or rewrites is checked with
# black and isort under the generated project's own configuration (and with
# ruff when it is installed).
#
# The templates are black-formatted for ordinary names; imports are sorted
# and wrapped for the names substituted, other lines are not reformatted.
# So the output is in black's format for names up to SUPPORTED_ROUTE_LENGTH;
# longer names are accepted and give valid, working code.
# --------------------------------------------------------------------------
import difflib
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import black
import isort
import pytest

from fastapi_fastkit.backend.main import add_new_route, write_fastkit_metadata
from fastapi_fastkit.backend.route_generators import plan_new_route
from fastapi_fastkit.backend.route_plan import RoutePlan
from fastapi_fastkit.backend.transducer import copy_and_convert_template
from fastapi_fastkit.core.settings import settings

LAYOUTS = {
    "classic": ("fastapi-default", "src.main:app"),
    "envelope": ("fastapi-custom-response", "src.main:app"),
    "domain": ("fastapi-domain-starter", "src.app.main:app"),
}

#: Longest route name and ``--entity`` class name whose generated files pass
#: black in every layout (measured; the boundary test below keeps it exact).
#: A derived entity is about as long as the route (``rrrs`` -> ``Rrr``). The
#: domain layout sets the bound with
#: ``return <Entity>Read.model_validate(service.get(<entity>_id))``; the
#: classic and envelope layouts reach a route of 23 and an entity of 22
#: characters, bounded by the list route's
#: ``items=[<Entity>Read.model_validate(record) for ...]``.
SUPPORTED_ROUTE_LENGTH = 19
SUPPORTED_ENTITY_LENGTH = 18

#: ``(route, --entity)`` pairs added one after another to the same project.
ROUTES: List[Tuple[str, Optional[str]]] = [
    ("orders", None),  # short
    ("archived_orders", None),  # sorts before ``base`` (envelope schemas)
    ("zebras", None),  # sorts after every module of the project
    ("stock_level_entries", None),  # long, inside the supported range
    ("people", "Member"),  # --entity override
    ("audit_entries", "AuditRevision"),  # longer --entity
]
LONG_ROUTE = "stock_level_entries"


def generate(root: Path, layout: str) -> Path:
    template, app_module = LAYOUTS[layout]
    project = root / layout
    copy_and_convert_template(
        str(Path(settings.FASTKIT_TEMPLATE_ROOT) / template), str(project)
    )
    write_fastkit_metadata(
        str(project), {"template": template, "app_module": app_module}
    )
    return project


def black_mode(project: Path) -> black.Mode:
    """The generated project's ``[tool.black]`` settings."""
    with open(project / "pyproject.toml", "rb") as file:
        config = tomllib.load(file)["tool"]["black"]
    return black.Mode(
        line_length=config["line-length"],
        target_versions={
            black.TargetVersion[version.upper()]
            for version in config.get("target-version", [])
        },
    )


def format_problems(project: Path, sources: Dict[str, str]) -> List[str]:
    """What black and isort would change, as one diff per file and tool."""
    mode = black_mode(project)
    isort_config = isort.Config(settings_path=str(project))
    problems: List[str] = []
    for name, source in sorted(sources.items()):
        expected = {
            "black": black.format_str(source, mode=mode),
            "isort": isort.code(source, config=isort_config),
        }
        for tool, formatted in expected.items():
            if formatted != source:
                diff = difflib.unified_diff(
                    source.splitlines(),
                    formatted.splitlines(),
                    f"{name} (generated)",
                    f"{name} ({tool})",
                    lineterm="",
                )
                problems.append("\n".join(diff))
    return problems


def planned_python(plan: RoutePlan) -> Dict[str, str]:
    return {
        plan.display(item.path): item.content
        for item in plan.created + plan.modified
        if item.path.endswith(".py")
    }


def add_routes(
    project: Path, routes: Iterable[Tuple[str, Optional[str]]]
) -> List[Path]:
    """Run addroute for each route; every Python file it wrote, once."""
    written: Dict[str, Path] = {}
    for route, entity in routes:
        plan = plan_new_route(str(project), route, entity=entity)
        for item in plan.created + plan.modified:
            if item.path.endswith(".py"):
                written[str(item.path)] = Path(item.path)
        add_new_route(str(project), route, entity=entity, plan=plan)
    return list(written.values())


def read_sources(project: Path, paths: Iterable[Path]) -> Dict[str, str]:
    return {
        path.relative_to(project).as_posix(): path.read_text(encoding="utf-8")
        for path in paths
    }


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_added_routes_are_black_and_isort_clean(tmp_path: Path, layout: str) -> None:
    project = generate(tmp_path, layout)

    written = add_routes(project, ROUTES)

    names = {path.name for path in written}
    assert names & {"api.py", "router.py"}, "the router aggregator was not rewritten"
    assert f"test_{LONG_ROUTE}.py" in names
    assert format_problems(project, read_sources(project, written)) == []


@pytest.mark.skipif(shutil.which("ruff") is None, reason="ruff is not installed")
@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_added_routes_are_ruff_clean(tmp_path: Path, layout: str) -> None:
    project = generate(tmp_path, layout)
    written = add_routes(project, ROUTES)

    ruff = shutil.which("ruff")
    assert ruff is not None
    result = subprocess.run(
        [ruff, "check", "--no-cache", "--extend-select", "I", *map(str, written)],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def route_of_length(length: int, underscores: bool) -> str:
    """A route name; without underscores its entity is one character shorter."""
    if not underscores:
        return "r" * (length - 1) + "s" if length > 1 else "r"
    words = "_".join(["ab"] * length)[:length]
    return words.rstrip("_") + "s" * (len(words) - len(words.rstrip("_")))


def entity_of_length(length: int) -> str:
    return "E" + "x" * (length - 1)


@pytest.fixture(scope="module")
def projects(tmp_path_factory: pytest.TempPathFactory) -> Dict[str, Path]:
    root = tmp_path_factory.mktemp("route_format")
    return {layout: generate(root, layout) for layout in LAYOUTS}


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_names_up_to_the_supported_length_are_black_and_isort_clean(
    projects: Dict[str, Path], layout: str
) -> None:
    project = projects[layout]
    problems: List[str] = []
    for length in [1, 2, 9, 17, SUPPORTED_ROUTE_LENGTH]:
        for underscores in (False, True):
            route = route_of_length(length, underscores)
            assert len(route) == length
            problems += format_problems(
                project, planned_python(plan_new_route(str(project), route))
            )
    for length in [1, 9, 17, SUPPORTED_ENTITY_LENGTH]:
        plan = plan_new_route(str(project), "things", entity=entity_of_length(length))
        problems += format_problems(project, planned_python(plan))

    assert problems == []


def test_supported_lengths_are_the_longest_that_pass(
    projects: Dict[str, Path],
) -> None:
    """One character more fails black in some layout: the bounds are exact."""
    route = route_of_length(SUPPORTED_ROUTE_LENGTH + 1, underscores=False)
    entity = entity_of_length(SUPPORTED_ENTITY_LENGTH + 1)
    route_problems: List[str] = []
    entity_problems: List[str] = []
    for project in projects.values():
        route_problems += format_problems(
            project, planned_python(plan_new_route(str(project), route))
        )
        entity_problems += format_problems(
            project,
            planned_python(plan_new_route(str(project), "things", entity=entity)),
        )

    assert route_problems and entity_problems


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
def test_names_beyond_the_supported_length_give_valid_sorted_code(
    projects: Dict[str, Path], layout: str
) -> None:
    project = projects[layout]
    isort_config = isort.Config(settings_path=str(project))
    route = route_of_length(60, underscores=True)
    plans = [
        plan_new_route(str(project), route),
        plan_new_route(str(project), "things", entity=entity_of_length(80)),
    ]

    for plan in plans:
        sources = planned_python(plan)
        assert len(sources) >= 5
        for name, source in sources.items():
            compile(source, name, "exec")
            assert isort.code(source, config=isort_config) == source, name


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
@pytest.mark.parametrize("length", [SUPPORTED_ROUTE_LENGTH + 1, 50, 70])
def test_router_registration_of_long_names_is_black_and_isort_clean(
    projects: Dict[str, Path], layout: str, length: int
) -> None:
    """The aggregator import and include_router() wrap at any length."""
    project = projects[layout]

    plan = plan_new_route(str(project), route_of_length(length, underscores=True))

    aggregator = {
        name: source
        for name, source in planned_python(plan).items()
        if name.endswith(("api/api.py", "api/router.py"))
    }
    assert len(aggregator) == 1
    assert format_problems(project, aggregator) == []


@pytest.mark.parametrize("layout", ["classic", "domain"])
def test_router_imports_with_numbers_sort_by_value(tmp_path: Path, layout: str) -> None:
    project = generate(tmp_path, layout)

    written = add_routes(project, [("orders10", None), ("orders9", None)])

    aggregator = [
        path
        for path in written
        if path.parent.name == "api" and path.name in ("api.py", "router.py")
    ]
    assert len(aggregator) == 1
    sources = read_sources(project, aggregator)
    assert format_problems(project, sources) == []
