# --------------------------------------------------------------------------
# Testcases of dependency resolution and dependency file rendering.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import tomllib
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.package_managers import (
    PdmManager,
    PipManager,
    PoetryManager,
    UvManager,
)
from fastapi_fastkit.backend.project_builder.dependency_collector import (
    DependencySet,
    merge_requirements,
)
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    ChoiceError,
    GenerationSpec,
    ProjectChoice,
    ProjectInfo,
    choice_dependency_conflict,
    dependency_name_conflict,
)
from fastapi_fastkit.generation.dependencies import (
    has_specifier,
    merge_dev_group,
    parse_requirements_text,
    render_dependency_files,
    requirement_name,
    resolve_dependencies,
    sanitized_custom_packages,
    sync_pyproject_dev_declarations,
    template_dependencies,
)
from fastapi_fastkit.utils.messages import capture_messages

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)

#: fastkit 1.x's "standard" stack list (stack mode stays in the API).
STANDARD_STACK = [
    "fastapi",
    "uvicorn",
    "sqlalchemy",
    "alembic",
    "pytest",
    "pydantic",
    "pydantic-settings",
]


def _templates() -> List[str]:
    return sorted(
        d.name
        for d in TEMPLATE_ROOT.iterdir()
        if d.is_dir() and (d / "pyproject.toml-tpl").is_file()
    )


def _fail_probe(self: Any) -> bool:
    raise AssertionError("rendering must not probe for installed tools")


