# --------------------------------------------------------------------------
# Test cases for the MkDocs redirect hook (scripts/mkdocs_hooks/redirects.py):
# the map points from pages that are gone to pages that exist, and the hook
# writes relative meta-refresh pages for every locale.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, Set

import pytest

from .docs_support import EN, ROOT, read, redirects

REDIRECTS: Dict[str, str] = redirects().REDIRECTS


def _slug(heading: str) -> str:
    """The anchor Python-Markdown's toc extension gives a heading."""
    text = unicodedata.normalize("NFKD", heading).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", text)


def _anchors(page: Path) -> Set[str]:
    anchors = set()
    for line in read(page).splitlines():
        match = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if match:
            anchors.add(_slug(match.group(1)))
    return anchors


def test_hook_is_registered_in_mkdocs_yml() -> None:
    lines = [line.rstrip() for line in read(ROOT / "mkdocs.yml").splitlines()]
    hooks = lines.index("hooks:")
    assert lines[hooks + 1] == "  - scripts/mkdocs_hooks/redirects.py"


@pytest.mark.parametrize("old", sorted(REDIRECTS))
def test_old_page_is_gone(old: str) -> None:
    assert not (EN / (old + ".md")).exists()


@pytest.mark.parametrize("old, new", sorted(REDIRECTS.items()))
def test_target_page_exists(old: str, new: str) -> None:
    path, _, anchor = new.partition("#")
    assert not path.endswith("/") and not path.endswith(".md"), new
    page = EN / (path + ".md")
    assert page.is_file(), new
    if anchor:
        assert anchor in _anchors(page), new


def _config(site: Path, lang: str) -> Dict[str, Any]:
    return {"site_dir": str(site), "theme": {"language": lang}}


def test_hook_writes_relative_refresh_pages_for_english(tmp_path: Path) -> None:
    redirects().on_post_build(_config(tmp_path, "en"))
    page = tmp_path / "tutorial" / "auth-jwt" / "index.html"
    html = page.read_text(encoding="utf-8")
    url = "../../how-to/example-projects/#fastapi-auth-jwt"
    assert f'<meta http-equiv="refresh" content="0; url={url}">' in html
    assert f'<link rel="canonical" href="{url}">' in html
    assert '<meta name="robots" content="noindex">' in html
    assert f'<a href="{url}">' in html
    quick = tmp_path / "user-guide" / "quick-start" / "index.html"
    assert 'content="0; url=../../learn/generate/"' in quick.read_text(encoding="utf-8")
    written = {
        p.parent.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.html")
    }
    assert written == set(REDIRECTS)


def test_hook_writes_under_the_locale_prefix(tmp_path: Path) -> None:
    redirects().on_post_build(_config(tmp_path, "ko"))
    assert not (tmp_path / "tutorial").exists()
    page = tmp_path / "ko" / "tutorial" / "async-crud-api" / "index.html"
    html = page.read_text(encoding="utf-8")
    assert 'content="0; url=../../how-to/example-projects/#fastapi-sqlmodel"' in html
    assert '<html lang="ko">' in html


def test_hook_keeps_pages_that_are_still_built(tmp_path: Path) -> None:
    existing = tmp_path / "ja" / "user-guide" / "quick-start" / "index.html"
    existing.parent.mkdir(parents=True)
    existing.write_text("old page", encoding="utf-8")
    assert redirects().write_redirects(str(tmp_path), "ja") == len(REDIRECTS) - 1
    assert existing.read_text(encoding="utf-8") == "old page"


def test_hook_rewrites_its_own_pages_from_an_earlier_build(tmp_path: Path) -> None:
    module = redirects()
    module.write_redirects(str(tmp_path), "en")
    page = tmp_path / "reference" / "faq" / "index.html"
    stale = page.read_text(encoding="utf-8").replace(
        "how-to/troubleshooting", "how-to/old-target"
    )
    page.write_text(stale, encoding="utf-8")
    assert module.write_redirects(str(tmp_path), "en") == len(REDIRECTS)
    html = page.read_text(encoding="utf-8")
    assert "old-target" not in html
    assert 'content="0; url=../../how-to/troubleshooting/"' in html
    assert module.MARKER in html


@pytest.mark.parametrize(
    "old, new, expected",
    [
        ("reference/faq", "how-to/troubleshooting", "../../how-to/troubleshooting/"),
        ("reference/cli-old", "reference/cli", "../cli/"),
        ("a/b/c", "d#x", "../../../d/#x"),
    ],
)
def test_relative_url(old: str, new: str, expected: str) -> None:
    assert redirects().relative_url(old, new) == expected
