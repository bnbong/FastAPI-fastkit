# --------------------------------------------------------------------------
# Shared helpers of the documentation tests: paths, the scripts loaded from
# their files and the mkdocs.yml nav.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import importlib.util
import os
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
EN = DOCS / "en"

#: Languages whose docs/<lang>/ still holds the 1.x pages. The parity checks
#: (test_locale_parity.py) run for every other language; a language's
#: translation pull request removes it from this tuple.
PENDING_LOCALES: Tuple[str, ...] = ("ja", "zh", "es", "fr", "de")

#: Pages that are the same file in every language (changelog.md only
#: includes the English CHANGELOG.md).
SAME_IN_EVERY_LOCALE: Tuple[str, ...] = ("changelog.md",)

#: English texts a translated page keeps unchanged, by page: table rows or
#: sentences that are the API's or a tool's own words. The parity checks
#: report any other English sentence of four words or more, and any table
#: row with such a cell, that a translated page leaves in English. Add an
#: entry here, reviewed, instead of rewording a text that must stay English.
UNCHANGED_IN_TRANSLATIONS: Dict[str, Tuple[str, ...]] = {
    # Endpoint summaries as the example projects' OpenAPI documents show them.
    "how-to/example-projects.md": (
        "| GET | `/api/v1/items/{item_id}` | Get item by ID |",
        "| GET | `/api/v1/users/me/scopes` | Read Current User Scopes |",
        "| POST | `/api/v1/auth/token` | Get an access token |",
        "| GET | `/api/v1/users/me` | Get the current user |",
        "| GET | `/api/v1/users` | List users (superusers only) |",
        "| PATCH | `/api/v1/items/{item_id}` | Update some fields of an item |",
        "| GET | `/api/v1/mcp-server` | Describe the MCP server |",
    ),
}


def load_script(name: str, path: Path) -> ModuleType:
    """Import a script that is not part of a package from its file."""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def docs_blocks() -> ModuleType:
    return load_script("fastkit_docs_blocks", ROOT / "scripts" / "docs_blocks.py")


def redirects() -> ModuleType:
    return load_script(
        "fastkit_docs_redirects", ROOT / "scripts" / "mkdocs_hooks" / "redirects.py"
    )


def translate_script() -> ModuleType:
    return load_script("fastkit_translate", ROOT / "scripts" / "translate.py")


def locales() -> Tuple[str, ...]:
    """Every docs language except English."""
    return tuple(lang for lang in docs_blocks().LANGUAGES if lang != "en")


def converted_locales() -> Tuple[str, ...]:
    """The languages whose pages must match the English ones."""
    return tuple(lang for lang in locales() if lang not in PENDING_LOCALES)


def english_pages() -> List[str]:
    """Every Markdown page under docs/en, "/"-separated and relative to it."""
    found = []
    for dirpath, dirnames, filenames in os.walk(EN):
        dirnames.sort()
        for name in filenames:
            if name.endswith(".md"):
                rel = os.path.relpath(os.path.join(dirpath, name), EN)
                found.append(rel.replace(os.sep, "/"))
    return sorted(found)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


_NAV_ENTRY = re.compile(r"^(?P<indent> *)- (?P<label>[^:]+):(?: (?P<page>\S+))?$")


def nav() -> List[Tuple[Tuple[str, ...], str]]:
    """(section labels, page) for every page of the mkdocs.yml nav."""
    lines = read(ROOT / "mkdocs.yml").splitlines()
    start = lines.index("nav:") + 1
    entries: List[Tuple[Tuple[str, ...], str]] = []
    sections: Dict[int, str] = {}
    for line in lines[start:]:
        if line and not line.startswith(" "):
            break
        match = _NAV_ENTRY.match(line.rstrip())
        if not match:
            continue
        depth = len(match.group("indent"))
        sections = {d: label for d, label in sections.items() if d < depth}
        if match.group("page"):
            path = tuple(sections[d] for d in sorted(sections))
            entries.append((path + (match.group("label"),), match.group("page")))
        else:
            sections[depth] = match.group("label")
    return entries


def nav_pages() -> List[str]:
    return [page for _, page in nav()]


def nav_labels() -> List[str]:
    """Every section and page label of the mkdocs.yml nav, in nav order."""
    labels: List[str] = []
    for path, _ in nav():
        labels.extend(label for label in path if label not in labels)
    return labels


def nav_translations(lang: str) -> Dict[str, str]:
    """The ``nav_translations`` of ``lang`` in the mkdocs.yml i18n plugin."""
    import yaml

    config = yaml.safe_load(read(ROOT / "mkdocs.yml"))
    for plugin in config.get("plugins", []):
        if isinstance(plugin, dict) and "i18n" in plugin:
            for language in plugin["i18n"]["languages"]:
                if language.get("locale") == lang:
                    return dict(language.get("nav_translations") or {})
    return {}
