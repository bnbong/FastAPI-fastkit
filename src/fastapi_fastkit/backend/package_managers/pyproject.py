# --------------------------------------------------------------------------
# pyproject.toml editing helpers shared by the package managers.
#
# Every template ships a complete ``pyproject.toml`` (PEP 621 metadata, the
# template's ``requires-python``, dependency groups, ``[tool.black]``,
# ``[tool.mypy]``, ``[tool.pytest.ini_options]``, the ``[tool.fastapi-fastkit]``
# marker, ...). The package managers used to replace that file wholesale with
# a hard-coded skeleton, which dropped all of it and declared Python 3.8.
#
# These helpers edit the file at the table / statement level instead. Text
# the caller does not own is kept byte for byte (comments, formatting and
# order included); only the tables or keys a package manager actually owns
# are replaced.
#
# Locating tables and keys is done on a *masked* copy of the text in which
# every string and comment character is blanked out, so brackets, ``#`` and
# header-looking lines inside strings or comments are never mistaken for
# syntax. Whatever the scanner might still get wrong is caught by a semantic
# post-condition: the edited document, parsed with ``tomllib``, must equal the
# original except for the keys / tables the operation owns. Anything else
# raises :class:`PyprojectMergeError` instead of being written.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import copy
import os
import re
import tomllib
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union

from fastapi_fastkit.core.settings import DEFAULT_REQUIRES_PYTHON
from fastapi_fastkit.utils.logging import debug_log
from fastapi_fastkit.utils.output import print_warning
from fastapi_fastkit.utils.textio import (
    read_text_preserving_newlines,
    write_text_preserving_newlines,
)

#: Fallback for a header line ``tomllib`` cannot parse on its own. The name
#: starts and ends with a non-blank character, so the blanks around it
#: belong to exactly one ``[ \t]*`` and a broken line fails in linear time.
_TABLE_HEADER_PATTERN = re.compile(
    r"^[ \t]*\[\[?[ \t]*(?P<name>[^\[\] \t](?:[^\[\]]*[^\[\] \t])?)"
    r"[ \t]*\]\]?[ \t]*(?:#.*)?$"
)

#: A key that needs no quoting in a table header.
_BARE_KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")

#: Mask characters standing in for string and comment characters.
_MASK_STRING = "S"
_MASK_COMMENT = "C"

#: (table name, text) pairs; ``None`` names the text before the first table.
TomlBlocks = List[Tuple[Optional[str], str]]

#: A key path inside a parsed TOML document.
KeyPath = Tuple[str, ...]


_TOML_ESCAPES = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def toml_string(value: str) -> str:
    """
    Render ``value`` as a TOML basic string.

    Quotes, backslashes and control characters are escaped, so user input
    (project name, description, author) can never break the document.
    ``fastapi_fastkit.utils.config_file`` is not used here because it
    imports the interactive package, which imports this module back.

    :param value: Text to quote
    :return: TOML string literal
    """
    escaped = []
    for char in str(value):
        if char in _TOML_ESCAPES:
            escaped.append(_TOML_ESCAPES[char])
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            escaped.append(f"\\u{ord(char):04X}")
        else:
            escaped.append(char)
    return '"' + "".join(escaped) + '"'


def toml_string_array(values: List[str]) -> str:
    """Render a list of strings as a single-line TOML array."""
    return "[" + ", ".join(toml_string(value) for value in values) + "]"


def render_pep621_authors(author: str, author_email: str) -> str:
    """
    Render the ``authors = [...]`` line(s) of a ``[project]`` table.

    Empty fields are left out of the inline table, and the whole key when
    both are empty: build backends reject an author entry with neither a
    name nor an email (hatchling: "must specify either `name` or `email`").

    :param author: Author name, may be empty
    :param author_email: Author email, may be empty
    :return: The ``authors`` key with a trailing newline, or ``""``
    """
    fields = []
    if author.strip():
        fields.append(f"name = {toml_string(author)}")
    if author_email.strip():
        fields.append(f"email = {toml_string(author_email)}")
    if not fields:
        return ""
    return f"authors = [\n    {{{', '.join(fields)}}},\n]\n"


class PyprojectMergeError(ValueError):
    """The pyproject text is invalid TOML, or cannot be edited safely."""


# ------------------------------------------------------------------
# Lexical scanning
# ------------------------------------------------------------------


def _mask_toml(content: str) -> str:
    """
    Return ``content`` with every string and comment character masked.

    Single-line basic / literal strings, both multi-line string kinds
    (including the newlines inside them) and comments are replaced
    character for character, so indices into the mask are indices into
    ``content``. A ``\\n`` left in the mask is therefore always a real line
    break of TOML syntax, and brackets left in it are real brackets.

    :param content: TOML text
    :return: Masked text of the same length
    """
    out = list(content)
    index = 0
    length = len(content)

    def blank(start: int, end: int, char: str) -> None:
        out[start:end] = char * (end - start)

    while index < length:
        char = content[index]
        if char == "#":
            end = content.find("\n", index)
            end = length if end == -1 else end
            blank(index, end, _MASK_COMMENT)
            index = end
            continue
        if content.startswith('"""', index) or content.startswith("'''", index):
            delimiter = content[index : index + 3]
            end = index + 3
            closed = False
            while end < length:
                if delimiter == '"""' and content[end] == "\\":
                    end += 2
                    continue
                if content.startswith(delimiter, end):
                    # Up to two quote characters may directly precede the
                    # closing delimiter: the last three of a run of 3-5
                    # quotes close the string.
                    run = end
                    while run < length and content[run] == delimiter[0]:
                        run += 1
                    end = min(run, end + 5)
                    closed = True
                    break
                end += 1
            end = min(end, length) if closed else length
            blank(index, end, _MASK_STRING)
            index = end
            continue
        if char in "\"'":
            end = index + 1
            while end < length and content[end] not in (char, "\n"):
                end += 2 if char == '"' and content[end] == "\\" else 1
            end = min(end, length)
            if end < length and content[end] == char:
                end += 1
            blank(index, end, _MASK_STRING)
            index = end
            continue
        index += 1
    return "".join(out)