@pytest.fixture
def no_probing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Any availability probe fails the test."""
    for cls in (PipManager, UvManager, PdmManager, PoetryManager):
        monkeypatch.setattr(cls, "is_available", _fail_probe)


# ------------------------------------------------------------------ template


@pytest.mark.parametrize("template", _templates())
def test_template_dependencies_follow_the_template_pyproject(template: str) -> None:
    # given
    data = tomllib.loads(
        (TEMPLATE_ROOT / template / "pyproject.toml-tpl").read_text(encoding="utf-8")
    )

    # when
    deps = template_dependencies(str(TEMPLATE_ROOT / template))

    # then
    assert list(deps.runtime) == data["project"]["dependencies"]
    assert list(deps.dev) == data.get("dependency-groups", {}).get("dev", [])
    assert not any(entry.startswith("#") for entry in [*deps.runtime, *deps.dev])


def test_requirements_fallback_strips_comments_options_and_dev_tools(
    tmp_path: Path,
) -> None:
    # given
    (tmp_path / "requirements.txt-tpl").write_text(
        "# Database drivers\n"
        "-r base.txt\n"
        "-c constraints.txt\n"
        "--index-url https://example.invalid/simple\n"
        "\n"
        "fastapi>=0.100  # web\n"
        "sqlmodel\n"
        "pytest>=8\n"
        "ruff\n"
    )

    # when
    deps = template_dependencies(str(tmp_path))

    # then
    assert deps.runtime == ("fastapi>=0.100", "sqlmodel")
    assert deps.dev == ("pytest>=8", "ruff")


def test_requirements_template_reads_the_dev_file_next_to_it(tmp_path: Path) -> None:
    # given: no pyproject.toml-tpl, runtime and dev requirements files
    (tmp_path / "requirements.txt-tpl").write_text("fastapi\nruff\n")
    (tmp_path / "requirements-dev.txt-tpl").write_text(
        "-r requirements.txt\nblack>=24  # fmt\nmypy\nfastapi\n"
    )

    # when
    deps = template_dependencies(str(tmp_path))

    # then: every entry of the dev file is dev; a runtime name stays runtime
    assert deps.runtime == ("fastapi",)
    assert deps.dev == ("black>=24", "mypy", "ruff")


def test_unreadable_dev_requirements_template_is_skipped(tmp_path: Path) -> None:
    (tmp_path / "requirements.txt-tpl").write_text("fastapi\npytest\n")
    (tmp_path / "requirements-dev.txt-tpl").write_bytes(b"\xff\xfe\x00 bad")

    assert template_dependencies(str(tmp_path)) == DependencySet(
        runtime=("fastapi",), dev=("pytest",)
    )


def test_pyproject_without_dependencies_falls_back(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml-tpl").write_text("[project]\nname = 'x'\n")
    (tmp_path / "requirements.txt-tpl").write_text("fastapi\n")

    assert template_dependencies(str(tmp_path)).runtime == ("fastapi",)


def test_broken_pyproject_falls_back(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml-tpl").write_text("[project\n")
    (tmp_path / "requirements.txt-tpl").write_text("uvicorn\n")

    assert template_dependencies(str(tmp_path)).runtime == ("uvicorn",)


def test_setup_py_fallback(tmp_path: Path) -> None:
    (tmp_path / "setup.py-tpl").write_text(
        'install_requires: list[str] = [\n    "fastapi",\n    "uvicorn",\n]\n'
    )

    assert template_dependencies(str(tmp_path)) == DependencySet(
        runtime=("fastapi", "uvicorn")
    )


def test_template_without_declarations(tmp_path: Path) -> None:
    assert template_dependencies(str(tmp_path)) == DependencySet()


def test_parse_requirements_text_keeps_markers() -> None:
    assert parse_requirements_text(
        'uvloop==0.22.1; sys_platform != "win32"\n  # x\n'
    ) == ['uvloop==0.22.1; sys_platform != "win32"']


def test_requirement_name_is_canonical() -> None:
    assert requirement_name("Pydantic_Settings[x]>=2; python_version>'3'") == (
        "pydantic-settings"
    )


def test_template_mode_resolves_the_template_declarations() -> None:
    spec = GenerationSpec(ProjectInfo("p"), "fastapi-hello")

    deps = resolve_dependencies(spec)

    assert deps == template_dependencies(str(TEMPLATE_ROOT / "fastapi-hello"))


# ------------------------------------------------------------- stack/features


def _features(**features: Any) -> GenerationSpec:
    return GenerationSpec(
        ProjectInfo("p"),
        "fastapi-default",
        preset="classic-layered",
        features=features,
        dependency_files="generated",
    )


def test_features_mode_puts_testing_and_tooling_into_dev() -> None:
    # when
    deps = resolve_dependencies(
        _features(testing="Coverage", tooling=("ruff", "pre-commit"))
    )

    # then
    names = {requirement_name(r) for r in deps.runtime}
    assert {"fastapi", "uvicorn", "pydantic", "pydantic-settings"} <= names
    assert {"pytest", "pytest-cov", "ruff", "pre-commit"} <= set(deps.dev)
    assert not {"pytest", "ruff"} & set(deps.runtime)


@pytest.mark.parametrize(
    ("template", "preset"),
    [
        ("fastapi-single-module", "single-module"),
        ("fastapi-default", "classic-layered"),
        ("fastapi-domain-starter", "domain-starter"),
    ],
)
@pytest.mark.parametrize(
    "features",
    [{}, {"database": "SQLite"}, {"database": "PostgreSQL", "authentication": "JWT"}],
)
def test_features_mode_keeps_the_template_floors(
    template: str, preset: str, features: Dict[str, Any]
) -> None:
    spec = GenerationSpec(
        ProjectInfo("p"),
        template,
        preset=preset,
        features=features,
        dependency_files="generated",
    )

    deps = resolve_dependencies(spec)

    floors = template_dependencies(str(TEMPLATE_ROOT / template)).runtime
    assert floors
    for requirement in floors:
        assert requirement in deps.runtime
    # A package appears once, with the template's specifier.
    names = [requirement_name(r) for r in deps.runtime]
    assert len(names) == len(set(names))


def test_single_file_sqlite_runtime_is_the_floors_plus_the_database() -> None:
    spec = GenerationSpec(
        ProjectInfo("p"),
        "fastapi-single-module",
        preset="single-module",
        features={"database": "SQLite"},
        dependency_files="generated",
    )

    runtime = resolve_dependencies(spec).runtime

    assert "aiosqlite" in runtime
    assert "sqlalchemy[asyncio]" in runtime
    assert "fastapi>=0.141.1" in runtime
    assert "uvicorn[standard]>=0.52.4" in runtime
    assert "fastapi" not in runtime


@pytest.mark.parametrize(
    ("custom", "extra", "expected"),
    [
        (("fastapi==0.115.0",), (), "fastapi==0.115.0"),
        ((), ("fastapi==0.115.0",), "fastapi==0.115.0"),
        # Without a specifier the user's entry folds into the floor.
        (("fastapi",), (), "fastapi>=0.141.1"),
    ],
)
def test_a_user_pin_replaces_the_template_floor(
    custom: tuple, extra: tuple, expected: str
) -> None:
    spec = GenerationSpec(
        ProjectInfo("p"),
        "fastapi-single-module",
        preset="single-module",
        features={},
        dependency_files="generated",
        custom_packages=custom,
        extra_dependencies=extra,
    )

    runtime = resolve_dependencies(spec).runtime

    assert [r for r in runtime if requirement_name(r) == "fastapi"] == [expected]


@pytest.mark.parametrize("source", ["custom", "extra"])
def test_a_user_pin_behind_a_marker_keeps_the_floor(source: str) -> None:
    """``fastapi==0.115.0; sys_platform == "win32"`` pins Windows only; the
    template's floor still holds on every other platform."""
    pin = 'fastapi==0.115.0; sys_platform == "win32"'
    spec = GenerationSpec(
        ProjectInfo("p"),
        "fastapi-single-module",
        preset="single-module",
        features={},
        dependency_files="generated",
        custom_packages=(pin,) if source == "custom" else (),
        extra_dependencies=(pin,) if source == "extra" else (),
    )

    runtime = resolve_dependencies(spec).runtime

    assert sorted(r for r in runtime if requirement_name(r) == "fastapi") == [
        pin,
        "fastapi>=0.141.1",
    ]


