# --------------------------------------------------------------------------
# generate() writes the next steps (and the feature sections) into the
# project's README and returns them; features mode keeps one concept comment
# per concept.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.backend.project_builder import DynamicConfigGenerator
from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.generation import (
    GenerationSpec,
    ProjectChoice,
    ProjectInfo,
    choice_spec,
    generate,
)
from fastapi_fastkit.generation import pipeline as pipeline_module
from fastapi_fastkit.generation import seeded_secret_factory
from fastapi_fastkit.generation.guide import (
    README_BLOCK_END,
    README_BLOCK_START,
    README_MARKER,
    render_markdown,
)
from fastapi_fastkit.generation.pipeline import (
    _feature_notes,
    project_facts,
    write_readme_block,
)

CATALOG = load_catalog()


def _readme(result: Any) -> str:
    return Path(result.project_dir, "README.md").read_text(encoding="utf-8")


def _generate(tmp_path: Path, choice: ProjectChoice) -> Any:
    return generate(
        choice_spec(choice),
        tmp_path / choice.project.name,
        secret_factory=seeded_secret_factory("readme"),
    )


class TestTemplateMode:
    def test_hello_readme_holds_the_returned_steps(self, tmp_path: Path) -> None:
        result = _generate(
            tmp_path, ProjectChoice(ProjectInfo("hello_api"), level="hello")
        )

        readme = _readme(result)
        assert render_markdown(result.next_steps, ()) in readme
        assert README_MARKER not in readme
        assert readme.count("## Next steps") == 1
        assert result.feature_sections == ()
        assert "README.md" in result.files
        assert [step.id for step in result.next_steps] == [
            "install",
            "run",
            "test",
            "extend",
            "read",
            "next_level",
        ]
        facts = result.facts
        assert (facts.template, facts.level, facts.selection) == (
            "fastapi-hello",
            "hello",
            None,
        )
        assert facts.addroute == "none"
        assert not facts.has_env_example
        assert facts.has_tests

    def test_layered_untouched(self, tmp_path: Path) -> None:
        result = _generate(
            tmp_path, ProjectChoice(ProjectInfo("shop"), level="layered")
        )

        assert result.facts.addroute == "classic"
        assert result.facts.has_env_example
        assert [step.id for step in result.next_steps] == [
            "install",
            "env",
            "run",
            "test",
            "extend",
            "read",
            "next_level",
        ]
        assert "## Selected features" not in _readme(result)

    def test_sqlmodel_example(self, tmp_path: Path) -> None:
        result = _generate(
            tmp_path,
            ProjectChoice(ProjectInfo("notes"), template="fastapi-sqlmodel"),
        )

        assert result.facts.uses_alembic
        assert result.facts.addroute == "none"
        assert result.facts.level is None
        ids = [step.id for step in result.next_steps]
        assert ids == ["install", "env", "migrate", "run", "test", "read"]

    def test_a_template_compose_file_is_not_the_compose_route(
        self, tmp_path: Path
    ) -> None:
        # fastapi-sqlmodel's docker-compose.yml starts database servers only.
        result = _generate(
            tmp_path,
            ProjectChoice(ProjectInfo("notes"), template="fastapi-sqlmodel"),
        )

        assert "docker-compose.yml" in result.files
        assert not result.facts.compose
        assert "docker compose up --build" not in _readme(result)

    def test_the_block_follows_the_package_manager(self, tmp_path: Path) -> None:
        result = _generate(
            tmp_path,
            ProjectChoice(ProjectInfo("shop"), level="layered", package_manager="pip"),
        )

        assert "pip install -r requirements-dev.txt" in _readme(result)
        assert "uv sync" not in _readme(result)


