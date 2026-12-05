# --------------------------------------------------------------------------
# One concept comment per concept per project.
#
# Templates and fragments carry hand-written concept comments: two comment
# lines, the second a catalog concept URL, directly above the code they
# explain. A template carries each concept at most once, but fragments that
# share a concept (``middleware``: structured logging, rate limiting,
# OpenTelemetry, sessions) can be selected together. After a features-mode
# run, ``dedupe_concept_comments`` keeps the first comment per URL in
# reading order and deletes the later ones. Pure Python: runs in the
# browser build.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import os
from typing import Iterable, Optional, Sequence

from fastapi_fastkit.catalog import Catalog, load_catalog
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_text_preserving_newlines,
)

_DOCKERFILE = "Dockerfile"
_TESTS_DIR = "tests"


def concept_urls(catalog: Catalog) -> frozenset[str]:
    """The URLs of the catalog's concepts."""
    return frozenset(concept.url for concept in catalog.concepts)


def _app_file(app_module: str) -> str:
    """``"src.app.main:app"`` -> ``"src/app/main.py"``."""
    module = app_module.split(":", 1)[0]
    return module.replace(".", "/") + ".py"


def _depth_key(path: str) -> tuple[int, str]:
    return (path.count("/"), path)


def reading_order(files: Iterable[str], app_module: str) -> list[str]:
    """
    Order project files the way a reader meets them.

    1. the app module file (``src/app/main.py``, ``src/main.py``, ``main.py``);
    2. the other files of the application package, by depth, then path;
    3. the other files outside ``tests/`` (root ``conftest.py``,
       ``alembic/**``), by depth, then path;
    4. ``tests/**``, by depth, then path;
    5. ``Dockerfile``.

    :param files: Project-relative POSIX paths
    :param app_module: ``module:attribute`` of the app
    """
    app_file = _app_file(app_module)
    package = app_file.rsplit("/", 1)[0] + "/" if "/" in app_file else ""
    groups: tuple[list[str], ...] = ([], [], [], [], [])
    for path in sorted(set(files)):
        if path == app_file:
            group = 0
        elif path == _DOCKERFILE:
            group = 4
        elif path.startswith(f"{_TESTS_DIR}/"):
            group = 3
        elif path.startswith(package):
            group = 1
        else:
            group = 2
        groups[group].append(path)
    ordered: list[str] = []
    for group_files in groups:
        ordered.extend(sorted(group_files, key=_depth_key))
    return ordered


def _considered(path: str) -> bool:
    return path.endswith(".py") or path.rsplit("/", 1)[-1] == _DOCKERFILE


def _comment(line: str) -> Optional[tuple[str, str]]:
    """``(indentation, text)`` of a ``# text`` comment line, else ``None``."""
    stripped = line.lstrip(" ")
    if not stripped.startswith("# "):
        return None
    return line[: len(line) - len(stripped)], stripped[2:].rstrip("\r")


def _block_url(lines: Sequence[str], index: int, urls: frozenset[str]) -> Optional[str]:
    """
    The concept URL of the two-line block starting at ``lines[index]``, or
    ``None`` when the lines there are not exactly such a block: a comment
    sentence, then ``# <concept URL>`` at the same indentation, directly
    followed by a code line, and not the end of a longer comment.
    """
    if index + 2 >= len(lines):
        return None
    first = _comment(lines[index])
    second = _comment(lines[index + 1])
    if first is None or second is None or first[0] != second[0]:
        return None
    if second[1] not in urls or first[1] in urls:
        return None
    following = lines[index + 2].strip()
    if not following or following.startswith("#"):
        return None
    if index > 0:
        previous = _comment(lines[index - 1])
        if previous is not None and previous[0] == first[0]:
            return None
    return second[1]


def dedupe_concept_comments(
    project_dir: str,
    files: Sequence[str],
    app_module: str,
    *,
    catalog: Optional[Catalog] = None,
) -> list[str]:
    """
    Keep the first concept comment per URL in reading order; delete the rest.

    Only ``files`` (this run's output) with a ``.py`` suffix or named
    ``Dockerfile`` are read, and only exact two-line blocks (see
    :func:`reading_order` and the block rule above) are removed. Files keep
    their line endings.

    :param project_dir: Project directory
    :param files: Project-relative POSIX paths this run wrote
    :param app_module: ``module:attribute`` of the app
    :param catalog: Source of the concept URLs; defaults to the bundled one
    :return: Project-relative paths of the files that changed
    """
    urls = concept_urls(catalog or load_catalog())
    seen: set[str] = set()
    changed: list[str] = []
    for relpath in reading_order((f for f in files if _considered(f)), app_module):
        path = os.path.join(project_dir, *relpath.split("/"))
        if not os.path.isfile(path):
            continue
        content, newline = read_text_preserving_newlines(path)
        lines = content.split("\n")
        kept: list[str] = []
        index = 0
        removed = False
        while index < len(lines):
            url = _block_url(lines, index, urls)
            if url is not None:
                if url in seen:
                    index += 2
                    removed = True
                    continue
                seen.add(url)
            kept.append(lines[index])
            index += 1
        if removed:
            write_text_preserving_newlines(path, "\n".join(kept), newline)
            changed.append(relpath)
    return changed


__all__ = [
    "concept_urls",
    "dedupe_concept_comments",
    "reading_order",
]