def test_has_specifier() -> None:
    assert has_specifier("fastapi==0.115.0")
    assert has_specifier(" uvicorn[standard]>=0.20 ")
    assert not has_specifier("fastapi")
    assert not has_specifier("sqlalchemy[asyncio]")


def test_compatible_release_names_the_package() -> None:
    # ``~=`` ends the name part everywhere a requirement is split.
    assert requirement_name("httpx~=0.27") == "httpx"
    assert has_specifier("httpx~=0.27")
    assert sanitized_custom_packages(["httpx~=0.27", "HTTPX~=0.27"]) == ["httpx~=0.27"]
    assert merge_requirements(["httpx~=0.27", "httpx[http2]"]) == ["httpx[http2]~=0.27"]


def test_httpx2_stays_runtime_with_oauth2() -> None:
    deps = resolve_dependencies(_features(authentication="OAuth2", testing="Basic"))

    assert "httpx2" in deps.runtime
    assert "httpx2" not in deps.dev
    assert "pytest" in deps.dev


def test_aiosqlite_is_a_dev_dependency_for_postgresql_tests() -> None:
    deps = resolve_dependencies(_features(database="PostgreSQL", testing="Basic"))

    assert "aiosqlite" in deps.dev
    assert "asyncpg" in deps.runtime


def test_custom_packages_are_sanitised_runtime_dependencies() -> None:
    spec = GenerationSpec(
        ProjectInfo("p"),
        "fastapi-single-module",
        features={},
        dependency_files="generated",
        custom_packages=("orjson", " ", "ORJSON", "bad name!"),
    )

    deps = resolve_dependencies(spec)

    assert "orjson" in deps.runtime
    assert not any(" " in d for d in deps.runtime)


