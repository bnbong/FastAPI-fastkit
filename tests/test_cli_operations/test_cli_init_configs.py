# --------------------------------------------------------------------------
# Testcases of ``fastkit init --config`` / ``--save-config``: identity and
# package manager overrides, the saved 2.0 shape, and ``--interactive`` as
# a no-op.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import json
import tomllib
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.commands import defaults
from fastapi_fastkit.utils.main import read_fastkit_metadata

from .init_helpers import flat, run_init, tree

LEGACY: Dict[str, Any] = {
    "project_name": "from_file",
    "author": "File Author",
    "author_email": "file@example.com",
    "description": "from the file",
    "architecture_preset": "classic-layered",
    "database": {"type": "SQLite"},
}


def _write(tmp_path: Path, config: Dict[str, Any], name: str = "c.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "config",
    [LEGACY, {"project_name": "from_file", "level": "layered", "author": "File"}],
    ids=["1.x", "2.0"],
)
def test_identity_flags_override_the_file(
    config: Dict[str, Any], tmp_path: Path
) -> None:
    # given
    path = _write(tmp_path, config)

    # when
    result = run_init(
        tmp_path,
        [
            "--config",
            str(path),
            "--no-venv",
            "--project-name",
            "renamed",
            "--author",
            "Flag Author",
            "--author-email",
            "flag@example.com",
            "--description",
            "from the flags",
        ],
    )

    # then
    assert result.exit_code == 0, result.output
    assert not (tmp_path / "from_file").exists()
    pyproject = (tmp_path / "renamed" / "pyproject.toml").read_text(encoding="utf-8")
    for value in ("renamed", "Flag Author", "flag@example.com", "from the flags"):
        assert value in pyproject
    assert "File Author" not in pyproject


def test_invalid_override_email_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, LEGACY)

    result = run_init(
        tmp_path, ["--config", str(path), "--author-email", "nope", "--no-venv"]
    )

    assert result.exit_code == 1
    assert "Invalid author email format: 'nope'" in flat(result.output)


@pytest.mark.parametrize(
    "in_file,flag,expected",
    [
        ("pdm", "poetry", "poetry"),
        ("pdm", None, "pdm"),
        (None, None, "uv"),  # conftest's machine default
    ],
)
def test_package_manager_precedence(
    in_file: Any, flag: Any, expected: str, tmp_path: Path
) -> None:
    # given
    config = dict(LEGACY)
    if in_file:
        config["package_manager"] = in_file
    path = _write(tmp_path, config)
    args: List[str] = ["--config", str(path), "--no-venv"]
    if flag:
        args += ["--package-manager", flag]

    # when
    result = run_init(tmp_path, args)

    # then
    assert result.exit_code == 0, result.output
    metadata = read_fastkit_metadata(str(tmp_path / "from_file"))
    assert metadata["package_manager"] == expected


def test_saved_level_config_shape(tmp_path: Path) -> None:
    # given
    saved = tmp_path / "saved.json"

    # when
    result = run_init(
        tmp_path,
        [
            "--project-name",
            "api",
            "--level",
            "production",
            "--database",
            "MongoDB",
            "--feature",
            "tooling=ruff",
            "--extra-package",
            "httpx",
            "--author",
            "Ann",
            "--package-manager",
            "pip",
            "--no-venv",
            "--save-config",
            str(saved),
        ],
    )

    # then
    assert result.exit_code == 0, result.output
    text = saved.read_text(encoding="utf-8")
    config = json.loads(text)
    assert list(config) == sorted(config)  # sorted keys
    assert config["level"] == "production"
    assert "template" not in config
    assert config["database"] == "MongoDB"
    assert config["migrations"] == "None"  # no SQL database
    assert config["authentication"] == "JWT"
    assert config["tooling"] == ["ruff"]
    assert config["deployment"] == ["Docker", "docker-compose"]
    assert config["custom_packages"] == ["httpx"]
    assert config["author"] == "Ann"
    assert config["package_manager"] == "pip"
    assert "Saved project configuration to" in flat(result.output)


def test_saved_template_config_shape(tmp_path: Path) -> None:
    saved = tmp_path / "saved.toml"

    result = run_init(
        tmp_path,
        [
            "--project-name",
            "api",
            "--template",
            "fastapi-mcp",
            "--no-venv",
            "--save-config",
            str(saved),
        ],
    )

    assert result.exit_code == 0, result.output
    text = saved.read_text(encoding="utf-8")
    assert 'template = "fastapi-mcp"' in text
    assert "level" not in text


def test_saved_1x_config_keeps_its_shape_with_overrides(tmp_path: Path) -> None:
    path = _write(tmp_path, LEGACY)
    saved = tmp_path / "saved.json"

    result = run_init(
        tmp_path,
        [
            "--config",
            str(path),
            "--author",
            "Flag",
            "--no-venv",
            "--save-config",
            str(saved),
        ],
    )

    assert result.exit_code == 0, result.output
    config = json.loads(saved.read_text(encoding="utf-8"))
    assert config["author"] == "Flag"
    assert config["architecture_preset"] == "classic-layered"
    assert config["package_manager"] == "uv"
    assert "level" not in config