def _logical_lines(mask: str) -> List[Tuple[int, int]]:
    """
    ``(start, end)`` spans of the logical lines of masked TOML text.

    A logical line ends at a real line break (``end`` points past the
    ``\\n``); newlines inside multi-line strings do not end one, so a logical
    line always starts outside any string.
    """
    spans: List[Tuple[int, int]] = []
    start = 0
    while start < len(mask):
        newline = mask.find("\n", start)
        end = len(mask) if newline == -1 else newline + 1
        spans.append((start, end))
        start = end
    return spans


def _bracket_delta(masked_line: str) -> int:
    return (
        masked_line.count("[")
        + masked_line.count("{")
        - masked_line.count("]")
        - masked_line.count("}")
    )


def _newline_of(content: str) -> str:
    """The line ending to use for text inserted into ``content``."""
    crlf = content.count("\r\n")
    return "\r\n" if crlf and crlf == content.count("\n") else "\n"


def _key_repr(part: str) -> str:
    return part if _BARE_KEY_PATTERN.match(part) else toml_string(part)


def _header_parts(line: str) -> Optional[Tuple[KeyPath, bool]]:
    """
    Parse a table header line into its key parts.

    The header is parsed with ``tomllib`` on its own, so quoted parts are
    decoded (``[tool."poetry"]`` is ``("tool", "poetry")``) and whitespace
    around dots is ignored.

    :param line: One logical line starting with ``[``
    :return: ``(parts, is_array_of_tables)``, or None when it doesn't parse
    """
    try:
        node: Any = tomllib.loads(line.strip())
    except tomllib.TOMLDecodeError:
        return None
    parts: List[str] = []
    while isinstance(node, dict) and len(node) == 1:
        key, node = next(iter(node.items()))
        parts.append(key)
        if isinstance(node, list):
            return (tuple(parts), True) if node == [{}] else None
    # A lone header line always parses to a chain of single-key tables
    # ending in ``{}``, so ``parts`` names the table.
    return tuple(parts), False


def _normalise_table_name(raw: str) -> str:
    """``tool . black`` -> ``tool.black`` (whitespace around dots is legal)."""
    return ".".join(part.strip() for part in raw.split("."))


@dataclass
class _Block:
    """One top-level table block (or the text before the first table)."""

    name: Optional[str]
    parts: Optional[KeyPath]
    is_array: bool
    text: str


def _split_blocks(content: str) -> List[_Block]:
    """
    Split TOML text into its top-level table blocks.

    A header is a logical line that starts outside every array and inline
    table and whose first syntax character is ``[``. Header-looking lines
    inside multi-line strings, comments or multi-line arrays (an inline
    array on its own line) are therefore never headers.
    """
    mask = _mask_toml(content)
    blocks: List[_Block] = [_Block(None, None, False, "")]
    texts: List[List[str]] = [[]]
    depth = 0
    for start, end in _logical_lines(mask):
        masked = mask[start:end]
        line = content[start:end]
        if depth == 0 and masked.lstrip().startswith("["):
            parsed = _header_parts(line)
            if parsed is not None:
                parts, is_array = parsed
                name = ".".join(_key_repr(part) for part in parts)
            else:
                match = _TABLE_HEADER_PATTERN.match(line.rstrip("\r\n"))
                raw = match.group("name") if match else line.strip()
                name = _normalise_table_name(raw)
                parts, is_array = None, masked.lstrip().startswith("[[")
            blocks.append(_Block(name, parts, is_array, ""))
            texts.append([line])
            # A header line is self-contained; never let a broken one leak
            # bracket depth into the next lines.
            continue
        texts[-1].append(line)
        depth = max(0, depth + _bracket_delta(masked))
    for block, lines in zip(blocks, texts):
        block.text = "".join(lines)
    return blocks


def split_toml_tables(content: str) -> TomlBlocks:
    """
    Split TOML text into its top-level table blocks.

    Each block runs from its header line up to (not including) the next
    header, so blank lines and comments between two tables belong to the
    first one. Header-looking lines inside multi-line strings (black's
    ``exclude`` regex, for example) or multi-line arrays are not treated as
    headers, and quoted header parts are normalised (``[tool."poetry"]`` is
    named ``tool.poetry``).

    :param content: TOML text
    :return: ``(name, text)`` pairs; joining the texts gives back ``content``
    """
    return [(block.name, block.text) for block in _split_blocks(content)]


@dataclass
class _Statement:
    """A ``key = value`` statement inside a block."""

    #: First key part (``a`` for ``a.b = 1``), None when it doesn't parse.
    key: Optional[str]
    #: Offset of the key's first character.
    key_start: int
    #: Offset just past the value (before any trailing comment).
    value_end: int
    #: Offset of the start of the statement's first line.
    line_start: int
    #: Offset just past the statement's last line break (or the text end).
    line_end: int


