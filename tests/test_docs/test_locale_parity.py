# --------------------------------------------------------------------------
# Test cases for translated docs: every language that is not pending
# (docs_support.PENDING_LOCALES) has the English pages with the same code,
# structure, images, links and anchors, translated prose and its own
# generated-block words. Temporary trees show that each check catches its
# problem; the English tree's anchors are checked so that links keep working
# once the headings are translated.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from pathlib import Path
from typing import Callable, Dict, List

import pytest

from . import docs_support
from .docs_support import (
    DOCS,
    EN,
    PENDING_LOCALES,
    SAME_IN_EVERY_LOCALE,
    UNCHANGED_IN_TRANSLATIONS,
    docs_blocks,
    english_pages,
    locales,
    nav_labels,
    nav_translations,
    read,
    redirects,
)
from .parity import (
    check_locale,
    fragment_problems,
    headings_problems,
    is_external,
    nav_problems,
    normalise,
    parse_page,
    sentences,
    slug,
)

blocks = docs_blocks()


# ------------------------------------------------------------ the docs tree


def test_pending_locales_are_docs_languages() -> None:
    assert len(set(PENDING_LOCALES)) == len(PENDING_LOCALES)
    assert set(PENDING_LOCALES) <= set(locales())
    assert "en" not in PENDING_LOCALES


@pytest.mark.parametrize("lang", locales())
def test_translated_language_matches_english(lang: str) -> None:
    if lang in PENDING_LOCALES:
        pytest.skip(f"{lang} is not translated yet (PENDING_LOCALES)")
    problems = check_locale(DOCS, lang)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("lang", locales())
def test_generated_block_words_of_a_language(lang: str) -> None:
    # A translated language has every word of the blocks; a pending one may
    # have a partial entry, which must still use the English placeholders.
    complete = lang not in PENDING_LOCALES
    problems = headings_problems(lang, blocks.HEADINGS, complete=complete)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("lang", locales())
def test_menu_labels_of_a_language(lang: str) -> None:
    # A translated language translates every section and page label of the
    # menu; a pending one may list some, but only labels the nav has.
    complete = lang not in PENDING_LOCALES
    problems = nav_problems(
        lang, nav_labels(), nav_translations(lang), complete=complete
    )
    assert not problems, "\n".join(problems)


def test_nav_problems_name_missing_and_unknown_labels() -> None:
    labels = ["Home", "Start", "Installation"]
    translations = {"Home": "홈", "Start": " ", "Old Page": "옛 페이지"}
    assert nav_problems("ko", labels, translations) == [
        "mkdocs.yml: nav_translations of 'ko' lacks 'Start'; add its translation",
        "mkdocs.yml: nav_translations of 'ko' lacks 'Installation'; add its "
        "translation",
        "mkdocs.yml: nav_translations of 'ko' has 'Old Page', which the nav "
        "lacks; remove it",
    ]
    assert nav_problems("ko", labels, translations, complete=False) == [
        "mkdocs.yml: nav_translations of 'ko' has 'Old Page', which the nav "
        "lacks; remove it",
    ]
    assert "Installation" in nav_labels() and "Start" in nav_labels()


def test_english_fragment_links_resolve() -> None:
    pages = {page: parse_page(read(EN / page)) for page in english_pages()}
    assert fragment_problems("en", pages) == []


def _linked_anchors() -> List[tuple[str, str, str]]:
    """(linking page or 'REDIRECTS', target page, fragment) of the English docs."""
    found = []
    for page in english_pages():
        for target in parse_page(read(EN / page)).links:
            if is_external(target) or "#" not in target:
                continue
            resolved, _, fragment = normalise(target, page).partition("#")
            if resolved.endswith(".md"):
                found.append((page, resolved, fragment))
    for new in redirects().REDIRECTS.values():
        path, _, fragment = new.partition("#")
        if fragment:
            found.append(("REDIRECTS", path + ".md", fragment))
    return found


