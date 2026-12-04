# --------------------------------------------------------------------------
# Testcases of generate() and plan().
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import tomllib
from pathlib import Path
from typing import Set
from unittest.mock import patch

import pytest

from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    GenerationError,
    GenerationSpec,
    ProjectInfo,
    SpecError,
    generate,
    plan,
    seeded_secret_factory,
)
from fastapi_fastkit.generation.dependencies import requirement_name
from fastapi_fastkit.utils.messages import Message

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)

#: Dependency files a template may ship next to its pyproject.toml.
_REQUIREMENT_FILES = ("requirements.txt", "requirements-dev.txt")


def _tree(root: Path) -> Set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def _features_spec(**overrides: object) -> GenerationSpec:
    values = dict(
        project=ProjectInfo("shop", "me", "me@example.com", "a shop"),
        template="fastapi-domain-starter",
        preset="domain-starter",
        features={
            "database": "SQLite",
            "authentication": "JWT",
            "testing": "Basic",
            "tooling": ("ruff", "makefile"),
            "deployment": ("Docker",),
        },
        dependency_files="generated",
        package_manager="uv",
    )
    values.update(overrides)
    return GenerationSpec(**values)  # type: ignore[arg-type]


def test_files_match_the_tree_for_a_fresh_directory(tmp_path: Path) -> None:
    # given
    target = tmp_path / "shop"

    # when
    result = generate(_features_spec(), target)

    # then
    assert result.project_dir == str(target)
    assert set(result.files) == _tree(target)
    assert list(result.files) == sorted(result.files)
    assert result.template == "fastapi-domain-starter"
    assert result.preset == "domain-starter"
    assert result.app_module == "src.app.main:app"
    assert result.metadata["package_manager"] == "uv"
    assert "database:SQLite" in result.metadata["features"]
    assert "pytest" in result.dependencies.dev
    # The template's version floor (features mode keeps it).
    assert "fastapi>=0.141.1" in result.dependencies.runtime
    assert {"requirements.txt", "requirements-dev.txt", ".env"} <= set(result.files)
    pyproject = tomllib.loads((target / "pyproject.toml").read_text())
    assert pyproject["tool"]["fastapi-fastkit"]["preset"] == "domain-starter"
    assert all(isinstance(m, Message) for m in result.messages)


def test_template_mode_keeps_the_template_dependency_files(tmp_path: Path) -> None:
    # when
    result = generate(
        GenerationSpec(ProjectInfo("hello"), "fastapi-hello"), tmp_path / "hello"
    )

    # then: dependency files are the template's own, not rendered
    project = tmp_path / "hello"
    for name in _REQUIREMENT_FILES:
        shipped = TEMPLATE_ROOT / "fastapi-hello" / f"{name}-tpl"
        if shipped.is_file():
            assert (project / name).read_text() == shipped.read_text()
        else:
            assert name not in result.files
    assert result.metadata["features"] == []
    assert "preset" not in result.metadata
    assert result.app_module == "main:app"
    assert set(result.files) == _tree(tmp_path / "hello")


def test_stack_mode_writes_a_dev_requirements_file(tmp_path: Path) -> None:
    # when
    result = generate(
        GenerationSpec(
            ProjectInfo("stack"),
            "fastapi-single-module",
            dependency_files="generated",
            package_manager="pip",
            extra_dependencies=("fastapi", "uvicorn", "pytest"),
        ),
        tmp_path / "stack",
    )

    # then
    project = tmp_path / "stack"
    assert (project / "requirements.txt").read_text().splitlines() == [
        "fastapi",
        "uvicorn",
    ]
    dev_lines = (project / "requirements-dev.txt").read_text().splitlines()
    assert dev_lines[0] == "-r requirements.txt"
    assert "pytest>=9.1.1" in dev_lines  # the template's pinned entry wins
    assert result.dependencies.dev == ("pytest",)


def test_generation_into_an_existing_directory_keeps_env_and_other_files(
    tmp_path: Path,
) -> None:
    # given
    target = tmp_path / "shop"
    target.mkdir()
    (target / ".env").write_text("SECRET_KEY=mine\n")
    (target / "NOTES.txt").write_text("keep")

    # when
    result = generate(_features_spec(), target)

    # then
    assert (target / ".env").read_text() == "SECRET_KEY=mine\n"
    assert (target / "NOTES.txt").read_text() == "keep"
    assert ".env" not in result.files
    assert "NOTES.txt" not in result.files
    assert any("Keeping the existing .env" in m.text for m in result.messages)