def _statements(block_text: str, has_header: bool) -> List[_Statement]:
    """
    List the top-level ``key = value`` statements of a block.

    A statement starts on a logical line outside every array / inline table
    and runs until the bracket depth is back to zero, so multi-line arrays
    (whatever strings or comments they hold) form one statement.
    """
    mask = _mask_toml(block_text)
    spans = _logical_lines(mask)
    if has_header and spans:
        spans = spans[1:]

    statements: List[_Statement] = []
    index = 0
    while index < len(spans):
        start, end = spans[index]
        masked = mask[start:end]
        stripped = masked.strip()
        if not stripped or stripped.startswith(_MASK_COMMENT):
            index += 1
            continue
        depth = _bracket_delta(masked)
        last = index
        while depth > 0 and last + 1 < len(spans):
            last += 1
            depth += _bracket_delta(mask[spans[last][0] : spans[last][1]])
        line_end = spans[last][1]

        value_end = line_end
        while value_end > start and mask[value_end - 1] in f" \t\r\n{_MASK_COMMENT}":
            value_end -= 1
        key_start = start + (len(masked) - len(masked.lstrip()))

        key: Optional[str] = None
        try:
            parsed = tomllib.loads(block_text[key_start:value_end])
            if len(parsed) == 1:
                key = next(iter(parsed))
        except tomllib.TOMLDecodeError:
            key = None
        statements.append(_Statement(key, key_start, value_end, start, line_end))
        index = last + 1
    return statements


# ------------------------------------------------------------------
# Parsing and the semantic post-condition
# ------------------------------------------------------------------


def parse_toml(content: str) -> Dict[str, Any]:
    """
    Parse TOML text, raising :class:`PyprojectMergeError` when it is invalid.

    :param content: TOML text
    :return: Parsed document
    """
    try:
        return tomllib.loads(content)
    except tomllib.TOMLDecodeError as e:
        raise PyprojectMergeError(f"Invalid pyproject.toml: {e}") from e


def _prune_empty(doc: Dict[str, Any], path: KeyPath) -> None:
    """Remove the dict at ``path`` and its ancestors while they are empty."""
    for depth in range(len(path), 0, -1):
        parent: Any = doc
        for part in path[: depth - 1]:
            parent = parent.get(part) if isinstance(parent, dict) else None
        if not isinstance(parent, dict):
            continue
        value = parent.get(path[depth - 1], None)
        if isinstance(value, dict) and not value:
            del parent[path[depth - 1]]


def _remove_path(doc: Dict[str, Any], path: KeyPath) -> None:
    parent: Any = doc
    for part in path[:-1]:
        parent = parent.get(part) if isinstance(parent, dict) else None
    if isinstance(parent, dict):
        parent.pop(path[-1], None)
    _prune_empty(doc, path[:-1])


def _first_difference(before: Any, after: Any, prefix: str = "") -> str:
    if isinstance(before, dict) and isinstance(after, dict):
        for key in list(before) + [key for key in after if key not in before]:
            if before.get(key, ...) != after.get(key, ...):
                return _first_difference(
                    before.get(key), after.get(key), f"{prefix}.{key}"
                )
    return prefix.lstrip(".") or "<document>"


def _check_preserved(
    before: str,
    after: str,
    owned_keys: Iterable[KeyPath] = (),
    owned_tables: Iterable[KeyPath] = (),
) -> Dict[str, Any]:
    """
    Check that an edit changed nothing but what it owns.

    Both documents are parsed; the owned keys are removed (and owned tables
    left empty by that are dropped) from both, after which they must be
    equal.

    :param before: Text before the edit
    :param after: Text after the edit
    :param owned_keys: Key paths the edit may add, change or remove
    :param owned_tables: Table paths that may appear or vanish when empty
    :return: The parsed ``after`` document
    :raises PyprojectMergeError: if ``after`` is invalid or anything not
        owned differs
    """
    try:
        parsed_after = tomllib.loads(after)
    except tomllib.TOMLDecodeError as e:
        raise PyprojectMergeError(
            f"Editing pyproject.toml would produce invalid TOML ({e})"
        ) from e
    left = copy.deepcopy(parse_toml(before))
    right = copy.deepcopy(parsed_after)
    owned_keys = list(owned_keys)
    owned_tables = sorted(owned_tables, key=len, reverse=True)
    for doc in (left, right):
        for path in owned_keys:
            _remove_path(doc, path)
        for path in owned_tables:
            _prune_empty(doc, path)
    if left != right:
        raise PyprojectMergeError(
            "Editing pyproject.toml would change content fastkit does not own "
            f"(at '{_first_difference(left, right)}'); the layout of the file "
            "is not supported"
        )
    return parsed_after


# ------------------------------------------------------------------
# Table merging (Poetry, PEP 621 files without [project])
# ------------------------------------------------------------------


def _ensure_trailing_newline(text: str, newline: str = "\n") -> str:
    return text if not text or text.endswith("\n") else text + newline


def _insert_statement(block_text: str, line: str, newline: str = "\n") -> str:
    """Append ``line`` to a block, before its trailing blank lines."""
    text = _ensure_trailing_newline(block_text, newline)
    spans = _logical_lines(_mask_toml(text))
    insert_at = len(text)
    for start, end in reversed(spans[1:]):
        if text[start:end].strip():
            break
        insert_at = start
    return text[:insert_at] + line.rstrip("\r\n") + newline + text[insert_at:]


def _block_keys(block: _Block) -> List[str]:
    return [
        statement.key
        for statement in _statements(block.text, block.name is not None)
        if statement.key is not None
    ]


