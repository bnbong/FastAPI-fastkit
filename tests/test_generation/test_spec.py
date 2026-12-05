# --------------------------------------------------------------------------
# Testcases of the generation spec and spec_from_config.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import tomllib
from pathlib import Path
from typing import Any, Dict

import pytest

from fastapi_fastkit.backend.project_builder.config_schema import (
    ConfigSchemaError,
    normalize_project_config,
)
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    GenerationError,
    GenerationSpec,
    ProjectInfo,
    SpecError,
    generate,
    spec_from_config,
)
from fastapi_fastkit.generation.spec import feature_keys, validate_spec

TEMPLATE_ROOT = FastkitConfig().FASTKIT_TEMPLATE_ROOT

INTERACTIVE_CONFIG: Dict[str, Any] = {
    "project_name": "shop",
    "author": "me",
    "author_email": "me@example.com",
    "description": "a shop",
    "architecture_preset": "classic-layered",
    "architecture_preset_description": "Layered split",
    "base_template": None,
    "database": {"type": "PostgreSQL", "packages": ["asyncpg"]},
    "authentication": "JWT",
    "async_tasks": "None",
    "caching": "None",
    "monitoring": "None",
    "testing": "Basic",
    "utilities": ["CORS"],
    "migrations": "Alembic",
    "tooling": ["ruff", "makefile"],
    "logging": "structured",
    "deployment": ["docker-compose"],
    "package_manager": "pdm",
    "custom_packages": ["orjson", "", "orjson"],
}


def test_mode_follows_features_and_dependency_files() -> None:
    project = ProjectInfo(name="p")
    assert GenerationSpec(project, "fastapi-default").mode == "template"
    assert (
        GenerationSpec(
            project, "fastapi-single-module", dependency_files="generated"
        ).mode
        == "stack"
    )
    assert (
        GenerationSpec(project, "fastapi-single-module", features={}).mode == "features"
    )


def test_spec_from_an_interactive_config() -> None:
    # when
    spec = spec_from_config(INTERACTIVE_CONFIG)

    # then
    assert spec.project == ProjectInfo("shop", "me", "me@example.com", "a shop")
    assert spec.preset == "classic-layered"
    assert spec.template == "fastapi-default"
    assert spec.package_manager == "pdm"
    assert spec.dependency_files == "generated"
    assert spec.mode == "features"
    assert spec.custom_packages == ("orjson",)
    assert spec.extra_dependencies == ()
    features = dict(spec.features or {})
    assert features["database"] == "PostgreSQL"
    assert features["authentication"] == "JWT"
    assert features["utilities"] == ("CORS",)
    assert features["tooling"] == ("ruff", "makefile")
    # compose implies Docker, inserted first
    assert features["deployment"] == ("Docker", "docker-compose")
    assert set(features) == set(feature_keys())


def test_hand_written_config_without_a_preset_uses_single_module() -> None:
    # when
    spec = spec_from_config({"project_name": "tiny", "testing": "Basic"})

    # then: fastkit 1.x used ``minimal`` here, now an alias of single-module
    assert spec.preset == "single-module"
    assert spec.template == "fastapi-single-module"
    assert spec.package_manager == FastkitConfig.DEFAULT_PACKAGE_MANAGER
    assert spec.project.author == ""
    assert dict(spec.features or {})["testing"] == "Basic"
    assert dict(spec.features or {})["database"] == "None"


def test_saved_1x_config_keeps_only_unexplained_dependencies() -> None:
    # given: a --save-config file written by fastkit 1.x
    config = dict(
        INTERACTIVE_CONFIG,
        version="0.1.0",
        base_template="fastapi-default",
        custom_packages=[],
        all_dependencies=[
            "fastapi",
            "uvicorn",
            "pydantic",
            "pydantic-settings",
            "asyncpg",
            "sqlalchemy[asyncio]",
            "pyjwt[crypto]",
            "pytest",
            "motor",
            "redis",
        ],
    )

    # when
    spec = spec_from_config(config)

    # then: catalog-derived entries are dropped, hand-added ones are kept
    assert spec.extra_dependencies == ("motor", "redis")


