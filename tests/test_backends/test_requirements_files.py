# --------------------------------------------------------------------------
# requirements.txt (runtime) and requirements-dev.txt (-r requirements.txt
# plus the development tools) written by write_requirements_files.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
from pathlib import Path
from unittest.mock import patch

import pytest

from fastapi_fastkit.backend.package_managers.requirements import (
    REQUIREMENTS_DEV_FILE,
    REQUIREMENTS_FILE,
    write_requirements_files,
)
from fastapi_fastkit.core.exceptions import BackendExceptions


def _read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def test_writes_both_files_with_one_requirement_per_line(tmp_path: Path) -> None:
    written = write_requirements_files(
        tmp_path,
        ["fastapi>=0.141.1", "uvicorn[standard]>=0.52.4"],
        ["pytest>=9.1.1", "ruff"],
    )

    assert written == ["requirements.txt", "requirements-dev.txt"]
    assert written == [REQUIREMENTS_FILE, REQUIREMENTS_DEV_FILE]
    assert _read_bytes(tmp_path / "requirements.txt") == (
        b"fastapi>=0.141.1\nuvicorn[standard]>=0.52.4\n"
    )
    assert _read_bytes(tmp_path / "requirements-dev.txt") == (
        b"-r requirements.txt\npytest>=9.1.1\nruff\n"
    )


def test_empty_dev_list_writes_only_the_include_line(tmp_path: Path) -> None:
    write_requirements_files(str(tmp_path), ["fastapi"], [])

    assert _read_bytes(tmp_path / "requirements-dev.txt") == b"-r requirements.txt\n"


def test_empty_runtime_list_writes_an_empty_file(tmp_path: Path) -> None:
    write_requirements_files(tmp_path, [], ["pytest"])

    assert _read_bytes(tmp_path / "requirements.txt") == b""


def test_existing_files_are_replaced_with_lf_endings(tmp_path: Path) -> None:
    (tmp_path / "requirements.txt").write_bytes(b"old\r\nstale\r\n")
    (tmp_path / "requirements-dev.txt").write_bytes(b"old-dev\r\n")

    write_requirements_files(tmp_path, ["fastapi"], ["pytest"])

    assert _read_bytes(tmp_path / "requirements.txt") == b"fastapi\n"
    assert _read_bytes(tmp_path / "requirements-dev.txt") == (
        b"-r requirements.txt\npytest\n"
    )


def test_non_ascii_requirement_is_written_as_utf8(tmp_path: Path) -> None:
    write_requirements_files(tmp_path, ["fastapi"], ["pytest  # tests ✓"])

    assert (tmp_path / "requirements-dev.txt").read_text(encoding="utf-8") == (
        "-r requirements.txt\npytest  # tests ✓\n"
    )


def test_write_failure_raises_backend_exception(tmp_path: Path) -> None:
    with patch(
        "fastapi_fastkit.backend.package_managers.requirements.write_generated_text",
        side_effect=OSError("disk full"),
    ):
        with pytest.raises(BackendExceptions, match="requirements.txt: disk full"):
            write_requirements_files(tmp_path, ["fastapi"], ["pytest"])


def test_missing_project_directory_raises_backend_exception(tmp_path: Path) -> None:
    with pytest.raises(BackendExceptions, match="Failed to generate requirements"):
        write_requirements_files(tmp_path / "missing", ["fastapi"], [])
