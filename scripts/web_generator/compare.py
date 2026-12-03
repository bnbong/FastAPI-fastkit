# --------------------------------------------------------------------------
# Compare a web generator zip with the project `fastkit init` wrote
#
# Used by compare_with_cli.py; importable and stdlib only. The rules are the
# equality definition of the web generator: same file set, same bytes (the
# random SECRET_KEY in .env masked after a shape check), same executable bits,
# and a clean zip (UTF-8 names, sorted, no duplicates, no unsafe names,
# deflated, Unix modes on regular files only).
# --------------------------------------------------------------------------
from __future__ import annotations

import difflib
import io
import os
import re
import stat
import zipfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# Same pattern fastkit uses to write the key (backend/main.py).
SECRET_LINE = re.compile(r"^([ \t]*(?:export[ \t]+)?SECRET_KEY[ \t]*=)(.*)$", re.M)
# secrets.token_urlsafe(32) on the CLI side, 32 random bytes in base64url on the web side.
SECRET_VALUE = re.compile(r"[A-Za-z0-9_-]{43}")
SECRET_MASK = "<masked>"
ENV_FILE = ".env"
MODE_EXECUTABLE = 0o755
MODE_REGULAR = 0o644
UNIX_SYSTEM = 3
UTF8_FLAG = 0x800
DIFF_LINES = 40


@dataclass
class Tree:
    """Files of a project: POSIX relpath -> bytes, and -> 0o755 / 0o644."""

    files: Dict[str, bytes] = field(default_factory=dict)
    modes: Dict[str, int] = field(default_factory=dict)


# ---------------------------------------------------------------- zip side


def unsafe_name_reason(name: str) -> Optional[str]:
    if not name:
        return "empty name"
    if "\x00" in name:
        return "NUL in name"
    if "\\" in name:
        return "backslash in name"
    if name.startswith("/"):
        return "absolute name"
    if re.match(r"^[A-Za-z]:", name):
        return "drive letter in name"
    if ".." in name.split("/"):
        return "'..' segment in name"
    return None


def stored_name(info: zipfile.ZipInfo) -> str:
    """The entry name as stored in the zip, before zipfile normalises it.

    ``ZipInfo.filename`` is cut at the first NUL and, on Windows, has every
    backslash turned into "/" (``os.sep``), which would hide exactly the
    names :func:`unsafe_name_reason` looks for.
    """
    return info.orig_filename


def zip_problems(data: bytes, root: str) -> List[str]:
    """Hygiene problems of a web zip whose entries must all live under ``root/``."""
    problems: List[str] = []
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        return [f"not a zip file: {exc}"]
    with archive:
        infos = archive.infolist()
        names = [stored_name(info) for info in infos]
        if not infos:
            problems.append("the zip is empty")
        if names != sorted(names):
            problems.append("entries are not sorted by name")
        seen: set[str] = set()
        for info, name in zip(infos, names):
            if name in seen:
                problems.append(f"{name}: duplicate entry")
            seen.add(name)
            reason = unsafe_name_reason(name)
            if reason:
                problems.append(f"{name!r}: {reason}")
                continue
            if not name.startswith(root + "/") or name == root + "/":
                problems.append(f"{name}: not under {root}/")
            if name.endswith("/"):
                problems.append(f"{name}: directory entry")
                continue
            if not name.isascii() and not info.flag_bits & UTF8_FLAG:
                problems.append(f"{name}: non-ASCII name without the UTF-8 flag")
            if info.compress_type != zipfile.ZIP_DEFLATED:
                problems.append(f"{name}: not deflated")
            if info.create_system != UNIX_SYSTEM:
                problems.append(
                    f"{name}: create_system {info.create_system}, expected {UNIX_SYSTEM}"
                )
            mode = info.external_attr >> 16
            if not stat.S_ISREG(mode):
                problems.append(f"{name}: not a regular file (mode {mode:o})")
            elif stat.S_IMODE(mode) not in (MODE_EXECUTABLE, MODE_REGULAR):
                problems.append(
                    f"{name}: mode {stat.S_IMODE(mode):o}, expected 755 or 644"
                )
    return problems


def read_zip(data: bytes, root: str) -> Tree:
    """Files under ``root/`` in a zip (call :func:`zip_problems` for hygiene)."""
    tree = Tree()
    prefix = root + "/"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            if info.is_dir() or not info.filename.startswith(prefix):
                continue
            rel = info.filename[len(prefix) :]
            tree.files[rel] = archive.read(info)
            mode = stat.S_IMODE(info.external_attr >> 16)
            tree.modes[rel] = MODE_EXECUTABLE if mode & stat.S_IXUSR else MODE_REGULAR
    return tree


