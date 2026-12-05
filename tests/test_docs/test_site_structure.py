# --------------------------------------------------------------------------
# Test cases for the structure of the English documentation: the nav and the
# pages agree, the Learn pages link the FastAPI documentation through
# generated blocks, and pages hold no PR references. No page in any
# language uses termy blocks, whose assets were removed.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from typing import List

import pytest

from .docs_support import (
    DOCS,
    EN,
    ROOT,
    docs_blocks,
    english_pages,
    locales,
    nav,
    nav_pages,
    read,
)

LEARN_PAGES = (
    "learn/generate.md",
    "learn/understand.md",
    "learn/extend.md",
    "learn/test.md",
    "learn/migrate.md",
    "learn/deploy.md",
)

#: FastAPI documentation pages a page may link outside the generated
#: ``concepts`` blocks although the catalog has no concept for them.
ALLOWED_FASTAPI_LINKS = frozenset(
    {
        "https://fastapi.tiangolo.com/advanced/testing-dependencies/",
        "https://fastapi.tiangolo.com/deployment/https/",
    }
)

#: Pull request links that are not references to this project's PRs (the
#: maintainer's "Significance of FastAPI-fastkit" section, kept verbatim).
ALLOWED_PULL_LINKS = frozenset(
    {
        "https://github.com/fastapi/fastapi/pull/11522",
    }
)

FASTAPI_URL = re.compile(r"https://fastapi\.tiangolo\.com/[^\s)\]>\"'`]*")
PULL_LINK = re.compile(r"https?://github\.com/[^\s)\]>\"'`]*?/pull/\d+")
#: "#123" as a PR or issue number; not "&#123;", "/#1" or "#1-install".
PR_NUMBER = re.compile(r"(?<![\w&/])#\d+\b(?!-)")


def _without_generated_blocks(text: str) -> str:
    module = docs_blocks()
    lines = text.replace("\r\n", "\n").split("\n")
    for block in reversed(module.find_blocks(text)):
        del lines[block.start : block.end + 1]
    return "\n".join(lines)


# ------------------------------------------------------------------ nav


def test_every_nav_entry_is_an_english_page() -> None:
    missing = [page for page in nav_pages() if not (EN / page).is_file()]
    assert not missing, missing


def test_nav_lists_each_page_once() -> None:
    pages = nav_pages()
    assert len(pages) == len(set(pages))


def test_every_english_page_is_in_the_nav() -> None:
    orphans = set(english_pages()) - set(nav_pages())
    assert not orphans, sorted(orphans)


def test_nav_sections() -> None:
    sections = []
    for path, _ in nav():
        if len(path) > 1 and path[0] not in sections:
            sections.append(path[0])
    assert sections == ["Start", "Learn", "How-to", "Reference", "Contributing"]
    assert nav()[0] == (("Home",), "index.md")
    assert nav()[-1] == (("Changelog",), "changelog.md")
    learn = [page for path, page in nav() if path[0] == "Learn"]
    assert learn == list(LEARN_PAGES)


# ------------------------------------------------------------ page rules


@pytest.mark.parametrize("page", LEARN_PAGES)
def test_learn_page_has_a_concepts_block(page: str) -> None:
    blocks = docs_blocks().find_blocks(read(EN / page))
    assert any(block.name == "concepts" for block in blocks), page


def test_fastapi_links_come_from_the_catalog() -> None:
    from fastapi_fastkit.catalog import load_catalog

    allowed = {c.url for c in load_catalog().concepts} | ALLOWED_FASTAPI_LINKS
    found = []
    for page in english_pages():
        text = _without_generated_blocks(read(EN / page))
        for url in FASTAPI_URL.findall(text):
            if url.split("#", 1)[0] not in allowed:
                found.append(f"{page}: {url}")
    assert not found, found


def test_no_termy_blocks() -> None:
    # The terminal animation assets are gone, so a termy block in any
    # language would render as a plain code block.
    found = [
        f"{lang}/{page}"
        for lang in ("en",) + locales()
        for page in english_pages()
        if (DOCS / lang / page).is_file() and "termy" in read(DOCS / lang / page)
    ]
    assert not found, found


def test_no_terminal_animation_assets() -> None:
    mkdocs = read(ROOT / "mkdocs.yml")
    assert "termynal" not in mkdocs
    for name in ("css/termynal.css", "js/termynal.js", "js/custom.js"):
        assert not (DOCS / name).exists(), name


def _pr_references(text: str) -> List[str]:
    links = [link for link in PULL_LINK.findall(text) if link not in ALLOWED_PULL_LINKS]
    return links + PR_NUMBER.findall(text)


def test_no_pr_references_in_english_pages() -> None:
    found = {}
    for page in english_pages():
        references = _pr_references(read(EN / page))
        if references:
            found[page] = references
    assert not found, found


def test_no_pr_references_in_readme() -> None:
    assert not _pr_references(read(ROOT / "README.md"))


def test_no_pr_references_in_the_v2_changelog() -> None:
    text = read(ROOT / "CHANGELOG.md")
    match = re.search(r"^## v2\.0\.0\b.*?(?=^## |\Z)", text, flags=re.M | re.S)
    assert match, "no '## v2.0.0' section"
    assert not _pr_references(match.group(0))


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Fixed in (#97).", ["#97"]),
        ("See https://github.com/bnbong/FastAPI-fastkit/pull/98.", None),
        ("[Install](#1-install) and &#123; and /#2", []),
        (
            "[motivation](https://github.com/fastapi/fastapi/pull/11522#issuecomment-1)",
            [],
        ),
    ],
)
def test_pr_reference_patterns(text: str, expected: object) -> None:
    found = _pr_references(text)
    if expected is None:
        assert found == ["https://github.com/bnbong/FastAPI-fastkit/pull/98"]
    else:
        assert found == expected