def test_saved_1x_pins_and_extras_win_over_derived_entries() -> None:
    """As 1.x merged ``all_dependencies`` with the derived set, a saved pin or
    extra replaces the bare derived requirement (runtime or dev by name)."""
    from fastapi_fastkit.generation.dependencies import resolve_dependencies

    # given
    config = dict(
        INTERACTIVE_CONFIG,
        all_dependencies=[
            "fastapi==0.99.0",
            "uvicorn[standard]>=0.20",
            "pytest>=8",
            "sqlalchemy",
            "pydantic",
            "  ",
            "fastapi==0.99.0",
        ],
    )

    # when
    spec = spec_from_config(config)
    deps = resolve_dependencies(spec, TEMPLATE_ROOT)

    # then: entries the selection explains as written are still dropped
    assert spec.extra_dependencies == (
        "fastapi==0.99.0",
        "uvicorn[standard]>=0.20",
        "pytest>=8",
    )
    assert "fastapi==0.99.0" in deps.runtime and "fastapi" not in deps.runtime
    assert "uvicorn[standard]>=0.20" in deps.runtime
    assert "uvicorn" not in deps.runtime
    assert "pytest>=8" in deps.dev and "pytest" not in deps.dev


@pytest.mark.parametrize(
    "value, expected",
    [("2.3.4", "2.3.4"), (2, "2"), (None, ""), ("", "")],
)
def test_config_version_becomes_the_project_version(value: Any, expected: str) -> None:
    config = {"project_name": "p", "preset": "minimal"}
    if value is not None:
        config["version"] = value

    spec = spec_from_config(config)

    assert spec.project.version == expected
    assert spec.to_config().get("version") == (expected or None)


#: One config per kind of project: every level, every template, every
#: 1.x preset.
VERSION_CASES = (
    [{"level": level.id} for level in load_catalog().levels]
    + [{"template": template.id} for template in load_catalog().templates]
    + [
        {"preset": preset}
        for preset in ("minimal", "single-module", "classic-layered", "domain-starter")
    ]
)


def _case_id(case: Dict[str, str]) -> str:
    return "-".join(f"{key}={value}" for key, value in case.items())


@pytest.mark.parametrize("manager", ["uv", "pdm", "poetry", "pip"])
@pytest.mark.parametrize("case", VERSION_CASES, ids=_case_id)
def test_config_version_becomes_the_pyproject_version(
    tmp_path: Path, case: Dict[str, str], manager: str
) -> None:
    # given
    base: Dict[str, Any] = {"project_name": "p", "package_manager": manager, **case}

    # when
    plain = generate(
        spec_from_config(base), tmp_path / "plain", secret_factory=lambda: "k" * 43
    )
    versioned = generate(
        spec_from_config(dict(base, version="3.1.4rc1")),
        tmp_path / "versioned",
        secret_factory=lambda: "k" * 43,
    )

    # then: pyproject.toml carries the version, Poetry's own table included
    text = (tmp_path / "versioned" / "pyproject.toml").read_text("utf-8")
    pyproject = tomllib.loads(text)
    assert pyproject["project"]["version"] == "3.1.4rc1"
    poetry = pyproject.get("tool", {}).get("poetry", {})
    assert poetry.get("version", "3.1.4rc1") == "3.1.4rc1"
    plain_text = (tmp_path / "plain" / "pyproject.toml").read_text("utf-8")
    assert tomllib.loads(plain_text)["project"]["version"] == "0.1.0"
    # ... and only the version lines differ
    changed = [
        (old, new)
        for old, new in zip(plain_text.splitlines(), text.splitlines())
        if old != new
    ]
    assert changed and all(
        old == 'version = "0.1.0"' and new == 'version = "3.1.4rc1"'
        for old, new in changed
    )
    assert len(plain_text.splitlines()) == len(text.splitlines())
    # every other file is byte-identical
    assert plain.files == versioned.files
    for relpath in plain.files:
        if relpath == "pyproject.toml":
            continue
        assert (tmp_path / "plain" / relpath).read_bytes() == (
            tmp_path / "versioned" / relpath
        ).read_bytes(), relpath


@pytest.mark.parametrize(
    "value, message",
    [
        ("abc", "must be a PEP 440 version such as 1.0.0, got 'abc'"),
        ("1..0", "got '1..0'"),
        ("1.0 beta", "got '1.0 beta'"),
        (1.5, 'must be a string (quote it: version: "1.10"), got float'),
        (True, "must be a string, got bool"),
        (["1.0"], "must be a string, got list"),
    ],
)
@pytest.mark.parametrize("kind", ["1.x", "2.0"])
def test_invalid_config_version_is_refused(
    tmp_path: Path, value: Any, message: str, kind: str
) -> None:
    config: Dict[str, Any] = {"project_name": "p", "version": value}
    config.update({"preset": "minimal"} if kind == "1.x" else {"level": "layered"})

    with pytest.raises(SpecError, match="Config key 'version'") as error:
        spec_from_config(config)

    assert message in str(error.value)
    assert not (tmp_path / "p").exists()


