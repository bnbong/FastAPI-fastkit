# --------------------------------------------------------------------------
# Testcases of the ProjectScaffolder service.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from contextlib import ExitStack
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.package_managers import (
    PdmManager,
    PipManager,
    PoetryManager,
    UvManager,
)
from fastapi_fastkit.backend.scaffolder import (
    ProjectScaffolder,
    ScaffoldOptions,
    cleanup_failed_project,
)
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.generation import (
    GenerationError,
    GenerationSpec,
    ProjectChoice,
    ProjectInfo,
    choice_spec,
)
from fastapi_fastkit.utils.main import read_fastkit_metadata


def _settings(workspace: str) -> FastkitConfig:
    """Build a settings object rooted at a throwaway workspace."""
    settings = FastkitConfig()
    settings.USER_WORKSPACE = workspace
    return settings


def _options(**overrides: Any) -> ScaffoldOptions:
    base: Dict[str, Any] = {
        "project_name": "scaffold-test",
        "author": "bnbong",
        "author_email": "bbbong9@gmail.com",
        "description": "scaffolder testcase project",
        "package_manager": "pip",
        "template": "fastapi-default",
        "with_venv": False,
        "with_install": False,
    }
    base.update(overrides)
    return ScaffoldOptions(**base)


class TestProjectScaffolder:
    @pytest.fixture(autouse=True)
    def _workspace(self, tmp_path: Path) -> None:
        self.workspace = str(tmp_path)
        self.settings = _settings(self.workspace)

    def test_build_metadata_records_the_generation_contract(self) -> None:
        # given
        config = {
            "database": {"type": "PostgreSQL"},
            "authentication": "JWT",
            "utilities": ["CORS"],
        }
        options = _options(
            template="fastapi-domain-starter",
            preset_id="domain-starter",
            config=config,
        )

        # when
        metadata = ProjectScaffolder(self.settings, options).build_metadata()

        # then
        assert metadata["managed"] is True
        assert metadata["template"] == "fastapi-domain-starter"
        assert metadata["preset"] == "domain-starter"
        assert metadata["package_manager"] == "pip"
        assert metadata["app_module"] == "src.app.main:app"
        assert "database:PostgreSQL" in metadata["features"]
        assert "authentication:JWT" in metadata["features"]
        assert "utilities:CORS" in metadata["features"]

    def test_app_module_follows_the_template_layout(self) -> None:
        # given / when
        classic = ProjectScaffolder(self.settings, _options(template="fastapi-default"))
        domain = ProjectScaffolder(
            self.settings, _options(template="fastapi-domain-starter")
        )

        # then
        assert classic.app_module == "src.main:app"
        assert domain.app_module == "src.app.main:app"

    def test_run_writes_metadata_into_pyproject(self) -> None:
        # given
        scaffolder = ProjectScaffolder(self.settings, _options())

        # when
        result = scaffolder.run()

        # then
        assert os.path.isdir(result.project_dir)
        metadata = read_fastkit_metadata(result.project_dir)
        assert metadata["managed"] is True
        assert metadata["template"] == "fastapi-default"
        assert metadata["app_module"] == "src.main:app"
        assert metadata["package_manager"] == "pip"
        assert "version" in metadata

    def test_run_skips_venv_and_install_when_disabled(self) -> None:
        # given
        scaffolder = ProjectScaffolder(self.settings, _options())

        # when
        with (
            patch(
                "fastapi_fastkit.backend.scaffolder.create_venv_with_manager"
            ) as mock_venv,
            patch(
                "fastapi_fastkit.backend.scaffolder.install_dependencies_with_manager"
            ) as mock_install,
        ):
            result = scaffolder.run()

        # then
        mock_venv.assert_not_called()
        mock_install.assert_not_called()
        assert result.venv_path == ""

    def test_run_creates_venv_but_skips_install(self) -> None:
        # given
        scaffolder = ProjectScaffolder(
            self.settings, _options(with_venv=True, with_install=False)
        )

        # when
        with (
            patch(
                "fastapi_fastkit.backend.scaffolder.create_venv_with_manager",
                return_value="/tmp/fake-venv",
            ) as mock_venv,
            patch(
                "fastapi_fastkit.backend.scaffolder.install_dependencies_with_manager"
            ) as mock_install,
        ):
            result = scaffolder.run()

        # then
        mock_venv.assert_called_once()
        mock_install.assert_not_called()
        assert result.venv_path == "/tmp/fake-venv"

    def test_run_rolls_back_the_project_folder_on_failure(self) -> None:
        # given
        scaffolder = ProjectScaffolder(self.settings, _options())

        # when
        with patch(
            "fastapi_fastkit.generation.pipeline.inject_project_metadata",
            side_effect=RuntimeError("simulated metadata failure"),
        ):
            with pytest.raises(GenerationError, match="simulated metadata failure"):
                scaffolder.run()

        # then
        assert not os.path.exists(os.path.join(self.workspace, "scaffold-test"))

    def test_run_never_deletes_the_workspace_on_failure(self) -> None:
        # given: deploying in place means project_dir == workspace
        bystander = Path(self.workspace) / "unrelated.txt"
        bystander.write_text("keep me")
        scaffolder = ProjectScaffolder(
            self.settings, _options(create_project_folder=False)
        )

        # when
        with patch(
            "fastapi_fastkit.generation.pipeline.inject_project_metadata",
            side_effect=RuntimeError("simulated metadata failure"),
        ):
            with pytest.raises(GenerationError):
                scaffolder.run()

        # then
        assert os.path.isdir(self.workspace)
        assert bystander.read_text() == "keep me"

    def test_preview_writes_nothing(self) -> None:
        # given
        scaffolder = ProjectScaffolder(self.settings, _options(dry_run=True))

        # when
        result = scaffolder.run()

        # then
        assert result.dry_run is True
        assert not os.path.exists(os.path.join(self.workspace, "scaffold-test"))
        assert os.listdir(self.workspace) == []
        assert result.dependencies  # template stack was resolved for the report

    def test_missing_template_is_reported_before_anything_is_written(self) -> None:
        # given
        scaffolder = ProjectScaffolder(
            self.settings, _options(template="does-not-exist")
        )

        # when & then
        with pytest.raises(Exception, match="does not exist"):
            scaffolder.run()
        assert os.listdir(self.workspace) == []


