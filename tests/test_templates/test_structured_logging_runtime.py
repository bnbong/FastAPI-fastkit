# --------------------------------------------------------------------------
# The structured logging module, run: access lines, request ids, errors.
#
# Needs FastAPI, pydantic-settings and httpx (the ``test-runtime`` group);
# skipped without them. The generated module runs in a child interpreter
# inside the generated project, so its ``src`` package never meets the
# test session's modules.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import importlib.util
import json
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any, Dict, List

import pytest

from fastapi_fastkit.generation import (
    GenerationSpec,
    ProjectInfo,
    generate,
    seeded_secret_factory,
)

pytestmark = pytest.mark.skipif(
    any(
        importlib.util.find_spec(name) is None
        for name in ("fastapi", "pydantic_settings", "httpx")
    ),
    reason="the generated module needs fastapi, pydantic-settings and httpx",
)

SCRIPT = textwrap.dedent("""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.logging_config import setup_logging

    app = FastAPI()


    @app.get("/ok")
    def ok() -> dict[str, str]:
        return {"status": "ok"}


    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("boom")


    setup_logging(app)
    client = TestClient(app)
    good = client.get("/ok?token=secret", headers={"X-Request-ID": "ada-1"})
    print("HEADER", good.headers["X-Request-ID"], flush=True)
    bad = client.get("/ok", headers={"X-Request-ID": "x" * 65})
    print("HEADER", bad.headers["X-Request-ID"], flush=True)
    try:
        client.get("/boom")
    except RuntimeError as exc:
        print("RAISED", exc, flush=True)
""")


@pytest.fixture(scope="module")
def output(tmp_path_factory: pytest.TempPathFactory) -> List[str]:
    project = tmp_path_factory.mktemp("logging") / "app"
    spec = GenerationSpec(
        ProjectInfo("app"),
        "fastapi-single-module",
        preset="single-module",
        # WARNING: the access lines are INFO and must still come out.
        features={"logging": "structured", "testing": "None"},
        dependency_files="generated",
    )
    generate(spec, project, secret_factory=seeded_secret_factory("logging"))
    env_file = project / ".env"
    env_file.write_text(
        env_file.read_text(encoding="utf-8") + "\nLOG_LEVEL=WARNING\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.splitlines()


def access_lines(lines: List[str]) -> List[Dict[str, Any]]:
    records = [json.loads(line) for line in lines if line.startswith("{")]
    return [record for record in records if record["logger"] == "app.access"]


def test_access_line_fields_without_the_query_string(output: List[str]) -> None:
    first = access_lines(output)[0]

    assert first["message"] == "GET /ok 200"
    assert first["request_id"] == "ada-1"
    assert (first["method"], first["path"], first["status_code"]) == ("GET", "/ok", 200)
    assert isinstance(first["duration_ms"], float)
    assert "secret" not in json.dumps(first)
    assert "color_message" not in json.dumps(first)
    assert "HEADER ada-1" in output


def test_an_invalid_client_id_is_replaced(output: List[str]) -> None:
    second = access_lines(output)[1]
    echoed = [line.split()[1] for line in output if line.startswith("HEADER")][1]

    assert second["request_id"] == echoed
    assert len(echoed) == 32 and "x" * 65 != echoed


def test_an_unhandled_exception_is_logged_as_500_and_raised(output: List[str]) -> None:
    third = access_lines(output)[2]

    assert (third["path"], third["status_code"]) == ("/boom", 500)
    assert "RAISED boom" in output
