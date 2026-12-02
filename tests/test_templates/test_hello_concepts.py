# --------------------------------------------------------------------------
# fastapi-hello links the official FastAPI docs only through the catalog's
# concept list, and its README points to ``fastkit init`` (``startdemo`` is
# the 1.x spelling).
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from pathlib import Path
from typing import List

from fastapi_fastkit.catalog import load_catalog
from fastapi_fastkit.core.settings import FastkitConfig

TEMPLATE = Path(FastkitConfig().FASTKIT_TEMPLATE_ROOT) / "fastapi-hello"

_DOCS_URL = re.compile(r"https://fastapi\.tiangolo\.com/[^\s)>\]\"'`]*")


def _shipped_texts() -> List[str]:
    return [
        path.read_text(encoding="utf-8")
        for path in sorted(TEMPLATE.rglob("*-tpl"))
        if path.is_file()
    ]


def test_every_fastapi_docs_link_is_a_catalog_concept() -> None:
    concept_urls = {concept.url for concept in load_catalog().concepts}
    links = {url for text in _shipped_texts() for url in _DOCS_URL.findall(text)}

    assert links
    assert links <= concept_urls, sorted(links - concept_urls)


def test_main_starts_with_the_first_steps_concept() -> None:
    first_steps = load_catalog().concept("first-steps").url
    main = (TEMPLATE / "main.py-tpl").read_text(encoding="utf-8")

    assert _DOCS_URL.findall(main)[0] == first_steps


def test_readme_points_to_init_not_startdemo() -> None:
    readme = (TEMPLATE / "README.md-tpl").read_text(encoding="utf-8")

    assert "startdemo" not in readme
    assert "`fastkit init`" in readme
    assert "`fastkit init --template <template>`" in readme
    assert "`fastkit list-templates`" in readme
