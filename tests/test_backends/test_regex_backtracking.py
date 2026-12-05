# --------------------------------------------------------------------------
# Regular expressions that read files fastkit did not write (the checked
# project's requirements.txt, pyproject.toml and .env.example) must not
# backtrack on a crafted line: a pattern with two ways to place the same
# whitespace fails exponentially (or polynomially) instead of linearly.
#
# Each timing test measures the match in a child process, so a regression
# fails at the child's timeout instead of hanging the test session.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import subprocess
import sys
from pathlib import Path
from typing import Optional, Tuple

import pytest

from fastapi_fastkit.backend.doctor.checks_files import (
    _SIMPLE_REQUIREMENT,
    SqlalchemyAsyncioCheck,
    python_floor,
)
from fastapi_fastkit.backend.doctor.model import FixRefused
from fastapi_fastkit.backend.doctor.runner import redact
from fastapi_fastkit.backend.package_managers.poetry_manager import (
    _DIRECT_REFERENCE,
)
from fastapi_fastkit.backend.package_managers.pyproject import split_toml_tables
from fastapi_fastkit.backend.project_builder.config_generator import (
    _env_block_variables,
    _env_example_declares,
)
from tests.test_backends.doctor_helpers import context, make_project

#: Generous bound for one match on an adversarial line of a few thousand
#: characters; the fixed patterns take a few milliseconds.
MATCH_SECONDS = 1.0

#: How long the child may run before the pattern counts as backtracking.
CHILD_TIMEOUT = 60

REPEATS = 5000


def seconds_in_child(setup: str, call: str) -> float:
    """Time ``call`` (after ``setup``) in a fresh interpreter."""
    code = (
        f"import time\n{setup}\n"
        f"start = time.perf_counter()\n{call}\n"
        "print(time.perf_counter() - start)\n"
    )
    try:
        completed = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=CHILD_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(f"no result after {CHILD_TIMEOUT} s: the pattern backtracks")
    assert completed.returncode == 0, completed.stderr
    return float(completed.stdout.strip().splitlines()[-1])


# ----------------------------------------------------------------------
# requirements.txt lines the sqlalchemy fix may rewrite
# ----------------------------------------------------------------------

REQUIREMENT_SETUP = (
    "from fastapi_fastkit.backend.doctor.checks_files import _SIMPLE_REQUIREMENT"
)


@pytest.mark.parametrize(
    "line",
    [
        "sqlalchemy",
        "SQLAlchemy",
        "sqlalchemy[postgresql]",
        "sqlalchemy [postgresql, mypy]",
        "sqlalchemy~=2.0",
        "sqlalchemy===2.0.30",
        "sqlalchemy==2.0.*",
        "sqlalchemy!=2.0.1",
        "sqlalchemy<=3",
        "sqlalchemy>=2",
        "sqlalchemy<3",
        "sqlalchemy>2",
        "sqlalchemy>=1!2.0",
        "sqlalchemy>=2.0,<3",
        "sqlalchemy>=2.0,!=2.0.1,<3",
        "sqlalchemy >= 2.0 , < 3",
        "sqlalchemy>=2.0, <3",
        "sqlalchemy[postgresql]>=2.0,<3",
        'sqlalchemy; python_version >= "3.12"',
        'SQLAlchemy>=2.0,<3 ; python_version >= "3.12"',
        "sqlalchemy[mypy]>=2;sys_platform=='linux'",
    ],
)
def test_plain_requirement_lines_match(line: str) -> None:
    assert _SIMPLE_REQUIREMENT.match(line)


@pytest.mark.parametrize(
    "line",
    [
        "",
        "--hash=sha256:aaaa",
        "sqlalchemy==2.0.30 --hash=sha256:aaaa",
        "-e .",
        "sqlalchemy @ https://example.com/sa.whl",
        "sqlalchemy @ git+https://example.com/sa.git@v2",
        "sqlalchemy>=2 \\",
        'sqlalchemy; python_version >= "3.12" \\',
        'sqlalchemy; python_version >= "3.12" @ x',
        "sqlalchemy>=",
        "sqlalchemy=>2",
        "sqlalchemy>=2,,<3",
        "sqlalchemy[asyncio",
    ],
)
def test_other_requirement_lines_do_not_match(line: str) -> None:
    assert not _SIMPLE_REQUIREMENT.match(line)