def test_linked_english_headings_have_explicit_ids() -> None:
    # A translated heading gets another automatic id; only an explicit
    # "{#id}" survives translation, so every linked heading needs one.
    assert _linked_anchors()
    missing = []
    for source, target, fragment in _linked_anchors():
        ids = {h.explicit_id for h in parse_page(read(EN / target)).headings}
        if fragment not in ids:
            missing.append(f"{source} -> {target}#{fragment}")
    assert not missing, missing


def test_english_pages_use_inline_links_and_close_every_fence() -> None:
    # The parity checks compare inline links; a reference-style link in a
    # translation is reported because English uses none.
    found = []
    for page in english_pages():
        parsed = parse_page(read(EN / page))
        if parsed.reference_links:
            found.append(f"{page}: {parsed.reference_links}")
        if parsed.unclosed_fence is not None:
            found.append(f"{page}: fence at line {parsed.unclosed_fence} not closed")
    assert not found, found


def test_only_the_changelog_includes_a_file() -> None:
    # mdx_include expands "{!file!}" even inside a code span; a page that
    # shows the syntax writes "\\{!file!}".
    found = [
        page
        for page in english_pages()
        if page not in SAME_IN_EVERY_LOCALE
        and re.search(r"(?<!\\)\{!", read(EN / page))
    ]
    assert not found, found


def test_unchanged_texts_are_on_their_english_page() -> None:
    stale = []
    for page, texts in UNCHANGED_IN_TRANSLATIONS.items():
        parsed = parse_page(read(EN / page))
        known = {row.text for row in parsed.rows} | {
            sentence
            for block in parsed.blocks
            for sentence in sentences(" ".join(block.split()))
        }
        stale.extend(f"{page}: {text}" for text in texts if text not in known)
    assert not stale, stale


def test_every_english_image_has_alt_text() -> None:
    missing = [
        f"{page}: {target}"
        for page in english_pages()
        for target, alt in parse_page(read(EN / page)).images
        if not alt
    ]
    assert not missing, missing


# ------------------------------------------------------------- the parser


def test_parse_page_reads_the_parts_that_must_match() -> None:
    page = parse_page(EN_PAGE.replace("{en_block}", _body("en")))
    assert page.front_matter == "hide:\n  - toc"
    assert page.markers == ["concepts testing"]
    assert [(f.info, f.body) for f in page.fences] == [
        ("console", "$ fastkit init"),
        ('python title="main.py"', "app = FastAPI()"),
    ]
    assert [(h.level, h.text, h.explicit_id) for h in page.headings] == [
        (1, "Guide", None),
        (2, "Run it", "run-it"),
        (2, "The `[tool]` table", None),
    ]
    assert page.admonitions == ["!!! warning"]
    assert page.images == [("../img/shot.png", "A terminal running fastkit init")]
    assert set(page.links) == {
        "other.md#details",
        "#run-it",
        "http://127.0.0.1:8000/docs",
    }  # the link inside the generated block is not the page's own
    assert {"run-it", "the-tool-table", "guide"} <= page.anchors


def test_parse_page_counts_paragraphs_list_items_and_table_cells() -> None:
    page = parse_page(EN_OTHER)
    assert page.blocks == [
        "The details of every step are here.",
        "- First, read the [guide](guide.md) from the top.",
        "- Then run the [guide](guide.md) commands in order.",
        "Run it:",
    ]
    assert page.block_sections == [2, 2, 2, 2]
    assert [len(row.cells) for row in page.rows] == [2, 2, 2, 2]
    assert page.rows[2].cells == ("CODE", "Creates a new project in a folder.")
    assert [(f.info, f.body) for f in page.fences] == [("console", "$ fastkit doctor")]
    assert page.links == ["guide.md", "guide.md"]


def test_parse_page_ids_follow_python_markdown_toc() -> None:
    text = (
        "# Setup\n\n## Setup\n\n## 설치\n\n## 설치\n\n## Setup {#setup_1}\n\n"
        "## **Bold** &amp; `code`\n\n<a id='top'></a>\n"
    )
    page = parse_page(text)
    assert page.anchors == {
        "setup",
        "setup_1",
        "setup_2",
        "_1",
        "_2",
        "bold-code",
        "top",
    }


