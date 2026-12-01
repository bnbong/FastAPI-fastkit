# --------------------------------------------------------------------------
# Minimal ``.env`` reader for ``fastkit doctor``.
#
# Enough of the dotenv format to find variable names and compare values
# (``KEY=value``, ``export KEY=value``, single and double quotes with
# backslash-escaped quote characters, values spanning several lines,
# inline comments, commented-out assignments), and to write a
# ``.env.example`` that never carries a real value.
#
# ``build_env_example`` fails closed: it drops every comment of the source
# file, keeps a value only for an allow-listed variable whose value matches
# a strict "obviously a setting" shape, and blanks everything else. Values
# are only compared, never returned for display.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from .known import NON_SECRET_ENV_NAMES

_ASSIGNMENT = re.compile(
    r"^(?P<lead>[ \t]*(?:#[ \t]*)?)(?P<export>export[ \t]+)?"
    r"(?P<key>[A-Za-z_][A-Za-z0-9_.]*)[ \t]*=(?P<value>.*)$"
)

#: A run of characters long and mixed enough to be a generated secret.
_SECRET_TOKEN = re.compile(r"[A-Za-z0-9_\-+/=.~]{20,}")

#: Longest value ``.env.example`` may keep.
MAX_KEPT_VALUE_LENGTH = 200

#: Characters a kept value may contain at all (no ``@``, quotes, ``#``,
#: ``$``, ``\``, ``%``, ``!``, ...).
_SAFE_VALUE_CHARS = re.compile(r"^[A-Za-z0-9_.,:/*\[\]\" -]*$")

#: The shapes one comma- or space-separated part of a kept value may have.
_SAFE_PARTS = (
    re.compile(r"^[A-Za-z0-9_.*-]+$"),  # word, number, host name, level
    re.compile(r"^[A-Za-z0-9.-]+:[0-9]{1,5}$"),  # host:port
    re.compile(r"^/[A-Za-z0-9._~/-]*$"),  # path such as /api/v1
    # URL without user info: scheme://host[:port][/path]
    re.compile(
        r"^[A-Za-z][A-Za-z0-9+.-]*://[A-Za-z0-9.-]+(?::[0-9]{1,5})?"
        r"(?:/[A-Za-z0-9._~/-]*)?$"
    ),
)

#: Segment separators used when looking for credential-like pieces.
_SEGMENT_SPLIT = re.compile(r"[/.:,\s\[\]\"]+")

_HEADER = (
    "# Written by `fastkit doctor --fix` from .env. Comments and values were\n"
    "# removed, except for settings that are never secret; fill in your own.\n"
)


@dataclass(frozen=True)
class EnvEntry:
    """One ``KEY=value`` assignment of a dotenv file.

    ``closed`` is False for a quoted value whose closing quote never came
    (the rest of the file was swallowed); ``multiline`` is True when the
    value spans more than one line.
    """

    line: int
    key: str
    value: str
    commented: bool
    export: bool = False
    multiline: bool = False
    closed: bool = True


def _scan_quoted(text: str, start: int, quote: str) -> Tuple[str, Optional[int]]:
    """Read a quoted value from ``text[start:]`` up to the closing ``quote``.

    A backslash escapes the next character (so ``\\"`` inside double quotes
    and ``\\'`` inside single quotes do not close the value).

    :return: ``(value, index just past the closing quote)``; the index is
        None when the text ends before the quote is closed
    """
    out: List[str] = []
    index = start
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            following = text[index + 1]
            out.append(following if following in (quote, "\\") else char + following)
            index += 2
            continue
        if char == quote:
            return "".join(out), index + 1
        out.append(char)
        index += 1
    return "".join(out), None


def _unquoted(raw: str) -> str:
    """Value of an unquoted assignment: up to an inline `` #`` comment."""
    text = raw.strip()
    match = re.search(r"[ \t]#", text)
    if match:
        text = text[: match.start()]
    return text.strip()