@pytest.mark.parametrize(
    "line",
    [
        # The input the CodeQL alert describes, failing at the end.
        f'"0<!" + " <!" * {REPEATS} + "\\\\"',
        f'"sqlalchemy<!" + " <!" * {REPEATS} + "@"',
        f'"sqlalchemy<" + "1!" * {REPEATS} + "@"',
        f'"sqlalchemy" + " " * {REPEATS} + "@"',
        f'"sqlalchemy<1" + " , <1" * {REPEATS} + " ,,"',
    ],
)
def test_crafted_requirement_lines_fail_in_linear_time(line: str) -> None:
    elapsed = seconds_in_child(
        f"{REQUIREMENT_SETUP}\nline = {line}",
        "assert _SIMPLE_REQUIREMENT.match(line) is None",
    )

    assert elapsed < MATCH_SECONDS


def test_long_plain_requirement_matches_in_linear_time() -> None:
    elapsed = seconds_in_child(
        f'{REQUIREMENT_SETUP}\nline = "sqlalchemy>=1" + ", <2" * {REPEATS}',
        "assert _SIMPLE_REQUIREMENT.match(line)",
    )

    assert elapsed < MATCH_SECONDS


def test_doctor_refuses_a_crafted_sqlalchemy_line_quickly(tmp_path: Path) -> None:
    line = "sqlalchemy<!" + " <!" * REPEATS + "@"
    elapsed = seconds_in_child(
        f"{REQUIREMENT_SETUP}\nline = {line!r}",
        "_SIMPLE_REQUIREMENT.match(line)",
    )
    assert elapsed < MATCH_SECONDS

    root = make_project(
        tmp_path / "p",
        {
            "src/db.py": "from sqlalchemy.ext.asyncio import create_async_engine\n",
            "requirements.txt": line + "\nfastapi\n",
        },
    )

    with pytest.raises(FixRefused, match="not a plain requirement"):
        SqlalchemyAsyncioCheck().plan_fix(context(root), [])


# ----------------------------------------------------------------------
# requires-python clauses
# ----------------------------------------------------------------------


def test_requires_python_with_long_blank_clause_is_linear() -> None:
    constraint = f'">=3.12," + " " * {REPEATS * 10} + "x"'
    elapsed = seconds_in_child(
        "from fastapi_fastkit.backend.doctor.checks_files import python_floor\n"
        f"constraint = {constraint}",
        "python_floor(constraint)",
    )

    assert elapsed < MATCH_SECONDS
    assert python_floor(">=3.12," + " " * 100 + "x") == (3, 12)


@pytest.mark.parametrize(
    "constraint,expected",
    [(" >= 3.11 ", (3, 11)), ("  3.12", (3, 12)), (">= 3.9, < 4", (3, 9))],
)
def test_requires_python_blanks_around_the_operator(
    constraint: str, expected: object
) -> None:
    assert python_floor(constraint) == expected


# ----------------------------------------------------------------------
# pyproject.toml header lines tomllib cannot parse on their own
# ----------------------------------------------------------------------


def test_broken_header_line_is_split_in_linear_time() -> None:
    content = f'"[" + " " * {REPEATS} + "\\n[tool.black]\\nx = 1\\n"'
    elapsed = seconds_in_child(
        "from fastapi_fastkit.backend.package_managers.pyproject import "
        f"split_toml_tables\ncontent = {content}",
        "split_toml_tables(content)",
    )

    assert elapsed < MATCH_SECONDS
    names = [
        name
        for name, _ in split_toml_tables("[" + " " * 50 + "\n[tool.black]\nx = 1\n")
    ]
    assert names == [None, "[", "tool.black"]


@pytest.mark.parametrize(
    "header,expected",
    [
        ("[tool.poetry]]", "tool.poetry"),
        ("[[ tool.x ]", "tool.x"),
        ("[ a b ]", "a b"),
        ("\t[\ttool . black\t]\t# note", "tool.black"),
        ("[tool.a]] # c", "tool.a"),
    ],
)
def test_unparsable_header_names(header: str, expected: str) -> None:
    names = [name for name, _ in split_toml_tables(f"x = 1\n{header}\ny = 2\n")]

    assert names == [None, expected]


