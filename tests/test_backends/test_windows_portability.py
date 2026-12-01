# --------------------------------------------------------------------------
# Windows portability of the generation backend, checked on every OS.
#
# - generated files are UTF-8 with LF line endings even when the platform
#   default would translate "\n" to "\r\n" (simulated, see tests/windows_sim)
# - in-place rewrites keep a file's own line endings byte for byte
# - Windows paths (backslashes, other drives) map to dotted modules
# - template requirements never force a POSIX-only package onto Windows
# - template READMEs decode regardless of the locale codec
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ntpath
import os
from pathlib import Path
from typing import List
from unittest.mock import patch

import pytest
from packaging.markers import Marker
from packaging.requirements import Requirement

from fastapi_fastkit.backend.main import (
    _dotted_module,
    _process_pyproject_file,
    _update_main_app,
    _update_pyproject_dependencies,
    replace_placeholders_in_project,
    write_fastkit_metadata,
)
from fastapi_fastkit.backend.project_builder.config_generator import (
    DynamicConfigGenerator,
)
from fastapi_fastkit.backend.project_builder.preset_layout import (
    PresetLayoutStrategist,
    app_module_from_main_path,
    app_module_from_relpath,
)
from fastapi_fastkit.backend.route_wiring import register_router
from fastapi_fastkit.core.settings import FastkitConfig
from fastapi_fastkit.utils.config_file import save_project_config
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_generated_text,
    write_text_preserving_newlines,
)
from tests.windows_sim import crlf_files, windows_newline_default

TEMPLATE_ROOT = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)

#: Packages that do not build or install on Windows.
POSIX_ONLY_PACKAGES = frozenset({"uvloop"})


def _crlf(text: str) -> bytes:
    return text.replace("\n", "\r\n").encode("utf-8")


def _only_crlf(data: bytes) -> bool:
    """Every newline in ``data`` is ``\\r\\n`` (and there is at least one)."""
    return data.count(b"\n") > 0 and data.count(b"\n") == data.count(b"\r\n")


# --------------------------------------------------------------------------
# Simulation sanity
# --------------------------------------------------------------------------


def test_simulation_really_translates_unset_newline(tmp_path: Path) -> None:
    """Guard against a vacuous simulation: a naive write must turn CRLF."""
    target = tmp_path / "naive.txt"
    with windows_newline_default():
        with open(target, "w", encoding="utf-8") as f:
            f.write("a\nb\n")
        (tmp_path / "naive2.txt").write_text("a\n", encoding="utf-8")
    assert target.read_bytes() == b"a\r\nb\r\n"
    assert (tmp_path / "naive2.txt").read_bytes() == b"a\r\n"


# --------------------------------------------------------------------------
# textio helpers
# --------------------------------------------------------------------------


class TestTextIOHelpers:
    def test_generated_text_is_lf_under_windows_default(self, tmp_path: Path) -> None:
        target = tmp_path / "gen.sh"
        with windows_newline_default():
            write_generated_text(target, "#!/bin/sh\necho ü\n")
        assert target.read_bytes() == "#!/bin/sh\necho ü\n".encode("utf-8")

    def test_crlf_file_round_trips_byte_for_byte(self, tmp_path: Path) -> None:
        target = tmp_path / "f.toml"
        original = _crlf('[project]\nname = "x"\n')
        target.write_bytes(original)

        text, newline = read_text_preserving_newlines(target)
        assert text == '[project]\nname = "x"\n'
        with windows_newline_default():
            write_text_preserving_newlines(target, text, newline)

        assert target.read_bytes() == original

    def test_crlf_file_edit_keeps_crlf_everywhere(self, tmp_path: Path) -> None:
        target = tmp_path / "f.toml"
        target.write_bytes(_crlf("a = 1\n"))

        text, newline = read_text_preserving_newlines(target)
        write_text_preserving_newlines(target, text + "b = 2\nc = 3\n", newline)

        assert target.read_bytes() == b"a = 1\r\nb = 2\r\nc = 3\r\n"

    @pytest.mark.parametrize(
        "original",
        [b"a\nb\n", b"a\r\nb\nc\r\n", b"no newline", b""],
        ids=["lf", "mixed", "single-line", "empty"],
    )
    def test_non_crlf_files_are_untouched(
        self, tmp_path: Path, original: bytes
    ) -> None:
        target = tmp_path / "f.txt"
        target.write_bytes(original)

        text, newline = read_text_preserving_newlines(target)
        with windows_newline_default():
            write_text_preserving_newlines(target, text, newline)

        assert target.read_bytes() == original