def merge_pyproject_tables(
    existing: str,
    generated: str,
    owned_prefixes: Sequence[str] = (),
    preserve_keys_in: Sequence[str] = (),
) -> str:
    """
    Replace the tables ``generated`` defines inside ``existing``.

    Every standard table named in ``generated`` is owned by the caller and
    replaced; its sub-tables are *not* owned (``[[tool.poetry.source]]`` or
    ``[tool.poetry.scripts]`` survive a new ``[tool.poetry]``) unless they
    fall under one of ``owned_prefixes``. The generated tables are inserted
    where the first replaced one was (or at the end); every other table of
    ``existing`` is kept unchanged.

    For a table listed in ``preserve_keys_in`` the existing statements whose
    key the generated table does not set are carried over into it.

    :param existing: Current pyproject text
    :param generated: Tables the caller owns, as TOML text
    :param owned_prefixes: Table names whose sub-tables are owned as well
    :param preserve_keys_in: Owned tables whose extra keys are kept
    :return: Merged TOML text
    :raises PyprojectMergeError: if either input is invalid TOML, or the
        result is invalid or changes anything the caller does not own
        (owned tables defined with dotted keys or inline tables, for example)
    """
    parse_toml(existing)
    parse_toml(generated)

    newline = _newline_of(existing)
    generated_blocks = [
        block for block in _split_blocks(generated) if block.name is not None
    ]
    owned_names: Set[str] = {
        block.name
        for block in generated_blocks
        if block.name is not None and not block.is_array
    }

    def is_owned(block: _Block) -> bool:
        if block.name is None:
            return False
        if not block.is_array and block.name in owned_names:
            return True
        return any(
            block.name == prefix or block.name.startswith(prefix + ".")
            for prefix in owned_prefixes
        )

    existing_blocks = _split_blocks(existing)
    owned_keys: Set[KeyPath] = set()
    owned_tables: Set[KeyPath] = set()

    rendered: List[str] = []
    for block in generated_blocks:
        text = block.text
        parts = block.parts or tuple((block.name or "").split("."))
        keys = _block_keys(block)
        owned_tables.add(parts)
        owned_keys.update(parts + (key,) for key in keys)
        if block.name in preserve_keys_in:
            for old in existing_blocks:
                if old.name != block.name or old.is_array:
                    continue
                for statement in _statements(old.text, True):
                    if statement.key is None or statement.key in keys:
                        continue
                    text = _insert_statement(
                        text,
                        old.text[statement.line_start : statement.line_end],
                        "\n",
                    )
        rendered.append(text)
    generated_text = "".join(rendered).replace("\r\n", "\n").strip("\n") + "\n"
    if newline != "\n":
        generated_text = generated_text.replace("\n", newline)

    kept: List[str] = []
    insert_at: Optional[int] = None
    for block in existing_blocks:
        if is_owned(block):
            if insert_at is None:
                insert_at = len(kept)
            parts = block.parts or tuple((block.name or "").split("."))
            if block.is_array or block.name not in preserve_keys_in:
                owned_tables.add(parts)
                if block.is_array:
                    owned_keys.add(parts)
                else:
                    owned_keys.update(parts + (key,) for key in _block_keys(block))
            continue
        kept.append(block.text)

    if insert_at is None or insert_at == len(kept):
        body = _ensure_trailing_newline("".join(kept), newline)
        if body.strip():
            body = body.rstrip("\r\n") + newline + newline
        merged = body + generated_text
    else:
        before = _ensure_trailing_newline("".join(kept[:insert_at]), newline)
        merged = before + generated_text + newline + "".join(kept[insert_at:])

    try:
        parse_toml(merged)
    except PyprojectMergeError as e:
        raise PyprojectMergeError(
            f"{e}; tables fastkit owns ({', '.join(sorted(owned_names))}) must "
            "be declared as standard [table] headers, not with dotted keys or "
            "inline tables"
        ) from e
    _check_preserved(existing, merged, owned_keys, owned_tables)
    return merged


# ------------------------------------------------------------------
# [project] editing (uv, PDM, ``fastkit addpkg``)
# ------------------------------------------------------------------


def _project_table(content: str) -> Tuple[Dict[str, Any], List[_Block], int]:
    """
    Locate the standard ``[project]`` table of ``content``.

    :return: ``(parsed [project], blocks, index of the [project] block)``
    :raises PyprojectMergeError: if ``[project]`` exists but is not a
        standard table (dotted keys or an inline table)
    """
    project = parse_toml(content).get("project")
    if not isinstance(project, dict):
        return {}, [], -1
    blocks = _split_blocks(content)
    for index, block in enumerate(blocks):
        if block.name == "project" and not block.is_array:
            return project, blocks, index
    raise PyprojectMergeError(
        "[project] is defined with dotted keys or as an inline table; fastkit "
        "only edits a standard [project] table"
    )


def _is_dynamic(project: Dict[str, Any], key: str) -> bool:
    dynamic = project.get("dynamic")
    return isinstance(dynamic, list) and key in dynamic


def _insert_into_project(content: str, line: str) -> str:
    _, blocks, index = _project_table(content)
    if index < 0:
        return content
    newline = _newline_of(content)
    blocks[index].text = _insert_statement(blocks[index].text, line, newline)
    return "".join(block.text for block in blocks)