def test_stack_standard_puts_pytest_into_dev() -> None:
    spec = GenerationSpec(
        ProjectInfo("p"),
        "fastapi-single-module",
        dependency_files="generated",
        extra_dependencies=tuple(STANDARD_STACK),
    )

    deps = resolve_dependencies(spec)

    assert deps.dev == ("pytest",)
    assert "sqlalchemy" in deps.runtime and "alembic" in deps.runtime


def test_legacy_leftovers_are_classified() -> None:
    spec = GenerationSpec(
        ProjectInfo("p"),
        "fastapi-single-module",
        features={},
        dependency_files="generated",
        extra_dependencies=("motor", "pytest"),
    )

    deps = resolve_dependencies(spec)

    assert "motor" in deps.runtime
    assert "pytest" in deps.dev


def test_conditional_custom_package_keeps_the_dev_tool_everywhere() -> None:
    marked = 'httpx>=0.27; sys_platform == "win32"'
    spec = GenerationSpec(
        ProjectInfo("p"),
        "fastapi-single-module",
        features={"testing": "Basic"},
        dependency_files="generated",
        custom_packages=(marked,),
    )

    deps = resolve_dependencies(spec)

    assert marked in deps.runtime
    assert "httpx" in deps.dev


# ------------------------------------------------------------------ dev merge


def test_merge_dev_group_keeps_template_entries_first_and_verbatim() -> None:
    template = ["pytest>=9.1.1", "httpx>=0.28.1", "black>=26"]

    assert merge_dev_group(template, ["pytest", "ruff", "pytest-cov"]) == [
        "pytest>=9.1.1",
        "httpx>=0.28.1",
        "black>=26",
        "pytest-cov",
        "ruff",
    ]
    assert merge_dev_group(template, ["httpx"]) == template


def test_merge_dev_group_adds_an_unconditional_entry_next_to_a_marked_one() -> None:
    template = ['httpx>=0.28; sys_platform == "win32"', "pytest"]

    assert merge_dev_group(template, ["httpx", "pytest"]) == [*template, "httpx"]


# ------------------------------------------------------------------ rendering


def _deploy(tmp_path: Path, template: str = "fastapi-default") -> Path:
    from fastapi_fastkit.backend.transducer import copy_and_convert_template

    project = tmp_path / "proj"
    copy_and_convert_template(str(TEMPLATE_ROOT / template), str(project), "")
    return project


def _load(path: Path) -> Dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


#: pre-commit is a tool no template declares, so the merge has to add it.
DEPS = DependencySet(runtime=("fastapi", "uvicorn"), dev=("pytest", "pre-commit"))


def test_pip_renders_both_requirements_files(tmp_path: Path, no_probing: None) -> None:
    # given
    project = _deploy(tmp_path)
    template_dev = _load(project / "pyproject.toml")["dependency-groups"]["dev"]
    spec = GenerationSpec(
        ProjectInfo("proj"),
        "fastapi-default",
        package_manager="pip",
        dependency_files="generated",
    )

    # when
    written = render_dependency_files(str(project), spec, DEPS)

    # then
    assert (project / "requirements.txt").read_text().splitlines() == [
        "fastapi",
        "uvicorn",
    ]
    dev_lines = (project / "requirements-dev.txt").read_text().splitlines()
    assert dev_lines[0] == "-r requirements.txt"
    assert dev_lines[1 : 1 + len(template_dev)] == template_dev
    assert dev_lines[-1] == "pre-commit"
    assert {"requirements.txt", "requirements-dev.txt", "pyproject.toml"} <= set(
        written
    )


