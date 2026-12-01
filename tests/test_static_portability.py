# --------------------------------------------------------------------------
# Static portability guard over the fastapi_fastkit package.
#
# Text I/O that leans on platform defaults breaks on Windows: the locale
# codec (cp1252, cp949, ...) decodes files and child-process output, and
# text-mode writes translate "\n" to "\r\n". This AST scan fails when a call
# site relies on either default:
#
# - text-mode ``open()`` / ``Path.open()`` / ``read_text()`` without
#   ``encoding=``
# - text-mode writes (``"w"``, ``"x"``, ``"+"`` and ``write_text()``) without
#   ``newline=``; append-mode log files only need ``encoding=``
# - ``text=True`` / ``universal_newlines=True`` (in a call or in a kwargs dict
#   literal) without ``encoding=``
#
# Generated template payloads (``fastapi_project_template``) are not fastkit
# code and are excluded.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import ast
from pathlib import Path
from typing import Iterator, List, Optional, Set, Tuple

import pytest

import fastapi_fastkit

PACKAGE_ROOT = Path(fastapi_fastkit.__file__).parent
EXCLUDED_DIRS = {"fastapi_project_template", "__pycache__"}

#: Call sites that are deliberately exempt, as ``(package-relative path,
#: substring of the offending source line)``. Every entry needs a reason.
ALLOWLIST: Set[Tuple[str, str]] = set()

#: Receivers whose ``.open()`` is not a text-file open.
_NON_FILE_OPEN_RECEIVERS = {"os", "webbrowser", "tarfile", "zipfile", "gzip", "bz2"}

#: Callables whose ``.open()`` takes the file as the first argument, so the
#: mode is the second positional argument.
_FILE_FIRST_OPEN_RECEIVERS = {"io", "codecs"}


def _keyword(call: ast.Call, name: str) -> Optional[ast.keyword]:
    return next((kw for kw in call.keywords if kw.arg == name), None)


def _has_kwargs_unpack(call: ast.Call) -> bool:
    return any(kw.arg is None for kw in call.keywords)


def _is_true(node: Optional[ast.expr]) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


def _open_mode(call: ast.Call, mode_index: int) -> Optional[ast.expr]:
    keyword = _keyword(call, "mode")
    if keyword is not None:
        return keyword.value
    if len(call.args) > mode_index:
        return call.args[mode_index]
    return None


def _check_open(call: ast.Call, mode_index: int) -> List[str]:
    """Problems of an ``open``-like call whose mode sits at ``mode_index``."""
    if _has_kwargs_unpack(call):
        return []

    mode_node = _open_mode(call, mode_index)
    if mode_node is None:
        mode: Optional[str] = "r"
    elif isinstance(mode_node, ast.Constant) and isinstance(mode_node.value, str):
        mode = mode_node.value
    else:
        mode = None  # computed mode: treat as text, demand an encoding

    if mode is not None and "b" in mode:
        return []

    problems = []
    # encoding is the 4th parameter of open() (index 3), 3rd of Path.open().
    encoding_index = mode_index + 2
    if _keyword(call, "encoding") is None and len(call.args) <= encoding_index:
        problems.append("text-mode open() without encoding=")
    if mode is not None and any(flag in mode for flag in "wx+"):
        if _keyword(call, "newline") is None:
            problems.append(f"text-mode write open(mode={mode!r}) without newline=")
    return problems


def _check_call(call: ast.Call) -> List[str]:
    func = call.func
    problems: List[str] = []

    if isinstance(func, ast.Name) and func.id == "open":
        problems += _check_open(call, mode_index=1)
    elif isinstance(func, ast.Attribute) and func.attr == "open":
        receiver = func.value
        receiver_name = receiver.id if isinstance(receiver, ast.Name) else None
        if receiver_name in _FILE_FIRST_OPEN_RECEIVERS:
            problems += _check_open(call, mode_index=1)
        elif receiver_name not in _NON_FILE_OPEN_RECEIVERS:
            problems += _check_open(call, mode_index=0)
    elif isinstance(func, ast.Attribute) and func.attr == "read_text":
        if not call.args and _keyword(call, "encoding") is None:
            problems.append("read_text() without encoding=")
    elif isinstance(func, ast.Attribute) and func.attr == "write_text":
        if len(call.args) < 2 and _keyword(call, "encoding") is None:
            problems.append("write_text() without encoding=")
        if len(call.args) < 4 and _keyword(call, "newline") is None:
            problems.append("write_text() without newline=")

    text_mode = _keyword(call, "text") or _keyword(call, "universal_newlines")
    if (
        text_mode is not None
        and _is_true(text_mode.value)
        and _keyword(call, "encoding") is None
        and not _has_kwargs_unpack(call)
    ):
        problems.append("text=True without encoding=")

    return problems