def declared_requires_python(content: str) -> Optional[str]:
    """
    Return the Python constraint a pyproject declares, if any.

    ``[project].requires-python`` wins; Poetry's
    ``[tool.poetry.dependencies].python`` is the fallback.

    :param content: pyproject text (must be valid TOML)
    :return: The constraint string, or None when the file declares none
    """
    data = parse_toml(content)
    project = data.get("project")
    if isinstance(project, dict):
        value = project.get("requires-python")
        if isinstance(value, str) and value.strip():
            return value.strip()
    poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    if isinstance(poetry_deps, dict):
        value = poetry_deps.get("python")
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def ensure_requires_python(content: str, default: str = DEFAULT_REQUIRES_PYTHON) -> str:
    """
    Make sure ``[project]`` declares ``requires-python``.

    An existing value (the template's floor) is never lowered or otherwise
    changed; ``default`` is only written when the key is missing and not
    listed in ``[project].dynamic``.

    :param content: pyproject text with a ``[project]`` table
    :param default: Constraint written when none is declared
    :return: Updated text (unchanged when the key is present or there is no
        ``[project]`` table)
    :raises PyprojectMergeError: if the key cannot be added safely
    """
    project = parse_toml(content).get("project")
    if not isinstance(project, dict) or "requires-python" in project:
        return content
    if _is_dynamic(project, "requires-python"):
        debug_log(
            "requires-python is dynamic in pyproject.toml; not adding it", "debug"
        )
        return content
    updated = _insert_into_project(content, f"requires-python = {toml_string(default)}")
    _check_preserved(content, updated, [("project", "requires-python")])
    return updated


def render_dependency_array(dependencies: List[str], newline: str = "\n") -> str:
    """Render a PEP 621 ``dependencies`` array as multi-line TOML."""
    if not dependencies:
        return "[]"
    body = newline.join(f"    {toml_string(dep)}," for dep in dependencies)
    return f"[{newline}{body}{newline}]"


def replace_project_dependencies(
    content: str, dependencies: List[str], insert_missing: bool = False
) -> Optional[str]:
    """
    Replace ``[project].dependencies`` in pyproject text.

    The key is looked up among the statements of the standard ``[project]``
    table, so a ``dependencies = [`` inside a multi-line string or another
    table is never touched, and the array's end is found by bracket
    matching that ignores brackets inside strings and comments
    (``redis[hiredis]``, ``# see [extras``). The result is checked with
    the semantic post-condition before it is returned.

    :param content: pyproject text
    :param dependencies: Dependency specifications to write
    :param insert_missing: Add the key when ``[project]`` has none (skipped
        when ``[project].dynamic`` lists ``dependencies``)
    :return: Updated text, or None when there is no ``[project]`` table or
        (without ``insert_missing``) no ``dependencies`` key in it
    :raises PyprojectMergeError: if ``content`` is invalid TOML or the key
        cannot be replaced without changing anything else
    """
    project, blocks, index = _project_table(content)
    if index < 0:
        return None

    newline = _newline_of(content)
    rendered = f"dependencies = {render_dependency_array(dependencies, newline)}"
    block = blocks[index]
    statement = next(
        (item for item in _statements(block.text, True) if item.key == "dependencies"),
        None,
    )

    if statement is None:
        if "dependencies" in project:
            raise PyprojectMergeError(
                "[project].dependencies is declared in a form fastkit cannot "
                "edit safely"
            )
        if not insert_missing:
            return None
        if _is_dynamic(project, "dependencies"):
            debug_log(
                "dependencies is dynamic in pyproject.toml; not adding it", "debug"
            )
            return content
        block.text = _insert_statement(block.text, rendered, newline)
    else:
        block.text = (
            block.text[: statement.key_start]
            + rendered
            + block.text[statement.value_end :]
        )

    updated = "".join(item.text for item in blocks)
    parsed = _check_preserved(content, updated, [("project", "dependencies")])
    if parsed.get("project", {}).get("dependencies") != list(dependencies):
        raise PyprojectMergeError(
            "[project].dependencies could not be replaced in pyproject.toml"
        )
    return updated


#: Tables whose ``version`` key is the project's version.
_VERSION_TABLES: Tuple[KeyPath, ...] = (("project",), ("tool", "poetry"))


def replace_project_version(content: str, version: str) -> str:
    """
    Set the project's version in pyproject text.

    ``[project].version`` is replaced, or added when the table has none and
    ``[project].dynamic`` does not list it. Poetry's ``[tool.poetry].version``
    is replaced too when the file declares one, so both keep one value.
    Everything else is kept byte for byte (checked with the semantic
    post-condition).

    :param content: pyproject text
    :param version: The version to write
    :return: Updated text (unchanged without a ``[project]`` table and a
        Poetry version, or when ``[project].version`` is dynamic)
    :raises PyprojectMergeError: if ``content`` is invalid TOML or the key
        cannot be replaced without changing anything else
    """
    data = parse_toml(content)
    newline = _newline_of(content)
    rendered = f"version = {toml_string(version)}"
    blocks = _split_blocks(content)
    owned: List[KeyPath] = []
    for path in _VERSION_TABLES:
        table: Any = data
        for part in path:
            table = table.get(part) if isinstance(table, dict) else None
        if not isinstance(table, dict):
            continue
        is_project = path == ("project",)
        if "version" not in table and (not is_project or _is_dynamic(table, "version")):
            continue
        block = next(
            (item for item in blocks if item.parts == path and not item.is_array),
            None,
        )
        if block is None:
            raise PyprojectMergeError(
                f"[{'.'.join(path)}] is defined with dotted keys or as an inline "
                "table; fastkit only edits a standard table"
            )
        statement = next(
            (item for item in _statements(block.text, True) if item.key == "version"),
            None,
        )
        if statement is None:
            if "version" in table:
                raise PyprojectMergeError(
                    f"[{'.'.join(path)}].version is declared in a form fastkit "
                    "cannot edit safely"
                )
            block.text = _insert_statement(block.text, rendered, newline)
        else:
            block.text = (
                block.text[: statement.key_start]
                + rendered
                + block.text[statement.value_end :]
            )
        owned.append(path + ("version",))

    updated = "".join(item.text for item in blocks)
    parsed = _check_preserved(content, updated, owned)
    for path in owned:
        value: Any = parsed
        for part in path:
            value = value.get(part) if isinstance(value, dict) else None
        if value != version:
            raise PyprojectMergeError(
                f"[{'.'.join(path[:-1])}].version could not be set in pyproject.toml"
            )
    return updated