@pytest.mark.parametrize("manager", ["uv", "pdm"])
def test_uv_and_pdm_render_the_dependency_group(
    tmp_path: Path, manager: str, no_probing: None
) -> None:
    # given
    project = _deploy(tmp_path)
    template_dev = _load(project / "pyproject.toml")["dependency-groups"]["dev"]
    spec = GenerationSpec(
        ProjectInfo("proj"),
        "fastapi-default",
        package_manager=manager,
        dependency_files="generated",
    )

    # when
    render_dependency_files(str(project), spec, DEPS)

    # then
    data = _load(project / "pyproject.toml")
    assert data["project"]["dependencies"] == ["fastapi", "uvicorn"]
    assert data["dependency-groups"]["dev"] == [*template_dev, "pre-commit"]
    assert (project / "requirements.txt").read_text().splitlines() == [
        "fastapi",
        "uvicorn",
    ]
    assert (project / "requirements-dev.txt").read_text().splitlines() == [
        "-r requirements.txt",
        *template_dev,
        "pre-commit",
    ]


def test_poetry_renders_its_dev_group(tmp_path: Path, no_probing: None) -> None:
    # given
    project = _deploy(tmp_path)
    spec = GenerationSpec(
        ProjectInfo("proj"),
        "fastapi-default",
        package_manager="poetry",
        dependency_files="generated",
    )

    # when
    render_dependency_files(str(project), spec, DEPS)

    # then
    data = _load(project / "pyproject.toml")
    poetry_dev = data["tool"]["poetry"]["group"]["dev"]["dependencies"]
    assert "pre-commit" in poetry_dev and "pytest" in poetry_dev
    assert set(data["tool"]["poetry"]["dependencies"]) == {
        "python",
        "fastapi",
        "uvicorn",
    }
    assert (project / "requirements-dev.txt").is_file()


def test_nothing_added_leaves_the_dev_group_byte_identical(
    tmp_path: Path, no_probing: None
) -> None:
    # given: requested dev packages are all in the template's group already
    project = _deploy(tmp_path)
    before = (project / "pyproject.toml").read_text(encoding="utf-8")
    spec = GenerationSpec(
        ProjectInfo("proj"),
        "fastapi-default",
        package_manager="uv",
        dependency_files="generated",
    )
    runtime = tuple(_load(project / "pyproject.toml")["project"]["dependencies"])

    # when
    render_dependency_files(
        str(project), spec, DependencySet(runtime=runtime, dev=("pytest",))
    )

    # then
    assert (project / "pyproject.toml").read_text(encoding="utf-8") == before


def test_project_without_pyproject_renders_requirements_only(
    tmp_path: Path, no_probing: None
) -> None:
    project = tmp_path / "bare"
    project.mkdir()
    spec = GenerationSpec(
        ProjectInfo("bare"),
        "fastapi-default",
        package_manager="pip",
        dependency_files="generated",
    )

    written = render_dependency_files(str(project), spec, DEPS)

    assert written == ["requirements.txt", "requirements-dev.txt"]


@pytest.mark.parametrize("name", ["requirements.txt-tpl", "setup.py-tpl"])
def test_unreadable_template_declarations_give_nothing(
    tmp_path: Path, name: str
) -> None:
    (tmp_path / name).write_bytes(b"\xff\xfe\x00 not utf-8")

    assert template_dependencies(str(tmp_path)) == DependencySet()


def test_unparsable_project_pyproject_counts_as_an_empty_dev_group(
    tmp_path: Path, no_probing: None
) -> None:
    # given: the project's pyproject cannot be parsed, so no group is read
    project = tmp_path / "broken"
    project.mkdir()
    (project / "pyproject.toml").write_text("[project\n")
    spec = GenerationSpec(
        ProjectInfo("broken"),
        "fastapi-default",
        package_manager="pip",
        dependency_files="generated",
    )

    # when
    render_dependency_files(str(project), spec, DEPS)

    # then
    assert (project / "requirements-dev.txt").read_text().splitlines() == [
        "-r requirements.txt",
        "pre-commit",
        "pytest",
    ]


# ------------------------------------------------- dev declarations stay equal


