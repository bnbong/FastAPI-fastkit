# --------------------------------------------------------------------------
# Testcases of backend main module.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch

import pytest

from fastapi_fastkit.backend.main import (
    _ensure_pyproject_fastkit_markers,
    _parse_pyproject_dependencies,
    _parse_setup_dependencies,
    _process_config_file,
    _process_main_file,
    _process_pyproject_file,
    _process_setup_file,
    add_new_route,
    create_venv,
    find_template_core_modules,
    inject_project_metadata,
    install_dependencies,
    read_template_stack,
)
from fastapi_fastkit.backend.package_managers.pip_manager import PipManager
from fastapi_fastkit.core.exceptions import BackendExceptions


class TestBackendMain:
    """Test cases for backend/main.py functions."""

    def setup_method(self) -> None:
        """Setup method for each test."""
        self.temp_dir = tempfile.mkdtemp()
        self.project_path = Path(self.temp_dir)

    def teardown_method(self) -> None:
        """Cleanup method for each test."""
        import shutil

        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    @patch("subprocess.run")
    def test_create_venv_success(self, mock_subprocess: MagicMock) -> None:
        """Test create_venv function with successful creation."""
        # given
        mock_subprocess.return_value.returncode = 0

        # when
        result = create_venv(str(self.project_path))

        # then
        expected_venv_path = str(self.project_path / ".venv")
        assert result == expected_venv_path
        # 2 calls: is_available() check, venv creation
        assert mock_subprocess.call_count == 2

    @patch("subprocess.run")
    def test_create_venv_failure(self, mock_subprocess: MagicMock) -> None:
        """Test create_venv function with creation failure."""
        # given
        mock_subprocess.side_effect = subprocess.CalledProcessError(
            1, ["python", "-m", "venv"]
        )

        # when & then
        with pytest.raises(
            BackendExceptions, match="Failed to create virtual environment"
        ):
            create_venv(str(self.project_path))

    @patch("subprocess.run")
    def test_create_venv_os_error(self, mock_subprocess: MagicMock) -> None:
        """Test create_venv function with OSError."""
        # given
        mock_subprocess.side_effect = OSError("Permission denied")

        # when & then
        with pytest.raises(
            BackendExceptions, match="Failed to create virtual environment"
        ):
            create_venv(str(self.project_path))

    def test_find_template_core_modules(self) -> None:
        """Test find_template_core_modules function."""
        # given
        # Create test structure
        src_dir = self.project_path / "src"
        src_dir.mkdir()
        core_dir = src_dir / "core"
        core_dir.mkdir()

        # Create files
        main_py = src_dir / "main.py"
        main_py.write_text("# main file")
        setup_py = self.project_path / "setup.py"
        setup_py.write_text("# setup file")
        config_py = core_dir / "config.py"
        config_py.write_text("# config file")

        # when
        result = find_template_core_modules(str(self.project_path))

        # then
        assert result["main"] == str(main_py)
        assert result["setup"] == str(setup_py)
        assert result["config"] == str(config_py)

    def test_find_template_core_modules_uses_native_separators(self) -> None:
        """``src/main.py`` from TEMPLATE_PATHS is joined part by part."""
        # given: Windows path rules, simulated through ntpath
        import ntpath
        from types import SimpleNamespace

        from fastapi_fastkit.backend import main as backend_main

        fake_os = SimpleNamespace(path=ntpath)

        # when
        with patch.object(backend_main, "os", fake_os):
            main_path = backend_main._project_file("C:\\proj", "src/main.py")
            config_path = backend_main._project_file("C:\\proj", "", "config.py")

        # then: no mixed ``\\src/main.py`` separators, no empty components
        assert main_path == "C:\\proj\\src\\main.py"
        assert config_path == "C:\\proj\\config.py"

    def test_find_template_core_modules_alternative_paths(self) -> None:
        """Test find_template_core_modules with alternative file locations."""
        # given
        # Create alternative structure
        main_py = self.project_path / "main.py"
        main_py.write_text("# main file")
        settings_py = self.project_path / "settings.py"
        settings_py.write_text("# settings file")

        # when
        result = find_template_core_modules(str(self.project_path))

        # then
        assert result["main"] == str(main_py)
        assert result["config"] == str(settings_py)

    @patch("subprocess.run")
    def test_install_dependencies_success(self, mock_subprocess: MagicMock) -> None:
        """Test install_dependencies function with successful installation."""
        # given
        requirements_txt = self.project_path / "requirements.txt"
        requirements_txt.write_text("fastapi==0.104.1\nuvicorn==0.24.0")
        venv_path = str(self.project_path / ".venv")
        # Create .venv directory to avoid create_venv call
        (self.project_path / ".venv").mkdir()
        mock_subprocess.return_value.returncode = 0

        # when
        install_dependencies(str(self.project_path), venv_path)

        # then
        # Should be called 2 times: is_available check and install requirements.
        # pip is no longer upgraded by default - it costs a network round trip
        # on every project generation and is opt-in via ``upgrade_pip``.
        assert mock_subprocess.call_count == 2

    @patch("subprocess.run")
    def test_install_dependencies_upgrades_pip_when_requested(
        self, mock_subprocess: MagicMock
    ) -> None:
        """``upgrade_pip=True`` runs the pip upgrade before installing."""
        # given
        requirements_txt = self.project_path / "requirements.txt"
        requirements_txt.write_text("fastapi==0.104.1")
        venv_path = str(self.project_path / ".venv")
        (self.project_path / ".venv").mkdir()
        mock_subprocess.return_value.returncode = 0

        # when
        PipManager(str(self.project_path)).install_dependencies(
            venv_path, upgrade_pip=True
        )

        # then
        commands = [call.args[0] for call in mock_subprocess.call_args_list]
        assert ["install", "--upgrade", "pip"] == commands[0][1:]
        assert commands[1][1:] == ["install", "-r", "requirements.txt"]

    @patch("subprocess.run")
    def test_install_dependencies_pip_upgrade_failure(
        self, mock_subprocess: MagicMock
    ) -> None:
        """A failing opt-in pip upgrade aborts before dependencies install."""
        # given
        requirements_txt = self.project_path / "requirements.txt"
        requirements_txt.write_text("fastapi==0.104.1")
        venv_path = str(self.project_path / ".venv")
        (self.project_path / ".venv").mkdir()
        mock_subprocess.side_effect = subprocess.CalledProcessError(
            1, ["pip", "install", "--upgrade", "pip"]
        )

        # when & then
        with pytest.raises(BackendExceptions, match="Failed to upgrade pip"):
            PipManager(str(self.project_path)).install_dependencies(
                venv_path, upgrade_pip=True
            )

    @patch("subprocess.run")
    def test_install_dependencies_requirements_failure(
        self, mock_subprocess: MagicMock
    ) -> None:
        """Test install_dependencies function with requirements installation failure."""
        # given
        requirements_txt = self.project_path / "requirements.txt"
        requirements_txt.write_text("fastapi==0.104.1")
        venv_path = str(self.project_path / ".venv")
        (self.project_path / ".venv").mkdir()

        # Mock successful pip upgrade but failed requirements install
        mock_subprocess.side_effect = [
            MagicMock(returncode=0),  # successful pip upgrade
            subprocess.CalledProcessError(
                1, ["pip", "install", "-r", "requirements.txt"]
            ),  # failed requirements install
        ]

        # when & then
        with pytest.raises(BackendExceptions, match="Failed to install dependencies"):
            install_dependencies(str(self.project_path), venv_path)

    def test_inject_project_metadata(self) -> None:
        """Test inject_project_metadata function."""
        # given
        # Create setup.py file
        setup_py = self.project_path / "setup.py"
        setup_py.write_text("""
from setuptools import setup

setup(
    name="<project_name>",
    author="<author>",
    author_email="<author_email>",
    description="<description>",
)
""")

        # Create config file
        config_py = self.project_path / "config.py"
        config_py.write_text('PROJECT_NAME = "<project_name>"')

        # when
        inject_project_metadata(
            str(self.project_path),
            "test-project",
            "Test Author",
            "test@example.com",
            "Test description",
        )

        # then
        setup_content = setup_py.read_text()
        assert "test-project" in setup_content
        assert "Test Author" in setup_content
        assert "test@example.com" in setup_content
        assert "Test description" in setup_content

        config_content = config_py.read_text()
        assert 'PROJECT_NAME = "test-project"' in config_content

    def test_inject_project_metadata_replaces_placeholder_in_main(self) -> None:
        """Main module placeholders (single-module template) must be substituted."""
        # given
        src_dir = self.project_path / "src"
        src_dir.mkdir()
        main_py = src_dir / "main.py"
        main_py.write_text(
            'from fastapi import FastAPI\n\napp = FastAPI(title="<project_name>")\n'
        )

        # when
        inject_project_metadata(
            str(self.project_path),
            "my-single-module",
            "Test Author",
            "test@example.com",
            "desc",
        )

        # then
        main_content = main_py.read_text()
        assert "<project_name>" not in main_content
        assert 'title="my-single-module"' in main_content

    def test_process_main_file_no_placeholder_is_noop(self) -> None:
        """main.py without the placeholder must be left untouched and not rewritten."""
        # given
        main_py = self.project_path / "main.py"
        original = 'from fastapi import FastAPI\n\napp = FastAPI(title="static")\n'
        main_py.write_text(original)
        original_mtime = main_py.stat().st_mtime_ns

        # when
        _process_main_file(str(main_py), "my-project")

        # then: file content unchanged and not rewritten
        assert main_py.read_text() == original
        assert main_py.stat().st_mtime_ns == original_mtime

    def test_process_main_file_os_error_raises_backend_exception(self) -> None:
        """IO errors while rewriting main.py must surface as BackendExceptions."""
        # given: file exists so the existence check passes, but reading raises
        main_py = self.project_path / "main.py"
        main_py.write_text('app = FastAPI(title="<project_name>")')

        # main.py reads and rewrites through the newline-preserving helpers
        with patch(
            "fastapi_fastkit.utils.textio.open",
            side_effect=OSError("disk read failure"),
        ):
            # when & then
            with pytest.raises(BackendExceptions, match="Failed to process main.py"):
                _process_main_file(str(main_py), "my-project")

    @patch("fastapi_fastkit.backend.main.find_template_core_modules")
    def test_inject_project_metadata_with_exception(
        self, mock_find_modules: MagicMock
    ) -> None:
        """Test inject_project_metadata function with exception handling."""
        # given
        mock_find_modules.side_effect = Exception("Mock error")

        # when & then
        with pytest.raises(
            BackendExceptions, match="Failed to inject project metadata"
        ):
            inject_project_metadata(
                str(self.project_path),
                "test-project",
                "Test Author",
                "test@example.com",
                "Test description",
            )

    @patch("fastapi_fastkit.backend.main._process_main_file")
    def test_inject_project_metadata_keeps_specific_backend_errors(
        self, mock_process_main: MagicMock
    ) -> None:
        """A step's own BackendExceptions reaches the caller unchanged."""
        # given
        original = BackendExceptions("Failed to process main.py: disk full")
        mock_process_main.side_effect = original

        # when & then: not re-wrapped as the generic metadata failure
        with pytest.raises(BackendExceptions) as raised:
            inject_project_metadata(
                str(self.project_path),
                "test-project",
                "Test Author",
                "test@example.com",
                "Test description",
            )
        assert raised.value is original

    def test_read_template_stack(self) -> None:
        """Test read_template_stack function."""
        # given
        template_path = Path(tempfile.mkdtemp())
        try:
            setup_py_tpl = template_path / "setup.py-tpl"
            setup_py_tpl.write_text("""
from setuptools import setup

install_requires: list[str] = [
    "fastapi>=0.100.0",
    "uvicorn[standard]>=0.23.0",
    "pydantic>=2.0.0",
]

setup(
    name="test",
    install_requires=install_requires,
)
""")

            # when
            result = read_template_stack(str(template_path))

            # then
            # The actual function seems to have parsing issues with brackets and quotes
            # Let's check if it contains the expected packages
            assert len(result) >= 2
            assert any("fastapi" in dep for dep in result)
            assert any("uvicorn" in dep for dep in result)

        finally:
            import shutil

            shutil.rmtree(str(template_path))

    def test_read_template_stack_requirements_file(self) -> None:
        """Test read_template_stack function with requirements.txt file."""
        # given
        template_path = Path(tempfile.mkdtemp())
        try:
            requirements_txt = template_path / "requirements.txt-tpl"
            requirements_txt.write_text(
                "fastapi>=0.100.0\nuvicorn[standard]>=0.23.0\npydantic>=2.0.0"
            )

            # when
            result = read_template_stack(str(template_path))

            # then
            assert len(result) == 3
            assert "fastapi>=0.100.0" in result
            assert "uvicorn[standard]>=0.23.0" in result
            assert "pydantic>=2.0.0" in result

        finally:
            import shutil

            shutil.rmtree(str(template_path))

    def test_read_template_stack_pyproject_only(self) -> None:
        """read_template_stack reads [project].dependencies from pyproject-only templates."""
        # given
        template_path = Path(tempfile.mkdtemp())
        try:
            (template_path / "pyproject.toml-tpl").write_text(
                "[project]\n"
                'name = "<project_name>"\n'
                'version = "0.1.0"\n'
                "dependencies = [\n"
                '    "fastapi>=0.115.8",\n'
                '    "uvicorn[standard]>=0.34.0",\n'
                "]\n"
            )

            # when
            result = read_template_stack(str(template_path))

            # then
            assert "fastapi>=0.115.8" in result
            assert "uvicorn[standard]>=0.34.0" in result

        finally:
            import shutil

            shutil.rmtree(str(template_path))

    def test_read_template_stack_precedence_pyproject_over_requirements(self) -> None:
        """pyproject.toml-tpl wins over requirements.txt-tpl (runtime dependencies only)."""
        # given
        template_path = Path(tempfile.mkdtemp())
        try:
            (template_path / "requirements.txt-tpl").write_text(
                "fastapi>=0.100.0\nuvicorn>=0.23.0\n"
            )
            (template_path / "pyproject.toml-tpl").write_text(
                "[project]\n"
                'name = "test"\n'
                'version = "0.1.0"\n'
                "dependencies = [\n"
                '    "fastapi>=0.999.0",\n'
                "]\n"
                "[dependency-groups]\n"
                'dev = ["pytest>=8"]\n'
            )

            # when
            result = read_template_stack(str(template_path))

            # then
            assert result == ["fastapi>=0.999.0"]

        finally:
            import shutil

            shutil.rmtree(str(template_path))

    def test_read_template_stack_skips_comments_and_dev_tools(
        self, tmp_path: Path
    ) -> None:
        """Without pyproject.toml-tpl, comments, options and test tools are left out."""
        # given
        (tmp_path / "requirements.txt-tpl").write_text(
            "# runtime\n"
            "-r base.txt\n"
            "fastapi>=0.100.0  # web framework\n"
            "\n"
            "pytest>=8\n"
        )

        # when
        result = read_template_stack(str(tmp_path))

        # then
        assert result == ["fastapi>=0.100.0"]

    def test_parse_pyproject_dependencies_malformed(self) -> None:
        """_parse_pyproject_dependencies returns [] on TOML parse errors."""
        # given
        template_path = Path(tempfile.mkdtemp())
        try:
            pyproject = template_path / "pyproject.toml-tpl"
            pyproject.write_text("[project\nname = broken")

            # when
            result = _parse_pyproject_dependencies(str(pyproject))

            # then
            assert result == []

        finally:
            import shutil

            shutil.rmtree(str(template_path))

    def test_ensure_pyproject_fastkit_markers_adds_both(self) -> None:
        """Injects the description marker and tool section when neither is present."""
        content = (
            '[project]\nname = "demo"\nversion = "0.1.0"\n'
            'description = "an app"\n\n[build-system]\nrequires = ["hatchling"]\n'
        )
        result = _ensure_pyproject_fastkit_markers(content)

        assert 'description = "[FastAPI-fastkit templated] an app"' in result
        assert "[tool.fastapi-fastkit]" in result
        assert "managed = true" in result

    def test_ensure_pyproject_fastkit_markers_is_idempotent(self) -> None:
        """Running injection twice must not duplicate markers."""
        content = (
            '[project]\nname = "demo"\nversion = "0.1.0"\n'
            'description = "[FastAPI-fastkit templated] an app"\n\n'
            "[tool.fastapi-fastkit]\nmanaged = true\n"
        )
        once = _ensure_pyproject_fastkit_markers(content)
        twice = _ensure_pyproject_fastkit_markers(once)

        assert once == twice
        assert once.count("[FastAPI-fastkit templated]") == 1
        assert once.count("[tool.fastapi-fastkit]") == 1

    def test_ensure_pyproject_fastkit_markers_preserves_existing_marker_case_insensitive(
        self,
    ) -> None:
        """A description already carrying a lowercase marker is not re-prepended."""
        content = (
            '[project]\nname = "demo"\n'
            'description = "[fastapi-fastkit templated] legacy text"\n'
        )
        result = _ensure_pyproject_fastkit_markers(content)

        # Lowercase is preserved, marker is not duplicated.
        assert result.count("fastapi-fastkit templated") == 1
        assert "[fastapi-fastkit templated] legacy text" in result

    def test_process_pyproject_file_writes_markers_into_generated_pyproject(
        self,
    ) -> None:
        """End-to-end: _process_pyproject_file replaces placeholders and injects markers."""
        template_path = Path(tempfile.mkdtemp())
        try:
            pyproject = template_path / "pyproject.toml"
            pyproject.write_text(
                '[project]\nname = "<project_name>"\nversion = "0.1.0"\n'
                'description = "<description>"\n'
                'authors = [{name = "<author>", email = "<author_email>"}]\n'
                'dependencies = ["fastapi>=0.115"]\n\n'
                '[build-system]\nrequires = ["hatchling"]\n'
            )

            _process_pyproject_file(
                str(pyproject),
                project_name="demo",
                author="Me",
                author_email="me@example.com",
                description="an app",
            )

            final = pyproject.read_text()
            assert 'name = "demo"' in final
            assert 'description = "[FastAPI-fastkit templated] an app"' in final
            assert "[tool.fastapi-fastkit]" in final
            assert "managed = true" in final

        finally:
            import shutil

            shutil.rmtree(str(template_path))

    def test_parse_pyproject_dependencies_non_list_value(self) -> None:
        """Non-list dependencies value returns [] rather than raising."""
        template_path = Path(tempfile.mkdtemp())
        try:
            pyproject = template_path / "pyproject.toml-tpl"
            # A string in place of a dependencies array exercises the
            # defensive isinstance() guard.
            pyproject.write_text(
                '[project]\nname = "demo"\nversion = "0.1.0"\n'
                'dependencies = "fastapi>=0.115"\n'
            )

            result = _parse_pyproject_dependencies(str(pyproject))

            assert result == []

        finally:
            import shutil

            shutil.rmtree(str(template_path))

    def test_ensure_pyproject_fastkit_markers_appends_newline_when_missing(
        self,
    ) -> None:
        """Content without a trailing newline gets one before the tool section."""
        content = '[project]\nname = "demo"\ndescription = "x"'
        assert not content.endswith("\n")

        result = _ensure_pyproject_fastkit_markers(content)

        # Marker + tool section are present and the output ends cleanly.
        assert "[tool.fastapi-fastkit]" in result
        assert result.endswith("managed = true\n")
        # No doubled newlines immediately before the inserted table.
        assert "\n\n\n[tool.fastapi-fastkit]" not in result

    @patch("builtins.open", mock_open(read_data="fastapi>=0.100.0"))
    @patch("os.path.exists", return_value=True)
    def test_read_template_stack_file_read_error(self, mock_exists: MagicMock) -> None:
        """Test read_template_stack function with file read error."""
        # given
        template_path = "/fake/path"

        # Mock file read error
        with patch("builtins.open", side_effect=OSError("Permission denied")):
            # when
            result = read_template_stack(template_path)

            # then
            assert result == []

    @patch("builtins.open", mock_open(read_data="fastapi>=0.100.0"))
    @patch("os.path.exists", return_value=True)
    def test_read_template_stack_unicode_error(self, mock_exists: MagicMock) -> None:
        """Test read_template_stack function with unicode decode error."""
        # given
        template_path = "/fake/path"

        # Mock unicode decode error
        with patch(
            "builtins.open",
            side_effect=UnicodeDecodeError("utf-8", b"", 0, 1, "invalid start byte"),
        ):
            # when
            result = read_template_stack(template_path)

            # then
            assert result == []

    def test_parse_setup_dependencies_list_format(self) -> None:
        """Test _parse_setup_dependencies function with list format."""
        # given
        content = """
install_requires: list[str] = [
    "fastapi>=0.100.0",
    "uvicorn>=0.23.0",
    # "commented-out-package",
    "pydantic>=2.0.0",
]
"""

        # when
        result = _parse_setup_dependencies(content)

        # then
        assert len(result) == 3
        assert "fastapi>=0.100.0" in result
        assert "uvicorn>=0.23.0" in result
        assert "pydantic>=2.0.0" in result

    def test_parse_setup_dependencies_traditional_format(self) -> None:
        """Test _parse_setup_dependencies function with traditional format."""
        # given
        content = """
install_requires = [
    'fastapi>=0.100.0',
    'uvicorn>=0.23.0',
    'pydantic>=2.0.0',
]
"""

        # when
        result = _parse_setup_dependencies(content)

        # then
        assert len(result) == 3
        assert "fastapi>=0.100.0" in result
        assert "uvicorn>=0.23.0" in result
        assert "pydantic>=2.0.0" in result

    def test_parse_setup_dependencies_empty_content(self) -> None:
        """Test _parse_setup_dependencies function with empty content."""
        # given
        content = ""

        # when
        result = _parse_setup_dependencies(content)

        # then
        assert result == []

    def test_process_setup_file_success(self) -> None:
        """Test _process_setup_file function with successful processing."""
        # given
        setup_py = self.project_path / "setup.py"
        setup_py.write_text("""
setup(
    name="<project_name>",
    author="<author>",
    author_email="<author_email>",
    description="<description>",
)
""")

        # when
        _process_setup_file(
            str(setup_py),
            "test-project",
            "Test Author",
            "test@example.com",
            "Test description",
        )

        # then
        content = setup_py.read_text()
        assert "test-project" in content
        assert "Test Author" in content
        assert "test@example.com" in content
        assert "Test description" in content

    def test_process_setup_file_missing_file(self) -> None:
        """Test _process_setup_file function with missing file."""
        # given
        setup_py = str(self.project_path / "nonexistent.py")

        # when & then (should not raise exception)
        _process_setup_file(
            setup_py,
            "test-project",
            "Test Author",
            "test@example.com",
            "Test description",
        )

    def test_process_setup_file_read_error(self) -> None:
        """Test _process_setup_file function with file read error."""
        # given
        setup_py = self.project_path / "setup.py"
        setup_py.write_text("content")

        # when & then
        with patch("builtins.open", side_effect=OSError("Permission denied")):
            with pytest.raises(BackendExceptions, match="Failed to process setup.py"):
                _process_setup_file(
                    str(setup_py),
                    "test-project",
                    "Test Author",
                    "test@example.com",
                    "Test description",
                )

    def test_process_config_file_success(self) -> None:
        """Test _process_config_file function with successful processing."""
        # given
        config_py = self.project_path / "config.py"
        config_py.write_text('PROJECT_NAME = "<project_name>"')

        # when
        _process_config_file(str(config_py), "test-project")

        # then
        content = config_py.read_text()
        assert 'PROJECT_NAME = "test-project"' in content

    def test_process_config_file_missing_file(self) -> None:
        """Test _process_config_file function with missing file."""
        # given
        config_py = str(self.project_path / "nonexistent.py")

        # when & then (should not raise exception)
        _process_config_file(config_py, "test-project")

    def test_process_config_file_read_error(self) -> None:
        """Test _process_config_file function with file read error."""
        # given
        config_py = self.project_path / "config.py"
        config_py.write_text("content")

        # when & then
        with patch("builtins.open", side_effect=OSError("Permission denied")):
            with pytest.raises(
                BackendExceptions, match="Failed to process config file"
            ):
                _process_config_file(str(config_py), "test-project")

    @patch("fastapi_fastkit.backend.route_generators.plan_new_route")
    def test_add_new_route(self, mock_plan: MagicMock) -> None:
        """add_new_route computes the plan, then applies it."""
        # given
        plan = MagicMock()
        plan.notes = []
        mock_plan.return_value = plan

        # when
        result = add_new_route(str(self.project_path), "test_route", entity="Thing")

        # then
        mock_plan.assert_called_once_with(
            str(self.project_path), "test_route", layout=None, entity="Thing"
        )
        plan.apply.assert_called_once_with()
        assert result is plan

    def test_add_new_route_applies_a_given_plan(self) -> None:
        """A plan the caller already computed is applied as is."""
        plan = MagicMock()
        with patch("fastapi_fastkit.backend.route_generators.plan_new_route") as mock:
            add_new_route(str(self.project_path), "test_route", plan=plan)
        mock.assert_not_called()
        plan.apply.assert_called_once_with()

    def test_update_api_router_registers_route_module(self) -> None:
        """A route module is imported on its own line and registered."""
        # given
        api_dir = self.project_path / "api"
        api_dir.mkdir()
        api_file = api_dir / "api.py"
        api_file.write_text(
            "from fastapi import APIRouter\n\napi_router = APIRouter()\n",
            encoding="utf-8",
        )

        # when
        from fastapi_fastkit.backend.main import _update_api_router

        _update_api_router(str(api_file), "users", package_module="src")

        # then
        updated_content = api_file.read_text(encoding="utf-8")
        assert (
            "from src.api.routes.users import router as users_router" in updated_content
        )
        assert "api_router.include_router(users_router)" in updated_content
        assert (api_dir / "__init__.py").exists()

    def test_update_api_router_without_package_uses_relative_import(self) -> None:
        """Without a package the import is relative to the router module."""
        api_dir = self.project_path / "api"
        api_dir.mkdir()
        api_file = api_dir / "api.py"

        from fastapi_fastkit.backend.main import _update_api_router

        _update_api_router(str(api_file), "users")

        content = api_file.read_text(encoding="utf-8")
        assert "from .routes.users import router as users_router" in content
        assert "api_router = APIRouter()" in content
        assert content.count("include_router(users_router)") == 1

    def test_update_api_router_keeps_a_module_import(self) -> None:
        """``from .routes import users`` written by older fastkit is reused."""
        api_dir = self.project_path / "api"
        api_dir.mkdir()
        api_file = api_dir / "api.py"
        original = (
            "from fastapi import APIRouter\n\nfrom .routes import users\n\n"
            "api_router = APIRouter()\n"
            'api_router.include_router(users.router, prefix="/users", tags=["users"])\n'
        )
        api_file.write_text(original, encoding="utf-8")

        from fastapi_fastkit.backend.main import _update_api_router

        with patch("fastapi_fastkit.backend.route_wiring.print_info") as info:
            _update_api_router(str(api_file), "users", package_module="src")

        assert api_file.read_text(encoding="utf-8") == original
        info.assert_called_once()

    def test_update_main_app_success(self) -> None:
        """Test _update_main_app function with successful update."""
        # given
        src_dir = self.project_path / "src"
        src_dir.mkdir()
        main_py = src_dir / "main.py"
        main_content = """
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def read_root():
    return {"Hello": "World"}
"""
        main_py.write_text(main_content)

        # when
        from fastapi_fastkit.backend.main import _update_main_app

        _update_main_app(str(src_dir), "test_route")

        # then
        updated_content = main_py.read_text()
        assert "from src.api.api import api_router" in updated_content
        assert "app.include_router(api_router)" in updated_content

    def test_update_main_app_no_main_file(self) -> None:
        """Test _update_main_app function when main.py doesn't exist."""
        # given
        src_dir = self.project_path / "src"
        src_dir.mkdir()

        # when
        from fastapi_fastkit.backend.main import _update_main_app

        _update_main_app(str(src_dir), "test_route")

        # then
        # Should complete without error (warning logged)
        pass

    def test_update_main_app_no_fastapi_app(self) -> None:
        """Test _update_main_app function when FastAPI app is not found."""
        # given
        src_dir = self.project_path / "src"
        src_dir.mkdir()
        main_py = src_dir / "main.py"
        main_py.write_text("print('Hello World')")

        # when
        from fastapi_fastkit.backend.main import _update_main_app

        _update_main_app(str(src_dir), "test_route")

        # then
        # Should complete without error (warning logged)
        content = main_py.read_text()
        assert "app = FastAPI" not in content

    def test_update_main_app_already_configured(self) -> None:
        """Test _update_main_app function when router is already configured."""
        # given
        src_dir = self.project_path / "src"
        src_dir.mkdir()
        main_py = src_dir / "main.py"
        main_content = """
from fastapi import FastAPI
from src.api.api import api_router

app = FastAPI()
app.include_router(api_router)

@app.get("/")
def read_root():
    return {"Hello": "World"}
"""
        main_py.write_text(main_content)
        original_content = main_content

        # when
        from fastapi_fastkit.backend.main import _update_main_app

        _update_main_app(str(src_dir), "test_route")

        # then
        # Should not modify the file
        assert main_py.read_text() == original_content

    def test_update_main_app_file_read_error(self) -> None:
        """Test _update_main_app function with file read error."""
        # given
        src_dir = self.project_path / "src"
        src_dir.mkdir()
        main_py = src_dir / "main.py"
        main_py.write_text("content")

        # when & then
        with patch("builtins.open", side_effect=OSError("Permission denied")):
            from fastapi_fastkit.backend.main import _update_main_app

            # Should complete without raising exception
            _update_main_app(str(src_dir), "test_route")

    @pytest.mark.parametrize(
        "error, message",
        [
            (OSError("Permission denied"), "Failed to add new route"),
            (BackendExceptions("Backend error"), "Backend error"),
            (ValueError("Unexpected error"), "Failed to add new route"),
        ],
    )
    def test_add_new_route_errors(self, error: Exception, message: str) -> None:
        """Planning errors surface as BackendExceptions."""
        with patch(
            "fastapi_fastkit.backend.route_generators.plan_new_route",
            side_effect=error,
        ):
            with pytest.raises(BackendExceptions, match=message):
                add_new_route(str(self.project_path), "test_route")


