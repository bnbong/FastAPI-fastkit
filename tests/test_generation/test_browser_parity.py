# --------------------------------------------------------------------------
# The web generator's zip equals ``fastkit init <its command line>``.
#
# For the cases of ``tests/fixtures/web_generator/cases.json`` marked
# ``"native": true``, ``browser.build`` (natively, not in Pyodide) is
# compared with the CLI run of the command line the page shows: file set,
# bytes (``.env`` SECRET_KEY values masked after a shape check), modes,
# zip hygiene and the next steps. The Pyodide side of the same comparison
# runs in CI (scripts/web_generator/compare_with_cli.py) for every case.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import io
import json
import os
import re
import stat
import tomllib
import zipfile
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List

import pytest
from click.testing import CliRunner

from fastapi_fastkit.cli import fastkit_cli
from fastapi_fastkit.commands import init as init_command
from fastapi_fastkit.generation import browser, seeded_secret_factory
from fastapi_fastkit.generation.guide import next_steps
from fastapi_fastkit.utils import platform
from fastapi_fastkit.utils.filemodes import is_executable_path
from tests.fs_names import skip_unless_encodable_name, unencodable_name_reason

CASES_FILE = (
    Path(__file__).resolve().parents[1] / "fixtures" / "web_generator" / "cases.json"
)
CASES: List[Dict[str, Any]] = json.loads(CASES_FILE.read_text(encoding="utf-8"))
NATIVE = [case for case in CASES if case.get("native")]

#: ``SECRET_KEY=`` lines (as backend/main.py writes them) and the value shape.
SECRET_LINE = re.compile(rb"^([ \t]*(?:export[ \t]+)?SECRET_KEY[ \t]*=)(.*)$", re.M)
SECRET_VALUE = re.compile(rb"[A-Za-z0-9_-]{43}")


def masked_env(content: bytes) -> bytes:
    """``.env`` with every SECRET_KEY value replaced, after checking its shape."""

    def mask(match: "re.Match[bytes]") -> bytes:
        assert SECRET_VALUE.fullmatch(match.group(2)), match.group(0)
        return match.group(1) + b"<masked>"

    masked, count = SECRET_LINE.subn(mask, content)
    assert count >= 1
    return masked


def regular_files(root: Path) -> Dict[str, Path]:
    """POSIX relpath -> path of every regular file under ``root``."""
    found: Dict[str, Path] = {}
    for current, _dirs, files in os.walk(root):
        for name in files:
            path = Path(current) / name
            if path.is_file() and not path.is_symlink():
                found[path.relative_to(root).as_posix()] = path
    return found


def run_cli(workspace: Path, argv: List[str]) -> Any:
    previous = os.getcwd()
    os.chdir(workspace)
    try:
        return CliRunner().invoke(fastkit_cli, argv)
    finally:
        os.chdir(previous)


def step_dicts(steps: Any) -> List[Dict[str, Any]]:
    return [
        {
            "id": step.id,
            "text": step.text,
            "commands": [
                {"text": command.text, "windows": command.windows}
                for command in step.commands
            ],
        }
        for step in steps
    ]


def test_cases_file_has_the_designed_cases() -> None:
    ids = [case["id"] for case in CASES]
    assert len(CASES) == 26
    assert len(set(ids)) == 26
    assert 9 <= len(NATIVE) <= 13
    for case in CASES:
        assert set(case) <= {"id", "form", "lang", "native", "covers"}
        assert browser.check_form(case["form"], case.get("lang", "en"))["ok"], case


def test_untouched_customise_gives_the_production_command() -> None:
    by_id = {case["id"]: case for case in CASES}
    plain = browser.check_form(by_id["05-production"]["form"])
    opened = browser.check_form(by_id["26-production-customise-untouched"]["form"])
    assert opened["command"] == plain["command"]
    assert "--feature" not in plain["command"]