class TestFeaturesMode:
    @pytest.mark.parametrize(
        ("level", "database", "compose"),
        [("production", None, True), ("domain", "PostgreSQL", False)],
    )
    def test_compose_fact_follows_the_generated_compose_file(
        self, tmp_path: Path, level: str, database: Any, compose: bool
    ) -> None:
        result = _generate(
            tmp_path, ProjectChoice(ProjectInfo("api"), level=level, database=database)
        )

        assert result.facts.compose is compose
        assert ("docker-compose.yml" in result.files) is compose
        readme = _readme(result)
        assert ("`docker compose up --build`" in readme) is compose
        assert (
            "A one-shot `migrate` service applies the Alembic migrations" in readme
        ) is compose

    def test_sections_are_written_and_returned(self, tmp_path: Path) -> None:
        result = _generate(
            tmp_path,
            ProjectChoice(ProjectInfo("api"), level="domain", database="PostgreSQL"),
        )

        readme = _readme(result)
        block = render_markdown(result.next_steps, result.feature_sections)
        assert block in readme
        assert [section.key for section in result.feature_sections] == [
            "database:PostgreSQL",
            "testing:Coverage",
        ]
        facts = result.facts
        assert facts.selection is not None
        assert facts.addroute == "domain"
        assert facts.items_api == "memory"
        assert facts.sql_items
        assert facts.project_name == "api"

    def test_layered_database_section_says_where_items_live(
        self, tmp_path: Path
    ) -> None:
        result = _generate(
            tmp_path,
            ProjectChoice(ProjectInfo("shop"), level="layered", database="MongoDB"),
        )

        (database,) = [
            s for s in result.feature_sections if s.key.startswith("database")
        ]
        assert result.facts.items_api == "file"
        assert database.text.endswith(CATALOG.guide["items_file"])

    def test_production(self, tmp_path: Path) -> None:
        result = _generate(
            tmp_path, ProjectChoice(ProjectInfo("shop"), level="production")
        )

        assert result.facts.uses_alembic
        assert "next_level" not in [step.id for step in result.next_steps]
        auth = next(s for s in result.feature_sections if s.key == "authentication:JWT")
        assert "users table" in auth.text
        assert "`docker build -t shop .`" in _readme(result)

    def test_generator_guide_methods_are_used_when_present(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: Dict[str, Any] = {}

        def guide_layout(self: Any) -> Dict[str, Any]:
            return {
                "services": ("PostgreSQL",),
                # Not used: compose does not publish the database ports.
                "compose_services": ("postgres",),
                "worker_command": ("celery", "-A", "src.app.worker.celery_app"),
                "sql_items": False,
                "uses_alembic": True,
                "single_file_split": True,
            }

        def feature_files(self: Any, written: List[str]) -> Dict[str, Any]:
            seen["written"] = list(written)
            return {"database:PostgreSQL": ["b.py", "a.py"]}

        def feature_settings(self: Any) -> Dict[str, Any]:
            return {"database:PostgreSQL": ["DATABASE_URL"]}

        monkeypatch.setattr(
            DynamicConfigGenerator, "guide_layout", guide_layout, raising=False
        )
        monkeypatch.setattr(
            DynamicConfigGenerator, "feature_files", feature_files, raising=False
        )
        monkeypatch.setattr(
            DynamicConfigGenerator, "feature_settings", feature_settings, raising=False
        )

        result = _generate(
            tmp_path,
            ProjectChoice(ProjectInfo("api"), level="domain", database="PostgreSQL"),
        )

        facts = result.facts
        assert facts.services == ("PostgreSQL",)
        assert facts.worker_command == ("celery", "-A", "src.app.worker.celery_app")
        assert not facts.sql_items and facts.uses_alembic and facts.single_file_split
        assert dict(facts.feature_files) == {"database:PostgreSQL": ("b.py", "a.py")}
        assert dict(facts.feature_settings) == {
            "database:PostgreSQL": ("DATABASE_URL",)
        }
        assert seen["written"] and all("\\" not in p for p in seen["written"])
        readme = _readme(result)
        assert "uv run celery -A src.app.worker.celery_app" in readme
        assert "- Files: `a.py`, `b.py`" in readme
        assert CATALOG.guide["single_file_split"] in readme

    def test_dedupe_runs_in_features_mode_only(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: List[str] = []

        def record(project_dir: str, files: List[str], app_module: str) -> List[str]:
            calls.append(app_module)
            return []

        monkeypatch.setattr(pipeline_module, "dedupe_concept_comments", record)

        _generate(tmp_path, ProjectChoice(ProjectInfo("a"), level="domain"))
        _generate(
            tmp_path, ProjectChoice(ProjectInfo("b"), level="domain", database="SQLite")
        )

        assert calls == ["src.app.main:app"]

    def test_middleware_concept_is_kept_once(self, tmp_path: Path) -> None:
        result = _generate(
            tmp_path,
            ProjectChoice(
                ProjectInfo("busy"),
                level="domain",
                features={
                    "logging": "structured",
                    "utilities": ("Rate-Limiting",),
                    "monitoring": "OpenTelemetry",
                },
            ),
        )

        url = CATALOG.concept("middleware").url
        count = sum(
            Path(result.project_dir, p).read_text(encoding="utf-8").count(url)
            for p in result.files
            if p.endswith(".py")
        )
        assert count <= 1


class TestFacts:
    def _spec(self, template: str) -> GenerationSpec:
        return GenerationSpec(ProjectInfo("p"), template)

    @pytest.mark.parametrize(
        ("template", "files", "addroute"),
        [
            ("my-template", ["src/app/domains/items/router.py"], "domain"),
            ("my-template", ["src/api/routes/items.py", "tests/test_x.py"], "classic"),
            ("my-template", ["main.py", "tests/test_main.py"], "none"),
            ("fastapi-sqlmodel", ["src/app/domains/items/router.py"], "none"),
            ("fastapi-custom-response", ["src/api/routes/items.py"], "classic"),
        ],
    )
    def test_template_mode_addroute(
        self, template: str, files: List[str], addroute: str
    ) -> None:
        facts = project_facts(self._spec(template), "main:app", files)

        assert facts.addroute == addroute

    def test_features_mode_without_preset_suggests_classic_routes(self) -> None:
        spec = GenerationSpec(
            ProjectInfo("p"),
            "fastapi-single-module",
            preset="single-module",
            features={},
        )

        facts = project_facts(spec, "src.main:app", ["src/main.py"], {})

        assert facts.addroute == "classic"
        assert facts.items_api == "none"
        assert facts.services == () and dict(facts.feature_files) == {}

    @pytest.mark.parametrize(
        ("config", "expected"),
        [
            ({"authentication": "None"}, {}),
            ({}, {}),
            ({"authentication": "OAuth2"}, {}),
            (
                {"authentication": "JWT", "database": {"type": "None"}},
                ("authentication:JWT", "IN MEMORY"),
            ),
            (
                {"authentication": "JWT", "database": {"type": "MongoDB"}},
                ("authentication:JWT", "MongoDB 'users' collection"),
            ),
        ],
    )
    def test_auth_notes(self, config: Dict[str, Any], expected: Any) -> None:
        from fastapi_fastkit.backend.project_builder.preset_layout import (
            PresetLayoutStrategist,
        )

        notes = _feature_notes(config, PresetLayoutStrategist("domain-starter"))

        if expected == {}:
            assert notes == {}
        else:
            key, fragment = expected
            assert list(notes) == [key]
            assert fragment in " ".join(notes[key])
            assert not any("generated in" in note for note in notes[key])

    def test_auth_notes_without_store_sentences(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from fastapi_fastkit.backend.project_builder.preset_layout import (
            PresetLayoutStrategist,
        )

        monkeypatch.setattr(
            pipeline_module, "auth_generation_notes", lambda config, relpath: ["x"]
        )

        assert (
            _feature_notes(
                {"authentication": "JWT"}, PresetLayoutStrategist("domain-starter")
            )
            == {}
        )


class TestWriteReadmeBlock:
    def test_no_readme_nothing_written(self, tmp_path: Path) -> None:
        assert write_readme_block(str(tmp_path), (), ()) is False
        assert not (tmp_path / "README.md").exists()

    def test_crlf_readme_keeps_its_line_endings(self, tmp_path: Path) -> None:
        from fastapi_fastkit.generation.guide import Step

        readme = tmp_path / "README.md"
        readme.write_bytes(f"# T\r\n\r\n{README_MARKER}\r\n\r\n## S\r\n".encode())

        assert write_readme_block(str(tmp_path), (Step("run", "Run."),), ())

        content = readme.read_bytes().decode("utf-8")
        assert content == (
            f"# T\r\n\r\n{README_BLOCK_START}\r\n## Next steps\r\n\r\n1. Run.\r\n"
            f"{README_BLOCK_END}\r\n\r\n## S\r\n"
        )
        # a second run with other steps keeps CRLF and replaces the block
        assert write_readme_block(str(tmp_path), (Step("test", "Test."),), ())
        assert readme.read_bytes().decode("utf-8") == content.replace(
            "1. Run.", "1. Test."
        )

    def test_unchanged_readme_is_not_rewritten(self, tmp_path: Path) -> None:
        from fastapi_fastkit.generation.guide import Step

        readme = tmp_path / "README.md"
        readme.write_text(
            f"# T\n\n{README_BLOCK_START}\n## Next steps\n\n1. Run.\n"
            f"{README_BLOCK_END}\n",
            encoding="utf-8",
        )
        before = readme.stat().st_mtime_ns

        assert write_readme_block(str(tmp_path), (Step("run", "Run."),), ())
        assert readme.stat().st_mtime_ns == before


def test_apply_feature_overlay_returns_the_written_paths(tmp_path: Path) -> None:
    from fastapi_fastkit.backend.project_builder.preset_layout import (
        PresetLayoutStrategist,
    )
    from fastapi_fastkit.generation.pipeline import apply_feature_overlay
    from fastapi_fastkit.utils.messages import capture_messages

    spec = choice_spec(
        ProjectChoice(ProjectInfo("api"), level="domain", database="SQLite")
    )
    generate(GenerationSpec(spec.project, spec.template), tmp_path / "api")
    strategist = PresetLayoutStrategist("domain-starter")

    with capture_messages():
        written = apply_feature_overlay(
            str(tmp_path / "api"), spec.to_config(), strategist, "src.app.main:app"
        )

    assert written
    assert all(isinstance(path, str) for path in written)


@pytest.mark.parametrize(
    "module",
    [
        "fastapi_fastkit.backend.main",
        "fastapi_fastkit.backend.scaffolder",
        "fastapi_fastkit.utils.config_file",
        "fastapi_fastkit.backend.interactive.next_steps",
        "fastapi_fastkit.generation.guide",
    ],
)
def test_module_imports_first_in_a_fresh_interpreter(module: str) -> None:
    """The next-steps panel module must not close an import cycle through
    the generation pipeline (backend.main -> ... -> pipeline -> backend.main)."""
    import subprocess
    import sys

    completed = subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    assert completed.returncode == 0, completed.stderr


def test_single_file_with_a_database_says_where_the_settings_went(
    tmp_path: Path,
) -> None:
    result = _generate(
        tmp_path,
        ProjectChoice(ProjectInfo("one"), level="single-file", database="SQLite"),
    )

    main = Path(result.project_dir, "src", "main.py").read_text(encoding="utf-8")
    assert "lives in this one module: settings" not in main
    assert "# The app and its routes; the settings are in src/core/config.py." in main
    read = next(step for step in result.next_steps if step.id == "read")
    assert read.text == CATALOG.guide["read_single_file_split"]
    assert result.facts.single_file_split
    assert CATALOG.guide["single_file_split"] in _readme(result)


def test_single_file_without_a_split_keeps_its_header(tmp_path: Path) -> None:
    result = _generate(
        tmp_path,
        ProjectChoice(
            ProjectInfo("one"), level="single-file", features={"tooling": ("ruff",)}
        ),
    )

    main = Path(result.project_dir, "src", "main.py").read_text(encoding="utf-8")
    assert "lives in this one module: settings, app and routes." in main
    read = next(step for step in result.next_steps if step.id == "read")
    assert read.text == CATALOG.level("single-file").read_first