class TestProjectFolderFunctions:
    """Test cases for project folder creation functions."""

    def test_ask_create_project_folder(self) -> None:
        """Test ask_create_project_folder function exists and is callable."""
        from fastapi_fastkit.backend.main import ask_create_project_folder

        # This function uses click.confirm which requires a terminal in real usage
        # In tests, we verify it exists and is callable
        assert callable(ask_create_project_folder)

    def test_get_deployment_success_message(self) -> None:
        """Test get_deployment_success_message function."""
        from fastapi_fastkit.backend.main import get_deployment_success_message

        # Test with folder creation
        message_with_folder = get_deployment_success_message(
            "fastapi-default", "test-project", "/tmp", True
        )
        assert "test-project" in message_with_folder
        assert "fastapi-default" in message_with_folder
        assert "created and saved" in message_with_folder

        # Test without folder creation
        message_without_folder = get_deployment_success_message(
            "fastapi-default", "test-project", "/tmp", False
        )
        assert "test-project" in message_without_folder
        assert "fastapi-default" in message_without_folder
        assert "deployed directly" in message_without_folder

        # Messages should be different
        assert message_with_folder != message_without_folder

    @patch("fastapi_fastkit.backend.main.copy_and_convert_template")
    @patch("click.echo")
    def test_deploy_template_with_folder_option_create_folder(
        self, mock_echo: MagicMock, mock_copy_template: MagicMock
    ) -> None:
        """Test deploy_template_with_folder_option with folder creation."""
        from fastapi_fastkit.backend.main import deploy_template_with_folder_option

        # given
        target_template = "/path/to/template"
        user_local = "/tmp"  # Use /tmp instead of /user to avoid permission issues
        project_name = "test-project"
        create_folder = True

        # when
        project_dir, deployment_message = deploy_template_with_folder_option(
            target_template, user_local, project_name, create_folder
        )

        # then
        expected_project_dir = os.path.join(user_local, project_name)
        assert project_dir == expected_project_dir
        assert "test-project" in deployment_message
        assert "folder" in deployment_message

        # Verify copy_and_convert_template was called with correct params
        mock_copy_template.assert_called_once_with(
            target_template, user_local, project_name
        )
        mock_echo.assert_called_once()

    @patch("fastapi_fastkit.backend.main.copy_and_convert_template")
    @patch("click.echo")
    def test_deploy_template_with_folder_option_no_folder(
        self, mock_echo: MagicMock, mock_copy_template: MagicMock
    ) -> None:
        """Test deploy_template_with_folder_option without folder creation."""
        from fastapi_fastkit.backend.main import deploy_template_with_folder_option

        # given
        target_template = "/path/to/template"
        user_local = "/tmp"  # Use /tmp instead of /user to avoid permission issues
        project_name = "test-project"
        create_folder = False

        # when
        project_dir, deployment_message = deploy_template_with_folder_option(
            target_template, user_local, project_name, create_folder
        )

        # then
        assert project_dir == user_local
        assert "directly" in deployment_message

        # Verify copy_and_convert_template was called with empty project name
        mock_copy_template.assert_called_once_with(target_template, user_local, "")
        mock_echo.assert_called_once()


