# --------------------------------------------------------------------------
# Test cases for scripts/translate.py: code, generated blocks and front
# matter never reach the API and come back unchanged, hand-maintained pages
# are skipped, and the providers agree with the translate-docs workflow.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import re
from pathlib import Path
from typing import List

import pytest

from .docs_support import EN, ROOT, docs_blocks, english_pages, read, translate_script

translate = translate_script()
blocks = docs_blocks()

PAGE = """---
hide:
  - toc
---
# Title

Some prose to translate.

```console
$ fastkit init
```

<!-- fastkit:generated concepts testing -->

- [Testing](https://fastapi.tiangolo.com/tutorial/testing/)

<!-- /fastkit:generated -->

More prose.
"""


class Prefixer(translate.TranslationAPI):
    """Marks every line it translates, as an API would change them."""

    def __init__(self) -> None:
        super().__init__("key")
        self.sent: List[str] = []

    def translate(self, text: str, target_lang: str, source_lang: str = "en") -> str:
        self.sent.append(text)
        return "\n".join(
            (
                line
                if not line.strip() or "fastkit:keep" in line
                else f"[{target_lang}] {line}"
            )
            for line in text.split("\n")
        )


def test_protect_hides_front_matter_code_and_generated_blocks() -> None:
    prose, kept = translate.protect(PAGE)
    assert prose.split("\n")[:3] == [
        "<!-- fastkit:keep 0 -->",
        "# Title",
        "",
    ]
    assert "$ fastkit init" not in prose and "Testing" not in prose
    assert "fastkit:generated" not in prose and "hide:" not in prose
    assert kept[1] == "```console\n$ fastkit init\n```"
    assert kept[2].startswith("<!-- fastkit:generated concepts testing -->")
    assert kept[2].endswith("<!-- /fastkit:generated -->")
    assert translate.restore(prose, kept) == PAGE


@pytest.mark.parametrize("page", english_pages())
def test_every_english_page_survives_protect_and_restore(page: str) -> None:
    text = read(EN / page)
    prose, kept = translate.protect(text)
    assert translate.restore(prose, kept) == text.replace("\r\n", "\n")
    assert not blocks.find_blocks(prose)
    assert not any(translate.FENCE.match(line) for line in prose.split("\n"))


INDENTED = """# Install

!!! note
    Run it:

    ```console
    $ fastkit init
    ```

=== "uv"

    ```console
    $ uv tool install fastapi-fastkit
    ```

- A list item with code:

      ```console
      $ fastkit doctor
      ```

!!! warning
    ```console
    $ fastkit runserver

The note ended without a closing fence.
"""


def test_protect_hides_indented_fences() -> None:
    prose, kept = translate.protect(INDENTED)
    assert "$ " not in prose and "```" not in prose
    assert len(kept) == 4
    assert kept[0] == "    ```console\n    $ fastkit init\n    ```"
    assert kept[3] == "    ```console\n    $ fastkit runserver"
    assert "The note ended without a closing fence." in prose
    assert "    Run it:" in prose
    assert "    <!-- fastkit:keep 0 -->" in prose.split("\n")
    assert translate.restore(prose, kept) == INDENTED


@pytest.mark.parametrize(
    "change",
    [
        lambda text: text.replace("<!-- fastkit:keep 1 -->\n", ""),
        lambda text: text + "\n<!-- fastkit:keep 1 -->",
        lambda text: text.replace("keep 1 -->", "keep 9 -->"),
    ],
    ids=["lost", "repeated", "changed"],
)
def test_restore_refuses_a_translation_that_lost_a_placeholder(change) -> None:
    prose, kept = translate.protect(PAGE)
    with pytest.raises(ValueError, match="placeholder lines"):
        translate.restore(change(prose), kept)


def test_restore_accepts_indented_placeholders() -> None:
    prose, kept = translate.protect(PAGE)
    assert (
        translate.restore(
            prose.replace("<!-- fastkit:keep 1", "  <!-- fastkit:keep 1"), kept
        )
        == PAGE
    )


def _translator(tmp_path: Path) -> object:
    docs = tmp_path / "docs" / "en"
    for rel, text in {
        "learn/a.md": PAGE,
        "start/web-generator.md": "# Web generator\n",
        "changelog.md": "{!CHANGELOG.md!}\n",
    }.items():
        path = docs.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    config = translate.TranslationConfig(api_key="key", create_pr=False)
    config.docs_dir = docs
    translator = translate.DocumentTranslator(config)
    translator.translator = Prefixer()
    return translator