def _check_dict(node: ast.Dict) -> List[str]:
    """``{"text": True, ...}`` kwargs dicts built for subprocess calls."""
    keys = {
        key.value: value
        for key, value in zip(node.keys, node.values)
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }
    text_mode = keys.get("text") or keys.get("universal_newlines")
    if _is_true(text_mode) and "encoding" not in keys:
        return ["kwargs dict with text=True but no 'encoding'"]
    return []


def scan_source(source: str, filename: str = "<string>") -> List[Tuple[int, str]]:
    """Return ``(line, problem)`` pairs for one module's source."""
    tree = ast.parse(source, filename=filename)
    found: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            found += [(node.lineno, problem) for problem in _check_call(node)]
        elif isinstance(node, ast.Dict):
            found += [(node.lineno, problem) for problem in _check_dict(node)]
    return sorted(found)


def _package_modules() -> Iterator[Path]:
    for path in sorted(PACKAGE_ROOT.rglob("*.py")):
        if EXCLUDED_DIRS.intersection(path.relative_to(PACKAGE_ROOT).parts):
            continue
        yield path


def _violations() -> List[str]:
    violations = []
    for path in _package_modules():
        relative = path.relative_to(PACKAGE_ROOT).as_posix()
        source = path.read_text(encoding="utf-8")
        lines = source.splitlines()
        for lineno, problem in scan_source(source, str(path)):
            line = lines[lineno - 1].strip()
            if any(rel == relative and snippet in line for rel, snippet in ALLOWLIST):
                continue
            violations.append(f"{relative}:{lineno}: {problem}: {line}")
    return violations


def test_package_text_io_is_portable() -> None:
    violations = _violations()
    assert violations == [], "Platform-default text I/O:\n" + "\n".join(violations)


def test_package_modules_are_scanned() -> None:
    relatives = {p.relative_to(PACKAGE_ROOT).as_posix() for p in _package_modules()}
    assert "backend/main.py" in relatives
    assert "utils/config_file.py" in relatives
    assert not any(r.startswith("fastapi_project_template/") for r in relatives)


@pytest.mark.parametrize(
    "snippet",
    [
        'open(p, "r")',
        "open(p)",
        'open(p, "w", encoding="utf-8")',
        'open(p, mode="x", encoding="utf-8")',
        'open(p, "r+", encoding="utf-8")',
        "open(p, mode)",
        'path.open("w", encoding="utf-8")',
        "path.open()",
        'io.open(p, "w")',
        "path.read_text()",
        'path.write_text("x")',
        'path.write_text("x", encoding="utf-8")',
        'subprocess.run(["x"], text=True)',
        'subprocess.Popen(["x"], universal_newlines=True)',
        'kwargs = {"text": True, "capture_output": True}',
    ],
)
def test_scanner_flags_platform_defaults(snippet: str) -> None:
    assert scan_source(snippet) != [], snippet


@pytest.mark.parametrize(
    "snippet",
    [
        'open(p, "rb")',
        'open(p, "wb")',
        'open(p, encoding="utf-8")',
        'open(p, "r", encoding="utf-8", errors="replace")',
        'open(p, "w", encoding="utf-8", newline="\\n")',
        'open(p, "x", encoding="utf-8", newline="")',
        'open(p, "a", encoding="utf-8")',
        'path.open("rb")',
        'path.open("w", encoding="utf-8", newline="\\n")',
        "os.open(p, os.O_RDONLY)",
        "webbrowser.open(url)",
        'path.read_text(encoding="utf-8")',
        'path.write_text("x", encoding="utf-8", newline="\\n")',
        'subprocess.run(["x"], text=True, encoding="utf-8")',
        'subprocess.run(["x"], capture_output=True)',
        "subprocess.run(cmd, **kwargs)",
        'kwargs = {"text": True, "encoding": "utf-8"}',
    ],
)
def test_scanner_accepts_explicit_settings(snippet: str) -> None:
    assert scan_source(snippet) == [], snippet