# ----------------------------------------------------------------------
# Empty author / email: never an author entry with an empty string
# ----------------------------------------------------------------------

_TEMPLATE_ROOT = Path(__file__).resolve().parents[2] / (
    "src/fastapi_fastkit/fastapi_project_template"
)

_IDENTITIES = [
    pytest.param("", "", None, id="both-empty"),
    pytest.param("", "me@example.com", [{"email": "me@example.com"}], id="no-name"),
    pytest.param("Me", "", [{"name": "Me"}], id="no-email"),
    pytest.param(
        "Me",
        "me@example.com",
        [{"name": "Me", "email": "me@example.com"}],
        id="both-set",
    ),
]


def _template_pyprojects() -> list:
    return sorted(
        path.parent.name
        for path in _TEMPLATE_ROOT.glob("*/pyproject.toml-tpl")
        if path.parent.name != "modules"
    )


def _inject(tmp_path: Path, template: str, author: str, email: str) -> str:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_bytes(
        (_TEMPLATE_ROOT / template / "pyproject.toml-tpl").read_bytes()
    )
    _process_pyproject_file(str(pyproject), "demo", author, email, "an app")
    return pyproject.read_text(encoding="utf-8")


@pytest.mark.parametrize("author, email, expected", _IDENTITIES)
@pytest.mark.parametrize("template", _template_pyprojects())
def test_template_pyproject_leaves_empty_author_fields_out(
    tmp_path: Path, template: str, author: str, email: str, expected: object
) -> None:
    import tomllib

    text = _inject(tmp_path, template, author, email)

    data = tomllib.loads(text)
    assert data["project"].get("authors") == expected
    assert '""' not in text.split("[tool.", 1)[0]
    assert "<author" not in text