@pytest.mark.parametrize(
    "encoding, skipped",
    [("utf-8", False), ("ascii", True), ("cp1252", False), ("cp949", True)],
)
def test_unencodable_project_names_are_skipped(
    encoding: str, skipped: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The CI encoding-guard job (C locale, PYTHONUTF8=0) uses ASCII file
    # names; macOS and Windows never do, so the encoding is patched here.
    assert "café_api" in {case["form"]["project_name"] for case in NATIVE}
    monkeypatch.setattr("sys.getfilesystemencoding", lambda: encoding)
    reason = unencodable_name_reason("café_api")
    assert (reason is not None) is skipped
    if skipped:
        assert reason is not None and repr(encoding) in reason
        with pytest.raises(pytest.skip.Exception, match="cannot be a file name"):
            skip_unless_encodable_name("café_api")
    else:
        skip_unless_encodable_name("café_api")
    assert unencodable_name_reason("hello_app") is None


@pytest.mark.parametrize("case", NATIVE, ids=[case["id"] for case in NATIVE])
def test_web_zip_equals_cli_project(
    case: Dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    form, lang = case["form"], case.get("lang", "en")
    name = form["project_name"]
    # Both sides write a directory named after the project.
    skip_unless_encodable_name(name)
    check = browser.check_form(form, lang)
    assert check["ok"], check
    archive, meta = browser.build(
        form,
        lang,
        secret_factory=seeded_secret_factory(case["id"]),
        work_dir=str(tmp_path),
    )
    assert os.listdir(tmp_path) == []

    # The CLI side: the page's own command line; git identity is empty
    # (tests/conftest.py), so omitted identity flags stay empty there too.
    reported: List[Any] = []
    monkeypatch.setattr(init_command, "report_next_steps", reported.append)
    workspace = tmp_path / "cli"
    workspace.mkdir()
    result = run_cli(workspace, check["command"])
    assert result.exit_code == 0, result.output
    assert sorted(os.listdir(workspace)) == [name]
    cli_files = regular_files(workspace / name)

    # 6. zip hygiene
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        infos = zipped.infolist()
        names = [info.filename for info in infos]
        assert names == sorted(names)
        assert len(set(names)) == len(names)
        for info in infos:
            assert info.filename.startswith(f"{name}/")
            assert "\\" not in info.filename and ".." not in info.filename.split("/")
            assert not info.filename.startswith("/")
            assert info.compress_type == zipfile.ZIP_DEFLATED
            assert info.create_system == 3
        contents = {
            info.filename[len(name) + 1 :]: (
                zipped.read(info),
                info.external_attr >> 16,
            )
            for info in infos
        }

    # 1. layout
    assert set(contents) == set(cli_files)
    assert meta["files"] == sorted(cli_files)
    assert meta["filename"] == f"{name}.zip" and meta["root"] == name

    # 2. bytes (.env masked) and 3. modes
    for relpath, path in cli_files.items():
        web_bytes, web_mode = contents[relpath]
        cli_bytes = path.read_bytes()
        if relpath == ".env":
            web_bytes, cli_bytes = masked_env(web_bytes), masked_env(cli_bytes)
        assert web_bytes == cli_bytes, relpath
        assert stat.S_ISREG(web_mode), relpath
        expected = 0o755 if is_executable_path(relpath) else 0o644
        assert stat.S_IMODE(web_mode) == expected, relpath
        if not platform.is_windows():
            cli_executable = bool(path.stat().st_mode & stat.S_IXUSR)
            assert cli_executable == (expected == 0o755), relpath

    # 5. identity: the CLI wrote what the command line says (equal bytes
    # above make the zip say the same)
    project = tomllib.loads(
        (workspace / name / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]
    customised = bool(form.get("customise"))
    author = form.get("author", "").strip() if customised else ""
    email = form.get("author_email", "").strip() if customised else ""
    if author or email:
        assert project["authors"] == [{"name": author, "email": email}]
    else:
        assert "authors" not in project
    description = form.get("description", "").strip() if customised else ""
    if description:
        assert description in project["description"]

    # 7. next steps (English) equal the CLI run's "no venv" steps
    assert len(reported) == 1
    scaffolded = reported[0]
    environment = replace(scaffolded.environment, windows=False)
    expected_steps = step_dicts(next_steps(scaffolded.generation.facts, environment))
    if lang == "en":
        assert meta["next_steps"] == expected_steps
    else:
        assert [step["id"] for step in meta["next_steps"]] == [
            step["id"] for step in expected_steps
        ]