def test_translate_all_skips_hand_maintained_pages_and_keeps_code(
    tmp_path: Path,
) -> None:
    translator = _translator(tmp_path)
    written = translator.translate_all("ko")
    ko = tmp_path / "docs" / "ko"
    assert written == [ko / "learn" / "a.md"]
    assert not (ko / "start").exists() and not (ko / "changelog.md").exists()
    text = (ko / "learn" / "a.md").read_bytes().decode("utf-8")
    assert "[ko] # Title" in text and "[ko] More prose." in text
    for part in translate.protect(PAGE)[1]:
        assert part in text
    assert text.endswith("\n") and "\r\n" not in text
    (sent,) = translator.translator.sent
    assert "fastkit init" not in sent


def test_crlf_page_keeps_its_line_endings_and_protected_parts(
    tmp_path: Path,
) -> None:
    translator = _translator(tmp_path)
    source = tmp_path / "docs" / "en" / "learn" / "a.md"
    source.write_bytes(PAGE.replace("\n", "\r\n").encode("utf-8"))
    translator.translate_all("ko")
    data = (tmp_path / "docs" / "ko" / "learn" / "a.md").read_bytes()
    assert data.count(b"\r\n") == data.count(b"\n") and data.endswith(b"\r\n")
    for part in translate.protect(PAGE)[1]:
        assert part.replace("\n", "\r\n").encode("utf-8") in data


def test_hand_maintained_pages_exist_in_english() -> None:
    for page in translate.HAND_MAINTAINED:
        assert (EN / page).is_file(), page


def test_providers_agree_with_the_workflow() -> None:
    workflow = read(ROOT / ".github" / "workflows" / "translate-docs.yml")
    block = re.search(r"api_provider:\n(?:\s{8,}.*\n)+", workflow)
    assert block
    options = re.findall(r"^\s+- (\S+)$", block.group(0), flags=re.M)
    assert tuple(options) == translate.API_PROVIDERS
    assert "--no-pr" in workflow and "scripts/docs_blocks.py" in workflow


def test_unknown_provider_is_refused() -> None:
    config = translate.TranslationConfig(api_key="key", api_provider="anthropic")
    with pytest.raises(ValueError, match="Unsupported API provider"):
        translate.DocumentTranslator(config)


def test_main_without_api_key_exits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TRANSLATION_API_KEY", raising=False)
    with pytest.raises(SystemExit) as exit_info:
        translate.main(["--target-lang", "ko", "--no-pr"])
    assert exit_info.value.code == 1


@pytest.mark.parametrize("provider", ["anthropic", "github"])
def test_main_refuses_an_unknown_provider(provider: str) -> None:
    with pytest.raises(SystemExit) as exit_info:
        translate.main(["--api-provider", provider])
    assert exit_info.value.code == 2


def test_base_url_reaches_the_openai_client() -> None:
    config = translate.TranslationConfig(
        api_key="key", api_base_url="https://llm.example.com/v1"
    )
    client = translate.DocumentTranslator(config).translator
    assert isinstance(client, translate.OpenAITranslator)
    assert client.base_url == "https://llm.example.com/v1"


class Dropper(Prefixer):
    """Loses the placeholder lines of one page, as a careless API might."""

    def __init__(self, **_: object) -> None:
        super().__init__()

    def translate(self, text: str, target_lang: str, source_lang: str = "en") -> str:
        translated = super().translate(text, target_lang, source_lang)
        if "Broken page" in text:
            return re.sub(r"<!-- fastkit:keep \d+ -->\n", "", translated)
        return translated


def _main(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *files: str) -> int:
    docs = tmp_path / "docs"
    for rel, text in {
        "learn/a.md": PAGE,
        "learn/b.md": PAGE.replace("# Title", "# Broken page"),
    }.items():
        path = docs.joinpath("en", *rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    monkeypatch.setenv("TRANSLATION_API_KEY", "key")
    monkeypatch.setattr(translate, "OpenAITranslator", Dropper)
    argv = ["--target-lang", "ko", "--no-pr", "--docs-dir", str(docs)]
    try:
        translate.main(argv + (["--files", *files] if files else []))
    except SystemExit as error:
        return int(error.code or 0)
    return 0


def test_main_exits_1_after_a_page_that_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _main(tmp_path, monkeypatch) == 1
    ko = tmp_path / "docs" / "ko" / "learn"
    assert (ko / "a.md").is_file() and not (ko / "b.md").exists()


def test_main_exits_1_for_a_requested_page_that_does_not_exist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _main(tmp_path, monkeypatch, "learn/a.md", "learn/nope.md") == 1
    assert (tmp_path / "docs" / "ko" / "learn" / "a.md").is_file()


def test_main_succeeds_when_every_page_is_translated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _main(tmp_path, monkeypatch, "learn/a.md") == 0
    assert (tmp_path / "docs" / "ko" / "learn" / "a.md").is_file()