def update_pep621_pyproject(
    existing: Optional[str], generated: str, dependencies: List[str]
) -> str:
    """
    Produce the pyproject a PEP 621 package manager (uv, PDM) should write.

    - No existing file: ``generated`` as is.
    - An existing file with a ``[project]`` table (every fastkit template):
      kept as is, except that ``[project].dependencies`` is replaced and a
      missing ``requires-python`` is filled with the shared default. The
      template's floor, dependency groups and ``[tool.*]`` tables survive.
    - An existing file without ``[project]``: the generated tables are merged
      in and every other table is kept.

    :param existing: Current pyproject text, or None when there is none
    :param generated: The manager's full skeleton (used when nothing exists)
    :param dependencies: Dependency specifications for ``[project]``
    :return: Text to write
    :raises PyprojectMergeError: if ``existing`` is not valid TOML or cannot
        be updated without changing content the manager does not own
    """
    if existing is None or not existing.strip():
        return generated

    data = parse_toml(existing)
    if not isinstance(data.get("project"), dict):
        return merge_pyproject_tables(existing, generated)

    updated = replace_project_dependencies(existing, dependencies, insert_missing=True)
    if updated is None:
        raise PyprojectMergeError(
            "Could not locate [project].dependencies in pyproject.toml"
        )
    return ensure_requires_python(updated)


# ------------------------------------------------------------------
# [dependency-groups] editing (PEP 735; uv, PDM, Poetry 2.2+)
# ------------------------------------------------------------------


def declared_dependency_group(content: str, group: str) -> List[str]:
    """
    Return the string entries of ``[dependency-groups].<group>``.

    Entries that are not strings (``{include-group = "..."}`` tables) are
    left out; a missing table or group gives an empty list.

    :param content: pyproject text
    :param group: Group name (``dev``)
    :return: The group's requirement strings, in file order
    :raises PyprojectMergeError: if ``content`` is invalid TOML
    """
    groups = parse_toml(content).get("dependency-groups")
    if not isinstance(groups, dict):
        return []
    entries = groups.get(group)
    if not isinstance(entries, list):
        return []
    return [entry for entry in entries if isinstance(entry, str)]


def _with_group_tables(current: Any, entries: List[str]) -> List[Any]:
    """
    ``entries`` with the non-string items of ``current`` kept in place.

    The strings of ``entries`` fill the string positions of ``current`` in
    order; an ``{include-group = ...}`` table stays after the same number of
    strings it followed (fewer when the list got shorter), and strings
    beyond the old ones are appended.
    """
    if not isinstance(current, list):
        return list(entries)
    merged: List[Any] = []
    remaining = iter(entries)
    for item in current:
        if isinstance(item, str):
            replacement = next(remaining, None)
            if replacement is not None:
                merged.append(replacement)
        else:
            merged.append(item)
    merged.extend(remaining)
    return merged


def _render_group_item(item: Any) -> str:
    if isinstance(item, str):
        return toml_string(item)
    if isinstance(item, dict) and all(
        isinstance(key, str) and isinstance(value, str) for key, value in item.items()
    ):
        pairs = ", ".join(
            f"{_key_repr(key)} = {toml_string(value)}" for key, value in item.items()
        )
        return f"{{{pairs}}}"
    raise PyprojectMergeError(
        f"dependency group entry {item!r} cannot be rewritten by fastkit"
    )


def _render_group_array(items: List[Any], newline: str) -> str:
    if not items:
        return "[]"
    body = newline.join(f"    {_render_group_item(item)}," for item in items)
    return f"[{newline}{body}{newline}]"


def replace_dependency_group(content: str, group: str, entries: List[str]) -> str:
    """
    Set ``[dependency-groups].<group>`` in pyproject text to ``entries``.

    The group's array is located among the statements of the standard
    ``[dependency-groups]`` table (masked scan, as for
    :func:`replace_project_dependencies`) and replaced; a missing group is
    added to that table, and a missing table is appended at the end of the
    file. Everything else is kept byte for byte, which the semantic
    post-condition checks before the text is returned.

    Non-string entries of an existing group (``{include-group = "lint"}``)
    are kept in place and the string entries are replaced around them
    (:func:`_with_group_tables`). The text is returned unchanged when the
    parsed group already equals that result, and when the group is missing
    and ``entries`` is empty (an empty group declares nothing).

    :param content: pyproject text
    :param group: Group name (``dev``)
    :param entries: Requirement strings to write, in order
    :return: Updated text
    :raises PyprojectMergeError: if ``content`` is invalid TOML, or the group
        is declared in a form that cannot be edited safely (dotted keys or an
        inline ``dependency-groups`` table)
    """
    data = parse_toml(content)
    groups = data.get("dependency-groups")
    current = groups.get(group) if isinstance(groups, dict) else None
    items = _with_group_tables(current, list(entries))
    if current == items or (current is None and not items):
        return content

    newline = _newline_of(content)
    rendered = f"{_key_repr(group)} = {_render_group_array(items, newline)}"
    blocks = _split_blocks(content)
    table = next(
        (
            block
            for block in blocks
            if block.parts == ("dependency-groups",) and not block.is_array
        ),
        None,
    )

    if groups is None:
        body = _ensure_trailing_newline(content, newline)
        if body.strip():
            body = body.rstrip("\r\n") + newline + newline
        else:
            body = ""
        updated = body + "[dependency-groups]" + newline + rendered + newline
    elif table is None or not isinstance(groups, dict):
        raise PyprojectMergeError(
            "[dependency-groups] is defined with dotted keys or as an inline "
            "table; fastkit only edits a standard [dependency-groups] table"
        )
    else:
        statement = next(
            (item for item in _statements(table.text, True) if item.key == group),
            None,
        )
        if statement is None:
            if group in groups:
                raise PyprojectMergeError(
                    f"[dependency-groups].{group} is declared in a form fastkit "
                    "cannot edit safely"
                )
            table.text = _insert_statement(table.text, rendered, newline)
        else:
            table.text = (
                table.text[: statement.key_start]
                + rendered
                + table.text[statement.value_end :]
            )
        updated = "".join(block.text for block in blocks)

    parsed = _check_preserved(
        content,
        updated,
        owned_keys=[("dependency-groups", group)],
        owned_tables=[("dependency-groups",)],
    )
    if parsed.get("dependency-groups", {}).get(group) != items:
        raise PyprojectMergeError(
            f"[dependency-groups].{group} could not be replaced in pyproject.toml"
        )
    return updated


