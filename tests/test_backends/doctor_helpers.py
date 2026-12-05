# --------------------------------------------------------------------------
# Shared fixtures for the ``fastkit doctor`` tests: small projects built
# from inline files, including one shaped like a v1.5.1 project.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Optional, Union

import pytest

from fastapi_fastkit.backend.doctor import ProjectContext
from fastapi_fastkit.core.settings import FastkitConfig

FileContent = Union[str, bytes]

TEMPLATE_ROOT = FastkitConfig().FASTKIT_TEMPLATE_ROOT

#: ``[tool.fastapi-fastkit]`` of a ``fastapi-empty`` project (a 1.x template
#: removed in 2.0; doctor must keep working on such projects).
DEFAULT_METADATA = """
[tool.fastapi-fastkit]
managed = true
version = "2.0.0"
template = "fastapi-empty"
package_manager = "uv"
app_module = "src.main:app"
features = []
"""

CLEAN_PYPROJECT = """[project]
name = "demo"
version = "0.1.0"
description = "[FastAPI-fastkit templated] demo"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
]
""" + DEFAULT_METADATA

CLEAN_MAIN = """from fastapi import FastAPI

app = FastAPI()
"""

CLEAN_GITIGNORE = "__pycache__/\n.env\n.env.*\n!.env.example\n"

#: Files of a project that passes every check.
CLEAN_FILES: Dict[str, FileContent] = {
    "pyproject.toml": CLEAN_PYPROJECT,
    "src/__init__.py": "",
    "src/main.py": CLEAN_MAIN,
    ".gitignore": CLEAN_GITIGNORE,
    ".gitattributes": "* text=auto\n*.sh text eol=lf\n",
    ".env": "SECRET_KEY=Zm9vYmFyYmF6cXV4cXV1eGNvcmdlZ3JhdWx0Z2FycGx5\n",
    ".env.example": "SECRET_KEY=changethis\n",
}

#: A v1.5.1-style ``fastkit init`` project (PostgreSQL, Prometheus, CORS,
#: Session auth, pre-commit), shaped like what that release generated.
V151_FILES: Dict[str, FileContent] = {
    "pyproject.toml": """[project]
name = "legacy"
version = "0.1.0"
description = "[FastAPI-fastkit templated] legacy app"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "sqlalchemy>=2.0",
    "prometheus-fastapi-instrumentator>=7.0",
]

[tool.fastapi-fastkit]
managed = true
version = "1.5.1"
template = "fastapi-empty"
preset = "minimal"
package_manager = "uv"
app_module = "src.main:app"
features = ["database:PostgreSQL", "authentication:Session-based", "monitoring:Prometheus"]
""",
    "requirements.txt": "fastapi>=0.115\nsqlalchemy>=2.0\n",
    ".env": "SECRET_KEY=changethis\nENVIRONMENT=development\nPOSTGRES_PASSWORD=hunter2hunter2\n",
    ".gitignore": "__pycache__/\n*.pyc\nenv\nvenv\n",
    ".pre-commit-config.yaml": (
        "# pre-commit configuration\n"
        "default_language_version:\n"
        "  python: python3.12\n"
        "\n"
        "repos:\n"
        "  - repo: https://github.com/astral-sh/ruff-pre-commit\n"
        "    rev: v0.9.6\n"
        "    hooks:\n"
        "      - id: ruff\n"
    ),
    "scripts/run-server.sh": b"#!/usr/bin/env bash\r\nuvicorn src.main:app\r\n",
    "src/__init__.py": "",
    "src/main.py": """from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.middleware.sessions import SessionMiddleware

from src.auth.session import SESSION_SECRET_KEY


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Initialize Prometheus metrics
    Instrumentator().instrument(app).expose(app)
    yield


app = FastAPI(lifespan=lifespan)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET_KEY)
""",
    "src/auth/__init__.py": "",
    "src/auth/session.py": """import os

SESSION_SECRET_KEY = os.getenv("SESSION_SECRET_KEY", "change-me-in-production")
""",
    "src/db/session.py": """from sqlalchemy.ext.asyncio import create_async_engine

engine = create_async_engine("postgresql+asyncpg://localhost/app")
""",
}


def write_files(root: Path, files: Dict[str, FileContent]) -> None:
    """Write ``files`` (relative path -> text or exact bytes) under ``root``.

    Text is written with LF line endings on every OS.
    """
    for relative, content in files.items():
        path = root.joinpath(*relative.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_bytes(content.encode("utf-8"))


def make_project(
    root: Path,
    files: Optional[Dict[str, FileContent]] = None,
    base: Optional[Dict[str, FileContent]] = None,
    remove: tuple = (),
) -> Path:
    """Create a project from ``base`` (clean by default) plus ``files``."""
    merged = dict(CLEAN_FILES if base is None else base)
    merged.update(files or {})
    for relative in remove:
        merged.pop(relative, None)
    root.mkdir(parents=True, exist_ok=True)
    write_files(root, merged)
    return root


def context(root: Path) -> ProjectContext:
    return ProjectContext.load(str(root), template_root=TEMPLATE_ROOT)


def git_env() -> Dict[str, str]:
    """Environment that keeps the user's git configuration out of tests."""
    env = dict(os.environ)
    env.update(
        {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
    )
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(name, None)
    return env


requires_git = pytest.mark.skipif(shutil.which("git") is None, reason="git missing")


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "core.autocrlf=false", *args],
        cwd=str(root),
        env=git_env(),
        check=True,
        capture_output=True,
    )


def git_init_and_commit(root: Path, *paths: str) -> None:
    """``git init`` and commit ``paths`` (``-f`` so ignored files go in too)."""
    git(root, "init", "-q")
    git(root, "add", "-f", "--", *paths)
    git(root, "commit", "-q", "-m", "init")


def read_bytes(root: Path, relative: str) -> bytes:
    return root.joinpath(*relative.split("/")).read_bytes()
