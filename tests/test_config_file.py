# --------------------------------------------------------------------------
# Testcases for project configuration file (de)serialization.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import codecs
import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.utils.config_file import (
    REQUIRED_KEYS,
    ConfigFileError,
    _yaml_module,
    format_toml_value,
    load_normalized_project_config,
    load_project_config,
    save_project_config,
    validate_project_config,
)

VALID_CONFIG = {
    "project_name": "demo-project",
    "author": "bnbong",
    "author_email": "bbbong9@gmail.com",
    "description": "demo",
}


class TestLoadProjectConfig:
    """``load_project_config`` reads JSON / TOML / YAML files by extension."""

    def test_raises_when_file_missing(self, tmp_path: Path) -> None:
        # given
        missing = tmp_path / "missing.json"

        # when / then
        with pytest.raises(ConfigFileError, match="not found"):
            load_project_config(str(missing))

    def test_loads_json_file(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.json"
        path.write_text('{"project_name": "demo"}')

        # when
        result = load_project_config(str(path))

        # then
        assert result == {"project_name": "demo"}

    def test_raises_on_invalid_json(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.json"
        path.write_text("{not valid json")

        # when / then
        with pytest.raises(ConfigFileError, match="Could not parse JSON"):
            load_project_config(str(path))

    def test_unreadable_file_raises_config_error(self, tmp_path: Path) -> None:
        # given: the path exists but cannot be read as a file
        path = tmp_path / "config.json"
        path.mkdir()

        # when / then: reported as a config error, not an OSError traceback
        with pytest.raises(ConfigFileError, match="Could not parse JSON config"):
            load_project_config(str(path))

    def test_loads_toml_file(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.toml"
        path.write_text('project_name = "demo"\n')

        # when
        result = load_project_config(str(path))

        # then
        assert result == {"project_name": "demo"}

    def test_raises_on_invalid_toml(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.toml"
        path.write_text("not = valid = toml")

        # when / then
        with pytest.raises(ConfigFileError, match="Could not parse TOML"):
            load_project_config(str(path))

    def test_loads_yaml_file(self, tmp_path: Path) -> None:
        # given
        yaml = pytest.importorskip("yaml")
        path = tmp_path / "config.yaml"
        path.write_text("project_name: demo\n")

        # when
        result = load_project_config(str(path))

        # then
        assert result == {"project_name": "demo"}

    def test_raises_when_yaml_module_missing(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.yaml"
        path.write_text("project_name: demo\n")

        # when / then
        with patch("fastapi_fastkit.utils.config_file._yaml_module", return_value=None):
            with pytest.raises(ConfigFileError, match="PyYAML"):
                load_project_config(str(path))

    def test_raises_on_invalid_yaml(self, tmp_path: Path) -> None:
        # given
        pytest.importorskip("yaml")
        path = tmp_path / "config.yaml"
        path.write_text("key: [unclosed\n")

        # when / then
        with pytest.raises(ConfigFileError, match="Could not parse YAML"):
            load_project_config(str(path))

    def test_raises_on_unsupported_extension(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.ini"
        path.write_text("project_name = demo")

        # when / then
        with pytest.raises(ConfigFileError, match="Unsupported config file extension"):
            load_project_config(str(path))

    def test_raises_when_top_level_is_not_a_mapping(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.json"
        path.write_text("[1, 2, 3]")

        # when / then
        with pytest.raises(ConfigFileError, match="must contain a mapping"):
            load_project_config(str(path))


class TestValidateProjectConfig:
    """Validation mirrors the interactive-mode rules."""

    def test_valid_config_has_no_errors(self) -> None:
        # given / when
        errors = validate_project_config(dict(VALID_CONFIG))

        # then
        assert errors == []

    def test_reports_missing_required_keys(self) -> None:
        # given
        config: dict = {}

        # when
        errors = validate_project_config(config)

        # then: only the project name is required
        assert errors == ["Missing required config key: 'project_name'"]

    def test_author_and_email_are_optional(self) -> None:
        assert REQUIRED_KEYS == ("project_name",)
        assert validate_project_config({"project_name": "my_app"}) == []

    def test_empty_author_email_is_accepted(self) -> None:
        config = {"project_name": "my_app", "author": "", "author_email": ""}

        assert validate_project_config(config) == []

    def test_invalid_non_empty_author_email_is_rejected(self) -> None:
        config = {"project_name": "my_app", "author_email": "not-an-email"}

        assert validate_project_config(config) == [
            "Invalid author email format: 'not-an-email'"
        ]

    def test_level_and_template_keys_pass_the_schema(self) -> None:
        assert validate_project_config({"project_name": "a", "level": "hello"}) == []
        assert (
            validate_project_config(
                {"project_name": "a", "template": "fastapi-sqlmodel"}
            )
            == []
        )

    def test_reports_invalid_project_name(self) -> None:
        # given
        config = dict(VALID_CONFIG)
        config["project_name"] = "1 invalid name!"

        # when
        errors = validate_project_config(config)

        # then
        assert len(errors) > 0

    def test_reports_invalid_email(self) -> None:
        # given
        config = dict(VALID_CONFIG)
        config["author_email"] = "not-an-email"

        # when
        errors = validate_project_config(config)

        # then
        assert any("Invalid author email format" in e for e in errors)


class TestLoadNormalizedProjectConfig:
    """The normalised loader wraps schema errors into ConfigFileError."""

    def test_loads_and_normalizes(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.json"
        path.write_text(
            '{"project_name": "demo", "author": "bnbong", '
            '"author_email": "bbbong9@gmail.com"}'
        )

        # when
        result = load_normalized_project_config(str(path))

        # then
        assert result["project_name"] == "demo"

    def test_raises_config_file_error_on_schema_error(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "config.json"
        path.write_text('{"project_name": "demo", "database": "not-a-mapping"}')

        # when / then
        with pytest.raises(ConfigFileError, match="Invalid project config"):
            load_normalized_project_config(str(path))


class TestSaveProjectConfig:
    """Serialization round-trips through JSON / TOML / YAML."""

    def test_saves_json(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "out.json"

        # when
        save_project_config(dict(VALID_CONFIG), str(path))

        # then
        assert '"project_name": "demo-project"' in path.read_text()

    def test_saves_toml(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "out.toml"
        config = dict(VALID_CONFIG)
        config["database"] = {"engine": "postgresql", "port": 5432}
        config["features"] = ["docker", "auth"]

        # when
        save_project_config(config, str(path))

        # then
        content = path.read_text()
        assert 'project_name = "demo-project"' in content
        assert "[database]" in content
        assert 'engine = "postgresql"' in content
        assert "port = 5432" in content
        assert 'features = ["docker", "auth"]' in content

    def test_saves_yaml(self, tmp_path: Path) -> None:
        # given
        pytest.importorskip("yaml")
        path = tmp_path / "out.yaml"

        # when
        save_project_config(dict(VALID_CONFIG), str(path))

        # then
        assert "project_name" in path.read_text()

    def test_raises_when_yaml_module_missing_on_save(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "out.yaml"

        # when / then
        with patch("fastapi_fastkit.utils.config_file._yaml_module", return_value=None):
            with pytest.raises(ConfigFileError, match="PyYAML"):
                save_project_config(dict(VALID_CONFIG), str(path))

    def test_raises_on_unsupported_extension(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "out.ini"

        # when / then
        with pytest.raises(ConfigFileError, match="Unsupported config file extension"):
            save_project_config(dict(VALID_CONFIG), str(path))

    def test_raises_on_write_failure(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "out.json"

        # when / then
        with patch("builtins.open", side_effect=OSError("disk full")):
            with pytest.raises(ConfigFileError, match="Could not write config file"):
                save_project_config(dict(VALID_CONFIG), str(path))

    def test_creates_parent_directories(self, tmp_path: Path) -> None:
        # given
        path = tmp_path / "nested" / "dir" / "out.json"

        # when
        save_project_config(dict(VALID_CONFIG), str(path))

        # then
        assert path.exists()


class TestFormatTomlValue:
    """TOML literal rendering for the scalar types the config dict carries."""

    def test_bool(self) -> None:
        assert format_toml_value(True) == "true"
        assert format_toml_value(False) == "false"

    def test_numbers(self) -> None:
        assert format_toml_value(5) == "5"
        assert format_toml_value(1.5) == "1.5"

    def test_list(self) -> None:
        assert format_toml_value(["a", "b"]) == '["a", "b"]'

    def test_string_escaping(self) -> None:
        assert format_toml_value('say "hi"\\') == '"say \\"hi\\"\\\\"'


class TestConfigFileEncodings:
    """Windows editors and shells write BOM-prefixed UTF-8 or UTF-16 files."""

    @pytest.mark.parametrize(
        "extension,content",
        [
            (".json", '{"project_name": "démo", "author": "bnbong"}'),
            (".toml", 'project_name = "démo"\nauthor = "bnbong"\n'),
            (".yaml", "project_name: démo\nauthor: bnbong\n"),
        ],
    )
    def test_utf8_bom_is_accepted(
        self, tmp_path: Path, extension: str, content: str
    ) -> None:
        # given: what Notepad / Out-File -Encoding utf8 produce, with CRLF
        if extension == ".yaml" and _yaml_module() is None:
            pytest.skip("PyYAML is not installed")
        path = tmp_path / f"config{extension}"
        path.write_bytes(
            codecs.BOM_UTF8 + content.replace("\n", "\r\n").encode("utf-8")
        )

        # when
        result = load_project_config(str(path))

        # then
        assert result == {"project_name": "démo", "author": "bnbong"}

    @pytest.mark.parametrize("encoding", ["utf-16", "utf-16-be", "utf-32"])
    @pytest.mark.parametrize("extension", [".json", ".toml"])
    def test_utf16_gives_a_readable_error(
        self, tmp_path: Path, encoding: str, extension: str
    ) -> None:
        # given: PowerShell 5 ``>`` writes UTF-16 LE with a BOM
        path = tmp_path / f"config{extension}"
        text = '{"project_name": "demo"}' if extension == ".json" else 'a = "b"\n'
        bom = codecs.BOM_UTF16_BE if encoding == "utf-16-be" else b""
        path.write_bytes(bom + text.encode(encoding))

        # when / then
        with pytest.raises(ConfigFileError, match="must be UTF-8") as excinfo:
            load_project_config(str(path))
        assert "UTF-16" in str(excinfo.value) or "UTF-32" in str(excinfo.value)

    def test_invalid_utf8_gives_a_readable_error(self, tmp_path: Path) -> None:
        # given: a legacy code page file (cp949 bytes)
        path = tmp_path / "config.json"
        path.write_bytes('{"author": "홍길동"}'.encode("cp949"))

        # when / then
        with pytest.raises(ConfigFileError, match="must be UTF-8"):
            load_project_config(str(path))

    def test_init_with_utf16_config_exits_with_status_1(self, tmp_path: Path) -> None:
        # given
        config = {
            **VALID_CONFIG,
            "package_manager": "pip",
            "architecture_preset": "minimal",
        }
        path = tmp_path / "fastkit.config.json"
        path.write_bytes(json.dumps(config).encode("utf-16"))
        previous = os.getcwd()
        os.chdir(tmp_path)

        # when
        try:
            result = CliRunner().invoke(
                fastkit_cli, ["init", "--config", str(path), "--no-venv"]
            )
        finally:
            os.chdir(previous)

        # then
        assert result.exit_code == 1, result.output
        assert "UTF-8" in result.output
        assert not (tmp_path / VALID_CONFIG["project_name"]).exists()

    def test_init_with_bom_config_succeeds(self, tmp_path: Path) -> None:
        # given
        config = {
            **VALID_CONFIG,
            "package_manager": "pip",
            "architecture_preset": "minimal",
            "all_dependencies": ["fastapi", "uvicorn"],
        }
        path = tmp_path / "fastkit.config.json"
        path.write_bytes(codecs.BOM_UTF8 + json.dumps(config).encode("utf-8"))
        previous = os.getcwd()
        os.chdir(tmp_path)

        # when
        try:
            result = CliRunner().invoke(
                fastkit_cli, ["init", "--config", str(path), "--no-venv"]
            )
        finally:
            os.chdir(previous)

        # then
        assert result.exit_code == 0, result.output
        assert (tmp_path / VALID_CONFIG["project_name"]).is_dir()
