# --------------------------------------------------------------------------
# Parity checks between a translated docs tree (docs/<lang>/) and docs/en:
# the same pages, generated blocks, code blocks, headings, paragraphs,
# tables, admonitions, images, links and anchors, and prose that is
# actually translated.
#
# check_locale() returns one message per problem, each naming the page and
# telling the translator what to fix; an empty list means the language
# matches English. test_locale_parity.py runs it on every language that is
# not in docs_support.PENDING_LOCALES and on temporary trees.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import html
import os
import posixpath
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Set, Tuple

from .docs_support import SAME_IN_EVERY_LOCALE, UNCHANGED_IN_TRANSLATIONS, docs_blocks

# A fence may be indented (inside a list item, an admonition or a tab).
_FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")
_ATTRS = re.compile(r"\s*\{:?([^{}]*)\}\s*$")
_ADMONITION = re.compile(r"^\s*(!!!|\?\?\?\+?|===\+?)(?=\s|$)(.*)$")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
_CODE_SPAN = re.compile(r"(`+)(.+?)\1", re.S)
_IMAGE = re.compile(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_LINK = re.compile(r"(?<!!)\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_REF_LINK = re.compile(r"!?\[[^\]]*\]\[([^\]]*)\]")
_AUTOLINK = re.compile(r"<((?:https?|mailto):[^>\s]+)>")
_REF_DEFINITION = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*<?(\S+?)>?(?:\s|$)")
_HTML_IMG = re.compile(r"<img\b[^>]*>", re.I)
_HTML_ATTR = re.compile(r"\b(href|src|alt|id)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", re.I)
_HTML_TAG = re.compile(r"<[^>]+>")
_SCHEME = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)
_WORD = re.compile(r"[^\W\d_][\w'’-]+")
_SENTENCE_END = re.compile(r"(?<=[.!?:;])\s+")
_IDCOUNT = re.compile(r"^(.*)_([0-9]+)$")

#: An English sentence or table cell with at least this many words that
#: appears unchanged in a translated page counts as untranslated.
UNTRANSLATED_MIN_WORDS = 4


