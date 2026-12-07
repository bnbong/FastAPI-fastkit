# --------------------------------------------------------------------------
# Test cases that keep the docs pages readable: short prose paragraphs in
# the English pages (translations follow their structure through the
# parity checks), and in every language admonitions with a translated
# title and only a few of them per page.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Set, Tuple

import pytest

from .docs_support import DOCS, EN, SAME_IN_EVERY_LOCALE, docs_blocks, locales, read
from .parity import markdown_pages, prose_words

#: The most words a prose paragraph of an English page may have (images
#: and code spans do not count). The longest paragraph had 45 words when
#: the limit was set.
MAX_PARAGRAPH_WORDS = 50

#: Paragraphs that may be longer, as (page, first words of the paragraph).
LONG_PARAGRAPHS: Set[Tuple[str, str]] = set()

#: The most admonitions ("!!!" and "???" boxes) a page may have. The pages
#: with the most had 3 when the limit was set.
MAX_ADMONITIONS_PER_PAGE = 4

#: Sections of index.md that are not reshaped like the other pages, by
#: heading text: they keep the wording of the README.
FIXED_INDEX_SECTIONS = ("Significance of FastAPI-fastkit", "License")

#: How many words of a paragraph the messages show.
SHOWN_WORDS = 8

_FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")
_LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])(\s+)\S")
_ADMONITION = re.compile(r"^(\s*)(!!!|\?\?\?\+?)(?=\s|$)(.*)$")
_TITLED = re.compile(r'^\s*[\w-]+(?:\s+[\w-]+)*\s+"([^"]*)"\s*$')
_TAB = re.compile(r"^(\s*)===\+?(?=\s|$)")
_HTML_BLOCK = re.compile(r"</?[a-zA-Z]")
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")


class Paragraph(NamedTuple):
    #: 1-based line of the paragraph's first line.
    line: int
    text: str


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def prose_paragraphs(text: str) -> List[Paragraph]:
    """
    The prose paragraphs of a page: paragraphs outside front matter, fenced
    code, generated blocks, tables, list items and HTML blocks. Paragraphs
    inside an admonition or a tab count.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    skip: Set[int] = set()
    if lines and lines[0] == "---" and "---" in lines[1:]:
        skip.update(range(lines.index("---", 1) + 1))
    for block in docs_blocks().find_blocks(text):
        skip.update(range(block.start, block.end + 1))

    paragraphs: List[Paragraph] = []
    current: Optional[List[str]] = None
    start = 0
    # Open containers as (is a list item, indent of their content).
    containers: List[Tuple[bool, int]] = []
    fence: Optional[Tuple[str, int]] = None
    # True from the first line of an HTML block to the next blank line.
    html = False

    def close() -> None:
        nonlocal current
        if current is not None:
            paragraphs.append(Paragraph(start, " ".join(current)))
        current = None

    for index, line in enumerate(lines):
        if index in skip:
            close()
            continue
        match = _FENCE.match(line)
        if fence is not None:
            marker, indent = fence
            if (
                match
                and match.group(2)[0] == marker[0]
                and len(match.group(2)) >= len(marker)
                and not match.group(3).strip()
            ) or (indent and line.strip() and _indent(line) < indent):
                fence = None
            if fence is not None or match:
                continue
        stripped = line.strip()
        if not stripped:
            close()
            html = False
            continue
        if html:
            continue
        depth = _indent(line)
        if current is None:
            while containers and containers[-1][1] > depth:
                containers.pop()
        if match and not (match.group(2)[0] == "`" and "`" in match.group(3)):
            close()
            fence = (match.group(2), len(match.group(1)))
            continue
        item = _LIST_ITEM.match(line)
        admonition = _ADMONITION.match(line) or _TAB.match(line)
        if item:
            close()
            containers.append((True, depth + len(item.group(2)) + len(item.group(3))))
            continue
        if admonition:
            close()
            containers.append((False, depth + 4))
            continue
        if current is None and _HTML_BLOCK.match(stripped):
            html = True
            continue
        if (
            _HEADING.match(line)
            or stripped.startswith("|")
            or any(is_list for is_list, _ in containers)
        ):
            close()
            continue
        if current is None:
            current, start = [], index + 1
        current.append(stripped)
    close()
    return paragraphs


def _fixed_index_lines(text: str) -> Set[int]:
    """1-based lines of the sections of index.md listed in FIXED_INDEX_SECTIONS."""
    lines = text.split("\n")
    fixed: Set[int] = set()
    level = 0
    for number, line in enumerate(lines, 1):
        heading = _HEADING.match(line)
        if heading:
            title = re.sub(r"\s*\{[^{}]*\}$", "", heading.group(2))
            if title in FIXED_INDEX_SECTIONS:
                level = len(heading.group(1))
            elif level and len(heading.group(1)) <= level:
                level = 0
        if level:
            fixed.add(number)
    return fixed


def word_count(paragraph: Paragraph) -> int:
    """The words of a paragraph, without images, code and link targets."""
    return len(prose_words(_IMAGE.sub(" ", paragraph.text)))


def english_paragraphs() -> Dict[str, List[Tuple[Paragraph, int]]]:
    """(paragraph, word count) of every English page's prose, by page."""
    found: Dict[str, List[Tuple[Paragraph, int]]] = {}
    for page in markdown_pages(EN):
        if page in SAME_IN_EVERY_LOCALE:
            continue
        text = read(EN / page)
        fixed = _fixed_index_lines(text) if page == "index.md" else set()
        found[page] = [
            (paragraph, word_count(paragraph))
            for paragraph in prose_paragraphs(text)
            if paragraph.line not in fixed and word_count(paragraph)
        ]
    return found