def test_unwritable_save_path_warns_and_continues(tmp_path: Path) -> None:
    # a regular file where a directory would be needed
    (tmp_path / "not-a-dir").write_text("", encoding="utf-8")
    saved = tmp_path / "not-a-dir" / "saved.json"

    result = run_init(
        tmp_path,
        ["--project-name", "api", "--no-venv", "--save-config", str(saved)],
    )

    assert result.exit_code == 0, result.output
    assert "Could not save config file" in flat(result.output)
    assert (tmp_path / "api").is_dir()


def test_save_config_with_dry_run_writes_nothing(tmp_path: Path) -> None:
    saved = tmp_path / "saved.json"

    result = run_init(
        tmp_path,
        ["--project-name", "api", "--dry-run", "--save-config", str(saved)],
    )

    assert result.exit_code == 0, result.output
    assert list(tmp_path.iterdir()) == []
    assert "--save-config is skipped with --dry-run." in flat(result.output)


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--level", "domain", "--database", "SQLite"],
        ["--template", "fastapi-default"],
        ["--level", "production", "--feature", "tooling=None"],
    ],
)
def test_interactive_flag_has_no_effect(args: List[str], tmp_path: Path) -> None:
    # given
    plain = tmp_path / "plain"
    flagged = tmp_path / "flagged"
    plain.mkdir()
    flagged.mkdir()
    base = ["--project-name", "api", "--no-venv", *args]

    # when
    first = run_init(plain, base)
    second = run_init(flagged, ["--interactive", *base])

    # then
    assert first.exit_code == 0, first.output
    assert second.exit_code == 0, second.output
    assert tree(plain / "api") == tree(flagged / "api")


def test_interactive_flag_with_a_config(tmp_path: Path) -> None:
    path = _write(tmp_path, LEGACY)

    result = run_init(tmp_path, ["--interactive", "--config", str(path), "--no-venv"])

    assert result.exit_code == 0, result.output


def test_config_in_place(tmp_path: Path) -> None:
    path = _write(tmp_path, {"project_name": "api", "level": "hello"})

    result = run_init(tmp_path, ["--config", str(path), "--in-place", "--no-venv"])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "main.py").is_file()
    assert not (tmp_path / "api").exists()


def test_config_summary_for_a_1x_file(tmp_path: Path) -> None:
    path = _write(tmp_path, LEGACY)

    result = run_init(tmp_path, ["--config", str(path), "--dry-run"])

    output = flat(result.output)
    assert result.exit_code == 0, result.output
    assert "Template fastapi-default" in output
    assert "Database SQLite" in output


def test_config_without_package_manager_reads_the_machine_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        defaults, "default_package_manager", lambda: ("pip", "uv is not installed")
    )
    path = _write(tmp_path, {"project_name": "api", "level": "layered"})

    result = run_init(tmp_path, ["--config", str(path), "--no-venv"])

    assert result.exit_code == 0, result.output
    assert "pip (uv is not installed)" in flat(result.output)
    assert read_fastkit_metadata(str(tmp_path / "api"))["package_manager"] == "pip"


@pytest.mark.parametrize(
    "config, saved_name",
    [
        (dict(LEGACY, version="1.4.0"), "saved.json"),
        (
            {"project_name": "from_file", "level": "domain", "version": "1.4.0"},
            "saved.toml",
        ),
    ],
    ids=["1.x", "2.0"],
)
def test_config_version_reaches_pyproject_and_survives_save_config(
    config: Dict[str, Any], saved_name: str, tmp_path: Path
) -> None:
    # given
    path = _write(tmp_path, config)
    saved = tmp_path / saved_name

    # when: generate from the file and save the config back
    first = run_init(
        tmp_path, ["--config", str(path), "--no-venv", "--save-config", str(saved)]
    )
    # ... then generate again from the saved file
    second_dir = tmp_path / "again"
    second_dir.mkdir()
    second = run_init(second_dir, ["--config", str(saved), "--no-venv"])

    # then
    assert first.exit_code == 0, first.output
    assert second.exit_code == 0, second.output
    for root in (tmp_path, second_dir):
        pyproject = tomllib.loads(
            (root / "from_file" / "pyproject.toml").read_text(encoding="utf-8")
        )
        assert pyproject["project"]["version"] == "1.4.0"
    assert tree(tmp_path / "from_file") == tree(second_dir / "from_file")


@pytest.mark.parametrize(
    "config",
    [
        dict(LEGACY, version="one"),
        {"project_name": "api", "level": "layered", "version": "one"},
    ],
    ids=["1.x", "2.0"],
)
def test_invalid_config_version_is_a_config_error(
    config: Dict[str, Any], tmp_path: Path
) -> None:
    path = _write(tmp_path, config)

    result = run_init(tmp_path, ["--config", str(path), "--no-venv"])

    assert result.exit_code != 0
    # The panel wraps the long temporary path, so compare without spaces.
    expected = (
        f"Invalid project config '{path}': Config key 'version' must be a PEP 440 "
        "version such as 1.0.0, got 'one'"
    )
    assert "".join(expected.split()) in "".join(flat(result.output).split())
    assert not (tmp_path / "api").exists()
    assert not (tmp_path / "from_file").exists()