def slug(text: str) -> str:
    """
    The id Python-Markdown's toc extension gives a heading's text (mkdocs.yml
    configures no other slugify): slugify of the rendered, unescaped text.
    """
    text = _CODE_SPAN.sub(lambda m: m.group(2), text)
    text = _IMAGE.sub("", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = _HTML_TAG.sub("", text)
    text = re.sub(r"(\*{1,3}|_{1,3})(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", text)
    text = html.unescape(text)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", text)


def unique(anchor: str, used: Set[str]) -> str:
    """Python-Markdown's toc ``unique``: "_1", "_2"... for a taken or empty id."""
    while anchor in used or not anchor:
        match = _IDCOUNT.match(anchor)
        if match:
            anchor = f"{match.group(1)}_{int(match.group(2)) + 1}"
        else:
            anchor = f"{anchor}_1"
    used.add(anchor)
    return anchor


@dataclass(frozen=True)
class Heading:
    level: int
    text: str
    #: The ``{#id}`` of the heading, if it has one.
    explicit_id: Optional[str]

    def __str__(self) -> str:
        return "#" * self.level + " " + self.text


@dataclass(frozen=True)
class Fence:
    info: str
    body: str
    #: 1-based line of the opening fence.
    line: int


@dataclass(frozen=True)
class Row:
    """A Markdown table row outside the generated blocks."""

    text: str
    cells: Tuple[str, ...]


@dataclass
class Page:
    """What the parity checks compare, parsed from one Markdown page."""

    error: str = ""
    front_matter: str = ""
    markers: List[str] = field(default_factory=list)
    fences: List[Fence] = field(default_factory=list)
    #: 1-based line of a fence that is never closed.
    unclosed_fence: Optional[int] = None
    headings: List[Heading] = field(default_factory=list)
    admonitions: List[str] = field(default_factory=list)
    #: (target, alt) of every image, in order.
    images: List[Tuple[str, str]] = field(default_factory=list)
    #: Link targets as written, in order.
    links: List[str] = field(default_factory=list)
    #: Reference-style links and definitions ("[text][ref]", "[ref]: url").
    reference_links: List[str] = field(default_factory=list)
    #: Every id a link can point to (heading ids, HTML ids).
    anchors: Set[str] = field(default_factory=set)
    #: Text lines outside code blocks, generated blocks and front matter.
    prose: List[str] = field(default_factory=list)
    #: Paragraphs and list items (lines joined), outside tables.
    blocks: List[str] = field(default_factory=list)
    #: For each entry of ``blocks``: the number of headings above it.
    block_sections: List[int] = field(default_factory=list)
    rows: List[Row] = field(default_factory=list)


def _heading(line: str) -> Optional[Heading]:
    match = _HEADING.match(line)
    if not match:
        return None
    text = re.sub(r"\s+#+$", "", match.group(2))
    explicit_id = None
    attrs = _ATTRS.search(text)
    if attrs:
        ids = re.findall(r"(?:^|\s)#([\w-]+)", attrs.group(1))
        if ids:
            explicit_id = ids[-1]
            text = text[: attrs.start()]
    return Heading(len(match.group(1)), text.strip(), explicit_id)


def _cells(line: str) -> Tuple[str, ...]:
    text = _CODE_SPAN.sub(lambda m: "CODE" * bool(m.group(2)), line.strip())
    text = text.replace("\\|", "")
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return tuple(cell.strip() for cell in text.split("|"))


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def parse_page(text: str) -> Page:
    """Parse a page; ``Page.error`` is set when its block markers are broken."""
    page = Page()
    text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    skip: Set[int] = set()
    if lines and lines[0] == "---" and "---" in lines[1:]:
        end = lines.index("---", 1)
        page.front_matter = "\n".join(lines[1:end])
        skip.update(range(end + 1))
    try:
        blocks = docs_blocks().find_blocks(text)
    except docs_blocks().BlockError as error:
        page.error = str(error)
        return page
    # Every heading in page order, generated ones included: toc gives each
    # one without an explicit id a unique id in this order.
    all_headings: List[Tuple[int, Heading]] = []
    for block in blocks:
        page.markers.append((block.name + " " + block.args).strip())
        skip.update(range(block.start, block.end + 1))
        for index in range(block.start + 1, block.end):
            heading = _heading(lines[index])
            if heading:
                all_headings.append((index, heading))

    outside: List[str] = []
    fence: Optional[Tuple[str, str, int, List[str], int]] = None
    in_block = False
    index = 0
    while index < len(lines):
        line = lines[index]
        if index in skip:
            in_block = False
            index += 1
            continue
        match = _FENCE.match(line)
        if fence is not None:
            marker, info, start, body, indent = fence
            if (
                match
                and match.group(2)[0] == marker[0]
                and len(match.group(2)) >= len(marker)
                and not match.group(3).strip()
            ):
                page.fences.append(Fence(info, "\n".join(body), start))
                fence = None
            elif indent and line.strip() and _indent(line) < indent:
                # The container (admonition, tab, list item) ends here, and
                # the fence with it; read the line again outside the fence.
                page.fences.append(Fence(info, "\n".join(body), start))
                fence = None
                continue
            else:
                body.append(line[indent:] if line[:indent].isspace() else line)
            index += 1
            continue
        if match and not (match.group(2)[0] == "`" and "`" in match.group(3)):
            fence = (
                match.group(2),
                match.group(3).strip(),
                index + 1,
                [],
                len(match.group(1)),
            )
            in_block = False
            index += 1
            continue
        index += 1
        outside.append(line)
        stripped = line.strip()
        if not stripped:
            in_block = False
            continue
        page.prose.append(stripped)
        heading = _heading(line)
        admonition = _ADMONITION.match(line)
        if heading:
            page.headings.append(heading)
            all_headings.append((index - 1, heading))
            in_block = False
        elif stripped.startswith("|"):
            page.rows.append(Row(stripped, _cells(stripped)))
            in_block = False
        elif admonition:
            kind = admonition.group(1).rstrip("+")
            words = admonition.group(2).split()
            if kind != "===" and words and not words[0].startswith('"'):
                kind += " " + words[0]
            page.admonitions.append(kind)
            in_block = False
        elif in_block and not _LIST_ITEM.match(line):
            page.blocks[-1] += " " + stripped
        else:
            page.blocks.append(stripped)
            page.block_sections.append(len(page.headings))
            in_block = True
        definition = _REF_DEFINITION.match(line)
        if definition:
            page.reference_links.append(f"[{definition.group(1)}]:")
            page.links.append(definition.group(2))
    if fence is not None:
        page.unclosed_fence = fence[2]

    used = {h.explicit_id for _, h in all_headings if h.explicit_id}
    page.anchors |= used
    for _, heading in sorted(all_headings, key=lambda item: item[0]):
        if not heading.explicit_id:
            page.anchors.add(unique(slug(heading.text), used))

    flat = _CODE_SPAN.sub("CODE", "\n".join(outside))
    for alt, target in _IMAGE.findall(flat):
        page.images.append((target, alt.strip()))
    page.links.extend(_LINK.findall(_IMAGE.sub("", flat)))
    page.reference_links.extend(f"[{ref}]" for ref in _REF_LINK.findall(flat))
    page.links.extend(_AUTOLINK.findall(flat))
    for tag in re.findall(r"<[a-z][^>]*>", flat, flags=re.I):
        attrs = {
            name.lower(): double or single
            for name, double, single in _HTML_ATTR.findall(tag)
        }
        if _HTML_IMG.match(tag):
            page.images.append((attrs.get("src", ""), attrs.get("alt", "").strip()))
        elif "href" in attrs:
            page.links.append(attrs["href"])
        elif "src" in attrs:
            page.links.append(attrs["src"])
        if attrs.get("id"):
            page.anchors.add(attrs["id"])
    return page


def is_external(target: str) -> bool:
    return bool(_SCHEME.match(target))


def normalise(target: str, page: str) -> str:
    """
    A link target as a path relative to the language root (``page`` is the
    linking page, "/"-separated); external URLs stay as they are.
    """
    if is_external(target):
        return target
    path, hash_, fragment = target.partition("#")
    if not path:
        resolved = page
    else:
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(page), path))
        if path.endswith("/"):
            resolved += "/"
    return resolved + (hash_ + fragment if hash_ else "")