def test_an_invalid_version_on_a_spec_is_refused_before_writing(
    tmp_path: Path,
) -> None:
    spec = GenerationSpec(
        ProjectInfo(name="p", version="not a version"), "fastapi-hello"
    )

    with pytest.raises(SpecError, match="PEP 440"):
        generate(spec, tmp_path / "p")

    assert not (tmp_path / "p").exists()


def test_a_pyproject_the_version_cannot_be_written_to_fails_generation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi_fastkit.backend.package_managers.pyproject import PyprojectMergeError
    from fastapi_fastkit.generation import pipeline

    def refuse(content: str, version: str) -> str:
        raise PyprojectMergeError("unsupported layout")

    monkeypatch.setattr(pipeline, "replace_project_version", refuse)
    spec = spec_from_config(
        {"project_name": "p", "preset": "minimal", "version": "1.0"}
    )

    with pytest.raises(GenerationError, match="Could not set version 1.0 in pyproject"):
        generate(spec, tmp_path / "p")


@pytest.mark.parametrize("value", [" 1.2.0 ", "v2.0", "1!1.0.post2.dev3+abc.1"])
def test_valid_versions_are_kept_as_written(value: str) -> None:
    spec = spec_from_config(
        {"project_name": "p", "preset": "minimal", "version": value}
    )

    assert spec.project.version == value.strip()


def test_legacy_dependencies_argument_wins_over_the_config() -> None:
    spec = spec_from_config(
        dict(INTERACTIVE_CONFIG, all_dependencies=["motor"]),
        legacy_dependencies=["fastapi", "httpie"],
    )

    assert spec.extra_dependencies == ("httpie",)


def test_preset_alias_and_overrides() -> None:
    # given
    config = {"project_name": "p", "preset": "single-module", "package_manager": "uv"}

    # when
    aliased = spec_from_config(config)
    overridden = spec_from_config(
        config,
        package_manager="poetry",
        preset="domain-starter",
        template="fastapi-default",
    )

    # then
    assert aliased.preset == "single-module"
    assert aliased.template == "fastapi-single-module"
    assert aliased.package_manager == "uv"
    assert overridden.preset == "domain-starter"
    assert overridden.template == "fastapi-default"
    assert overridden.package_manager == "poetry"


def test_missing_project_name_is_a_spec_error() -> None:
    with pytest.raises(SpecError, match="project_name"):
        spec_from_config({"testing": "Basic"})


def test_invalid_config_is_a_spec_error() -> None:
    with pytest.raises(SpecError, match="Unknown 'database' option"):
        spec_from_config({"project_name": "p", "database": "Oracle"})


def test_to_config_round_trip_is_idempotent() -> None:
    # given
    spec = spec_from_config(INTERACTIVE_CONFIG)

    # when
    config = spec.to_config()

    # then
    assert normalize_project_config(config) == config
    assert spec_from_config(config) == spec
    assert config["database"]["type"] == "PostgreSQL"
    assert config["architecture_preset"] == "classic-layered"
    assert config["deployment"] == ["Docker", "docker-compose"]


def test_to_config_accepts_a_bare_string_for_a_multi_axis() -> None:
    spec = GenerationSpec(
        ProjectInfo("p"), "fastapi-single-module", features={"tooling": "ruff"}
    )

    assert spec.to_config()["tooling"] == ["ruff"]


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        (GenerationSpec(ProjectInfo(""), "fastapi-default"), "project name"),
        (
            GenerationSpec(ProjectInfo("p"), "fastapi-default", package_manager="npm"),
            "Unknown package manager",
        ),
        (GenerationSpec(ProjectInfo("p"), "no-such-template"), "does not exist"),
        (
            GenerationSpec(
                ProjectInfo("p"), "fastapi-single-module", features={"colour": "x"}
            ),
            "Unknown feature key",
        ),
        (
            GenerationSpec(ProjectInfo("p"), "fastapi-single-module", preset="huge"),
            "Unknown architecture preset",
        ),
        (
            GenerationSpec(
                ProjectInfo("p"),
                "fastapi-single-module",
                features={"database": "Oracle"},
            ),
            "Unknown 'database' option",
        ),
    ],
)
def test_validate_spec_rejects(spec: GenerationSpec, message: str) -> None:
    with pytest.raises(SpecError, match=message):
        validate_spec(spec, TEMPLATE_ROOT)