def test_generating_twice_into_the_same_directory_works(tmp_path: Path) -> None:
    target = tmp_path / "again"
    generate(_features_spec(), target)

    result = generate(_features_spec(), target)

    assert (target / "pyproject.toml").is_file()
    assert tomllib.loads((target / "pyproject.toml").read_text())
    assert ".env" not in result.files


@pytest.mark.parametrize(
    ("spec", "error"),
    [
        (GenerationSpec(ProjectInfo("p"), "no-such-template"), "does not exist"),
        (
            GenerationSpec(ProjectInfo("p"), "fastapi-default", package_manager="npm"),
            "Unknown package manager",
        ),
        (
            _features_spec(features={"authentication": "Kerberos"}),
            "Unknown 'authentication' option",
        ),
        (
            _features_spec(features={"authentication": "FastAPI-Users"}),
            "FastAPI-Users",
        ),
    ],
)
def test_invalid_specs_fail_before_anything_is_written(
    tmp_path: Path, spec: GenerationSpec, error: str
) -> None:
    # given
    target = tmp_path / "never"

    # when / then
    with pytest.raises(SpecError, match=error):
        generate(spec, target)
    assert not target.exists()


def test_step_failure_keeps_messages_and_the_directory(tmp_path: Path) -> None:
    # given
    target = tmp_path / "broken"

    # when
    with patch(
        "fastapi_fastkit.generation.pipeline.write_fastkit_metadata",
        side_effect=OSError("disk full"),
    ):
        with pytest.raises(GenerationError, match="disk full") as excinfo:
            generate(_features_spec(), target)

    # then: no rollback, and what was emitted before the failure is kept
    assert target.is_dir()
    assert (target / "pyproject.toml").is_file()
    texts = [m.text for m in excinfo.value.messages]
    assert "Project metadata injected successfully" in texts
    assert isinstance(excinfo.value.__cause__, OSError)


def test_seeded_secret_factory_is_used_for_env(tmp_path: Path) -> None:
    # given
    expected = seeded_secret_factory("x")()

    # when
    generate(
        _features_spec(),
        tmp_path / "seeded",
        secret_factory=seeded_secret_factory("x"),
    )

    # then
    env = (tmp_path / "seeded" / ".env").read_text()
    assert f"SECRET_KEY={expected}" in env.splitlines()


def test_target_dir_accepts_a_path_and_is_made_absolute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    result = generate(GenerationSpec(ProjectInfo("rel"), "fastapi-hello"), "rel")

    assert result.project_dir == os.path.join(str(tmp_path), "rel")


# ----------------------------------------------------------------------- plan


def test_plan_writes_nothing_and_lists_requirements_dev(tmp_path: Path) -> None:
    # given
    target = tmp_path / "planned"

    # when
    planned = plan(_features_spec(), target)

    # then
    assert not target.exists()
    assert os.listdir(tmp_path) == []
    assert "requirements-dev.txt" in planned.files
    assert "pyproject.toml" in planned.files
    assert ".env" in planned.files
    assert "Dockerfile" in planned.files and ".dockerignore" in planned.files
    assert planned.app_module == "src.app.main:app"
    assert planned.metadata["preset"] == "domain-starter"
    assert "pytest" in planned.dependencies.dev


def test_plan_matches_what_generate_writes(tmp_path: Path) -> None:
    # given
    spec = _features_spec()

    # when
    planned = plan(spec, tmp_path / "p")
    result = generate(spec, tmp_path / "p")

    # then
    assert set(planned.files) <= _tree(tmp_path / "p")
    assert planned.dependencies == result.dependencies
    assert dict(planned.metadata) == dict(result.metadata)


_TEMPLATE_IDS = [template.id for template in load_catalog().templates]

_RICH_FEATURES = {
    "database": "PostgreSQL",
    "authentication": "JWT",
    "async_tasks": "Celery",
    "testing": "Coverage",
    "caching": "Redis",
    "monitoring": "Prometheus",
    "migrations": "Alembic",
    "logging": "structured",
    "tooling": ("ruff", "pre-commit", "github-actions", "makefile", "devcontainer"),
    "deployment": ("Docker", "docker-compose"),
}