class TestCleanupFailedProject:
    def test_removes_created_project_folder(self, tmp_path: Path) -> None:
        # given
        workspace = tmp_path / "workspace"
        project = workspace / "proj"
        project.mkdir(parents=True)

        # when
        cleanup_failed_project(str(project), str(workspace), True)

        # then
        assert not project.exists()

    def test_keeps_workspace_when_deployed_in_place(self, tmp_path: Path) -> None:
        # given
        workspace = tmp_path / "workspace"
        workspace.mkdir()

        # when
        cleanup_failed_project(str(workspace), str(workspace), True)

        # then
        assert workspace.exists()

    def test_noop_when_folder_was_not_created(self, tmp_path: Path) -> None:
        # given
        project = tmp_path / "proj"
        project.mkdir()

        # when
        cleanup_failed_project(str(project), str(tmp_path), False)

        # then
        assert project.exists()


def test_auth_route_conflicts_are_reported(tmp_path: Path) -> None:
    """A template router claiming /auth or /users is warned about."""
    config = {"authentication": "JWT"}
    options = _options(
        template="fastapi-default", preset_id="classic-layered", config=config
    )
    scaffolder = ProjectScaffolder(_settings(str(tmp_path)), options)
    project = tmp_path / "project"
    project.mkdir()

    with (
        patch.object(
            scaffolder.strategist,
            "auth_route_conflicts",
            return_value=["src/api/routes/users.py already defines /users routes"],
        ),
        patch("fastapi_fastkit.backend.scaffolder.print_warning") as warn,
    ):
        scaffolder._generate_dynamic_config(str(project), config)

    titles = [call.kwargs.get("title") for call in warn.call_args_list]
    assert "Authentication routes" in titles


def _fail_probe(self: Any) -> bool:
    raise AssertionError("must not probe for installed tools")