def prose_words(line: str) -> List[str]:
    """The words of a prose line, without code, link targets and HTML tags."""
    line = _CODE_SPAN.sub(" ", line)
    line = re.sub(r"\]\([^)]*\)", "]", line)
    line = _AUTOLINK.sub(" ", line)
    line = _HTML_TAG.sub(" ", line)
    line = re.sub(r"https?://\S+", " ", line)
    return _WORD.findall(line)


def sentences(block: str) -> List[str]:
    """The sentences of a paragraph or list item (never split inside code)."""
    spans: List[str] = []

    def mask(match: "re.Match[str]") -> str:
        spans.append(match.group(0))
        return f"\x00{len(spans) - 1}\x00"

    masked = _CODE_SPAN.sub(mask, block)
    return [
        re.sub("\x00(\\d+)\x00", lambda m: spans[int(m.group(1))], part)
        for part in _SENTENCE_END.split(masked)
        if part
    ]


# ------------------------------------------------------------- comparing


def _first_difference(english: List[str], other: List[str]) -> str:
    for index, (a, b) in enumerate(zip(english, other)):
        if a != b:
            return f"item {index + 1} is {b!r} here, {a!r} in English"
    if len(english) > len(other):
        return f"missing here: {english[len(other):]}"
    return f"not in English: {other[len(english):]}"


def _section(page: Page, number: int) -> str:
    if number == 0:
        return "before the first heading"
    return f"under heading {number} ('{page.headings[number - 1]}' in English)"


def _counts(page: Page) -> List[int]:
    counts = [0] * (len(page.headings) + 1)
    for section in page.block_sections:
        counts[section] += 1
    return counts