# ----------------------------------------------------------------------
# .env.example assignments
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "content,expected",
    [
        ("FOO=1\n", True),
        ("  # FOO=\n", True),
        ("#export FOO =x\n", True),
        ("# \texport\tFOO=\n", True),
        ("BAR=1\nFOO=2\n", True),
        ("FOOBAR=1\n", False),
        ("## FOO=1\n", False),
        ("# note about FOO=1\n", False),
    ],
)
def test_env_example_declares(content: str, expected: bool) -> None:
    assert _env_example_declares(content, "FOO") is expected


def test_env_example_declares_is_linear_on_a_blank_line() -> None:
    content = f'" " * {REPEATS * 10} + "#" + " " * {REPEATS * 10} + "x\\n"'
    elapsed = seconds_in_child(
        "from fastapi_fastkit.backend.project_builder.config_generator import "
        f"_env_example_declares\ncontent = {content}",
        "assert not _env_example_declares(content, 'FOO')",
    )

    assert elapsed < MATCH_SECONDS


def test_env_block_variables() -> None:
    lines = ["# FOO=1", "export BAR=2", "  #  BAZ_1 = 3", "lower=1", "##QUX=1"]

    assert _env_block_variables("MAIN", lines) == ["MAIN", "FOO", "BAR", "BAZ_1"]


# ----------------------------------------------------------------------
# PEP 508 direct references rendered for Poetry
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "requirement,expected",
    [
        ("pkg @ https://h/p.whl", ("pkg", None, "https://h/p.whl", None)),
        ("pkg@https://h/p.whl", ("pkg", None, "https://h/p.whl", None)),
        ("  pkg [a, b] @ git+https://h/r.git@v1  ", ("pkg", "a, b", None, None)),
        (
            "pkg[x]@file:///w/p ; python_version < '3.13'  ",
            ("pkg", "x", "file:///w/p", "python_version < '3.13'"),
        ),
        ("pkg @ u;m", ("pkg", None, "u;m", None)),
        ("pkg", None),
        ("pkg @ ", None),
        ("pkg @ u v", None),
    ],
)
def test_direct_reference_groups(
    requirement: str,
    expected: Optional[Tuple[str, Optional[str], Optional[str], Optional[str]]],
) -> None:
    match = _DIRECT_REFERENCE.match(requirement)

    if expected is None:
        assert match is None
        return
    assert match is not None
    name, extras, url, marker = expected
    assert match.group("name") == name
    assert match.group("extras") == extras
    if url is not None:
        assert match.group("url") == url
    assert match.group("marker") == marker


@pytest.mark.parametrize(
    "requirement",
    [
        f'"pkg" + " " * {REPEATS * 10} + "x"',
        f'"pkg @ u" + " " * {REPEATS * 10} + "x"',
        f'"pkg @ u ;" + " " * {REPEATS * 10} + "\\n"',
    ],
)
def test_crafted_direct_reference_fails_in_linear_time(requirement: str) -> None:
    elapsed = seconds_in_child(
        "from fastapi_fastkit.backend.package_managers.poetry_manager import "
        f"_DIRECT_REFERENCE\nrequirement = {requirement}",
        "assert _DIRECT_REFERENCE.match(requirement) is None",
    )

    assert elapsed < MATCH_SECONDS


# ----------------------------------------------------------------------
# URL credentials in doctor diffs
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1http://u:p@host/x", "1http://***@host/x"),
        ("+.-9s3+x://u:p@h", "+.-9s3+x://***@h"),
        ("a1http://u:p@host", "a1http://***@host"),
        ("x 'postgres://u:p@db/x'", "x 'postgres://***@db/x'"),
        ("1+2 http://plain/x", "1+2 http://plain/x"),
        ("a" * 50 + " ftp://u@h", "a" * 50 + " ftp://***@h"),
    ],
)
def test_redact_keeps_what_precedes_the_scheme(text: str, expected: str) -> None:
    assert redact(text) == expected


@pytest.mark.parametrize(
    "line",
    [
        '"a" * 200_000',
        '"a1" * 100_000',
        '"1http://u:p@h/" + "a" * 200_000',
        '("x" * 99 + " ") * 2_000',
    ],
)
def test_redact_scans_a_200_kb_line_in_linear_time(line: str) -> None:
    elapsed = seconds_in_child(
        f"from fastapi_fastkit.backend.doctor.runner import redact\nline = {line}",
        "redact(line)",
    )

    assert elapsed < MATCH_SECONDS
