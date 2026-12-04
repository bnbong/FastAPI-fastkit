# --------------------------------------------------------------------------
# Test cases for the shipped translation overlays (catalog/i18n/<lang>.toml)
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import tomllib
from typing import Any, Dict, Mapping, Tuple

import pytest

from fastapi_fastkit.catalog import (
    available_languages,
    load_catalog,
    translatable_strings,
)
from fastapi_fastkit.catalog.loader import LANGUAGES, resource_root

Path = Tuple[str, ...]

OVERLAY_LANGUAGES = LANGUAGES[1:]
ENGLISH = load_catalog()


def _flatten(table: Mapping[str, Any], prefix: Path = ()) -> Dict[Path, str]:
    result: Dict[Path, str] = {}
    for key, value in table.items():
        if isinstance(value, Mapping):
            result.update(_flatten(value, prefix + (key,)))
        else:
            result[prefix + (key,)] = value
    return result


ENGLISH_STRINGS = _flatten(translatable_strings(ENGLISH))

#: Texts that may equal the English text in every language: a proper name,
#: an acronym or a bare file name, none of which is translated.
ALLOWED_EVERYWHERE = frozenset(
    {
        ("levels", "hello", "label"),  # the level's name, as typed in `--level`
        ("concepts", "cors", "title"),  # acronym
        ("axes", "tooling", "options", "pre-commit", "summary"),  # file name
        ("axes", "tooling", "options", "github-actions", "summary"),  # file name
        ("axes", "tooling", "options", "devcontainer", "summary"),  # file name
        ("guide", "list_separator"),  # punctuation: many languages use ", "
    }
)

#: Further texts that may equal English because the language uses the same
#: word (a loanword that FastAPI's own documentation does not translate).
_LOANWORDS: Dict[str, frozenset[Path]] = {
    "es": frozenset(
        {
            ("concepts", "middleware", "title"),
            ("concepts", "websockets", "title"),
            # The title of FastAPI's own Spanish page ("Request Body").
            ("concepts", "request-body", "title"),
        }
    ),
    "fr": frozenset(
        {
            ("concepts", "middleware", "title"),
            ("concepts", "websockets", "title"),
            ("levels", "production", "label"),
            ("axes", "migrations", "label"),
        }
    ),
    "de": frozenset(
        {
            ("concepts", "middleware", "title"),
            ("concepts", "websockets", "title"),
            ("axes", "caching", "label"),
            ("axes", "monitoring", "label"),
            ("axes", "logging", "label"),
            ("axes", "deployment", "label"),
        }
    ),
}


def _overlay(lang: str) -> Dict[Path, str]:
    text = resource_root().joinpath("i18n", f"{lang}.toml").read_bytes()
    return _flatten(tomllib.loads(text.decode("utf-8")))


def test_all_six_languages_are_available() -> None:
    assert available_languages() == ("en",) + OVERLAY_LANGUAGES
    assert len(OVERLAY_LANGUAGES) == 6


@pytest.mark.parametrize("lang", OVERLAY_LANGUAGES)
class TestOverlay:
    def test_loads_with_the_requested_language(self, lang: str) -> None:
        catalog = load_catalog(lang)

        assert catalog.lang == lang
        assert catalog.level("hello").description != ""

    def test_translates_every_string(self, lang: str) -> None:
        overlay = _overlay(lang)

        assert set(overlay) == set(ENGLISH_STRINGS)
        assert all(text.strip() for text in overlay.values())

    def test_translated_catalog_matches_the_overlay(self, lang: str) -> None:
        # Nothing is silently left in English by the loader.
        translated = _flatten(translatable_strings(load_catalog(lang)))

        assert translated == _overlay(lang)

    def test_only_allowed_texts_equal_english(self, lang: str) -> None:
        allowed = ALLOWED_EVERYWHERE | _LOANWORDS.get(lang, frozenset())
        overlay = _overlay(lang)

        same = {path for path, text in overlay.items() if text == ENGLISH_STRINGS[path]}

        assert same <= allowed, sorted(same - allowed)

    def test_placeholders_match_english(self, lang: str) -> None:
        import string

        def names(text: str) -> set[str]:
            return {
                field
                for _, field, _, _ in string.Formatter().parse(text)
                if field is not None
            }

        for path, text in _overlay(lang).items():
            assert names(text) == names(ENGLISH_STRINGS[path]), path

    def test_code_spans_and_urls_are_kept(self, lang: str) -> None:
        import re

        pattern = re.compile(r"`[^`]*`|https?://[0-9A-Za-z./:_-]*[0-9A-Za-z/]")
        for path, text in _overlay(lang).items():
            english = ENGLISH_STRINGS[path]
            assert sorted(pattern.findall(text)) == sorted(
                pattern.findall(english)
            ), path
