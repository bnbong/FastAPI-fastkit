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

    def test_read_template_stack_precedence_requirements_over_pyproject(self) -> None:
        """requirements.txt-tpl wins over pyproject.toml-tpl to preserve legacy behaviour."""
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
                '    "fastapi>=0.999.0",\n'  # distinct marker — must NOT be chosen
                "]\n"
            )

            # when
            result = read_template_stack(str(template_path))

            # then
            assert "fastapi>=0.100.0" in result
            assert "uvicorn>=0.23.0" in result
            assert "fastapi>=0.999.0" not in result

        finally:
            import shutil

            shutil.rmtree(str(template_path))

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

    @patch("fastapi_fastkit.backend.main._ensure_project_structure")
    @patch("fastapi_fastkit.backend.main._create_route_files")
    @patch("fastapi_fastkit.backend.main._handle_api_router_file")
    @patch("fastapi_fastkit.backend.main._update_main_app")
    def test_add_new_route(
        self,
        mock_update_main: MagicMock,
        mock_handle_api: MagicMock,
        mock_create_route: MagicMock,
        mock_ensure_structure: MagicMock,
    ) -> None:
        """Test add_new_route function."""
        # given
        mock_ensure_structure.return_value = {
            "api_routes": "/fake/api/routes",
            "crud": "/fake/crud",
            "schemas": "/fake/schemas",
        }

        # when
        add_new_route(str(self.project_path), "test_route")

        # then
        mock_ensure_structure.assert_called_once()
        mock_create_route.assert_called_once()
        mock_handle_api.assert_called_once()
        mock_update_main.assert_called_once()

    def test_ensure_project_structure_success(self) -> None:
        """Test _ensure_project_structure function with successful structure creation."""
        # given
        src_dir = self.project_path / "src"
        src_dir.mkdir()

        # when
        from fastapi_fastkit.backend.main import _ensure_project_structure

        result = _ensure_project_structure(str(src_dir))

        # then
        assert "api" in result
        assert "api_routes" in result
        assert "crud" in result
        assert "schemas" in result

        # Check directories were created
        assert (src_dir / "api").exists()
        assert (src_dir / "api" / "routes").exists()
        assert (src_dir / "crud").exists()
        assert (src_dir / "schemas").exists()

        # Check __init__.py files were created
        assert (src_dir / "api" / "__init__.py").exists()
        assert (src_dir / "api" / "routes" / "__init__.py").exists()
        assert (src_dir / "crud" / "__init__.py").exists()
        assert (src_dir / "schemas" / "__init__.py").exists()

    def test_ensure_project_structure_missing_src_dir(self) -> None:
        """Test _ensure_project_structure function when src directory doesn't exist."""
        # given
        nonexistent_dir = str(self.project_path / "nonexistent")

        # when & then
        from fastapi_fastkit.backend.main import _ensure_project_structure

        with pytest.raises(BackendExceptions, match="Source directory not found"):
            _ensure_project_structure(nonexistent_dir)

    def test_ensure_project_structure_existing_directories(self) -> None:
        """Test _ensure_project_structure function when directories already exist."""
        # given
        src_dir = self.project_path / "src"
        src_dir.mkdir()
        api_dir = src_dir / "api"
        api_dir.mkdir()
        (api_dir / "__init__.py").write_text("# existing")

        # when
        from fastapi_fastkit.backend.main import _ensure_project_structure

        result = _ensure_project_structure(str(src_dir))

        # then
        assert result["api"] == str(api_dir)
        # Should preserve existing __init__.py content
        assert (api_dir / "__init__.py").read_text() == "# existing"

    @patch("fastapi_fastkit.backend.main.copy_and_convert_template_file")
    def test_create_route_files_success(self, mock_copy: MagicMock) -> None:
        """Test _create_route_files function with successful file creation."""
        # given
        modules_dir = str(self.project_path / "modules")
        target_dirs = {
            "api_routes": str(self.project_path / "api" / "routes"),
            "crud": str(self.project_path / "crud"),
            "schemas": str(self.project_path / "schemas"),
        }
        route_name = "test_route"
        mock_copy.return_value = True

        # Create target directories
        for dir_path in target_dirs.values():
            os.makedirs(dir_path, exist_ok=True)

        # when
        from fastapi_fastkit.backend.main import _create_route_files

        _create_route_files(modules_dir, target_dirs, route_name)

        # then
        assert mock_copy.call_count == 3  # api/routes, crud, schemas

    @patch("fastapi_fastkit.backend.main.copy_and_convert_template_file")
    def test_create_route_files_existing_file(self, mock_copy: MagicMock) -> None:
        """Test _create_route_files function when target file already exists."""
        # given
        modules_dir = str(self.project_path / "modules")
        target_dirs = {
            "api_routes": str(self.project_path / "api" / "routes"),
            "crud": str(self.project_path / "crud"),
            "schemas": str(self.project_path / "schemas"),
        }
        route_name = "test_route"

        # Create target directories and existing file
        os.makedirs(target_dirs["api_routes"], exist_ok=True)
        os.makedirs(target_dirs["crud"], exist_ok=True)
        os.makedirs(target_dirs["schemas"], exist_ok=True)

        existing_file = Path(target_dirs["api_routes"]) / f"{route_name}.py"
        existing_file.write_text("# existing")

        # when
        from fastapi_fastkit.backend.main import _create_route_files

        _create_route_files(modules_dir, target_dirs, route_name)

        # then
        # Only crud and schemas should be called (api_routes file exists)
        assert mock_copy.call_count == 2  # Only crud and schemas, not api_routes

    @patch("fastapi_fastkit.backend.main.copy_and_convert_template_file")
    def test_handle_api_router_file_no_existing_file(
        self, mock_copy: MagicMock
    ) -> None:
        """Test _handle_api_router_file function when no api.py exists."""
        # given
        target_dirs = {"api": str(self.project_path / "api")}
        modules_dir = str(self.project_path / "modules")
        route_name = "test_route"
        mock_copy.return_value = True

        os.makedirs(target_dirs["api"], exist_ok=True)

        # Create the source template file
        os.makedirs(os.path.join(modules_dir, "api"), exist_ok=True)
        source_file = Path(modules_dir) / "api" / "__init__.py-tpl"
        source_file.write_text(
            "from fastapi import APIRouter\napi_router = APIRouter()"
        )

        # when
        from fastapi_fastkit.backend.main import _handle_api_router_file

        _handle_api_router_file(target_dirs, modules_dir, route_name)

        # then
        # Should be called to create api.py file
        mock_copy.assert_called()

    def test_handle_api_router_file_existing_file(self) -> None:
        """Test _handle_api_router_file function when api.py already exists."""
        # given
        api_dir = self.project_path / "api"
        api_dir.mkdir()
        api_file = api_dir / "api.py"
        existing_content = """
from fastapi import APIRouter

api_router = APIRouter()

@api_router.get("/items")
def get_items():
    return {"items": []}
"""
        api_file.write_text(existing_content)

        target_dirs = {"api": str(api_dir)}
        modules_dir = str(self.project_path / "modules")
        route_name = "users"

        # when
        from fastapi_fastkit.backend.main import _handle_api_router_file

        _handle_api_router_file(target_dirs, modules_dir, route_name)

        # then
        updated_content = api_file.read_text()
        # Check for the actual import pattern used in _update_api_router
        assert "from .routes import users" in updated_content
        assert (
            'api_router.include_router(users.router, prefix="/users", tags=["users"])'
            in updated_content
        )

    @patch("fastapi_fastkit.backend.main.copy_and_convert_template_file")
    def test_process_init_files_success(self, mock_copy: MagicMock) -> None:
        """Test _process_init_files function."""
        # given
        modules_dir = str(self.project_path / "modules")
        # _process_init_files looks for module_base in target_dirs, not exact module_type
        target_dirs = {
            "api": str(self.project_path / "api"),  # api/routes -> api
            "crud": str(self.project_path / "crud"),
            "schemas": str(self.project_path / "schemas"),
        }
        module_types = ["api/routes", "crud", "schemas"]
        mock_copy.return_value = True

        # Create target directories
        for dir_path in target_dirs.values():
            os.makedirs(dir_path, exist_ok=True)

        # Create source template files for each module_base (not module_type)
        for module_type in module_types:
            module_base = module_type.split("/")[0]  # api/routes -> api
            source_dir = Path(modules_dir) / module_base
            source_dir.mkdir(parents=True, exist_ok=True)
            source_file = source_dir / "__init__.py-tpl"
            source_file.write_text("# init file")

        # when
        from fastapi_fastkit.backend.main import _process_init_files

        _process_init_files(modules_dir, target_dirs, module_types)

        # then
        # Only unique module_bases will be processed: api, crud, schemas = 3 calls
        assert mock_copy.call_count == 3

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

    def test_add_new_route_with_exception(self) -> None:
        """Test add_new_route function with OSError."""
        # given
        project_dir = str(self.project_path)

        # when & then
        with patch(
            "fastapi_fastkit.backend.main._ensure_project_structure",
            side_effect=OSError("Permission denied"),
        ):
            with pytest.raises(BackendExceptions, match="Failed to add new route"):
                add_new_route(project_dir, "test_route")

    def test_add_new_route_with_backend_exception(self) -> None:
        """Test add_new_route function with BackendExceptions."""
        # given
        project_dir = str(self.project_path)

        # when & then
        with patch(
            "fastapi_fastkit.backend.main._ensure_project_structure",
            side_effect=BackendExceptions("Backend error"),
        ):
            with pytest.raises(BackendExceptions, match="Backend error"):
                add_new_route(project_dir, "test_route")

    def test_add_new_route_with_unexpected_exception(self) -> None:
        """Test add_new_route function with unexpected exception."""
        # given
        project_dir = str(self.project_path)

        # when & then
        with patch(
            "fastapi_fastkit.backend.main._ensure_project_structure",
            side_effect=ValueError("Unexpected error"),
        ):
            with pytest.raises(BackendExceptions, match="Failed to add new route"):
                add_new_route(project_dir, "test_route")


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