def _structure(english: Page, other: Page, where: str, source: str) -> List[str]:
    problems: List[str] = []
    levels = [str(h.level) for h in english.headings]
    other_levels = [str(h.level) for h in other.headings]
    if other_levels != levels:
        problems.append(
            f"{where}: headings differ from English (levels: "
            f"{_first_difference(levels, other_levels)}); translate each heading "
            f"of {source} at the same level, in the same order"
        )
    else:
        for number, (a, b) in enumerate(zip(english.headings, other.headings), 1):
            if a.explicit_id != b.explicit_id:
                problems.append(
                    f"{where}: heading {number} ('{a}' in English) has the id "
                    f"{b.explicit_id!r} here, {a.explicit_id!r} in English; keep "
                    f"each '{{#id}}' on the heading that translates its English "
                    f"heading"
                )
    if len(other.blocks) != len(english.blocks):
        detail = ""
        if other_levels == levels:
            mine, theirs = _counts(other), _counts(english)
            first = next(n for n, (a, b) in enumerate(zip(mine, theirs)) if a != b)
            detail = (
                f"; first difference {_section(english, first)}: "
                f"{mine[first]} here, {theirs[first]} in English"
            )
        problems.append(
            f"{where}: {len(other.blocks)} paragraphs and list items, "
            f"{len(english.blocks)} in English{detail}; translate each paragraph "
            f"and list item of {source} as one paragraph or list item"
        )
    cells = [str(len(row.cells)) for row in english.rows]
    other_cells = [str(len(row.cells)) for row in other.rows]
    if other_cells != cells:
        problems.append(
            f"{where}: tables differ from English (cells per row: "
            f"{_first_difference(cells, other_cells)}); keep every table row of "
            f"{source} with the same number of cells"
        )
    return problems


def compare_page(
    english: Page, other: Page, where: str, source: str, allowed: Iterable[str] = ()
) -> List[str]:
    """
    Problems of one translated page (``where``) against the English one;
    ``allowed`` are English texts the page may keep unchanged.
    """
    if other.error:
        return [
            f"{where}: broken generated block markers ({other.error}); copy the "
            f"marker lines from {source}"
        ]
    problems: List[str] = []
    if other.unclosed_fence is not None:
        problems.append(
            f"{where}: the code block opened at line {other.unclosed_fence} is "
            f"never closed; close it as in {source}"
        )
    if other.front_matter != english.front_matter:
        problems.append(
            f"{where}: the front matter differs from English; copy it from {source}"
        )
    if other.markers != english.markers:
        problems.append(
            f"{where}: generated blocks differ from English "
            f"({_first_difference(english.markers, other.markers)}); copy the "
            f"'<!-- fastkit:generated ... -->' lines of {source} in the same order"
        )
    if len(other.fences) != len(english.fences):
        problems.append(
            f"{where}: {len(other.fences)} code blocks, {len(english.fences)} in "
            f"English; keep every code block of {source}, and add none"
        )
    else:
        for number, (a, b) in enumerate(zip(english.fences, other.fences), 1):
            if (a.info, a.body) != (b.info, b.body):
                problems.append(
                    f"{where}: code block {number} (line {b.line}, ```{b.info}) "
                    f"differs from the English one (```{a.info}, line {a.line} of "
                    f"{source}); code blocks stay exactly as in English"
                )
    problems.extend(_structure(english, other, where, source))
    if other.admonitions != english.admonitions:
        problems.append(
            f"{where}: admonitions and tabs differ from English "
            f"({_first_difference(english.admonitions, other.admonitions)}); keep "
            f"each '!!!', '???' and '===' line of {source} with its type"
        )
    english_images = [target for target, _ in english.images]
    other_images = [target for target, _ in other.images]
    if other_images != english_images:
        problems.append(
            f"{where}: images differ from English "
            f"({_first_difference(english_images, other_images)}); use the same "
            f"image files, in the same order, as {source}"
        )
    for target, alt in other.images:
        if not alt:
            problems.append(
                f"{where}: image {target} has no alt text; translate the English "
                f"alt text"
            )
    if Counter(other.reference_links) != Counter(english.reference_links):
        problems.append(
            f"{where}: reference-style links differ from English "
            f"({sorted(other.reference_links)} here, "
            f"{sorted(english.reference_links)} in English); write links as "
            f"[text](target) like {source}"
        )
    page = where.split("/", 1)[1]
    english_links = Counter(normalise(t, page) for t in english.links)
    other_links = Counter(normalise(t, page) for t in other.links)
    if english_links - other_links:
        problems.append(
            f"{where}: links of the English page are missing: "
            f"{sorted((english_links - other_links).elements())}; keep every "
            f"link of {source}, as often as it occurs there, with its target "
            f"unchanged (translate only the link text)"
        )
    if other_links - english_links:
        problems.append(
            f"{where}: links not on the English page: "
            f"{sorted((other_links - english_links).elements())}; link the same "
            f"targets as {source}, as often as it does"
        )
    problems.extend(_untranslated(english, other, where, set(allowed)))
    return problems