# --------------------------------------------------------------------------
# In-place rewrites preserve line endings
# --------------------------------------------------------------------------


class TestInPlaceRewritesPreserveLineEndings:
    def test_placeholder_substitution_keeps_crlf(self, tmp_path: Path) -> None:
        readme = tmp_path / "README.md"
        readme.write_bytes(_crlf("# <project_name>\n\nby <author>\n"))

        rewritten = replace_placeholders_in_project(
            str(tmp_path), {"<project_name>": "demo", "<author>": "me"}
        )

        assert rewritten == ["README.md"]
        assert readme.read_bytes() == _crlf("# demo\n\nby me\n")

    def test_placeholder_substitution_keeps_lf_under_windows_default(
        self, tmp_path: Path
    ) -> None:
        readme = tmp_path / "README.md"
        readme.write_bytes(b"# <project_name>\n")

        with windows_newline_default():
            replace_placeholders_in_project(str(tmp_path), {"<project_name>": "demo"})

        assert readme.read_bytes() == b"# demo\n"

    def test_pyproject_metadata_injection_keeps_crlf(self, tmp_path: Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_bytes(
            _crlf(
                "[project]\n"
                'name = "<project_name>"\n'
                'description = "<description>"\n'
                "\n"
                "[tool.ruff]\n"
                "line-length = 88\n"
            )
        )

        _process_pyproject_file(str(pyproject), "demo", "me", "me@example.com", "d")

        data = pyproject.read_bytes()
        assert _only_crlf(data), data
        assert b'name = "demo"' in data
        assert b"[tool.fastapi-fastkit]\r\nmanaged = true\r\n" in data

    def test_fastkit_metadata_rewrite_keeps_crlf(self, tmp_path: Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_bytes(
            _crlf(
                '[project]\nname = "demo"\n\n'
                "[tool.fastapi-fastkit]\nmanaged = true\n\n"
                "[tool.ruff]\nline-length = 88\n"
            )
        )

        write_fastkit_metadata(
            str(tmp_path),
            {"template": "fastapi-default", "app_module": "src.main:app"},
        )

        data = pyproject.read_bytes()
        assert _only_crlf(data), data
        assert b'app_module = "src.main:app"\r\n' in data
        assert b"[tool.ruff]\r\nline-length = 88\r\n" in data

    def test_fastkit_metadata_rewrite_keeps_lf_under_windows_default(
        self, tmp_path: Path
    ) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_bytes(b'[project]\nname = "demo"\n')

        with windows_newline_default():
            write_fastkit_metadata(str(tmp_path), {"template": "fastapi-default"})

        assert b"\r" not in pyproject.read_bytes()

    def test_dependency_rewrite_keeps_crlf(self, tmp_path: Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_bytes(
            _crlf('[project]\nname = "demo"\ndependencies = [\n    "old",\n]\n')
        )

        assert _update_pyproject_dependencies(str(pyproject), ["fastapi", "uvicorn"])

        data = pyproject.read_bytes()
        assert _only_crlf(data), data
        assert b'    "fastapi",\r\n    "uvicorn",\r\n' in data
        assert b"old" not in data

    def test_main_app_update_keeps_crlf(self, tmp_path: Path) -> None:
        src = tmp_path / "src"
        src.mkdir()
        main_py = src / "main.py"
        main_py.write_bytes(_crlf("from fastapi import FastAPI\n\napp = FastAPI()\n"))

        _update_main_app(str(src), "users")

        data = main_py.read_bytes()
        assert _only_crlf(data), data
        assert b"from src.api.api import api_router\r\n" in data
        assert b"app.include_router(api_router)" in data

    def test_router_registration_keeps_crlf(self, tmp_path: Path) -> None:
        api = tmp_path / "api.py"
        api.write_bytes(
            _crlf("from fastapi import APIRouter\n\napi_router = APIRouter()\n")
        )

        register_router(
            {"api_dir": str(tmp_path), "api_router_file": str(api)},
            "from .routes import users",
            'api_router.include_router(users.router, prefix="/users")',
        )

        data = api.read_bytes()
        assert _only_crlf(data), data
        assert b"from .routes import users\r\n" in data

    def test_new_router_module_is_lf_under_windows_default(
        self, tmp_path: Path
    ) -> None:
        api = tmp_path / "api" / "api.py"

        with windows_newline_default():
            register_router(
                {"api_dir": str(api.parent), "api_router_file": str(api)},
                "from .routes import users",
                'api_router.include_router(users.router, prefix="/users")',
            )

        assert crlf_files(api.parent) == []
        assert b"from .routes import users\n" in api.read_bytes()

    def test_preset_router_wiring_keeps_crlf(self, tmp_path: Path) -> None:
        main_py = tmp_path / "src" / "main.py"
        main_py.parent.mkdir(parents=True)
        main_py.write_bytes(
            _crlf(
                "from fastapi import FastAPI\n\n# fastkit:imports\n\n"
                "app = FastAPI()\n\n# fastkit:routes\n"
            )
        )

        wired = PresetLayoutStrategist("classic-layered").wire_generated_routers(
            str(tmp_path), {"async_tasks": "Celery"}
        )

        data = main_py.read_bytes()
        assert wired == ["Background tasks"]
        assert _only_crlf(data), data
        assert (
            b"app.include_router(tasks_router, prefix=settings.API_V1_PREFIX)\r\n"
            in data
        )

    def test_ruff_merge_keeps_crlf(self, tmp_path: Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_bytes(_crlf('[project]\nname = "demo"\n'))

        DynamicConfigGenerator(
            {"tooling": ["ruff"]}, str(tmp_path)
        ).apply_ruff_configuration()

        data = pyproject.read_bytes()
        assert _only_crlf(data), data
        assert b"[tool.ruff]" in data


# --------------------------------------------------------------------------
# Generated content is LF even with a translating platform default
# --------------------------------------------------------------------------


class TestGeneratedContentIsLF:
    FULL_CONFIG = {
        "project_name": "Everything App",
        "description": "All features at once",
        "database": {"type": "PostgreSQL"},
        "authentication": "JWT",
        "async_tasks": "Celery",
        "caching": "Redis",
        "monitoring": "Prometheus",
        "logging": "structured",
        "testing": "Advanced",
        "migrations": "Alembic",
        "utilities": ["CORS", "Rate-Limiting", "WebSocket", "Pagination"],
        "tooling": ["ruff", "pre-commit", "github-actions", "devcontainer", "makefile"],
        "deployment": ["Docker", "docker-compose"],
    }

    def test_dynamic_config_artifacts_are_lf(self, tmp_path: Path) -> None:
        (tmp_path / "pyproject.toml").write_bytes(b'[project]\nname = "p"\n')
        generator = DynamicConfigGenerator(self.FULL_CONFIG, str(tmp_path))

        with windows_newline_default():
            written = generator.generate_all_files()

        assert "scripts/migrate.sh" in written
        assert "Dockerfile" in written
        assert crlf_files(tmp_path) == []

    def test_standalone_ruff_toml_is_lf(self, tmp_path: Path) -> None:
        with windows_newline_default():
            DynamicConfigGenerator(
                {"tooling": ["ruff"]}, str(tmp_path)
            ).apply_ruff_configuration()

        assert (tmp_path / "ruff.toml").is_file()
        assert crlf_files(tmp_path) == []

    @pytest.mark.parametrize("extension", [".json", ".toml"])
    def test_saved_config_is_lf(self, tmp_path: Path, extension: str) -> None:
        path = tmp_path / f"fastkit{extension}"
        with windows_newline_default():
            save_project_config(
                {"project_name": "x", "utilities": ["CORS", "WebSocket"]}, str(path)
            )
        assert b"\r" not in path.read_bytes()


# --------------------------------------------------------------------------
# Windows paths to dotted modules (audit #13)
# --------------------------------------------------------------------------


class TestWindowsPathsToModules:
    def test_backslash_relpath_to_app_module(self) -> None:
        assert app_module_from_relpath("src\\app\\main.py") == "src.app.main:app"

    def test_dotted_module_with_windows_paths(self) -> None:
        with patch("os.path.relpath", ntpath.relpath):
            assert _dotted_module("C:\\work\\proj", "C:\\work\\proj\\src\\app") == (
                "src.app"
            )
            assert _dotted_module("C:\\work\\proj", "C:\\work\\proj") == ""

    def test_dotted_module_across_drives_does_not_raise(self) -> None:
        with patch("os.path.relpath", ntpath.relpath):
            assert _dotted_module("C:\\work\\proj", "D:\\elsewhere\\src") == "src"

    def test_dotted_module_posix(self, tmp_path: Path) -> None:
        package = tmp_path / "src" / "app"
        assert _dotted_module(str(tmp_path), str(package)) == "src.app"

    def test_app_module_from_main_path_with_windows_paths(self) -> None:
        with patch("os.path.relpath", ntpath.relpath):
            assert (
                app_module_from_main_path(
                    "C:\\work\\proj", "C:\\work\\proj\\src\\app\\main.py"
                )
                == "src.app.main:app"
            )

    def test_app_module_from_main_path_across_drives(self) -> None:
        with patch("os.path.relpath", ntpath.relpath):
            assert (
                app_module_from_main_path("C:\\work\\proj", "D:\\other\\main.py")
                == "src.main:app"
            )


# --------------------------------------------------------------------------
# Template requirements are installable on Windows (audit #9)
# --------------------------------------------------------------------------


def _requirement_files() -> List[Path]:
    return sorted(TEMPLATE_ROOT.glob("*/requirements.txt-tpl"))


@pytest.mark.parametrize(
    "requirements", _requirement_files(), ids=lambda p: p.parent.name
)
def test_posix_only_packages_are_excluded_on_windows(requirements: Path) -> None:
    windows = {"sys_platform": "win32", "os_name": "nt", "platform_system": "Windows"}
    linux = {"sys_platform": "linux", "os_name": "posix", "platform_system": "Linux"}

    for line in requirements.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "-")):
            continue
        requirement = Requirement(line)
        if requirement.name.lower() not in POSIX_ONLY_PACKAGES:
            continue
        marker = requirement.marker
        assert marker is not None, f"{requirements}: {line} has no platform marker"
        assert not marker.evaluate(windows), f"{requirements}: {line}"
        assert marker.evaluate(linux), f"{requirements}: {line} dropped on Linux"


def test_uvloop_marker_shape() -> None:
    assert not Marker('sys_platform != "win32"').evaluate({"sys_platform": "win32"})


# --------------------------------------------------------------------------
# Template README decoding (audit #1, interactive part)
# --------------------------------------------------------------------------


def test_template_selection_reads_readmes_as_utf8(tmp_path: Path) -> None:
    """A README with non-ASCII bytes must not depend on the locale codec."""
    from fastapi_fastkit.backend.interactive import prompts

    template = tmp_path / "fastapi-unicode"
    template.mkdir()
    (template / "README.md-tpl").write_bytes("# Ünïcode 템플릿\n".encode("utf-8"))

    real_open = open
    seen = {}

    def strict_ascii_open(file, mode="r", *args, **kwargs):  # type: ignore[no-untyped-def]
        # Behave like an ASCII locale: text mode without encoding= fails.
        if "b" not in mode and kwargs.get("encoding") is None:
            kwargs["encoding"] = "ascii"
        seen[str(file)] = kwargs["encoding"]
        return real_open(file, mode, *args, **kwargs)

    settings = FastkitConfig()
    settings.FASTKIT_TEMPLATE_ROOT = str(tmp_path)

    with (
        patch("builtins.open", strict_ascii_open),
        patch.object(prompts.click, "prompt", return_value=2),
        patch.object(prompts, "render_selection_table") as table,
    ):
        prompts.prompt_template_selection(settings)

    options = table.call_args[0][1]
    assert options["fastapi-unicode"] == "Ünïcode 템플릿"
    assert seen[os.path.join(str(tmp_path), "fastapi-unicode", "README.md-tpl")] == (
        "utf-8"
    )