def parse_env(text: str) -> List[EnvEntry]:
    """Every assignment in a dotenv file, commented-out ones included.

    A small state machine: a quoted value continues until the same quote
    character closes it (backslash escapes honoured), so lines inside a
    multi-line value are never mistaken for assignments or comments. A
    commented-out assignment never opens a multi-line value. A UTF-8 byte
    order mark before the first line is ignored.
    """
    if text.startswith("﻿"):
        text = text[1:]
    lines = text.split("\n")
    entries: List[EnvEntry] = []
    index = 0
    while index < len(lines):
        number = index + 1
        line = lines[index].rstrip("\r")
        index += 1
        match = _ASSIGNMENT.match(line)
        if not match:
            continue
        commented = "#" in match.group("lead")
        raw = match.group("value").lstrip(" \t")
        value: str
        multiline = False
        closed = True
        if raw[:1] in ("'", '"') and not commented:
            quote = raw[0]
            buffer = raw
            value, end = _scan_quoted(buffer, 1, quote)
            while end is None and index < len(lines):
                multiline = True
                buffer += "\n" + lines[index].rstrip("\r")
                index += 1
                value, end = _scan_quoted(buffer, 1, quote)
            closed = end is not None
        elif raw[:1] in ("'", '"'):
            value, end = _scan_quoted(raw, 1, raw[0])
            closed = end is not None
        else:
            value = _unquoted(raw)
        entries.append(
            EnvEntry(
                line=number,
                key=match.group("key"),
                value=value,
                commented=commented,
                export=bool(match.group("export")),
                multiline=multiline,
                closed=closed,
            )
        )
    return entries


def _char_classes(token: str) -> int:
    return sum(
        (
            any(c.islower() for c in token),
            any(c.isupper() for c in token),
            any(c.isdigit() for c in token),
        )
    )


def looks_like_secret(value: str) -> bool:
    """Heuristic: does a value look like a credential rather than a setting?"""
    if "@" in value:
        return True  # user info (``user:pass@host``), with or without scheme
    for token in _SECRET_TOKEN.findall(value):
        if _char_classes(token) >= 2:
            return True
    for segment in _SEGMENT_SPLIT.split(value):
        if len(segment) >= 32 or (len(segment) >= 16 and _char_classes(segment) >= 2):
            return True
    return False


def is_safe_value(value: str) -> bool:
    """Whether a value has the strict shape of a non-secret setting.

    Short, no ``@`` or other credential punctuation, every comma- or
    space-separated part a plain word, ``host:port``, a path or a URL
    without user info, and nothing that looks like a generated token.
    """
    if len(value) > MAX_KEPT_VALUE_LENGTH or not _SAFE_VALUE_CHARS.match(value):
        return False
    if looks_like_secret(value):
        return False
    parts = [part for part in re.split(r"[,\s]+", value.strip("[]")) if part]
    for part in parts:
        part = part.strip('"')
        if not part:
            continue
        if not any(shape.match(part) for shape in _SAFE_PARTS):
            return False
    return True


def keeps_value(key: str, value: str) -> bool:
    """Whether ``.env.example`` may keep this variable's value."""
    return key in NON_SECRET_ENV_NAMES and is_safe_value(value)


def build_env_example(text: str) -> Tuple[str, List[str], List[str]]:
    """
    Turn the text of ``.env`` into a ``.env.example``.

    The result is a neutral header followed by one ``KEY=`` line per active
    variable, in the order of the source (blank lines between groups are
    kept). Comments and commented-out assignments are dropped. A value is
    kept only for a variable in
    :data:`~fastapi_fastkit.backend.doctor.known.NON_SECRET_ENV_NAMES`
    whose value is on one line and passes :func:`is_safe_value`.

    :param text: ``.env`` text with ``\\n`` line endings
    :return: ``(example text, kept keys, blanked keys)``
    """
    out: List[str] = []
    kept: List[str] = []
    blanked: List[str] = []
    seen = set()
    entries = [entry for entry in parse_env(text) if not entry.commented]
    source = text[1:] if text.startswith("﻿") else text
    lines = source.split("\n")
    previous_end = 0
    for entry in entries:
        gap = lines[previous_end : entry.line - 1]
        if out and any(not line.strip() for line in gap):
            out.append("")
        previous_end = entry.line + (entry.value.count("\n") if entry.multiline else 0)
        if entry.key in seen:
            continue
        seen.add(entry.key)
        prefix = f"{'export ' if entry.export else ''}{entry.key}="
        if entry.closed and not entry.multiline and keeps_value(entry.key, entry.value):
            out.append(f"{prefix}{entry.value}")
            kept.append(entry.key)
        else:
            out.append(prefix)
            blanked.append(entry.key)

    while out and out[-1] == "":
        out.pop()
    body = "\n".join(out)
    return _HEADER + (body + "\n" if body else ""), kept, blanked


def find_env_value_keys(text: str, values: "frozenset[str]") -> List[str]:
    """Names of active (not commented) variables whose value is in ``values``."""
    seen: List[str] = []
    for entry in parse_env(text):
        if entry.commented or entry.value.strip() not in values:
            continue
        if entry.key not in seen:
            seen.append(entry.key)
    return seen


__all__ = [
    "EnvEntry",
    "MAX_KEPT_VALUE_LENGTH",
    "build_env_example",
    "find_env_value_keys",
    "is_safe_value",
    "keeps_value",
    "looks_like_secret",
    "parse_env",
]