class TestScaffolderOnTheGenerationApi:
    @pytest.fixture(autouse=True)
    def _workspace(self, tmp_path: Path) -> None:
        self.workspace = str(tmp_path)
        self.settings = _settings(self.workspace)

    def test_spec_follows_the_options(self) -> None:
        # given
        template = ProjectScaffolder(self.settings, _options())
        stack = ProjectScaffolder(
            self.settings,
            _options(
                template="fastapi-single-module", dependencies=["fastapi", "pytest"]
            ),
        )
        features = ProjectScaffolder(
            self.settings,
            _options(
                template="fastapi-default",
                preset_id="classic-layered",
                config={"testing": "Basic"},
                dependencies=["fastapi", "motor"],
            ),
        )

        # then
        assert template.spec().mode == "template"
        assert stack.spec().mode == "stack"
        assert stack.spec().extra_dependencies == ("fastapi", "pytest")
        assert stack.spec("uv").package_manager == "uv"
        spec = features.spec()
        assert spec.mode == "features"
        assert spec.project.name == "scaffold-test"
        assert spec.preset == "classic-layered"
        assert spec.extra_dependencies == ("motor",)

    def test_run_without_venv_never_probes(self) -> None:
        # given
        scaffolder = ProjectScaffolder(
            self.settings,
            _options(
                template="fastapi-single-module",
                package_manager="poetry",
                dependencies=["fastapi"],
            ),
        )

        # when
        with ExitStack() as stack:
            for cls in (PipManager, UvManager, PdmManager, PoetryManager):
                stack.enter_context(patch.object(cls, "is_available", _fail_probe))
            result = scaffolder.run()

        # then
        assert result.metadata["package_manager"] == "poetry"
        assert read_fastkit_metadata(result.project_dir)["package_manager"] == "poetry"

    def test_missing_manager_with_venv_warns_once_and_uses_the_fallback(self) -> None:
        # given
        scaffolder = ProjectScaffolder(
            self.settings,
            _options(package_manager="poetry", with_venv=True, with_install=True),
        )

        # when
        with (
            patch.object(PoetryManager, "is_available", return_value=False),
            patch.object(UvManager, "is_available", return_value=True),
            patch.object(UvManager, "check_supported", return_value=None),
            patch(
                "fastapi_fastkit.backend.scaffolder.create_venv_with_manager",
                return_value="venv",
            ) as venv,
            patch(
                "fastapi_fastkit.backend.scaffolder.install_dependencies_with_manager"
            ) as install,
            patch("fastapi_fastkit.backend.scaffolder.print_warning") as warn,
        ):
            result = scaffolder.run()

        # then
        fallback_warnings = [
            call
            for call in warn.call_args_list
            if call.kwargs.get("title") == "Package manager"
        ]
        assert len(fallback_warnings) == 1
        assert fallback_warnings[0].args[0] == (
            "poetry is not installed; the project is set up for uv instead."
        )
        assert result.metadata["package_manager"] == "uv"
        assert read_fastkit_metadata(result.project_dir)["package_manager"] == "uv"
        venv.assert_called_once_with(result.project_dir, "uv")
        install.assert_called_once_with(result.project_dir, "venv", "uv")

    def test_no_package_manager_at_all_fails_before_writing(self) -> None:
        # given
        scaffolder = ProjectScaffolder(self.settings, _options(with_venv=True))

        # when
        with ExitStack() as stack:
            for cls in (PipManager, UvManager, PdmManager, PoetryManager):
                stack.enter_context(
                    patch.object(cls, "is_available", return_value=False)
                )
            with pytest.raises(BackendExceptions, match="No package manager"):
                scaffolder.run()

        # then
        assert os.listdir(self.workspace) == []

    def test_messages_are_replayed_in_order(self) -> None:
        # given
        scaffolder = ProjectScaffolder(
            self.settings,
            _options(template="fastapi-single-module", dependencies=["fastapi"]),
        )
        order: List[str] = []

        def record(level: str) -> Any:
            return lambda message, title="": order.append(f"{level}:{message}")

        # when: --debug prints the internal steps too
        with (
            patch.object(self.settings, "DEBUG_MODE", True),
            patch("fastapi_fastkit.backend.scaffolder.print_info", record("info")),
            patch(
                "fastapi_fastkit.backend.scaffolder.print_success", record("success")
            ),
            patch(
                "fastapi_fastkit.backend.scaffolder.print_warning", record("warning")
            ),
        ):
            scaffolder.run()

        # then
        assert order.index("success:Project metadata injected successfully") < (
            order.index("success:Generated dependency file with 1 packages")
        )
        assert order[-1] == "info:Skipping virtual environment creation (--no-venv)."

    def test_default_run_prints_progress_not_internal_steps(self) -> None:
        # given
        scaffolder = ProjectScaffolder(
            self.settings,
            _options(template="fastapi-single-module", dependencies=["fastapi"]),
        )
        order: List[str] = []

        def record(level: str) -> Any:
            return lambda message, title="": order.append(f"{level}:{message}")

        # when
        with (
            patch.object(self.settings, "DEBUG_MODE", False),
            patch("fastapi_fastkit.backend.scaffolder.print_info", record("info")),
            patch(
                "fastapi_fastkit.backend.scaffolder.print_success", record("success")
            ),
            patch("fastapi_fastkit.backend.scaffolder.click.echo") as echo,
        ):
            result = scaffolder.run()

        # then
        assert result.generation is not None
        count = len(result.generation.files)
        assert order[-1] == (
            f"success:Created {count} project files in the new folder 'scaffold-test'."
        )
        # The .env note stays; the internal steps do not.
        assert order[:-1] == [
            "success:Created .env from .env.example with a unique SECRET_KEY "
            "(git-ignored; share .env.example instead)"
        ]
        echo.assert_not_called()

    def test_generation_failure_replays_messages_and_rolls_back(self) -> None:
        # given
        scaffolder = ProjectScaffolder(self.settings, _options())

        # when (--debug: the internal steps are replayed too)
        with (
            patch.object(self.settings, "DEBUG_MODE", True),
            patch(
                "fastapi_fastkit.generation.pipeline.write_fastkit_metadata",
                side_effect=OSError("disk full"),
            ),
            patch("fastapi_fastkit.backend.scaffolder.print_success") as success,
        ):
            with pytest.raises(GenerationError, match="disk full"):
                scaffolder.run()

        # then
        replayed = [call.args[0] for call in success.call_args_list]
        assert "Project metadata injected successfully" in replayed
        assert not os.path.exists(os.path.join(self.workspace, "scaffold-test"))

    def test_results_carry_the_dev_dependencies(self) -> None:
        # given
        options = _options(
            template="fastapi-single-module",
            dependencies=["fastapi", "uvicorn", "pytest"],
        )

        # when
        preview = ProjectScaffolder(
            self.settings,
            _options(
                template="fastapi-single-module",
                dependencies=["fastapi", "uvicorn", "pytest"],
                dry_run=True,
            ),
        ).run()
        result = ProjectScaffolder(self.settings, options).run()

        # then
        for outcome in (preview, result):
            assert outcome.dev_dependencies == ["pytest"]
            assert outcome.dependencies == ["fastapi", "pytest", "uvicorn"]
        assert ProjectScaffolder(self.settings, options).resolve_dependencies() == [
            "fastapi",
            "pytest",
            "uvicorn",
        ]

    def test_preview_without_dependencies_says_so(self, tmp_path: Path) -> None:
        # given: a template that declares no dependencies at all
        root = tmp_path / "templates"
        (root / "bare").mkdir(parents=True)
        (root / "bare" / "main.py-tpl").write_text("app = None\n")
        self.settings.FASTKIT_TEMPLATE_ROOT = str(root)
        scaffolder = ProjectScaffolder(
            self.settings, _options(template="bare", dry_run=True)
        )

        # when
        result = scaffolder.run()

        # then
        assert result.dependencies == []
        assert result.app_module == "main:app"

    def test_no_venv_with_install_requested_warns(self) -> None:
        scaffolder = ProjectScaffolder(
            self.settings, _options(with_venv=False, with_install=True)
        )

        with patch("fastapi_fastkit.backend.scaffolder.print_warning") as warn:
            scaffolder.run()

        assert any(
            "not installed without a virtual environment" in call.args[0]
            for call in warn.call_args_list
        )