def zip_root(data: bytes) -> str:
    """The single top-level folder of a zip, or ``""`` when there is none."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        roots = {info.filename.split("/", 1)[0] for info in archive.infolist()}
    return roots.pop() if len(roots) == 1 else ""


# ---------------------------------------------------------------- CLI side


def read_dir(path: str) -> Tuple[Tree, List[str]]:
    """Regular files under ``path`` (recursive) and anything that is not one."""
    tree = Tree()
    problems: List[str] = []
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames.sort()
        for name in sorted(filenames) + [
            d for d in dirnames if os.path.islink(os.path.join(dirpath, d))
        ]:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, path).replace(os.sep, "/")
            info = os.lstat(full)
            if not stat.S_ISREG(info.st_mode):
                problems.append(f"{rel}: not a regular file in the CLI project")
                continue
            with open(full, "rb") as handle:
                tree.files[rel] = handle.read()
            tree.modes[rel] = (
                MODE_EXECUTABLE if info.st_mode & stat.S_IXUSR else MODE_REGULAR
            )
    return tree, problems


# ---------------------------------------------------------------- comparison


def mask_secrets(data: bytes, side: str) -> Tuple[bytes, List[str]]:
    """Replace each ``SECRET_KEY=`` value by a mask after checking its shape."""
    problems: List[str] = []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data, [f"{side} {ENV_FILE} is not UTF-8"]

    def replace(match: "re.Match[str]") -> str:
        value = match.group(2)
        if not SECRET_VALUE.fullmatch(value):
            problems.append(
                f"{side} {ENV_FILE}: SECRET_KEY value is not 43 base64url characters "
                f"(length {len(value)})"
            )
        return match.group(1) + SECRET_MASK

    return SECRET_LINE.sub(replace, text).encode("utf-8"), problems


def is_env_file(rel: str) -> bool:
    # fastkit writes a random key only into the project root's .env (rendered
    # from .env.example); every other file must match byte for byte.
    return rel == ENV_FILE


def text_diff(rel: str, web: bytes, cli: bytes, limit: int = DIFF_LINES) -> List[str]:
    try:
        web_text = web.decode("utf-8").splitlines(keepends=True)
        cli_text = cli.decode("utf-8").splitlines(keepends=True)
    except UnicodeDecodeError:
        return [f"  binary content differs ({len(web)} vs {len(cli)} bytes)"]
    if [line.rstrip("\r\n") for line in web_text] == [
        line.rstrip("\r\n") for line in cli_text
    ]:
        return ["  line endings or final newline differ"]
    lines = [
        "  " + line.rstrip("\r\n")
        for line in difflib.unified_diff(cli_text, web_text, f"cli/{rel}", f"web/{rel}")
    ]
    if len(lines) > limit:
        lines = lines[:limit] + [f"  ... ({len(lines) - limit} more diff lines)"]
    return lines


def compare_trees(web: Tree, cli: Tree, *, diff_lines: int = DIFF_LINES) -> List[str]:
    """Differences between the web zip and the CLI project; empty means equal."""
    out: List[str] = []
    for rel in sorted(set(cli.files) - set(web.files)):
        out.append(f"{rel}: only in the CLI project")
    for rel in sorted(set(web.files) - set(cli.files)):
        out.append(f"{rel}: only in the web zip")
    for rel in sorted(set(web.files) & set(cli.files)):
        web_bytes, cli_bytes = web.files[rel], cli.files[rel]
        if is_env_file(rel):
            web_bytes, web_problems = mask_secrets(web_bytes, "web")
            cli_bytes, cli_problems = mask_secrets(cli_bytes, "CLI")
            out.extend(f"{rel}: {p}" for p in web_problems + cli_problems)
        if web_bytes != cli_bytes:
            out.append(f"{rel}: content differs")
            out.extend(text_diff(rel, web_bytes, cli_bytes, diff_lines))
        if web.modes.get(rel) != cli.modes.get(rel):
            out.append(
                f"{rel}: mode {web.modes.get(rel, 0):o} in the web zip, "
                f"{cli.modes.get(rel, 0):o} in the CLI project"
            )
    return out


def compare_zip_with_dir(
    zip_bytes: bytes, root: str, project_dir: str, *, diff_lines: int = DIFF_LINES
) -> List[str]:
    """Every difference between a web zip and a CLI project directory."""
    problems = zip_problems(zip_bytes, root)
    if problems and problems[0].startswith("not a zip file"):
        return problems
    cli, dir_problems = read_dir(project_dir)
    return (
        problems
        + dir_problems
        + compare_trees(read_zip(zip_bytes, root), cli, diff_lines=diff_lines)
    )
