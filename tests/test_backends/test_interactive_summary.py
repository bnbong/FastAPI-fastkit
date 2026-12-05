# --------------------------------------------------------------------------
# Test cases for backend/interactive/summary.py
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.interactive import summary
from fastapi_fastkit.backend.interactive.summary import (
    TEMPLATE_MODE_FEATURES,
    ProjectSummary,
    author_text,
    environment_text,
    features_text,
    render_project_summary,
    summary_rows,
)
from fastapi_fastkit.catalog import load_catalog

BASE = dict(
    project_name="api",
    template="fastapi-domain-starter",
    location="/work/api",
    package_manager="uv",
)


def test_level_path_rows() -> None:
    level = load_catalog().level("production")
    rows = summary_rows(
        ProjectSummary(
            **BASE,
            level=level,
            database="PostgreSQL",
            features={"authentication": "JWT", "tooling": ("ruff",)},
            extra_packages=("httpx", "rich"),
        )
    )

    assert rows == [
        ("Project name", "api"),
        ("Level", f"production: {level.description}"),
        ("Template", "fastapi-domain-starter"),
        ("Database", "PostgreSQL"),
        ("Features", "Authentication: JWT; Developer tooling: ruff"),
        ("Extra packages", "httpx, rich"),
        ("Author", "(not set)"),
        ("Package manager", "uv"),
        ("Location", "/work/api"),
        ("Environment", ".venv with dependencies installed"),
    ]


def test_template_path_rows() -> None:
    rows = dict(
        summary_rows(
            ProjectSummary(
                **dict(BASE, template="fastapi-sqlmodel"),
                template_description="FastAPI SQLModel",
                dependencies=("fastapi", "sqlmodel"),
                package_manager_note="uv is not installed",
            )
        )
    )

    assert rows["Template"] == "fastapi-sqlmodel (FastAPI SQLModel)"
    assert rows["Dependencies"] == "fastapi, sqlmodel"
    assert "Features" not in rows
    assert rows["Package manager"] == "uv (uv is not installed)"
    assert "Level" not in rows and "Database" not in rows


def test_level_in_template_mode_shows_the_features_row() -> None:
    rows = dict(
        summary_rows(ProjectSummary(**BASE, level=load_catalog().level("hello")))
    )

    assert rows["Features"] == TEMPLATE_MODE_FEATURES


def test_features_text_order_and_values() -> None:
    text = features_text(
        {
            "database": "SQLite",
            "deployment": ("Docker", "docker-compose"),
            "logging": "None",
            "utilities": (),
            "testing": "Coverage",
            "tooling": ("None",),
        }
    )

    assert text == "Testing: Coverage; Deployment: Docker, docker-compose"
    assert features_text(None) == TEMPLATE_MODE_FEATURES
    assert features_text({}) == ""


@pytest.mark.parametrize(
    "author,email,from_git,expected",
    [
        ("Jane", "j@example.com", False, "Jane <j@example.com>"),
        ("Jane", "", False, "Jane"),
        ("", "j@example.com", False, "<j@example.com>"),
        ("", "", True, "(not set)"),
        ("Jane", "", True, "Jane (from git config)"),
    ],
)
def test_author_text(author: str, email: str, from_git: bool, expected: str) -> None:
    assert author_text(author, email, from_git) == expected


def test_environment_text() -> None:
    assert environment_text(True, True) == ".venv with dependencies installed"
    assert environment_text(True, False) == (
        ".venv without dependencies (--no-install)"
    )
    assert environment_text(False, False) == "none (--no-venv)"


def test_render_prints_notes_below_the_table() -> None:
    with patch.object(summary, "console") as console:
        render_project_summary(ProjectSummary(**BASE, notes=("Redis is shared.",)))

    printed = [c.args[0] for c in console.print.call_args_list if c.args]
    # A Text, so a note's brackets (``redis[hiredis]``) print as they are.
    assert str(printed[-1]) == "Note: Redis is shared."
    assert printed[-1].style == "dim"
    table = printed[-2]
    assert table.title == "Project summary"
    assert [column.header for column in table.columns] == ["Setting", "Value"]