class TestScaffoldFromSpec:
    """``init`` hands the scaffolder a complete spec (``ScaffoldOptions.spec``)."""

    @pytest.fixture(autouse=True)
    def _workspace(self, tmp_path: Path) -> None:
        self.workspace = str(tmp_path)
        self.settings = _settings(self.workspace)

    @staticmethod
    def _production() -> GenerationSpec:
        return choice_spec(
            ProjectChoice(
                project=ProjectInfo("shop", "Jane", "jane@example.com", "Shop"),
                level="production",
                database="SQLite",
                package_manager="pip",
            )
        )

    def test_from_spec_copies_the_spec_fields(self) -> None:
        spec = self._production()

        options = ScaffoldOptions.from_spec(
            spec,
            create_project_folder=False,
            dry_run=True,
            with_venv=False,
            with_install=False,
            assume_yes=True,
        )

        assert options.spec is spec
        assert options.project_name == "shop"
        assert options.author == "Jane"
        assert options.author_email == "jane@example.com"
        assert options.description == "Shop"
        assert options.package_manager == "pip"
        assert options.template == "fastapi-domain-starter"
        assert options.preset_id == "domain-starter"
        assert options.dependencies is None and options.config is None
        assert options.create_project_folder is False
        assert options.dry_run is True
        assert options.with_venv is False
        assert options.with_install is False
        assert options.assume_yes is True

    def test_from_spec_defaults(self) -> None:
        options = ScaffoldOptions.from_spec(self._production())

        assert options.create_project_folder is True
        assert options.dry_run is False
        assert options.with_venv is True
        assert options.with_install is True
        assert options.assume_yes is False

    def test_spec_is_returned_with_the_effective_manager(self) -> None:
        spec = self._production()
        scaffolder = ProjectScaffolder(self.settings, ScaffoldOptions.from_spec(spec))

        assert scaffolder.spec() == spec
        assert scaffolder.spec("uv").package_manager == "uv"
        assert scaffolder.spec("uv").features == spec.features
        assert scaffolder.spec("uv").level == "production"

    def test_the_spec_wins_over_dependencies_and_config(self) -> None:
        spec = GenerationSpec(ProjectInfo("plain"), "fastapi-default")
        options = ScaffoldOptions.from_spec(spec)
        options.dependencies = ["motor"]

        assert ProjectScaffolder(self.settings, options).spec() == spec

    def test_preview_uses_the_spec(self) -> None:
        options = ScaffoldOptions.from_spec(
            self._production(), dry_run=True, with_venv=False, with_install=False
        )

        result = ProjectScaffolder(self.settings, options).run()

        assert result.dry_run is True
        assert os.listdir(self.workspace) == []
        assert "alembic" in result.dependencies
        assert "pyjwt[crypto]" in result.dependencies
        assert "ruff" in result.dev_dependencies
        assert result.metadata["preset"] == "domain-starter"

    def test_run_generates_the_spec(self) -> None:
        options = ScaffoldOptions.from_spec(
            self._production(), with_venv=False, with_install=False
        )

        result = ProjectScaffolder(self.settings, options).run()

        assert result.project_dir == os.path.join(self.workspace, "shop")
        metadata = read_fastkit_metadata(result.project_dir)
        assert metadata["template"] == "fastapi-domain-starter"
        assert metadata["preset"] == "domain-starter"
        assert "database:SQLite" in metadata["features"]
        assert "authentication:JWT" in metadata["features"]
        assert os.path.isfile(os.path.join(result.project_dir, "alembic.ini"))

    def test_template_mode_level_run(self) -> None:
        spec = choice_spec(
            ProjectChoice(project=ProjectInfo("tiny"), level="single-file")
        )
        options = ScaffoldOptions.from_spec(spec, with_venv=False, with_install=False)

        result = ProjectScaffolder(self.settings, options).run()

        metadata = read_fastkit_metadata(result.project_dir)
        assert metadata["template"] == "fastapi-single-module"
        assert metadata["preset"] == "single-module"
        assert metadata["features"] == []