def test_parse_page_reports_reference_links_and_unclosed_fences() -> None:
    page = parse_page(
        "# T\n\nSee [the guide][g].\n\n[g]: guide.md\n\n```python\nx = 1\n"
    )
    assert page.reference_links == ["[g]:", "[g]"]
    assert page.links == ["guide.md"]
    assert page.unclosed_fence == 7 and page.fences == []


def test_parse_page_ends_an_indented_fence_with_its_container() -> None:
    text = "!!! note\n    ```console\n    $ fastkit doctor\n\nAfter the note.\n"
    page = parse_page(text)
    assert [(f.body, f.line) for f in page.fences] == [("$ fastkit doctor\n", 2)]
    assert page.unclosed_fence is None
    assert page.blocks == ["After the note."]


def test_parse_page_ignores_markers_and_links_inside_code() -> None:
    text = (
        "# T\n\n"
        "Use `[x](nowhere.md)` here.\n\n"
        "```markdown\n<!-- fastkit:generated levels -->\n[y](gone.md)\n```\n"
    )
    page = parse_page(text)
    assert page.markers == [] and page.links == []


@pytest.mark.parametrize(
    "heading, expected",
    [
        ("Configurations saved by fastkit 1.x", "configurations-saved-by-fastkit-1x"),
        ("The `[tool.fastapi-fastkit]` block", "the-toolfastapi-fastkit-block"),
        ("[Link](x.md) text", "link-text"),
        ("설치하기", ""),
    ],
)
def test_slug_follows_python_markdown(heading: str, expected: str) -> None:
    assert slug(heading) == expected


@pytest.mark.parametrize(
    "target, page, expected",
    [
        ("other.md", "how-to/a.md", "how-to/other.md"),
        ("./other.md#x", "how-to/a.md", "how-to/other.md#x"),
        (
            "../reference/cli.md#fastkit-init",
            "how-to/a.md",
            "reference/cli.md#fastkit-init",
        ),
        ("#top", "how-to/a.md", "how-to/a.md#top"),
        ("../installation/", "start/web-generator.md", "installation/"),
        ("https://example.com/a#b", "a.md", "https://example.com/a#b"),
    ],
)
def test_normalise(target: str, page: str, expected: str) -> None:
    assert normalise(target, page) == expected


# --------------------------------------------------------- temporary trees

EN_PAGE = """---
hide:
  - toc
---
# Guide

Start the server and open the page in your browser.

![A terminal running fastkit init](../img/shot.png)

## Run it {#run-it}

Run the command below in an empty folder first:

```console
$ fastkit init
```

!!! warning
    The command overwrites nothing and stops when the folder exists.

See [the details](other.md#details) and [the steps above](#run-it), or
open <http://127.0.0.1:8000/docs> in a browser window.

## The `[tool]` table

```python title="main.py"
app = FastAPI()
```

<!-- fastkit:generated concepts testing -->
{en_block}<!-- /fastkit:generated -->
"""

KO_PAGE = """---
hide:
  - toc
---
# 안내

서버를 시작하고 브라우저에서 페이지를 여세요.

![fastkit init을 실행한 터미널](../img/shot.png)

## 실행하기 {#run-it}

먼저 빈 폴더에서 아래 명령을 실행하세요:

```console
$ fastkit init
```

!!! warning
    이 명령은 아무것도 덮어쓰지 않으며, 폴더가 이미 있으면 멈춥니다.

[자세한 내용](other.md#details)과 [위의 단계](#run-it)를 보거나,
브라우저 창에서 <http://127.0.0.1:8000/docs>를 여세요.

## `[tool]` 표

```python title="main.py"
app = FastAPI()
```

<!-- fastkit:generated concepts testing -->
{ko_block}<!-- /fastkit:generated -->
"""

EN_OTHER = """# Other page

## Details {#details}

The details of every step are here.

- First, read the [guide](guide.md) from the top.
- Then run the [guide](guide.md) commands in order.

| Command | What it does |
|---|---|
| `fastkit init` | Creates a new project in a folder. |
| `fastkit doctor` | Checks the project. |

!!! note
    Run it:

    ```console
    $ fastkit doctor
    ```
"""