def _is_allowed(text: str, allowed: Set[str]) -> bool:
    return any(text == entry or text in entry for entry in allowed)


def _untranslated(
    english: Page, other: Page, where: str, allowed: Set[str]
) -> List[str]:
    english_text = [line for line in english.prose if prose_words(line)]
    if not english_text:
        return []
    if [line for line in other.prose if prose_words(line)] == english_text:
        return [f"{where}: the page is the English text; translate it"]
    # Sentences are looked for in the page's text with the line breaks
    # removed, so that rewrapping an English sentence does not hide it.
    text = " ".join(" ".join(other.blocks).split())
    left = [
        sentence
        for block in english.blocks
        for sentence in sentences(" ".join(block.split()))
        if len(prose_words(sentence)) >= UNTRANSLATED_MIN_WORDS
        and sentence in text
        and not _is_allowed(sentence, allowed)
    ]
    rows = {row.text for row in other.rows}
    left.extend(
        row.text
        for row in english.rows
        if row.text in rows
        and any(len(prose_words(cell)) >= UNTRANSLATED_MIN_WORDS for cell in row.cells)
        and not _is_allowed(row.text, allowed)
    )
    if not left:
        return []
    shown = "; ".join(repr(item[:70]) for item in left[:3])
    more = f" and {len(left) - 3} more" if len(left) > 3 else ""
    count = (
        f"{len(left)} sentences or table rows are"
        if len(left) > 1
        else ("1 sentence or table row is")
    )
    return [
        f"{where}: {count} still in English ({shown}{more}); translate "
        f"{'them' if len(left) > 1 else 'it'} (a text that must stay English "
        f"goes into UNCHANGED_IN_TRANSLATIONS in tests/test_docs/docs_support.py)"
    ]


# ------------------------------------------------------------- languages


