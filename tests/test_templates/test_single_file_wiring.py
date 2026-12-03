# --------------------------------------------------------------------------
# single-file + features keeps the template's src/main.py (design R1).
#
# Generated features are wired into the shipped module through its anchors.
# Once a generated module imports the settings, the settings block moves from
# src/main.py to src/core/config.py (a module imported by main.py cannot
# import main.py). Selections that generate no such module (tooling, testing,
# deployment) leave src/main.py exactly as the template ships it.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import builtins
import importlib.util
import subprocess
import symtable
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import pytest

from fastapi_fastkit.backend.project_builder.config_generator import (
    SETTINGS_END_ANCHOR,
    SETTINGS_START_ANCHOR,
    DynamicConfigGenerator,
    SettingsInjectionError,
    _prune_unused_imports,
    cut_settings_block,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    SETTINGS_SPLIT_NOTE,
    PresetLayoutStrategist,
    _binds_at_top_level,
)
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    ChoiceError,
    GenerationError,
    GenerationSpec,
    ProjectChoice,
    ProjectInfo,
    choice_spec,
    generate,
    seeded_secret_factory,
)

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
TEMPLATE_MAIN = TEMPLATE_ROOT / "fastapi-single-module" / "src" / "main.py-tpl"
PROJECT = ProjectInfo("wiring", "bnbong", "bbbong9@gmail.com", "wiring test")