def replace_declared_optional_dependencies(
    content: str, extra: str, entries: List[str]
) -> str:
    """
    Set ``[project.optional-dependencies].<extra>`` to ``entries`` when the
    file already declares that extra.

    Templates declare their development tools twice: as the PEP 735 ``dev``
    group (uv, PDM) and as a ``dev`` extra (``pip install -e ".[dev]"``).
    PDM installs the extra instead of the group when both exist, so the two
    lists have to stay equal. A missing extra is never added; the text is
    returned unchanged then, and when the extra already equals ``entries``.
    Everything else is kept byte for byte (semantic post-condition).

    :param content: pyproject text
    :param extra: Extra name (``dev``)
    :param entries: Requirement strings to write, in order
    :return: Updated text
    :raises PyprojectMergeError: if ``content`` is invalid TOML, or the extra
        is declared in a form that cannot be edited safely (an inline
        ``optional-dependencies`` table or dotted keys)
    """
    entries = list(entries)
    project = parse_toml(content).get("project")
    extras = project.get("optional-dependencies") if isinstance(project, dict) else None
    if not isinstance(extras, dict) or extra not in extras:
        return content
    if extras[extra] == entries:
        return content

    blocks = _split_blocks(content)
    table = next(
        (
            block
            for block in blocks
            if block.parts == ("project", "optional-dependencies")
            and not block.is_array
        ),
        None,
    )
    statement = None
    if table is not None:
        statement = next(
            (item for item in _statements(table.text, True) if item.key == extra),
            None,
        )
    if table is None or statement is None:
        raise PyprojectMergeError(
            f"[project.optional-dependencies].{extra} is declared in a form "
            "fastkit cannot edit safely"
        )

    newline = _newline_of(content)
    rendered = f"{_key_repr(extra)} = {render_dependency_array(entries, newline)}"
    table.text = (
        table.text[: statement.key_start] + rendered + table.text[statement.value_end :]
    )
    updated = "".join(block.text for block in blocks)

    parsed = _check_preserved(
        content, updated, owned_keys=[("project", "optional-dependencies", extra)]
    )
    if parsed.get("project", {}).get("optional-dependencies", {}).get(extra) != entries:
        raise PyprojectMergeError(
            f"[project.optional-dependencies].{extra} could not be replaced in "
            "pyproject.toml"
        )
    return updated


def replace_dev_declarations(
    content: str, entries: Sequence[str], *, add_group: bool = True
) -> str:
    """
    Make the development declarations of pyproject text list ``entries``.

    Templates declare their development tools both as the ``dev``
    dependency group and as the ``dev`` extra. PDM installs the extra and
    ignores the group when both exist, pip installs the extra
    (``pip install -e ".[dev]"``) and uv the group, so every manager that
    writes a dev list keeps both equal through this helper.

    The group is replaced (:func:`replace_dependency_group`, which keeps
    ``{include-group = ...}`` entries); it is added when missing only with
    ``add_group``. The extra is replaced only when the text already declares
    it; when it cannot be edited safely a warning says so and the rest of
    the update is kept.

    :param content: pyproject text
    :param entries: The final dev list
    :param add_group: Create ``[dependency-groups].dev`` when it is missing
    :return: Updated text
    :raises PyprojectMergeError: if ``content`` is invalid TOML or the group
        cannot be edited safely
    """
    entries = list(entries)
    updated = content
    groups = parse_toml(content).get("dependency-groups")
    if add_group or (isinstance(groups, dict) and "dev" in groups):
        updated = replace_dependency_group(updated, "dev", entries)
    try:
        return replace_declared_optional_dependencies(updated, "dev", entries)
    except PyprojectMergeError as e:
        print_warning(
            "Could not update [project.optional-dependencies].dev in "
            f"pyproject.toml safely ({e}); it was left unchanged and may "
            "list other development dependencies than the dev group."
        )
        return updated