def markdown_pages(root: Path) -> List[str]:
    """Every Markdown page under ``root``, "/"-separated, symlinks not followed."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in filenames:
            if name.endswith(".md"):
                rel = os.path.relpath(os.path.join(dirpath, name), root)
                found.append(rel.replace(os.sep, "/"))
    return sorted(found)


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def fragment_problems(lang: str, pages: Mapping[str, Page]) -> List[str]:
    """
    Links with a ``#fragment`` to a page of ``lang`` that lacks the anchor,
    and internal links with a fragment that do not name a Markdown file.
    """
    problems = []
    for name, page in sorted(pages.items()):
        for target in page.links:
            if is_external(target) or "#" not in target:
                continue
            path = target.partition("#")[0]
            resolved, _, fragment = normalise(target, name).partition("#")
            if path and not path.endswith(".md"):
                problems.append(
                    f"{lang}/{name}: link '{target}' does not name a Markdown "
                    f"file; link the page's .md file, as docs/en does, so that "
                    f"its anchor can be checked"
                )
                continue
            if resolved not in pages:
                continue
            if fragment not in pages[resolved].anchors:
                problems.append(
                    f"{lang}/{name}: link '{target}' points to an anchor that "
                    f"docs/{lang}/{resolved} lacks; keep the '{{#{fragment}}}' of "
                    f"the English heading"
                )
    return problems


def check_locale(docs: Path, lang: str) -> List[str]:
    """Every difference between ``docs/<lang>`` and ``docs/en`` a translator must fix."""
    english_root, root = docs / "en", docs / lang
    english_names = markdown_pages(english_root)
    names = markdown_pages(root) if root.is_dir() else []
    problems = [
        f"{lang}/{name}: missing; translate docs/en/{name}"
        for name in english_names
        if name not in names
    ]
    problems.extend(
        f"{lang}/{name}: not an English page; delete it (old pages redirect "
        f"to their new address)"
        for name in names
        if name not in english_names
    )
    pages: Dict[str, Page] = {}
    for name in english_names:
        if name not in names:
            continue
        english_text, text = _read(english_root / name), _read(root / name)
        where, source = f"{lang}/{name}", f"docs/en/{name}"
        if name in SAME_IN_EVERY_LOCALE:
            if text.replace("\r\n", "\n") != english_text.replace("\r\n", "\n"):
                problems.append(f"{where}: must be the same file as {source}; copy it")
            continue
        pages[name] = parse_page(text)
        problems.extend(
            compare_page(
                parse_page(english_text),
                pages[name],
                where,
                source,
                UNCHANGED_IN_TRANSLATIONS.get(name, ()),
            )
        )
    problems.extend(fragment_problems(lang, pages))
    for problem in docs_blocks().run(str(docs), [lang]):
        if problem.stale:
            problems.append(
                f"{problem.path}: generated block '{problem.name}' is not rendered "
                f"for {lang}; run python scripts/docs_blocks.py --lang {lang}"
            )
        elif problem.name:
            problems.append(
                f"{problem.path}: generated block '{problem.name}': "
                f"{problem.reason}; copy the marker line from the English page"
            )
        # Broken markers (no name) are reported with the page above.
    return problems


def nav_problems(
    lang: str,
    labels: Iterable[str],
    translations: Mapping[str, str],
    complete: bool = True,
) -> List[str]:
    """
    The ``nav_translations`` of ``lang`` in mkdocs.yml against the nav: no
    label the nav lacks, and with ``complete`` every section and page label.
    """
    labels = list(labels)
    problems = [
        f"mkdocs.yml: nav_translations of '{lang}' lacks '{label}'; "
        f"add its translation"
        for label in labels
        if complete and not str(translations.get(label) or "").strip()
    ]
    problems.extend(
        f"mkdocs.yml: nav_translations of '{lang}' has '{label}', which the "
        f"nav lacks; remove it"
        for label in translations
        if label not in labels
    )
    return problems


def headings_problems(
    lang: str, headings: Mapping[str, Mapping[str, str]], complete: bool = True
) -> List[str]:
    """
    ``HEADINGS[lang]`` of scripts/docs_blocks.py against the English entry:
    no unknown key, the same placeholders, no blank text except for the
    keys of ``BLANK_ALLOWED``, and with ``complete`` every key.
    """
    english = headings["en"]
    entry = headings.get(lang)
    if entry is None:
        if not complete:
            return []
        return [
            f"HEADINGS has no '{lang}' entry; add one to scripts/docs_blocks.py "
            f"with every key of 'en'"
        ]
    problems = [
        f"HEADINGS['{lang}'] lacks '{key}'; translate HEADINGS['en']['{key}']"
        for key in english
        if complete and key not in entry
    ]
    problems.extend(
        f"HEADINGS['{lang}'] has '{key}', which 'en' lacks; remove it"
        for key in entry
        if key not in english
    )
    for key in english:
        if key in entry:
            want = set(re.findall(r"\{(\w+)\}", english[key]))
            have = set(re.findall(r"\{(\w+)\}", entry[key]))
            if want != have:
                problems.append(
                    f"HEADINGS['{lang}']['{key}'] must use the placeholders "
                    f"{sorted(want)}, not {sorted(have)}"
                )
            if not entry[key].strip() and key not in docs_blocks().BLANK_ALLOWED:
                problems.append(f"HEADINGS['{lang}']['{key}'] is empty")
    return problems