def _assert_plan_lists_exactly_what_generate_writes(
    spec: GenerationSpec, target: Path
) -> None:
    planned = plan(spec, target)
    result = generate(spec, target)

    assert planned.files == result.files
    assert set(result.files) == _tree(target)


@pytest.mark.parametrize("template", _TEMPLATE_IDS)
def test_plan_files_equal_generate_files_for_every_template(
    tmp_path: Path, template: str
) -> None:
    """The dry-run tree of ``startdemo`` is the tree a real run writes."""
    spec = GenerationSpec(ProjectInfo("demo"), template)

    _assert_plan_lists_exactly_what_generate_writes(spec, tmp_path / "demo")


@pytest.mark.parametrize(
    "preset, template",
    [
        ("single-module", "fastapi-single-module"),
        ("classic-layered", "fastapi-default"),
        ("domain-starter", "fastapi-domain-starter"),
    ],
)
@pytest.mark.parametrize("package_manager", ["pip", "uv", "pdm", "poetry"])
def test_plan_files_equal_generate_files_in_features_mode(
    tmp_path: Path, preset: str, template: str, package_manager: str
) -> None:
    spec = GenerationSpec(
        ProjectInfo("demo"),
        template,
        preset=preset,
        features=_RICH_FEATURES,
        dependency_files="generated",
        package_manager=package_manager,
    )

    _assert_plan_lists_exactly_what_generate_writes(spec, tmp_path / "demo")


def test_plan_files_equal_generate_files_in_stack_mode(tmp_path: Path) -> None:
    spec = GenerationSpec(
        ProjectInfo("demo"),
        "fastapi-default",
        dependency_files="generated",
        package_manager="pip",
        extra_dependencies=("fastapi", "uvicorn", "pytest"),
    )

    _assert_plan_lists_exactly_what_generate_writes(spec, tmp_path / "demo")


def test_plan_leaves_out_template_only_files(tmp_path: Path) -> None:
    """``template-config.yml`` drives inspection and is never written."""
    planned = plan(GenerationSpec(ProjectInfo("p"), "fastapi-sqlmodel"), tmp_path)

    assert "template-config.yml" not in planned.files
    assert not any(path.endswith("/template-config.yml") for path in planned.files)


@pytest.mark.parametrize("package_manager", ["pip", "uv", "pdm", "poetry"])
def test_ci_lint_step_relies_on_ruff_from_the_dev_requirements(
    tmp_path: Path, package_manager: str
) -> None:
    """The workflow installs requirements-dev.txt, which carries ruff."""
    # given
    spec = _features_spec(
        features={"tooling": ("ruff", "github-actions")},
        package_manager=package_manager,
    )

    # when
    generate(spec, tmp_path / "p")

    # then
    workflow = (tmp_path / "p" / ".github" / "workflows" / "test.yml").read_text()
    dev_requirements = (tmp_path / "p" / "requirements-dev.txt").read_text()
    # The template declares ruff with its floor (``ruff>=...``).
    assert "ruff" in {
        requirement_name(line) for line in dev_requirements.splitlines()[1:]
    }
    assert "pip install -r requirements-dev.txt" in workflow
    assert "pip install ruff" not in workflow
    assert workflow.index("requirements-dev.txt") < workflow.index("ruff check .")


def test_plan_template_mode_lists_only_shipped_dependency_files(
    tmp_path: Path,
) -> None:
    planned = plan(GenerationSpec(ProjectInfo("p"), "fastapi-default"), tmp_path / "p")

    for name in _REQUIREMENT_FILES:
        shipped = (TEMPLATE_ROOT / "fastapi-default" / f"{name}-tpl").is_file()
        assert (name in planned.files) == shipped