def _first_words(text: str) -> str:
    return " ".join(text.split()[:SHOWN_WORDS])


def _admonitions(text: str) -> List[Tuple[int, str]]:
    """(1-based line, line) of every admonition outside fenced code."""
    found = []
    fence: Optional[str] = None
    for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        match = _FENCE.match(line)
        if fence is not None:
            if (
                match
                and match.group(2).startswith(fence)
                and not match.group(3).strip()
            ):
                fence = None
            continue
        if match and not (match.group(2)[0] == "`" and "`" in match.group(3)):
            fence = match.group(2)
            continue
        if _ADMONITION.match(line):
            found.append((number, line))
    return found


def _language_pages(lang: str) -> List[Tuple[str, Path]]:
    root = DOCS / lang
    return [(f"{lang}/{page}", root / page) for page in markdown_pages(root)]


# ------------------------------------------------------------- paragraphs


def test_english_paragraphs_are_short() -> None:
    long = []
    for page, paragraphs in english_paragraphs().items():
        for paragraph, words in paragraphs:
            first = _first_words(paragraph.text)
            if words > MAX_PARAGRAPH_WORDS and (page, first) not in LONG_PARAGRAPHS:
                long.append(
                    f"en/{page}: the paragraph '{first} ...' (line "
                    f"{paragraph.line}) has {words} words, more than "
                    f"{MAX_PARAGRAPH_WORDS}; split it into shorter paragraphs "
                    f"or turn it into a list"
                )
    assert not long, "\n".join(long)


def test_long_paragraph_entries_are_on_their_page() -> None:
    known = {
        (page, _first_words(paragraph.text))
        for page, paragraphs in english_paragraphs().items()
        for paragraph, _ in paragraphs
    }
    stale = sorted(entry for entry in LONG_PARAGRAPHS if entry not in known)
    assert not stale, f"LONG_PARAGRAPHS entries no longer on their page: {stale}"


def test_english_pages_have_prose_paragraphs() -> None:
    # The parser finds the paragraphs, so the limit above checks something.
    paragraphs = english_paragraphs()
    assert sum(len(found) for found in paragraphs.values()) > 100
    assert paragraphs["learn/generate.md"]


def test_prose_paragraphs_skip_code_lists_tables_html_and_blocks() -> None:
    page = "\n".join(
        [
            "---",
            "hide:",
            "  - toc",
            "---",
            "# Title",
            "",
            '<p align="center">',
            "a logo",
            "</p>",
            "",
            "First paragraph",
            "on two lines.",
            "",
            "1. A step.",
            "",
            "    ```console",
            "    $ fastkit init",
            "    ```",
            "",
            "    More about the step.",
            "",
            "- an item",
            "  that goes on",
            "",
            "| a | b |",
            "|---|---|",
            "",
            '!!! note "Note"',
            "",
            "    Inside the box.",
            "",
            "```python",
            "",
            "text in code",
            "```",
            "",
            "<!-- fastkit:generated concepts testing -->",
            "",
            "generated text",
            "",
            "<!-- /fastkit:generated -->",
            "",
            "Last paragraph.",
        ]
    )
    assert prose_paragraphs(page) == [
        Paragraph(11, "First paragraph on two lines."),
        Paragraph(30, "Inside the box."),
        Paragraph(43, "Last paragraph."),
    ]


def test_fixed_index_sections_are_on_the_index_page() -> None:
    text = read(EN / "index.md")
    headings = {
        re.sub(r"\s*\{[^{}]*\}$", "", match.group(2))
        for match in map(_HEADING.match, text.split("\n"))
        if match
    }
    assert set(FIXED_INDEX_SECTIONS) <= headings
    assert _fixed_index_lines(text)


# ------------------------------------------------------------- admonitions


@pytest.mark.parametrize("lang", locales())
def test_admonitions_have_a_title(lang: str) -> None:
    # Without a title, Material shows the English type name ("Note") on
    # every language's site.
    untitled = [
        f"{where}: line {number}: '{line.strip()}' has no title; write "
        f"it as '!!! type \"Title\"' with the title in the page's language"
        for where, path in _language_pages(lang)
        for number, line in _admonitions(read(path))
        if not (
            (match := _TITLED.match(_ADMONITION.match(line).group(3)))
            and match.group(1).strip()
        )
    ]
    assert not untitled, "\n".join(untitled)


@pytest.mark.parametrize("lang", locales())
def test_pages_have_few_admonitions(lang: str) -> None:
    crowded = []
    for where, path in _language_pages(lang):
        count = len(_admonitions(read(path)))
        if count > MAX_ADMONITIONS_PER_PAGE:
            crowded.append(
                f"{where}: {count} admonitions, more than "
                f"{MAX_ADMONITIONS_PER_PAGE}; keep the text in paragraphs and "
                f"lists, and use a box only for what the reader must not miss"
            )
    assert not crowded, "\n".join(crowded)


def test_admonition_titles_are_recognised() -> None:
    def titled(line: str) -> bool:
        match = _TITLED.match(_ADMONITION.match(line).group(3))
        return bool(match and match.group(1).strip())

    assert titled('!!! note "Note"')
    assert titled('    ??? tip "참고"')
    assert titled('???+ warning inline end "Achtung"')
    assert not titled("!!! note")
    assert not titled('!!! note ""')
    assert not titled("!!! note Title")
    text = '!!! note "A"\n\n```markdown\n!!! tip\n```\n\n=== "Tab"\n'
    assert _admonitions(text) == [(1, '!!! note "A"')]