KO_OTHER = """# 다른 페이지

## 자세히 {#details}

모든 단계의 자세한 내용이 여기 있습니다.

- 먼저 [안내](guide.md)를 처음부터 읽으세요.
- 그다음 [안내](guide.md)의 명령을 순서대로 실행하세요.

| 명령 | 하는 일 |
|---|---|
| `fastkit init` | 폴더에 새 프로젝트를 만듭니다. |
| `fastkit doctor` | 프로젝트를 검사합니다. |

!!! note
    실행하세요:

    ```console
    $ fastkit doctor
    ```
"""
CHANGELOG = "{!CHANGELOG.md!}\n"


def _write(root: Path, rel: str, text: str) -> None:
    path = root.joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _tree(tmp_path: Path, ko: Dict[str, str]) -> Path:
    _write(tmp_path, "en/learn/guide.md", EN_PAGE.replace("{en_block}", _body("en")))
    _write(tmp_path, "en/learn/other.md", EN_OTHER)
    _write(tmp_path, "en/changelog.md", CHANGELOG)
    for rel, text in ko.items():
        _write(tmp_path, "ko/" + rel, text)
    return tmp_path


def _body(lang: str) -> str:
    return blocks.render("concepts", "testing", lang) + "\n"


def _good() -> Dict[str, str]:
    return {
        "learn/guide.md": KO_PAGE.replace("{ko_block}", _body("ko")),
        "learn/other.md": KO_OTHER,
        "changelog.md": CHANGELOG,
    }


def test_good_translation_passes(tmp_path: Path) -> None:
    assert check_locale(_tree(tmp_path, _good()), "ko") == []


def test_crlf_translation_passes(tmp_path: Path) -> None:
    pages = {rel: text.replace("\n", "\r\n") for rel, text in _good().items()}
    assert check_locale(_tree(tmp_path, pages), "ko") == []


def _guide(change: Callable[[str], str]) -> Dict[str, str]:
    pages = _good()
    pages["learn/guide.md"] = change(pages["learn/guide.md"])
    return pages


def _other(change: Callable[[str], str]) -> Dict[str, str]:
    pages = _good()
    pages["learn/other.md"] = change(pages["learn/other.md"])
    return pages


def _swap(old: str, new: str) -> Callable[[str], str]:
    def change(text: str) -> str:
        assert old in text, old
        return text.replace(old, new, 1)

    return change


