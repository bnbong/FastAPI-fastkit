# --------------------------------------------------------------------------
# Testcases of the local .env generation.
#
# Templates ship only ``.env.example``; generation derives the git-ignored
# ``.env`` from it with a unique SECRET_KEY.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.main import (
    create_local_env_file,
    render_local_env,
)
from fastapi_fastkit.backend.scaffolder import ProjectScaffolder, ScaffoldOptions
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.core.settings import FastkitConfig, settings
from fastapi_fastkit.utils.logging import debug_log, setup_logging

EXAMPLE = "ENVIRONMENT=development\nSECRET_KEY=changethis\nDEBUG=false\n"


def _secret_key(content: str) -> str:
    match = re.search(r"^SECRET_KEY=(.*)$", content, re.M)
    assert match, content
    return match.group(1)


def _reads_configuration(template_root: Path) -> bool:
    """Whether a template's code declares settings or reads the environment."""
    for source in template_root.rglob("*.py-tpl"):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and any(
                ast.unparse(base).endswith("BaseSettings") for base in node.bases
            ):
                return True
            if isinstance(node, ast.Call) and ast.unparse(node.func) in (
                "os.getenv",
                "os.environ.get",
            ):
                return True
    return False


def _write_example(project: Path, content: str) -> None:
    (project / ".env.example").write_bytes(content.encode("utf-8"))


class TestRenderLocalEnv:
    def test_secret_key_value_is_replaced_with_a_random_key(self) -> None:
        # when
        rendered = render_local_env(EXAMPLE)

        # then
        key = _secret_key(rendered)
        assert key != "changethis"
        assert len(key) >= 32
        assert "ENVIRONMENT=development\n" in rendered
        assert "DEBUG=false\n" in rendered

    def test_each_render_gets_a_different_key(self) -> None:
        keys = {_secret_key(render_local_env(EXAMPLE)) for _ in range(5)}
        assert len(keys) == 5

    def test_commented_secret_key_is_left_alone(self) -> None:
        # given
        content = "# SECRET_KEY=changethis\nOTHER=1\n"

        # when / then
        assert render_local_env(content) == content

    def test_export_prefixed_and_spaced_assignments_are_replaced(self) -> None:
        # given
        content = "export SECRET_KEY=changethis\n  SECRET_KEY = old\n"

        # when
        rendered = render_local_env(content)

        # then
        assert "changethis" not in rendered
        assert "old" not in rendered
        assert rendered.startswith("export SECRET_KEY=")
        assert "\n  SECRET_KEY =" in rendered

    def test_similar_variable_names_are_not_touched(self) -> None:
        # given
        content = "JWT_SECRET_KEY=keep\nSECRET_KEY_FILE=keep\n"

        # when / then
        assert render_local_env(content) == content

    def test_crlf_input_is_normalised(self) -> None:
        rendered = render_local_env("A=1\r\nSECRET_KEY=x\r\nB=2\rC=3\r\n")
        assert "\r" not in rendered
        assert rendered.startswith("A=1\nSECRET_KEY=")
        assert rendered.endswith("\nB=2\nC=3\n")