def sync_pyproject_dev_file(
    project_dir: Union[str, "os.PathLike[str]"], dev: Sequence[str]
) -> bool:
    """
    Apply :func:`replace_dev_declarations` (without adding a group) to the
    project's pyproject.toml, for managers whose own file is not
    pyproject.toml (pip).

    The file is left as it is when it is missing, unreadable or cannot be
    edited safely (a warning says so).

    :param project_dir: Project directory
    :param dev: The final dev list
    :return: True when pyproject.toml was rewritten
    """
    path = os.path.join(os.fspath(project_dir), "pyproject.toml")
    if not os.path.isfile(path):
        return False
    try:
        content, newline = read_text_preserving_newlines(path)
    except (OSError, UnicodeDecodeError) as e:
        debug_log(f"Could not read {path}: {e}", "warning")
        return False

    text = content.removeprefix("\ufeff")
    try:
        updated = replace_dev_declarations(text, dev, add_group=False)
    except PyprojectMergeError as e:
        print_warning(
            f"Could not update the development dependencies in {path} safely "
            f"({e}); the file was left unchanged."
        )
        return False
    if updated == text:
        return False

    try:
        write_text_preserving_newlines(path, updated, newline)
    except OSError as e:
        debug_log(f"Error writing {path}: {e}", "error")
        return False
    return True


def append_tool_table(
    content: str,
    tool: str,
    statements: Sequence[str],
    only_without_build_system: bool = False,
) -> Optional[str]:
    """
    Add a ``[tool.<tool>]`` table to a pyproject.toml text.

    Nothing already in the file changes. Without any ``[tool.<tool>*]``
    table the new table goes at the end, after one blank line. When the
    file has only sub-tables (``[tool.poetry.group.dev.dependencies]``,
    ``[tool.pdm.scripts]``, ...), ``[tool.<tool>]`` itself is still
    undefined and the statements are still missing, so the table is
    inserted just before the first sub-table (and the comment lines
    directly above it).

    A ``[tool.<tool>]`` table the file defines itself, as a header or
    through dotted keys, is the owner's configuration and is left alone,
    whether or not it sets the keys of ``statements``.

    :param content: Current pyproject text (LF line endings)
    :param tool: Tool name (``poetry``, ``pdm``)
    :param statements: ``key = value`` lines of the new table
    :param only_without_build_system: Add only when the file declares no
        ``[build-system]`` (a project with nothing to install)
    :return: The new text, or None when the file already defines
        ``[tool.<tool>]`` (or has a ``[build-system]`` with
        ``only_without_build_system``)
    :raises PyprojectMergeError: if ``content`` is not valid TOML, or the
        table cannot be added without changing anything else
    """
    data = parse_toml(content)
    if only_without_build_system and "build-system" in data:
        return None
    tool_tables = data.get("tool")
    existing = tool_tables.get(tool) if isinstance(tool_tables, dict) else None
    header = f"[tool.{_key_repr(tool)}]"
    if existing is None:
        separator = "\n" if not content or content.endswith("\n") else "\n\n"
        table = "\n".join([header, *statements]) + "\n"
        updated = content + separator + table if content else table
        parse_toml(updated)
        return updated

    blocks = _split_blocks(content)
    parent = ("tool", tool)
    if not isinstance(existing, dict) or any(
        not isinstance(value, dict) for value in existing.values()
    ):
        return None
    if any(block.parts == parent for block in blocks):
        return None
    first = next(
        (
            index
            for index, block in enumerate(blocks)
            if block.parts is not None and block.parts[: len(parent)] == parent
        ),
        None,
    )
    if first is None:
        # Only dotted keys (``[tool]`` with ``poetry.x.y = ...``) define it.
        return None

    table = "\n".join([header, *statements]) + "\n\n"
    # The comment lines right above the sub-table header describe it: keep
    # them with it. The previous block's own header line never moves.
    previous = blocks[first - 1]
    lines = previous.text.splitlines(keepends=True)
    floor = 0 if previous.name is None else 1
    split_at = len(lines)
    while split_at > floor and lines[split_at - 1].lstrip().startswith("#"):
        split_at -= 1
    head = "".join(lines[:split_at])
    if head.strip() and not head.endswith("\n\n"):
        head += "\n"
    previous.text = head + table + "".join(lines[split_at:])
    updated = "".join(block.text for block in blocks)
    statement_keys = [
        tuple(tomllib.loads(statement)) for statement in statements if statement
    ]
    _check_preserved(
        content,
        updated,
        owned_keys=[parent + key for key in statement_keys],
    )
    return updated


def append_tool_table_to_file(
    path: Union[str, "os.PathLike[str]"],
    tool: str,
    statements: Sequence[str],
    only_without_build_system: bool = False,
) -> bool:
    """
    :func:`append_tool_table` on a file, keeping its line endings.

    A missing file or one that is not valid TOML is left alone.

    :return: Whether the file was changed
    :raises OSError: if the file cannot be read or written
    :raises UnicodeDecodeError: if the file is not UTF-8
    """
    if not os.path.isfile(path):
        return False
    text, newline = read_text_preserving_newlines(path)
    try:
        updated = append_tool_table(
            text.removeprefix("\ufeff"), tool, statements, only_without_build_system
        )
    except PyprojectMergeError as e:
        debug_log(f"Not adding [tool.{tool}] to {path}: {e}", "warning")
        return False
    if updated is None:
        return False
    write_text_preserving_newlines(path, updated, newline)
    debug_log(f"Added [tool.{tool}] to {path}", "info")
    return True


__all__ = [
    "PyprojectMergeError",
    "append_tool_table",
    "append_tool_table_to_file",
    "declared_dependency_group",
    "declared_requires_python",
    "ensure_requires_python",
    "merge_pyproject_tables",
    "parse_toml",
    "render_dependency_array",
    "render_pep621_authors",
    "replace_declared_optional_dependencies",
    "replace_dependency_group",
    "replace_project_dependencies",
    "replace_project_version",
    "split_toml_tables",
    "toml_string",
    "toml_string_array",
    "update_pep621_pyproject",
]