#: id -> (pages of the translated tree, text every expected message holds)
DEVIATIONS: Dict[str, tuple[Callable[[], Dict[str, str]], List[str]]] = {
    "missing page": (
        lambda: {k: v for k, v in _good().items() if k != "learn/other.md"},
        ["ko/learn/other.md: missing; translate docs/en/learn/other.md"],
    ),
    "old page": (
        lambda: {**_good(), "user-guide/quick-start.md": "# 빠른 시작\n"},
        ["ko/user-guide/quick-start.md: not an English page; delete it"],
    ),
    "changelog differs": (
        lambda: {**_good(), "changelog.md": "# 변경 로그\n"},
        ["ko/changelog.md: must be the same file as docs/en/changelog.md"],
    ),
    "front matter": (
        lambda: _guide(_swap("  - toc\n", "  - navigation\n")),
        ["ko/learn/guide.md: the front matter differs from English"],
    ),
    "generated block args": (
        lambda: _guide(_swap("concepts testing -->", "concepts first-steps -->")),
        [
            "ko/learn/guide.md: generated blocks differ from English "
            "(item 1 is 'concepts first-steps' here, 'concepts testing' in English)",
            "ko/learn/guide.md: generated block 'concepts' is not rendered for "
            "ko; run python scripts/docs_blocks.py --lang ko",
        ],
    ),
    "generated block not rendered for the language": (
        lambda: _guide(_swap(_body("ko"), _body("en"))),
        [
            "ko/learn/guide.md: generated block 'concepts' is not rendered for "
            "ko; run python scripts/docs_blocks.py --lang ko"
        ],
    ),
    "broken markers": (
        lambda: _guide(_swap("<!-- /fastkit:generated -->\n", "")),
        [
            "ko/learn/guide.md: broken generated block markers (line 31: block "
            "'concepts' is not closed); copy the marker lines from "
            "docs/en/learn/guide.md"
        ],
    ),
    "code changed": (
        lambda: _guide(_swap("$ fastkit init\n", "$ fastkit init --name shop\n")),
        [
            "ko/learn/guide.md: code block 1 (line 15, ```console) differs from "
            "the English one (```console, line 15 of docs/en/learn/guide.md); "
            "code blocks stay exactly as in English"
        ],
    ),
    "code info string changed": (
        lambda: _guide(_swap('```python title="main.py"', "```python")),
        ["ko/learn/guide.md: code block 2 (line 27, ```python) differs"],
    ),
    "code block dropped": (
        lambda: _guide(_swap('```python title="main.py"\napp = FastAPI()\n```\n', "")),
        ["ko/learn/guide.md: 1 code blocks, 2 in English"],
    ),
    "heading level": (
        lambda: _guide(_swap("## `[tool]` 표", "### `[tool]` 표")),
        [
            "ko/learn/guide.md: headings differ from English (levels: item 3 is "
            "'3' here, '2' in English)"
        ],
    ),
    "heading id dropped": (
        lambda: _guide(_swap("## 실행하기 {#run-it}", "## 실행하기")),
        [
            "ko/learn/guide.md: heading 2 ('## Run it' in English) has the id "
            "None here, 'run-it' in English; keep each '{#id}' on the heading "
            "that translates its English heading",
            "ko/learn/guide.md: link '#run-it' points to an anchor that "
            "docs/ko/learn/guide.md lacks; keep the '{#run-it}'",
        ],
    ),
    "linked heading id dropped on another page": (
        lambda: {**_good(), "learn/other.md": KO_OTHER.replace(" {#details}", "")},
        [
            "ko/learn/other.md: heading 2 ('## Details' in English) has the id None",
            "ko/learn/guide.md: link 'other.md#details' points to an anchor that "
            "docs/ko/learn/other.md lacks",
        ],
    ),
    "admonition type": (
        lambda: _guide(_swap("!!! warning", "!!! note")),
        [
            "ko/learn/guide.md: admonitions and tabs differ from English (item 1 "
            "is '!!! note' here, '!!! warning' in English)"
        ],
    ),
    "image target": (
        lambda: _guide(_swap("../img/shot.png", "../img/shot-ko.png")),
        ["ko/learn/guide.md: images differ from English"],
    ),
    "image without alt text": (
        lambda: _guide(_swap("![fastkit init을 실행한 터미널]", "![]")),
        ["ko/learn/guide.md: image ../img/shot.png has no alt text"],
    ),
    "relative link changed": (
        lambda: _guide(_swap("(other.md#details)", "(other.md)")),
        [
            "ko/learn/guide.md: links of the English page are missing: "
            "['learn/other.md#details']",
            "ko/learn/guide.md: links not on the English page: ['learn/other.md']",
        ],
    ),
    "external link changed": (
        lambda: _guide(
            _swap("<http://127.0.0.1:8000/docs>", "<http://localhost:8000/docs>")
        ),
        [
            "links of the English page are missing: ['http://127.0.0.1:8000/docs']",
            "links not on the English page: ['http://localhost:8000/docs']",
        ],
    ),
    "page left in English": (
        lambda: {
            **_good(),
            "learn/other.md": EN_OTHER,
        },
        ["ko/learn/other.md: the page is the English text; translate it"],
    ),
    "one sentence left in English": (
        lambda: _guide(
            _swap(
                "먼저 빈 폴더에서 아래 명령을 실행하세요:",
                "Run the command below in an empty folder first:",
            )
        ),
        [
            "ko/learn/guide.md: 1 sentence or table row is still in English ('Run "
            "the command below in an empty folder first:'); translate it"
        ],
    ),
    "two sentences left in English": (
        lambda: _guide(
            lambda text: text.replace(
                "먼저 빈 폴더에서 아래 명령을 실행하세요:",
                "Run the command below in an empty folder first:",
            ).replace(
                "서버를 시작하고 브라우저에서 페이지를 여세요.",
                "Start the server and open the page in your browser.",
            )
        ),
        [
            "ko/learn/guide.md: 2 sentences or table rows are still in English "
            "('Start the server"
        ],
    ),
    "untranslated alt text": (
        lambda: _guide(
            _swap("fastkit init을 실행한 터미널", "A terminal running fastkit init")
        ),
        [
            "ko/learn/guide.md: 1 sentence or table row is still in English ('![A "
            "terminal running"
        ],
    ),
    "English sentence rewrapped": (
        lambda: _guide(
            _swap(
                "먼저 빈 폴더에서 아래 명령을 실행하세요:",
                "Run the command below\nin an empty folder first:",
            )
        ),
        [
            "ko/learn/guide.md: 1 sentence or table row is still in English ('Run "
            "the command below in an empty folder first:')"
        ],
    ),
    "heading id moved to another heading": (
        lambda: _guide(
            lambda text: text.replace("## 실행하기 {#run-it}", "## 실행하기").replace(
                "## `[tool]` 표", "## `[tool]` 표 {#run-it}"
            )
        ),
        [
            "ko/learn/guide.md: heading 2 ('## Run it' in English) has the id None "
            "here, 'run-it' in English",
            "ko/learn/guide.md: heading 3 ('## The `[tool]` table' in English) has "
            "the id 'run-it' here, None in English",
        ],
    ),
    "paragraph dropped": (
        lambda: _other(_swap("모든 단계의 자세한 내용이 여기 있습니다.\n\n", "")),
        [
            "ko/learn/other.md: 3 paragraphs and list items, 4 in English; first "
            "difference under heading 2 ('## Details' in English): 3 here, 4 in "
            "English; translate each paragraph and list item of "
            "docs/en/learn/other.md as one paragraph or list item"
        ],
    ),
    "two list items merged": (
        lambda: _other(_swap("읽으세요.\n- 그다음", "읽으세요. 그다음")),
        [
            "ko/learn/other.md: 3 paragraphs and list items, 4 in English; first "
            "difference under heading 2"
        ],
    ),
    "duplicate link dropped": (
        lambda: _other(_swap("[안내](guide.md)의", "안내의")),
        [
            "ko/learn/other.md: links of the English page are missing: "
            "['learn/guide.md']"
        ],
    ),
    "reference-style link": (
        lambda: _other(
            lambda text: text.replace("[안내](guide.md)를", "[안내][g]를").replace(
                "\n\n| 명령", "\n\n[g]: guide.md\n\n| 명령"
            )
        ),
        [
            "ko/learn/other.md: reference-style links differ from English "
            "(['[g]', '[g]:'] here, [] in English); write links as [text](target)",
            "ko/learn/other.md: 5 paragraphs and list items, 4 in English",
        ],
    ),
    "directory link with a fragment": (
        lambda: _guide(_swap("(other.md#details)", "(other/#details)")),
        [
            "ko/learn/guide.md: links of the English page are missing: "
            "['learn/other.md#details']",
            "ko/learn/guide.md: links not on the English page: "
            "['learn/other/#details']",
            "ko/learn/guide.md: link 'other/#details' does not name a Markdown file",
        ],
    ),
    "unclosed fence": (
        lambda: _guide(_swap("app = FastAPI()\n```\n", "app = FastAPI()\n")),
        [
            "ko/learn/guide.md: the code block opened at line 27 is never closed",
            "ko/learn/guide.md: generated blocks differ from English",
            "ko/learn/guide.md: 1 code blocks, 2 in English",
        ],
    ),
    "indented code changed": (
        lambda: _other(_swap("    $ fastkit doctor\n", "    $ fastkit doctor --fix\n")),
        ["ko/learn/other.md: code block 1 (line 18, ```console) differs"],
    ),
    "table row dropped": (
        lambda: _other(_swap("| `fastkit doctor` | 프로젝트를 검사합니다. |\n", "")),
        [
            "ko/learn/other.md: tables differ from English (cells per row: missing "
            "here: ['2']); keep every table row of docs/en/learn/other.md with the "
            "same number of cells"
        ],
    ),
    "table cells merged": (
        lambda: _other(
            _swap("| `fastkit doctor` | 프로젝트를", "| `fastkit doctor` 프로젝트를")
        ),
        [
            "ko/learn/other.md: tables differ from English (cells per row: item 4 "
            "is '1' here, '2' in English)"
        ],
    ),
    "table row left in English": (
        lambda: _other(
            _swap(
                "폴더에 새 프로젝트를 만듭니다.", "Creates a new project in a folder."
            )
        ),
        [
            "ko/learn/other.md: 1 sentence or table row is still in English ('| "
            "`fastkit init` | Creates a new project in a folder. |')"
        ],
    ),
}