@pytest.mark.parametrize(
    "template", ["../outside", "OUTSIDE", "root/inner", ".hidden", "__pycache__"]
)
def test_validate_spec_accepts_only_a_template_directory_name(
    tmp_path: Path, template: str
) -> None:
    """Like ``startdemo``, only a direct, listed child of the root is a template."""
    root = tmp_path / "root"
    for directory in ("inner", ".hidden", "__pycache__"):
        (root / directory).mkdir(parents=True)
    (tmp_path / "outside").mkdir()
    if template == "OUTSIDE":
        template = str(tmp_path / "outside")  # an absolute path
    elif template == "root/inner":
        template = os.path.join("..", "root", "inner")

    with pytest.raises(SpecError, match="does not exist"):
        validate_spec(GenerationSpec(ProjectInfo("p"), template), str(root))


def test_validate_spec_and_startdemo_agree_on_template_names() -> None:
    from fastapi_fastkit.cli import available_templates
    from fastapi_fastkit.generation.spec import is_template_name

    names = sorted(os.listdir(TEMPLATE_ROOT))

    assert [n for n in names if is_template_name(TEMPLATE_ROOT, n)] == sorted(
        available_templates(TEMPLATE_ROOT)
    )
    assert not is_template_name(TEMPLATE_ROOT, "modules")


def test_app_module_falls_back_to_the_preset_without_a_template_main(
    tmp_path: Path,
) -> None:
    from fastapi_fastkit.backend.project_builder.preset_layout import (
        PresetLayoutStrategist,
    )
    from fastapi_fastkit.generation.metadata import (
        app_module_for,
        template_main_relpath,
    )

    (tmp_path / "README.md-tpl").write_text("# x\n")

    assert template_main_relpath(str(tmp_path)) == ""
    strategist = PresetLayoutStrategist("domain-starter")
    assert app_module_for(str(tmp_path), strategist) == strategist.app_module


# ------------------------------------------------------- the minimal alias


@pytest.mark.parametrize("key", ["architecture_preset", "preset"])
def test_normalize_maps_the_minimal_alias(key: str) -> None:
    normalized = normalize_project_config({"project_name": "p", key: "minimal"})

    assert normalized["architecture_preset"] == "single-module"
    assert "preset" not in normalized


def test_minimal_and_single_module_are_not_a_conflict() -> None:
    normalized = normalize_project_config(
        {
            "project_name": "p",
            "architecture_preset": "minimal",
            "preset": "single-module",
        }
    )

    assert normalized["architecture_preset"] == "single-module"


def test_a_real_preset_conflict_names_the_written_values() -> None:
    with pytest.raises(ConfigSchemaError) as error:
        normalize_project_config(
            {
                "project_name": "p",
                "architecture_preset": "minimal",
                "preset": "domain-starter",
            }
        )

    assert str(error.value) == (
        "Conflicting presets: 'architecture_preset' is 'minimal' but 'preset' is "
        "'domain-starter'. Use one of them."
    )


def test_an_unknown_preset_lists_the_three_presets() -> None:
    with pytest.raises(ConfigSchemaError) as error:
        normalize_project_config({"project_name": "p", "preset": "fastapi-empty"})

    assert str(error.value) == (
        "Unknown architecture preset 'fastapi-empty'. Allowed values: "
        "classic-layered, domain-starter, single-module"
    )


def test_a_minimal_config_generates_a_single_module_project(tmp_path: Path) -> None:
    spec = spec_from_config({"project_name": "p", "architecture_preset": "minimal"})

    result = generate(spec, tmp_path / "p")

    assert spec.preset == "single-module"
    assert result.metadata["template"] == "fastapi-single-module"
    assert result.metadata["preset"] == "single-module"


def test_the_minimal_preset_is_not_a_spec_preset() -> None:
    with pytest.raises(SpecError, match="Unknown architecture preset 'minimal'"):
        validate_spec(
            GenerationSpec(ProjectInfo("p"), "fastapi-single-module", preset="minimal"),
            TEMPLATE_ROOT,
        )