def test_plan_does_not_list_env_when_the_target_has_one(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("X=1\n")

    planned = plan(GenerationSpec(ProjectInfo("p"), "fastapi-default"), tmp_path)

    assert ".env" not in planned.files
    assert ".env.example" in planned.files


def test_plan_rejects_an_invalid_spec(tmp_path: Path) -> None:
    with pytest.raises(SpecError):
        plan(GenerationSpec(ProjectInfo("p"), "nope"), tmp_path)


def test_plan_wraps_unexpected_errors(tmp_path: Path) -> None:
    with patch(
        "fastapi_fastkit.generation.pipeline.resolve_dependencies",
        side_effect=RuntimeError("catalog broke"),
    ):
        with pytest.raises(GenerationError, match="catalog broke"):
            plan(GenerationSpec(ProjectInfo("p"), "fastapi-default"), tmp_path)


# ------------------------------------------------------- SQL-backed /items


@pytest.mark.parametrize("database", ["PostgreSQL", "MySQL", "SQLite"])
def test_sql_items_leave_out_the_in_memory_store(database: str, tmp_path: Path) -> None:
    from fastapi_fastkit.generation.pipeline import template_directories

    spec = _features_spec(features={"database": database})
    target = tmp_path / "shop"

    planned = plan(spec, target)
    result = generate(spec, target, secret_factory=seeded_secret_factory("sql"))

    assert not (target / "src" / "app" / "db").exists()
    assert not any(path.startswith("src/app/db/") for path in result.files)
    assert set(planned.files) == set(result.files)
    assert "src/app/db" not in template_directories(spec)
    # Every directory the rollback snapshot lists is one the copy created.
    for directory in template_directories(spec):
        assert (target / directory).is_dir(), directory


@pytest.mark.parametrize(
    "features", [{"database": "MongoDB"}, {"database": "None"}, None]
)
def test_the_in_memory_store_stays_otherwise(features: object, tmp_path: Path) -> None:
    from fastapi_fastkit.generation.pipeline import template_directories

    if features is None:
        spec = GenerationSpec(ProjectInfo("shop"), "fastapi-domain-starter")
    else:
        spec = _features_spec(features=features)
    target = tmp_path / "shop"

    result = generate(spec, target, secret_factory=seeded_secret_factory("mem"))

    assert "src/app/db/memory.py" in result.files
    assert "src/app/db" in template_directories(spec)
    assert set(plan(spec, tmp_path / "other").files) == set(result.files)


# ------------------------------------------------ empty description / author


@pytest.mark.parametrize(
    "template, readme_line",
    [
        ("fastapi-hello", "**p**\n"),
        ("fastapi-auth-jwt", "> Generated project: **p**\n"),
        ("fastapi-sqlmodel", "> Generated project: **p**\n"),
        ("fastapi-llm-agent", "> Generated project: **p**\n"),
    ],
)
def test_an_empty_description_leaves_no_dangling_separator(
    tmp_path: Path, template: str, readme_line: str
) -> None:
    generate(GenerationSpec(ProjectInfo("p"), template), tmp_path / "p")

    readme = (tmp_path / "p" / "README.md").read_text(encoding="utf-8")
    pyproject = (tmp_path / "p" / "pyproject.toml").read_text(encoding="utf-8")
    assert readme_line in readme
    assert "**p**: " not in readme and "**p** —" not in readme
    assert tomllib.loads(pyproject)["project"]["description"] == (
        "[FastAPI-fastkit templated]"
    )
    # Empty author and email leave no empty author entry either.
    assert "authors" not in tomllib.loads(pyproject)["project"]


def test_a_description_keeps_the_separators(tmp_path: Path) -> None:
    generate(
        GenerationSpec(ProjectInfo("p", description="A shop"), "fastapi-hello"),
        tmp_path / "p",
    )

    readme = (tmp_path / "p" / "README.md").read_text(encoding="utf-8")
    pyproject = tomllib.loads((tmp_path / "p" / "pyproject.toml").read_text("utf-8"))
    assert "**p**: A shop\n" in readme
    assert pyproject["project"]["description"] == "[FastAPI-fastkit templated] A shop"


def test_empty_description_cleanup_skips_binary_files(tmp_path: Path) -> None:
    from fastapi_fastkit.generation.pipeline import _drop_empty_description

    binary = tmp_path / "logo.png"
    binary.write_bytes(b"\x89PNG\xff\xfe<description>")
    text = tmp_path / "README.md"
    text.write_text("**x**: <description>\nkeep <description>\n", encoding="utf-8")

    _drop_empty_description([str(binary), str(text), str(tmp_path / "missing")])

    assert binary.read_bytes() == b"\x89PNG\xff\xfe<description>"
    assert text.read_text(encoding="utf-8") == "**x**\nkeep <description>\n"