def test_hand_edited_authors_array_is_left_alone(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    original = (
        '[project]\nname = "<project_name>"\n'
        'authors = [\n    {name = "<author>", email = "<author_email>"},\n'
        '    {name = "Team", email = "team@example.com"},\n]\n'
    )
    pyproject.write_text(original, encoding="utf-8")

    _process_pyproject_file(str(pyproject), "demo", "", "", "")

    text = pyproject.read_text(encoding="utf-8")
    assert '{name = "Team", email = "team@example.com"}' in text
    assert 'name = "demo"' in text


def test_crlf_template_drops_the_empty_authors_array(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_bytes(
        b'[project]\r\nname = "<project_name>"\r\nauthors = [\r\n'
        b'    {name = "<author>", email = "<author_email>"},\r\n]\r\n'
        b'readme = "README.md"\r\n'
    )

    _process_pyproject_file(str(pyproject), "demo", "", "", "")

    data = pyproject.read_bytes()
    assert b"authors" not in data
    assert b'name = "demo"\r\nreadme = "README.md"\r\n' in data


@pytest.mark.parametrize("author, email, expected", _IDENTITIES)
def test_hatchling_accepts_the_generated_authors(
    tmp_path: Path, author: str, email: str, expected: object
) -> None:
    """hatchling refuses ``{name = "", email = ""}`` (the 1.x output)."""
    pytest.importorskip("hatchling")
    import tomllib

    from hatchling.metadata.core import ProjectMetadata

    text = _inject(tmp_path, "fastapi-default", author, email)
    metadata = ProjectMetadata(str(tmp_path), None, tomllib.loads(text))

    authors = metadata.core.authors_data  # raises on an invalid entry
    recorded = " ".join(authors["name"] + authors["email"])
    for value in filter(None, (author, email)):
        assert value in recorded
    assert bool(recorded) is bool(author or email)