@pytest.mark.parametrize("template", _templates())
def test_template_dev_extra_equals_the_dev_group(template: str) -> None:
    """
    PDM installs ``[project.optional-dependencies].dev`` instead of
    ``[dependency-groups].dev`` when a project declares both, so a template
    that ships both must list the same packages in each.
    """
    data = tomllib.loads(
        (TEMPLATE_ROOT / template / "pyproject.toml-tpl").read_text(encoding="utf-8")
    )
    extras = data["project"].get("optional-dependencies", {})

    if "dev" in extras:
        assert extras["dev"] == data["dependency-groups"]["dev"]


@pytest.mark.parametrize("manager", ["pip", "uv", "pdm", "poetry"])
def test_every_dev_declaration_lists_the_final_dev_packages(
    tmp_path: Path, manager: str, no_probing: None
) -> None:
    # given: the template declares its tools as a group and as an extra
    project = _deploy(tmp_path, "fastapi-domain-starter")
    template_dev = _load(project / "pyproject.toml")["dependency-groups"]["dev"]
    spec = GenerationSpec(
        ProjectInfo("proj"),
        "fastapi-domain-starter",
        package_manager=manager,
        dependency_files="generated",
    )

    # when
    render_dependency_files(str(project), spec, DEPS)

    # then: the group, the extra and requirements-dev.txt agree
    expected = [*template_dev, "pre-commit"]
    data = _load(project / "pyproject.toml")
    assert data["dependency-groups"]["dev"] == expected
    assert data["project"]["optional-dependencies"]["dev"] == expected
    assert (project / "requirements-dev.txt").read_text().splitlines() == [
        "-r requirements.txt",
        *expected,
    ]


def test_sync_adds_no_declaration_the_file_does_not_have(tmp_path: Path) -> None:
    content = '[project]\nname = "x"\ndependencies = []\n'
    (tmp_path / "pyproject.toml").write_text(content)

    assert not sync_pyproject_dev_declarations(str(tmp_path), ["ruff"])
    assert (tmp_path / "pyproject.toml").read_text() == content


def test_sync_without_pyproject_does_nothing(tmp_path: Path) -> None:
    assert not sync_pyproject_dev_declarations(str(tmp_path), ["ruff"])
    assert not (tmp_path / "pyproject.toml").exists()


