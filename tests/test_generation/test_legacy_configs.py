# --------------------------------------------------------------------------
# Config files written by fastkit 1.x produce what 1.x produced.
#
# ``tests/fixtures/configs_1x`` holds configs in the shapes 1.x wrote
# (``--save-config`` output made with v1.5.2's own code, and hand-written
# files). ``golden/<fixture>.json`` records what the stage-2 tree (the last
# one with 1.x semantics) planned for each: template, preset, features,
# package manager, entrypoint, dependencies and the files the feature
# overlay adds, less ``pytest.ini`` (the pytest and coverage settings now go
# into ``pyproject.toml``). Configs that named ``minimal`` (or no preset) now get the
# single-module preset; they are compared with
# ``golden/<fixture>.as-single-module.json``, captured from the same config
# with ``architecture_preset = "single-module"``.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import tomllib
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.generation import (
    GenerationSpec,
    generate,
    plan,
    seeded_secret_factory,
    spec_from_config,
)
from fastapi_fastkit.generation.pipeline import planned_files
from fastapi_fastkit.utils.config_file import _yaml_module, load_project_config

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "configs_1x"
GOLDEN = FIXTURES / "golden"

#: Fixtures whose 1.x preset was ``minimal`` (named, or by having none).
MINIMAL_FIXTURES = {
    "save_minimal.json",
    "handwritten_no_preset.json",
    "handwritten_minimal_leftovers.json",
}


def _fixtures() -> List[str]:
    return sorted(path.name for path in FIXTURES.iterdir() if path.is_file())


def _load(fixture: str) -> Dict[str, Any]:
    if fixture.endswith((".yaml", ".yml")) and _yaml_module() is None:
        pytest.skip("PyYAML is not installed")
    return load_project_config(str(FIXTURES / fixture))


def _golden(fixture: str) -> Dict[str, Any]:
    suffix = ".as-single-module.json" if fixture in MINIMAL_FIXTURES else ".json"
    data: Dict[str, Any] = json.loads(
        (GOLDEN / f"{fixture}{suffix}").read_text(encoding="utf-8")
    )
    return data


def test_every_fixture_has_a_golden_file() -> None:
    fixtures = _fixtures()

    assert len(fixtures) == 8
    for fixture in fixtures:
        assert (GOLDEN / f"{fixture}.json").is_file()
    for fixture in MINIMAL_FIXTURES:
        assert (GOLDEN / f"{fixture}.as-single-module.json").is_file()
        # The 1.x record shows what changed: the fastapi-empty template.
        recorded = json.loads((GOLDEN / f"{fixture}.json").read_text("utf-8"))
        assert (recorded["template"], recorded["preset"]) == (
            "fastapi-empty",
            "minimal",
        )


@pytest.mark.parametrize("fixture", _fixtures())
def test_plan_matches_the_1x_golden(fixture: str, tmp_path: Path) -> None:
    golden = _golden(fixture)
    spec = spec_from_config(_load(fixture))
    target = tmp_path / "project"

    planned = plan(spec, target)

    assert planned.template == golden["template"]
    assert planned.preset == golden["preset"]
    assert planned.metadata["features"] == golden["features"]
    assert planned.metadata["package_manager"] == golden["package_manager"]
    assert planned.app_module == golden["app_module"]
    assert list(planned.dependencies.runtime) == golden["runtime"]
    assert list(planned.dependencies.dev) == golden["dev"]
    # Every file the 1.x run added is still written, and nothing is added on
    # top of the template except those files. (The template itself may ship
    # more files now, e.g. a requirements-dev.txt.)
    files = set(planned.files)
    template_files = set(
        planned_files(
            GenerationSpec(project=spec.project, template=spec.template), target
        )
    )
    overlay = set(golden["overlay_files"])
    assert overlay <= files
    assert files - template_files == overlay - template_files


@pytest.mark.parametrize("fixture", sorted(MINIMAL_FIXTURES))
def test_minimal_configs_become_single_module_projects(fixture: str) -> None:
    spec = spec_from_config(_load(fixture))

    assert spec.preset == "single-module"
    assert spec.template == "fastapi-single-module"
    assert spec.level is None


@pytest.mark.parametrize("fixture", _fixtures())
def test_generate_each_fixture(fixture: str, tmp_path: Path) -> None:
    spec = spec_from_config(_load(fixture))

    result = generate(
        spec, tmp_path / "project", secret_factory=seeded_secret_factory("legacy")
    )

    pyproject = tomllib.loads(
        (tmp_path / "project" / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert pyproject["tool"]["fastapi-fastkit"]["template"] == spec.template
    assert result.metadata["features"] == _golden(fixture)["features"]