class TestCreateLocalEnvFile:
    def test_creates_env_with_unique_key_and_keeps_example(
        self, tmp_path: Path
    ) -> None:
        # given
        _write_example(tmp_path, EXAMPLE)

        # when
        written = create_local_env_file(str(tmp_path))

        # then
        env = tmp_path / ".env"
        assert written == str(env)
        assert (tmp_path / ".env.example").read_text(encoding="utf-8") == EXAMPLE
        assert _secret_key(env.read_text(encoding="utf-8")) != "changethis"

    def test_two_projects_get_different_keys(self, tmp_path: Path) -> None:
        # given
        first, second = tmp_path / "a", tmp_path / "b"
        for project in (first, second):
            project.mkdir()
            _write_example(project, EXAMPLE)

        # when
        create_local_env_file(str(first))
        create_local_env_file(str(second))

        # then
        assert _secret_key((first / ".env").read_text()) != _secret_key(
            (second / ".env").read_text()
        )

    def test_existing_env_is_never_overwritten(self, tmp_path: Path) -> None:
        # given
        _write_example(tmp_path, EXAMPLE)
        (tmp_path / ".env").write_text("SECRET_KEY=mine\n", encoding="utf-8")

        # when
        written = create_local_env_file(str(tmp_path))

        # then
        assert written is None
        assert (tmp_path / ".env").read_text(encoding="utf-8") == "SECRET_KEY=mine\n"

    def test_no_example_means_no_env(self, tmp_path: Path) -> None:
        assert create_local_env_file(str(tmp_path)) is None
        assert not (tmp_path / ".env").exists()

    def test_example_without_secret_key_is_copied_verbatim(
        self, tmp_path: Path
    ) -> None:
        # given
        content = "DATABASE_URL=sqlite:///./app.db\n# comment\n"
        _write_example(tmp_path, content)

        # when
        create_local_env_file(str(tmp_path))

        # then
        assert (tmp_path / ".env").read_bytes() == content.encode("utf-8")

    def test_written_file_uses_lf_newlines(self, tmp_path: Path) -> None:
        # given: an example checked out with CRLF (Windows, autocrlf)
        _write_example(tmp_path, "A=1\r\nSECRET_KEY=changethis\r\nB=ü\r\n")

        # when
        create_local_env_file(str(tmp_path))

        # then
        raw = (tmp_path / ".env").read_bytes()
        assert b"\r" not in raw
        assert raw.startswith(b"A=1\nSECRET_KEY=")
        assert raw.endswith("\nB=ü\n".encode("utf-8"))
        # .env.example itself is not rewritten by this step
        assert (tmp_path / ".env.example").read_bytes().count(b"\r\n") == 3

    def test_generated_key_is_not_printed(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # given
        _write_example(tmp_path, EXAMPLE)

        # when
        create_local_env_file(str(tmp_path))

        # then
        key = _secret_key((tmp_path / ".env").read_text())
        captured = capsys.readouterr()
        assert key not in captured.out
        assert key not in captured.err

    def test_generated_key_is_not_written_to_the_debug_log(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # given: debug mode on, with the fastkit log file redirected into
        # tmp_path, and stdout/stderr tee'd into it like `fastkit --debug`
        project = tmp_path / "project"
        project.mkdir()
        _write_example(project, EXAMPLE)
        log_file = tmp_path / "logs" / "fastkit.log"
        monkeypatch.setattr(settings, "DEBUG_MODE", True)
        monkeypatch.setattr(settings, "LOG_FILE_PATH", str(log_file))
        logger = logging.getLogger("fastapi-fastkit")
        saved_handlers = list(logger.handlers)
        saved_level = logger.level
        saved_propagate = logger.propagate

        # when
        try:
            capture = setup_logging(settings)
            assert capture is not None
            with capture:
                create_local_env_file(str(project))
                debug_log("local env step finished", "info")
        finally:
            logger.handlers[:] = saved_handlers
            logger.setLevel(saved_level)
            logger.propagate = saved_propagate

        # then: the log did capture this run, but never the key
        key = _secret_key((project / ".env").read_text(encoding="utf-8"))
        log = log_file.read_text(encoding="utf-8")
        assert "local env step finished" in log
        assert "SECRET_KEY" in log  # the success message went through the tee
        assert key not in log

    def test_write_failure_is_raised(self, tmp_path: Path) -> None:
        # given
        _write_example(tmp_path, EXAMPLE)

        real_open = open

        def refuse_create(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
            if mode == "x":
                raise PermissionError("denied")
            return real_open(file, mode, *args, **kwargs)

        # when / then
        with patch("builtins.open", side_effect=refuse_create):
            with pytest.raises(BackendExceptions):
                create_local_env_file(str(tmp_path))
        assert not (tmp_path / ".env").exists()

    def test_undecodable_example_is_raised(self, tmp_path: Path) -> None:
        # given: a .env.example saved in a legacy code page
        (tmp_path / ".env.example").write_bytes(b"SECRET_KEY=caf\xe9\n")

        # when / then
        with pytest.raises(BackendExceptions, match=r"Failed to read \.env\.example"):
            create_local_env_file(str(tmp_path))
        assert not (tmp_path / ".env").exists()

    def test_env_appearing_after_the_check_is_kept(self, tmp_path: Path) -> None:
        # given: another process creates .env between the existence check and
        # the exclusive create
        _write_example(tmp_path, EXAMPLE)
        env = tmp_path / ".env"
        real_open = open

        def create_first(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
            if mode == "x":
                env.write_text("SECRET_KEY=theirs\n", encoding="utf-8")
            return real_open(file, mode, *args, **kwargs)

        # when
        with patch("builtins.open", side_effect=create_first):
            written = create_local_env_file(str(tmp_path))

        # then: the other process's file wins and is not overwritten
        assert written is None
        assert env.read_text(encoding="utf-8") == "SECRET_KEY=theirs\n"


# --------------------------------------------------------------------------
# Scaffolder integration
# --------------------------------------------------------------------------


def _settings(workspace: Path) -> FastkitConfig:
    settings = FastkitConfig()
    settings.USER_WORKSPACE = str(workspace)
    return settings


def _options(**overrides: Any) -> ScaffoldOptions:
    base: Dict[str, Any] = {
        "project_name": "env-test",
        "author": "bnbong",
        "author_email": "bbbong9@gmail.com",
        "description": "env testcase project",
        "package_manager": "pip",
        "template": "fastapi-default",
        "with_venv": False,
        "with_install": False,
    }
    base.update(overrides)
    return ScaffoldOptions(**base)


def _templates() -> List[str]:
    root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT)
    return sorted(
        d.name
        for d in root.iterdir()
        if d.is_dir() and d.name not in {"__pycache__", "modules"}
    )


class TestScaffolderLocalEnv:
    def test_run_generates_env_from_example(self, tmp_path: Path) -> None:
        # when
        result = ProjectScaffolder(_settings(tmp_path), _options()).run()

        # then
        project = Path(result.project_dir)
        example = (project / ".env.example").read_text(encoding="utf-8")
        env = (project / ".env").read_text(encoding="utf-8")
        assert _secret_key(example) == "changethis"
        assert _secret_key(env) != "changethis"

    def test_in_place_deploy_keeps_existing_env(self, tmp_path: Path) -> None:
        # given
        (tmp_path / ".env").write_text("SECRET_KEY=mine\n", encoding="utf-8")
        scaffolder = ProjectScaffolder(
            _settings(tmp_path),
            _options(create_project_folder=False, assume_yes=True),
        )

        # when
        assert ".env" not in scaffolder.existing_targets()
        scaffolder.run()

        # then
        assert (tmp_path / ".env").read_text(encoding="utf-8") == "SECRET_KEY=mine\n"
        assert (tmp_path / ".env.example").is_file()

    def test_dry_run_writes_nothing_but_lists_env(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # given
        scaffolder = ProjectScaffolder(_settings(tmp_path), _options(dry_run=True))

        # when
        result = scaffolder.run()

        # then
        assert result.dry_run is True
        assert list(tmp_path.iterdir()) == []
        planned = scaffolder._planned_files()
        assert ".env" in planned
        assert ".env.example" in planned

    def test_failure_after_env_creation_rolls_back_the_project(
        self, tmp_path: Path
    ) -> None:
        # given
        scaffolder = ProjectScaffolder(_settings(tmp_path), _options())

        # when
        with patch(
            "fastapi_fastkit.generation.pipeline.write_fastkit_metadata",
            side_effect=BackendExceptions("boom"),
        ):
            with pytest.raises(BackendExceptions):
                scaffolder.run()

        # then
        assert not (tmp_path / "env-test").exists()

    @pytest.mark.parametrize("template", _templates())
    def test_template_ships_example_not_env(self, template: str) -> None:
        root = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT) / template
        assert not (root / ".env-tpl").exists()
        assert not (root / ".env").exists()
        # Every template whose code reads settings documents them in an
        # example; one without settings (fastapi-hello) has nothing to list.
        assert (root / ".env.example-tpl").is_file() == _reads_configuration(root)


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
@pytest.mark.parametrize("template", _templates())
def test_generated_project_ignores_env_but_tracks_example(
    template: str, tmp_path: Path
) -> None:
    # given
    result = ProjectScaffolder(_settings(tmp_path), _options(template=template)).run()
    project = Path(result.project_dir)
    # A template without settings (fastapi-hello) gets neither file, but its
    # .gitignore still keeps a .env the user adds later out of git.
    ships_example = (project / ".env.example").is_file()
    assert (project / ".env").is_file() == ships_example

    # Isolate from the developer's global/system git config and excludes
    # file, which could ignore .env* on their own and mask the template.
    empty_excludes = tmp_path / "empty-excludes"
    empty_excludes.write_text("", encoding="utf-8")
    # An empty file rather than os.devnull: "nul" is not a path git for
    # Windows accepts everywhere.
    empty_config = tmp_path / "empty-gitconfig"
    empty_config.write_text("", encoding="utf-8")
    env = {
        **os.environ,
        "GIT_CONFIG_GLOBAL": str(empty_config),
        "GIT_CONFIG_NOSYSTEM": "1",
    }

    def git(*args: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run(
            ["git", "-c", f"core.excludesFile={empty_excludes}", *args],
            cwd=project,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    assert git("init", "-q").returncode == 0

    # when / then: .env and every per-environment variant are ignored,
    # including deployment files such as .env.production that hold real
    # secrets (not only the *.local ones)
    for name in (
        ".env",
        ".env.local",
        ".env.production",
        ".env.staging",
        ".env.development",
        ".env.production.local",
    ):
        assert git("check-ignore", "-q", name).returncode == 0, name
    # ...while the shareable example is not
    assert git("check-ignore", "-q", ".env.example").returncode == 1
    untracked = git("status", "--porcelain", "--untracked-files=all").stdout
    assert (".env.example" in untracked) == ships_example
    assert not re.search(r"^\?\? \.env$", untracked, re.M)

    # A real .env.production on disk stays untracked as well
    (project / ".env.production").write_text("SECRET_KEY=prod\n", encoding="utf-8")
    untracked = git("status", "--porcelain", "--untracked-files=all").stdout
    assert ".env.production" not in untracked
    assert (".env.example" in untracked) == ships_example