DATABASES = ["None", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis"]

#: Representative selections: every kind of wiring (routers, setup calls,
#: middleware above CORS, the database lifespan) and selections without any.
FEATURE_SETS: Dict[str, Mapping[str, Any]] = {
    "plain": {},
    "jwt": {"authentication": "JWT"},
    "session": {"authentication": "Session-based"},
    "websocket-rate-limit": {"utilities": ("WebSocket", "Rate-Limiting")},
    "structured-otel": {"logging": "structured", "monitoring": "OpenTelemetry"},
    "prometheus": {"monitoring": "Prometheus"},
    "loguru": {"monitoring": "Loguru"},
    "celery-cache": {"async_tasks": "Celery", "caching": "Redis"},
    "tooling-only": {"tooling": ("ruff", "pre-commit", "makefile")},
    "no-tests": {"testing": "None", "deployment": ("Docker",)},
}

#: Selections that generate no module importing the settings.
UNTOUCHED = {
    "tooling": {"tooling": ("ruff", "pre-commit", "github-actions", "makefile")},
    "testing": {"testing": "Advanced"},
    "deployment": {"deployment": ("Docker", "docker-compose")},
    "cors": {"utilities": ("CORS",)},
}


def _generate(
    target: Path, database: Optional[str], features: Mapping[str, Any]
) -> Optional[Path]:
    choice = ProjectChoice(
        PROJECT,
        level="single-file",
        database=None if database == "None" else database,
        features=dict(features) or None,
    )
    try:
        spec = choice_spec(choice)
    except ChoiceError:
        return None
    generate(spec, target, secret_factory=seeded_secret_factory("wiring"))
    return target


def _template_mode_main(target: Path) -> bytes:
    spec = GenerationSpec(PROJECT, "fastapi-single-module")
    generate(spec, target, secret_factory=seeded_secret_factory("wiring"))
    return (target / "src" / "main.py").read_bytes()


# --------------------------------------------------------------------------
# Name checks (what ruff reports as F821 / F401), from the symbol tables
# --------------------------------------------------------------------------


def unbound_names(source: str) -> List[str]:
    """Names the module reads that nothing at the top level binds."""
    table = symtable.symtable(source, "main.py", "exec")
    top = {
        s.get_name()
        for s in table.get_symbols()
        if s.is_assigned() or s.is_imported() or s.is_namespace()
    }
    missing = set()
    pending = [table]
    while pending:
        current = pending.pop()
        pending.extend(current.get_children())
        for symbol in current.get_symbols():
            looked_up_globally = symbol.is_global() or (
                current.get_type() == "module" and not symbol.is_assigned()
            )
            if (
                symbol.is_referenced()
                and looked_up_globally
                and not symbol.is_imported()
                and symbol.get_name() not in top
                and not hasattr(builtins, symbol.get_name())
            ):
                missing.add(symbol.get_name())
    return sorted(missing)


def unused_imports(source: str) -> List[str]:
    """Top-level imported names no scope of the module reads."""
    table = symtable.symtable(source, "main.py", "exec")
    referenced = set()
    pending = [table]
    while pending:
        current = pending.pop()
        pending.extend(current.get_children())
        referenced.update(
            s.get_name() for s in current.get_symbols() if s.is_referenced()
        )
    return sorted(
        s.get_name()
        for s in table.get_symbols()
        if s.is_imported() and s.get_name() not in referenced
    )


def _run_tool(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )


# --------------------------------------------------------------------------
# The sweep: single-file x every database x representative features
# --------------------------------------------------------------------------

_CASES: List[Tuple[str, str]] = [
    (database, name) for database in DATABASES for name in FEATURE_SETS
]


@pytest.fixture(scope="module")
def sweep(tmp_path_factory: Any) -> Dict[Tuple[str, str], Path]:
    root = tmp_path_factory.mktemp("single-file-sweep")
    projects: Dict[Tuple[str, str], Path] = {}
    for database, name in _CASES:
        project = _generate(root / f"{database}-{name}", database, FEATURE_SETS[name])
        if project is not None:
            projects[(database, name)] = project
    return projects


def test_sweep_generates_every_database(sweep: Dict[Tuple[str, str], Path]) -> None:
    assert {database for database, _ in sweep} == set(DATABASES)
    assert len(sweep) >= len(_CASES) - 6


@pytest.mark.parametrize(("database", "name"), _CASES, ids=lambda v: str(v))
def test_main_module_binds_every_name_it_uses(
    sweep: Dict[Tuple[str, str], Path], database: str, name: str
) -> None:
    project = sweep.get((database, name))
    if project is None:
        pytest.skip("not a valid selection")
    source = (project / "src" / "main.py").read_text(encoding="utf-8")

    ast.parse(source)
    assert unbound_names(source) == []
    assert unused_imports(source) == []


@pytest.mark.parametrize(("database", "name"), _CASES, ids=lambda v: str(v))
def test_settings_live_in_exactly_one_module(
    sweep: Dict[Tuple[str, str], Path], database: str, name: str
) -> None:
    project = sweep.get((database, name))
    if project is None:
        pytest.skip("not a valid selection")
    main = (project / "src" / "main.py").read_text(encoding="utf-8")
    config = project / "src" / "core" / "config.py"
    imports_settings = any(
        "from src.core.config import" in path.read_text(encoding="utf-8")
        for path in project.rglob("*.py")
        if path != config and path.parts[-2:] != ("src", "main.py")
    )

    if imports_settings:
        assert config.is_file()
        assert "class Settings(" in config.read_text(encoding="utf-8")
        assert "class Settings(" not in main
        assert "from src.core.config import settings" in main
        assert SETTINGS_START_ANCHOR not in main and SETTINGS_END_ANCHOR not in main
    else:
        assert not config.exists()
        assert "class Settings(" in main
        assert "from src.core.config" not in main


def test_lint_tools_accept_every_generated_main(
    sweep: Dict[Tuple[str, str], Path], tmp_path: Path
) -> None:
    """black, isort and ruff (F401, F821, E402, isort) over every main.py at once."""
    root = next(iter(sweep.values())).parent
    mains = [str(project / "src" / "main.py") for project in sweep.values()]
    config = next(iter(sweep.values())) / "pyproject.toml"

    black = _run_tool(root, "black", "--config", str(config), "--check", *mains)
    isort = _run_tool(
        root, "isort", "--settings-path", str(config), "--check-only", *mains
    )

    assert black.returncode == 0, black.stdout + black.stderr
    assert isort.returncode == 0, isort.stdout + isort.stderr
    if importlib.util.find_spec("ruff") is None:
        pytest.skip("ruff is not installed")
    for project in sweep.values():
        ruff = _run_tool(project, "ruff", "check", "--no-cache", "src/main.py")
        assert ruff.returncode == 0, f"{project.name}: {ruff.stdout}{ruff.stderr}"
        selected = _run_tool(
            project,
            "ruff",
            "check",
            "--no-cache",
            "--select",
            "F401,F821,E402,I",
            "src/main.py",
        )
        assert selected.returncode == 0, f"{project.name}: {selected.stdout}"


def test_wired_features_reach_the_app(sweep: Dict[Tuple[str, str], Path]) -> None:
    main = (sweep[("SQLite", "jwt")] / "src" / "main.py").read_text(encoding="utf-8")

    assert "app.include_router(database_lifespan)" in main
    assert "app.include_router(readiness_router)" in main
    assert "app.include_router(auth_router, prefix=settings.API_V1_PREFIX)" in main
    # The template's own routes are kept: /health is not regenerated.
    assert '@app.get("/health", tags=["health"])' in main
    assert "async def health()" in main


def test_middleware_goes_above_the_cors_block(
    sweep: Dict[Tuple[str, str], Path],
) -> None:
    main = (sweep[("None", "structured-otel")] / "src" / "main.py").read_text("utf-8")

    cors = main.index("if settings.all_cors_origins:")
    assert main.index("setup_logging(app)") < cors
    assert main.index("setup_telemetry(app)") < cors


# --------------------------------------------------------------------------
# Selections without a settings-importing module
# --------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(UNTOUCHED))
def test_main_stays_byte_identical_without_settings_imports(
    name: str, tmp_path: Path
) -> None:
    expected = _template_mode_main(tmp_path / "template")
    project = _generate(tmp_path / "features", "None", UNTOUCHED[name])
    assert project is not None

    assert (project / "src" / "main.py").read_bytes() == expected
    assert not (project / "src" / "core" / "config.py").exists()


def test_prometheus_is_wired_into_the_kept_module(tmp_path: Path) -> None:
    project = _generate(tmp_path / "p", "None", {"monitoring": "Prometheus"})
    assert project is not None
    main = (project / "src" / "main.py").read_text(encoding="utf-8")

    # Prometheus needs no settings, so main.py keeps them and gains the call.
    assert "class Settings(" in main
    assert "Instrumentator().instrument(app)" in main


# --------------------------------------------------------------------------
# The moved settings equal the template's
# --------------------------------------------------------------------------


def _settings_fields(source: str) -> Dict[str, str]:
    tree = ast.parse(source)
    cls = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "Settings"
    )
    fields = {
        node.target.id: ast.unparse(node.value) if node.value else ""
        for node in cls.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    for node in cls.body:
        if isinstance(node, ast.FunctionDef):
            fields[f"def {node.name}"] = ""
    return fields


def _module_constant(source: str, name: str) -> Any:
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            value = node.value
            if isinstance(value, ast.Call):  # frozenset({...})
                value = value.args[0]
            return ast.literal_eval(value)
    raise AssertionError(name)


def test_moved_settings_keep_the_template_fields_and_rules(tmp_path: Path) -> None:
    template = TEMPLATE_MAIN.read_text(encoding="utf-8")
    project = _generate(tmp_path / "p", "SQLite", {})
    assert project is not None
    moved = (project / "src" / "core" / "config.py").read_text(encoding="utf-8")

    template_fields = _settings_fields(template)
    moved_fields = _settings_fields(moved)
    template_fields["PROJECT_NAME"] = repr("wiring")
    for name in ("PROJECT_NAME", "ENVIRONMENT", "SECRET_KEY", "API_V1_PREFIX"):
        assert moved_fields[name] == template_fields[name], name
    assert "BACKEND_CORS_ORIGINS" in moved_fields
    for method in ("def all_cors_origins", "def _check_secret_key"):
        assert method in moved_fields
    assert _module_constant(moved, "KNOWN_EXAMPLE_SECRET_KEYS") >= _module_constant(
        template, "KNOWN_EXAMPLE_SECRET_KEYS"
    )
    assert _module_constant(moved, "MIN_SECRET_KEY_BYTES") == _module_constant(
        template, "MIN_SECRET_KEY_BYTES"
    )
    assert moved_fields["DATABASE_URL"] == "'sqlite+aiosqlite:///./app.db'"


def test_template_tests_find_the_moved_settings(tmp_path: Path) -> None:
    """tests/test_config.py reads the constants from the settings' own module."""
    project = _generate(tmp_path / "p", "SQLite", {})
    assert project is not None
    test_config = (project / "tests" / "test_config.py").read_text(encoding="utf-8")

    assert "from src.main import settings" in test_config
    assert "sys.modules[Settings.__module__]" in test_config
    assert not (project / "tests" / "test_main.py.orig").exists()


# --------------------------------------------------------------------------
# The cut itself
# --------------------------------------------------------------------------

MODULE = """# header
import json
import secrets
from typing import Any, Literal

from fastapi import FastAPI
from pydantic import BaseModel

# fastkit:imports


# fastkit:settings-start
def parse(value: Any) -> Any:
    return json.loads(value)


class Settings(BaseModel):
    NAME: Literal["a"] = "a"
    KEY: str = secrets.token_hex()

    def copy_of(self) -> "Settings":
        return self


settings = Settings()
# fastkit:settings-end

app = FastAPI(title=settings.NAME)
"""


def test_cut_removes_the_block_and_its_imports() -> None:
    result = cut_settings_block(MODULE, "src.core.config")

    assert result == (
        "# header\n"
        "from fastapi import FastAPI\n"
        "\n"
        "# fastkit:imports\n"
        "from src.core.config import settings\n"
        "\n"
        "app = FastAPI(title=settings.NAME)\n"
    )


def test_cut_keeps_two_blank_lines_before_a_function() -> None:
    module = MODULE.replace(
        "app = FastAPI(title=settings.NAME)\n",
        "def build() -> FastAPI:\n    return FastAPI(title=settings.NAME)\n",
    )

    result = cut_settings_block(module, "src.core.config")

    assert "from src.core.config import settings\n\n\ndef build()" in result


def test_cut_keeps_names_the_rest_of_the_module_still_uses() -> None:
    module = MODULE.replace(
        "app = FastAPI(title=settings.NAME)\n",
        "app = FastAPI(title=settings.NAME)\nVALUES: Any = json.dumps([])\n",
    )

    result = cut_settings_block(module, "src.core.config")

    assert "import json\n" in result
    assert "from typing import Any\n" in result
    assert "import secrets" not in result
    assert "Literal" not in result


def test_cut_keeps_imports_the_original_never_used() -> None:
    """Side-effect imports (unused before the cut) are not the cut's business."""
    module = MODULE.replace("import secrets\n", "import secrets\nimport logging\n")

    result = cut_settings_block(module, "src.core.config")

    assert "import logging\n" in result


def test_cut_rejects_a_module_using_a_name_of_the_block() -> None:
    module = MODULE + "default = Settings()\n"

    with pytest.raises(SettingsInjectionError, match="uses Settings outside"):
        cut_settings_block(module, "src.core.config")


@pytest.mark.parametrize(
    "module",
    [
        MODULE.replace("# fastkit:settings-start\n", ""),
        MODULE.replace("# fastkit:settings-end\n", ""),
        MODULE + "# fastkit:settings-end\n",
        MODULE.replace("# fastkit:settings-start\n", "").replace(
            "app = FastAPI", "# fastkit:settings-start\napp = FastAPI"
        ),
        MODULE.replace("# header", 'TEXT = "# fastkit:settings-start"', 1).replace(
            "# fastkit:settings-start\ndef", "def"
        ),
    ],
    ids=["no-start", "no-end", "two-ends", "reversed", "start-only-in-a-string"],
)
def test_cut_needs_one_start_above_one_end(module: str) -> None:
    with pytest.raises(SettingsInjectionError, match="needs one"):
        cut_settings_block(module, "src.core.config")


def test_cut_refuses_a_module_that_does_not_parse() -> None:
    with pytest.raises(SettingsInjectionError, match="does not parse"):
        cut_settings_block(MODULE + "def broken(:\n", "src.core.config")


def test_cut_refuses_anchors_that_split_a_statement() -> None:
    module = MODULE.replace(
        "settings = Settings()\n# fastkit:settings-end\n",
        "settings = Settings(\n# fastkit:settings-end\n)\n",
    )

    with pytest.raises(SettingsInjectionError, match="split a statement"):
        cut_settings_block(module, "src.core.config")


def test_cut_of_the_shipped_template_is_clean() -> None:
    template = TEMPLATE_MAIN.read_text(encoding="utf-8").replace("\r\n", "\n")

    result = cut_settings_block(template, "src.core.config")

    assert unbound_names(result) == []
    assert unused_imports(result) == []
    assert "class Settings" not in result and "def parse_cors" not in result
    assert result.startswith("# ---")
    assert "from fastapi import FastAPI\n" in result
    assert "\nimport json" not in result


def test_cut_reads_every_kind_of_binding_and_annotation() -> None:
    """Annotated, augmented and string-annotated names of the block count."""
    module = MODULE.replace(
        "settings = Settings()\n",
        "COUNT: int = 0\nCOUNT += 1\n\n\n"
        'def build(*args: "Settings", **kwargs: "not valid(") -> None:\n'
        "    pass\n\n\nsettings = Settings()\n",
    )

    module = module.replace(
        "# fastkit:settings-start\n", "# fastkit:settings-start\nimport re\n\n\n"
    ).replace("return json.loads(value)", "return json.loads(re.escape(value))")

    result = cut_settings_block(module, "src.core.config")

    assert "COUNT" not in result and "def build" not in result
    assert "import re" not in result
    with pytest.raises(SettingsInjectionError, match="uses COUNT outside"):
        cut_settings_block(module + "print(COUNT)\n", "src.core.config")


@pytest.mark.parametrize(
    ("source", "bound"),
    [
        ("from x import settings\n", True),
        ("import settings.sub\n", True),
        ("settings = 1\n", True),
        ("settings: int = 1\n", True),
        ("def settings() -> None: ...\n", True),
        ("class settings: ...\n", True),
        ("other = 1\nif True:\n    settings = 1\n", False),
        ("def broken(:\n", False),
    ],
)
def test_top_level_binding_detection(source: str, bound: bool) -> None:
    assert _binds_at_top_level(source, "settings") is bound


def test_pruning_rewrites_partly_used_statements() -> None:
    source = (
        "from __future__ import annotations\n"
        "import os, sys\n"
        "from .local import a, b as c\n"
        "print(os, a)\n"
    )

    result = _prune_unused_imports(source, {"sys", "c", "annotations"})

    assert result == (
        "from __future__ import annotations\n"
        "import os\n"
        "from .local import a\n"
        "print(os, a)\n"
    )


def test_pruning_a_whole_section_drops_its_blank_line() -> None:
    source = "# header\nimport json\n\nimport fastapi\n\nprint(fastapi)\n"

    assert _prune_unused_imports(source, {"json"}) == (
        "# header\nimport fastapi\n\nprint(fastapi)\n"
    )


def test_pruning_the_tail_of_a_section_keeps_the_section_break() -> None:
    source = "import fastapi\nimport pydantic\n\n# anchor\nprint(fastapi)\n"

    assert _prune_unused_imports(source, {"pydantic"}) == (
        "import fastapi\n\n# anchor\nprint(fastapi)\n"
    )


def test_pruning_the_last_line_of_a_module() -> None:
    assert _prune_unused_imports("import os\nimport sys", {"sys"}) == "import os"


# --------------------------------------------------------------------------
# Generator and strategist decisions
# --------------------------------------------------------------------------


def _single_module_generator(
    config: Dict[str, Any], project_dir: Path, **options: Any
) -> DynamicConfigGenerator:
    layout = PresetLayoutStrategist("single-module").generator_options()
    layout.update(options)
    return DynamicConfigGenerator(config, str(project_dir), **layout)


def test_settings_move_only_for_a_module_holding_them(tmp_path: Path) -> None:
    config = {"database": {"type": "SQLite"}}

    assert _single_module_generator(config, tmp_path).settings_moved
    assert not _single_module_generator(
        config, tmp_path, settings_in_main=False
    ).settings_moved
    assert not _single_module_generator({}, tmp_path).settings_moved


def test_preset_named_in_the_config_decides_the_defaults(tmp_path: Path) -> None:
    single = DynamicConfigGenerator({"architecture_preset": "minimal"}, str(tmp_path))
    domain = DynamicConfigGenerator(
        {"architecture_preset": "domain-starter"}, str(tmp_path)
    )
    unnamed = DynamicConfigGenerator({}, str(tmp_path))

    assert (single.settings_in_main, single.sql_items) == (True, False)
    assert (domain.settings_in_main, domain.sql_items) == (False, True)
    assert (unnamed.settings_in_main, unnamed.sql_items) == (False, False)


def test_unimported_settings_module_is_neither_planned_nor_written(
    tmp_path: Path,
) -> None:
    generator = _single_module_generator({"tooling": ["ruff"]}, tmp_path)

    assert "src/core/config.py" not in generator.planned_files()
    assert generator.apply_settings_module() == []
    assert not (tmp_path / "src" / "core" / "config.py").exists()


def test_planned_files_name_the_rewritten_main(tmp_path: Path) -> None:
    planned = _single_module_generator(
        {"database": {"type": "SQLite"}}, tmp_path
    ).planned_files()

    assert {"src/main.py", "src/core/config.py", "src/core/database.py"} <= set(planned)


def test_moving_without_a_main_module_writes_nothing(tmp_path: Path) -> None:
    generator = _single_module_generator({"database": {"type": "SQLite"}}, tmp_path)

    assert generator.move_settings_out_of_main() == []


def test_generation_notes_say_when_the_settings_moved() -> None:
    strategist = PresetLayoutStrategist("single-module")

    assert SETTINGS_SPLIT_NOTE in strategist.generation_notes(
        {"database": {"type": "PostgreSQL"}}
    )
    assert SETTINGS_SPLIT_NOTE not in strategist.generation_notes(
        {"monitoring": "Prometheus"}
    )
    assert SETTINGS_SPLIT_NOTE not in PresetLayoutStrategist(
        "domain-starter"
    ).generation_notes({"database": {"type": "PostgreSQL"}})


def test_guide_layout_reports_the_split(tmp_path: Path) -> None:
    moved = _single_module_generator({"database": {"type": "SQLite"}}, tmp_path)
    kept = _single_module_generator({"tooling": ["ruff"]}, tmp_path)

    assert moved.guide_layout()["single_file_split"] is True
    assert kept.guide_layout()["single_file_split"] is False


def test_wiring_skips_the_settings_import_when_main_defines_settings(
    tmp_path: Path,
) -> None:
    main = tmp_path / "src" / "main.py"
    main.parent.mkdir(parents=True)
    main.write_text(
        "from fastapi import FastAPI\n\n# fastkit:imports\n\n"
        "settings = object()\napp = FastAPI()\n# fastkit:routes\n",
        encoding="utf-8",
    )

    wired = PresetLayoutStrategist("single-module").wire_generated_routers(
        str(tmp_path), {"utilities": ["WebSocket"]}
    )

    content = main.read_text(encoding="utf-8")
    assert wired == ["WebSocket"]
    assert "from src.core.config import settings" not in content
    assert "from src.features import websocket" in content


def test_single_module_warns_only_when_main_is_missing(tmp_path: Path) -> None:
    strategist = PresetLayoutStrategist("single-module")
    config = {"database": {"type": "SQLite"}}

    warnings = strategist.compatibility_warnings(config)

    assert warnings[0] == strategist.profile.manual_wiring_note
    assert "Database lifespan" in warnings[1]
    assert (
        strategist.compatibility_warnings(
            config, wired=["Database lifespan", "Readiness probe"]
        )
        == []
    )


def test_every_preset_keeps_its_template_main(tmp_path: Path) -> None:
    for preset in PresetLayoutStrategist.supported_presets():
        strategist = PresetLayoutStrategist(preset)
        generator = DynamicConfigGenerator(
            {"database": {"type": "SQLite"}},
            str(tmp_path),
            **strategist.generator_options(),
        )
        # main.py may be edited in place (wiring), never generated.
        assert strategist.profile.main_py_relpath not in generator.build_artifacts()


# --------------------------------------------------------------------------
# In place over an existing settings module
# --------------------------------------------------------------------------


def _single_file_spec(database: str) -> Any:
    return choice_spec(ProjectChoice(PROJECT, level="single-file", database=database))


def _files(root: Path) -> Dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


@pytest.mark.parametrize(
    "content",
    [
        "from pydantic_settings import BaseSettings\n\n\n"
        "class Config(BaseSettings):\n    x: int = 1\n",
        # the class alone: main.py imports the instance
        "from pydantic_settings import BaseSettings\n\n\n"
        "class Settings(BaseSettings):\n    x: int = 1\n",
        "def broken(:\n",
    ],
    ids=["other-class", "class-without-instance", "unparsable"],
)
def test_a_kept_settings_module_without_settings_is_refused(
    tmp_path: Path, content: str
) -> None:
    # given: an in-place target that already has src/core/config.py
    config = tmp_path / "src" / "core" / "config.py"
    config.parent.mkdir(parents=True)
    config.write_text(content, encoding="utf-8")
    before = _files(tmp_path)

    # when / then: refused before anything is written
    with pytest.raises(GenerationError, match="does not define 'settings'") as error:
        generate(_single_file_spec("SQLite"), tmp_path)

    assert "src/core/config.py already exists" in str(error.value)
    assert _files(tmp_path) == before


def test_a_kept_settings_module_that_defines_settings_is_used(
    tmp_path: Path,
) -> None:
    config = tmp_path / "src" / "core" / "config.py"
    config.parent.mkdir(parents=True)
    config.write_text(
        "from pydantic_settings import BaseSettings\n\n\n"
        "class Settings(BaseSettings):\n    x: int = 1\n\n\n"
        "settings = Settings()\n",
        encoding="utf-8",
    )

    generate(_single_file_spec("SQLite"), tmp_path)

    main = (tmp_path / "src" / "main.py").read_text(encoding="utf-8")
    assert "from src.core.config import settings" in main
    assert "DATABASE_URL" in config.read_text(encoding="utf-8")


def test_a_second_run_over_its_own_output_keeps_working(tmp_path: Path) -> None:
    # given: a single-file + SQLite project generated earlier
    generate(_single_file_spec("SQLite"), tmp_path)

    # when: generated again in place with another database
    generate(_single_file_spec("PostgreSQL"), tmp_path)

    # then: main.py imports the settings the kept module still defines
    main = (tmp_path / "src" / "main.py").read_text(encoding="utf-8")
    config = (tmp_path / "src" / "core" / "config.py").read_text(encoding="utf-8")
    assert "from src.core.config import settings" in main
    assert "class Settings" not in main
    tree = ast.parse(config)
    assert any(
        isinstance(node, ast.Assign)
        and any(getattr(t, "id", "") == "settings" for t in node.targets)
        for node in tree.body
    )