@pytest.mark.parametrize("name", list(DEVIATIONS))
def test_deviation_is_reported(tmp_path: Path, name: str) -> None:
    pages, expected = DEVIATIONS[name]
    problems = check_locale(_tree(tmp_path, pages()), "ko")
    for text in expected:
        assert any(text in problem for problem in problems), (text, problems)
    assert len(problems) == len(expected), problems


def test_unchanged_texts_may_stay_english(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pages = _other(
        lambda text: text.replace(
            "폴더에 새 프로젝트를 만듭니다.", "Creates a new project in a folder."
        ).replace(
            "모든 단계의 자세한 내용이 여기 있습니다.",
            "The details of every step are here.",
        )
    )
    monkeypatch.setitem(
        docs_support.UNCHANGED_IN_TRANSLATIONS,
        "learn/other.md",
        (
            "| `fastkit init` | Creates a new project in a folder. |",
            "The details of every step are here.",
        ),
    )
    assert check_locale(_tree(tmp_path, pages), "ko") == []


def test_short_english_table_cells_may_stay(tmp_path: Path) -> None:
    pages = _other(_swap("프로젝트를 검사합니다.", "Checks the project."))
    assert check_locale(_tree(tmp_path, pages), "ko") == []


def test_missing_language_directory_lists_every_page(tmp_path: Path) -> None:
    problems = check_locale(_tree(tmp_path, {}), "ko")
    assert problems == [
        "ko/changelog.md: missing; translate docs/en/changelog.md",
        "ko/learn/guide.md: missing; translate docs/en/learn/guide.md",
        "ko/learn/other.md: missing; translate docs/en/learn/other.md",
    ]


# ------------------------------------------------------- HEADINGS entries


def test_headings_entry_must_have_every_key_and_placeholder() -> None:
    english = {"level": "Level", "any": "any {axis}", "or": "{items} or {last}"}
    headings = {
        "en": english,
        "ko": {"level": "레벨", "any": "모든 {label}", "extra": "x"},
    }
    assert headings_problems("ko", headings) == [
        "HEADINGS['ko'] lacks 'or'; translate HEADINGS['en']['or']",
        "HEADINGS['ko'] has 'extra', which 'en' lacks; remove it",
        "HEADINGS['ko']['any'] must use the placeholders ['axis'], not ['label']",
    ]
    assert headings_problems("ko", headings, complete=False) == [
        "HEADINGS['ko'] has 'extra', which 'en' lacks; remove it",
        "HEADINGS['ko']['any'] must use the placeholders ['axis'], not ['label']",
    ]
    assert headings_problems("ja", headings) == [
        "HEADINGS has no 'ja' entry; add one to scripts/docs_blocks.py with "
        "every key of 'en'"
    ]
    assert headings_problems("ja", headings, complete=False) == []
    headings["ko"] = {"level": " ", "any": "모든 {axis}", "or": "{items} 또는 {last}"}
    assert headings_problems("ko", headings) == ["HEADINGS['ko']['level'] is empty"]


def test_headings_entry_may_leave_only_allowed_keys_blank() -> None:
    english = {"level": "Level", "description_end": ". "}
    for blank in ("", " "):
        headings = {
            "en": english,
            "ko": {"level": "레벨", "description_end": blank},
        }
        assert headings_problems("ko", headings) == []
        headings["ko"] = {"level": blank, "description_end": blank}
        assert headings_problems("ko", headings) == ["HEADINGS['ko']['level'] is empty"]
    assert blocks.BLANK_ALLOWED == frozenset({"description_end"})
