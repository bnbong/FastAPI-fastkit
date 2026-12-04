# Translation guide

The documentation is published in seven languages: English (`en`), Korean (`ko`), Japanese (`ja`), Chinese (`zh`), Spanish (`es`), French (`fr`) and German (`de`). This page explains what to translate, what stays in English, and how the generated tables, the catalog texts and the web generator page are translated.

## English is the source

Every page is written in English first, in `docs/en/`. Each language has the same page at the same path under `docs/<lang>/`, for example `docs/en/learn/generate.md` and `docs/ko/learn/generate.md`. Every page exists in all seven languages; when you add or change an English page, the six translations follow in the same pull request or the next one.

When a language has no file for a page, the site shows the English page in that language's menu. Treat that as a gap to fill, not as the normal state.

`CHANGELOG.md` stays in English. Each `docs/<lang>/changelog.md` contains only `{!CHANGELOG.md!}`, which includes the English file.

## What stays in English

- Everything the command line prints or asks: prompts, messages, tables and help texts. Readers compare the page with their terminal.
- Commands, options, file names, paths, code, configuration keys and package names, inside and outside code blocks.
- The `cli` generated blocks (the `--help` texts on the CLI reference page) and the check titles of the `doctor-checks` table. The script renders them in English in every language.
- Text inside images. Images are shared files in `docs/img/`; every language uses the same image, so link to it and never make a translated copy.
- The template-id headings on the example projects page (`## fastapi-auth-jwt` and the others). Their anchors are redirect targets.

Translate the prose around them, headings, admonition text and link texts. Keep relative links as they are: the paths are the same in every language.

## Generated blocks

Some tables are generated from the catalog and the CLI. In the page they sit between two comment lines:

```markdown
<!-- fastkit:generated levels -->
...
<!-- /fastkit:generated -->
```

Copy the two comment lines from the English page and never translate or edit what is between them. Then render the blocks of your language:

```console
$ python scripts/docs_blocks.py --lang ko
$ python scripts/docs_blocks.py --check
```

Catalog blocks (`levels`, `features`, `rules`, `package-managers`, `examples`, `concepts`) take their texts from the catalog overlay of the page's language, described below. The fixed words of the tables, such as the column headings, come from the `HEADINGS` table at the top of `scripts/docs_blocks.py`; a language without an entry there gets the English words, so add one for yours. The `cli` blocks and the check titles in the `doctor-checks` table stay in English, because they are the command line's own text.

## Catalog overlays

Level descriptions, feature labels and summaries, rule messages, concept titles and the Next steps texts come from the catalog. The English text is in `src/fastapi_fastkit/catalog/catalog.toml`; each language has an overlay at `src/fastapi_fastkit/catalog/i18n/<lang>.toml` with the same keys:

```toml title="src/fastapi_fastkit/catalog/i18n/ko.toml"
[levels."hello"]
label = "Hello"
description = "main.py 하나에 엔드포인트 3개, 메모리 데이터, 테스트가 들어 있습니다."
```

The overlays feed the generated blocks and the web generator page. To see every key to translate, print the English skeleton:

```console
$ python -m fastapi_fastkit.catalog strings
[levels."hello"]
label = "Hello"
description = "One main.py: 3 endpoints, in-memory data, tests."
...
```

Rules that `tests/test_catalog` checks:

- An overlay translates every text of the skeleton, and has no key the catalog lacks.
- Ids, package names and URLs are never translated, and code spans in backticks stay exactly as in English.
- Placeholders such as `{services}` stay, with the same names.
- A text may equal the English one only for the few names listed in `tests/test_catalog/test_overlays.py` (for example the `Hello` level label).

## Web generator page

`docs/<lang>/start/web-generator.md` is a copy of the English page in which you translate only:

- the H1 and the intro paragraph (keep the Pyodide link and the `fastkit init ... --no-venv` code span);
- the `<noscript>` text, keeping `<code>fastkit init</code>` and the link's `href`, and translating the link text;
- the text of the `fkg-static` paragraph;
- the sentence and the link text of the hidden `fkg-static-failed` paragraph, keeping `hidden`, the class, `<code>fastkit init</code>` and the `href`.

Keep the front matter, the `<div id="fastkit-generator" class="fkg" data-fkg-schema="1">` line, every tag and the `<script>` line byte for byte, and leave no blank line inside the `<div>`.

The page's own strings are in `docs/js/web-generator-strings/<lang>.json`: a flat `{"key": "text"}` file in UTF-8 with LF line endings and two-space indentation. Each language file has exactly the keys of `en.json`, in the same order, and each text keeps the `{placeholder}` names of the English text (`{name}`, `{package}`, `{max}`, `{count}`, `{filename}`, `{version}`, `{commit}`). The texts contain no HTML. Do not translate `fastkit`, `fastkit init`, `--author`, `--author-email`, `git config`, `Pyodide`, `MPL-2.0`, `PyPI`, `PowerShell`, `Ctrl+C` / `⌘C`, the example `orjson, httpx>=0.28` or `(_)` / `(-)`. `tests/test_docs/test_web_generator_page.py` checks the keys and placeholders.

## Navigation labels

The menu labels come from `nav` in `mkdocs.yml`. Each language lists its translated labels under `nav_translations`:

```yaml title="mkdocs.yml"
        - locale: ko
          name: 한국어
          build: true
          nav_translations:
            Home: 홈
            Web Generator: 웹 생성기
            Start: 시작하기
```

A label that is not listed stays in English. When the English `nav` gets a new section or page label that should be translated, add it to all six languages. `mkdocs.yml` uses CRLF line endings; keep them.

## Machine translation

`scripts/translate.py` sends English pages to an OpenAI-compatible API and writes the result to `docs/<lang>/` at the same path. It needs the `translation` dependency group (`pdm install -G translation`) and an API key in `--api-key`, `TRANSLATION_API_KEY` or, with `--api-provider github`, `GITHUB_TOKEN`.

```console
$ python scripts/translate.py --help
usage: translate.py [-h] [--target-lang TARGET_LANG]
                    [--api-provider {openai,github}] [--api-key API_KEY]
                    [--api-base-url API_BASE_URL] [--model MODEL] [--no-pr]
                    [--files FILES [FILES ...]] [--docs-dir DOCS_DIR]
                    [--max-retries MAX_RETRIES] [--retry-delay RETRY_DELAY]
                    [--request-delay REQUEST_DELAY]
...
```

Use it with care:

- Without `--files` it translates every `.md` file under `docs/en/` and overwrites the existing translations. Pass the pages you mean with `--files` (paths relative to `docs/en/`), and leave out `start/web-generator.md`, whose rules are above.
- It translates the whole file, generated blocks included. Run `python scripts/docs_blocks.py --lang <lang>` afterwards to restore them.
- Without `--no-pr` it creates a branch, commits, pushes and opens a pull request with `gh`, then switches to `main`. Pass `--no-pr` to review the files locally first.
- A fluent speaker reviews every machine translation before it is merged.

`make translate LANG=ko PROVIDER=github MODEL=openai/gpt-4o-mini` runs the same script.

## Check your translation

```console
$ python scripts/docs_blocks.py --check
$ python -m pytest tests/test_docs tests/test_catalog -q
$ mkdocs build --strict -d site
```

The strict build fails on a link to a page that exists neither in your language nor in English. Open the built pages of your language and check the menu labels, the generated tables and the web generator page.