def test_sync_keeps_crlf_line_endings(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_bytes(
        b'[project]\r\nname = "x"\r\n\r\n[project.optional-dependencies]\r\n'
        b'dev = ["pytest"]\r\n\r\n[dependency-groups]\r\ndev = ["pytest"]\r\n'
    )

    assert sync_pyproject_dev_declarations(str(tmp_path), ["pytest", "ruff"])

    raw = (tmp_path / "pyproject.toml").read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n")
    data = tomllib.loads(raw.decode("utf-8"))
    assert data["project"]["optional-dependencies"]["dev"] == ["pytest", "ruff"]
    assert data["dependency-groups"]["dev"] == ["pytest", "ruff"]


def test_sync_warns_and_keeps_a_file_it_cannot_edit_safely(tmp_path: Path) -> None:
    # given: the extra is an inline table fastkit does not edit
    content = '[project]\nname = "x"\noptional-dependencies = {dev = ["pytest"]}\n'
    (tmp_path / "pyproject.toml").write_text(content)

    # when
    with capture_messages() as messages:
        changed = sync_pyproject_dev_declarations(str(tmp_path), ["ruff"])

    # then
    assert not changed
    assert (tmp_path / "pyproject.toml").read_text() == content
    assert [m.level for m in messages] == ["warning"]
    assert "left unchanged" in messages[0].text


def test_sync_keeps_a_group_it_cannot_edit_safely(tmp_path: Path) -> None:
    # given: the dev group is written with dotted keys
    content = '[project]\nname = "x"\n\n[dependency-groups.dev]\nx = 1\n'
    (tmp_path / "pyproject.toml").write_text(content)

    with capture_messages() as messages:
        changed = sync_pyproject_dev_declarations(str(tmp_path), ["ruff"])

    assert not changed
    assert (tmp_path / "pyproject.toml").read_text() == content
    assert "left unchanged" in messages[0].text


def test_sync_ignores_an_unreadable_file(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_bytes(b"\xff\xfe not utf-8")

    assert not sync_pyproject_dev_declarations(str(tmp_path), ["ruff"])


def test_sync_reports_a_failed_write(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "x"\n\n[project.optional-dependencies]\n'
        'dev = ["pytest"]\n'
    )

    with patch(
        "fastapi_fastkit.backend.package_managers.pyproject."
        "write_text_preserving_newlines",
        side_effect=OSError("disk full"),
    ):
        assert not sync_pyproject_dev_declarations(str(tmp_path), ["ruff"])


# ------------------------------------------- project named like a dependency


@pytest.mark.parametrize(
    "name, choice_kwargs, expected",
    [
        ("sqlmodel", {"template": "fastapi-sqlmodel"}, "sqlmodel>=0.0.42"),
        ("SQLModel", {"template": "fastapi-sqlmodel"}, "sqlmodel>=0.0.42"),
        ("shop", {"template": "fastapi-sqlmodel"}, None),
        ("FastAPI", {"level": "hello"}, "fastapi>=0.141.1"),
        # Development dependencies count too.
        ("pytest_cov", {"level": "layered"}, "pytest-cov>=7.1.0"),
        # Features mode: a package the selection adds.
        (
            "redis",
            {"level": "single-file", "features": {"caching": "Redis"}},
            "redis[hiredis]",
        ),
        ("redis", {"level": "single-file"}, None),
    ],
)
def test_choice_dependency_conflict(
    name: str, choice_kwargs: Dict[str, Any], expected: Optional[str]
) -> None:
    choice = ProjectChoice(project=ProjectInfo(name), **choice_kwargs)

    assert choice_dependency_conflict(choice) == expected


def test_dependency_name_conflict_reads_the_spec() -> None:
    spec = GenerationSpec(ProjectInfo("uvicorn"), "fastapi-default")

    assert dependency_name_conflict(spec) == "uvicorn[standard]>=0.52.4"


def test_choice_dependency_conflict_raises_for_an_invalid_choice() -> None:
    choice = ProjectChoice(project=ProjectInfo("p"), level="hello", database="SQLite")

    with pytest.raises(ChoiceError):
        choice_dependency_conflict(choice)


@pytest.mark.parametrize(
    "requirement, name",
    [
        ("fastapi", "fastapi"),
        ("Py_JWT[crypto]>=2.8", "py-jwt"),
        ("uvicorn[standard] >= 0.30", "uvicorn"),
        ('uvloop==0.22.1; sys_platform != "win32"', "uvloop"),
        ("pkg @ https://example.com/pkg-1.0.whl", "pkg"),
        ("pkg@git+https://example.com/pkg.git", "pkg"),
        ("pkg (>=1.0)", "pkg"),
        ("zope.interface~=6.0", "zope-interface"),
        ("  black  ", "black"),
    ],
)
def test_requirement_name_handles_every_pep_508_form(
    requirement: str, name: str
) -> None:
    assert requirement_name(requirement) == name


@pytest.mark.parametrize("name", ["black", "pytest", "mypy", "ruff", "pytest-cov"])
@pytest.mark.parametrize("level", ["single-file", "layered", "domain", "production"])
def test_customised_projects_check_the_template_dev_tools_too(
    level: str, name: str
) -> None:
    """Features mode keeps the template's dev group, so its tools count."""
    choice = ProjectChoice(
        project=ProjectInfo(name), level=level, features={"testing": "Basic"}
    )

    assert choice_dependency_conflict(choice) is not None
