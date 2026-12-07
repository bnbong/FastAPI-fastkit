# Translation guide

The documentation is published in seven languages: English (`en`), Korean (`ko`), Japanese (`ja`), Chinese (`zh`), Spanish (`es`), French (`fr`) and German (`de`).

This page explains:

- what to translate;
- what stays in English;
- how the generated tables, the catalog texts and the web generator page are translated;
- how the tests check a translation.

## English is the source

Every page is written in English first, in `docs/en/`. Each language has the same page at the same path under `docs/<lang>/`, for example `docs/en/learn/generate.md` and `docs/ko/learn/generate.md`.

Every page exists in all seven languages; when you add or change an English page, the six translations follow in the same pull request or the next one.

When a language has no file for a page, the site shows the English page in that language's menu. Treat that as a gap to fill, not as the normal state.

`CHANGELOG.md` stays in English. Each `docs/<lang>/changelog.md` contains only `\{!CHANGELOG.md!}`, which includes the English file.

## What stays in English

- Everything the command line prints or asks: prompts, messages, tables, help texts and other output. Readers compare the page with their terminal.
- Commands, options, file names, paths, code, configuration keys and package names, inside and outside code blocks.
- Code blocks. Every fenced block stays exactly as in English, comments and sample output included.
- The `cli` generated blocks (the `--help` texts on the CLI reference page) and the check titles of the `doctor-checks` table. The script renders them in English in every language.
- Text inside images. Images are shared files in `docs/img/`; every language uses the same image, so link to it and never make a translated copy.
- Link targets and heading ids. Some headings end with an id such as `{#features}`, because other pages and redirects link to it. Translate the heading text and keep the id. The template-id headings on the example projects page (`## fastapi-auth-jwt {#fastapi-auth-jwt}` and the others) stay as they are.

Translate the prose around them, headings, admonition text, link texts and the alt text of every image. Keep relative links as they are: the paths are the same in every language.

## Generated blocks

Some tables are generated from the catalog and the CLI. In the page they sit between two comment lines:

```markdown
<!-- fastkit:generated levels -->
...
<!-- /fastkit:generated -->
```

1. Copy the two comment lines from the English page and never translate or edit what is between them.
2. Render the blocks of your language:

    ```console
    $ python scripts/docs_blocks.py --lang ko
    $ python scripts/docs_blocks.py --check
    ```

Catalog blocks (`levels`, `features`, `rules`, `package-managers`, `examples`, `concepts`) take their texts from the catalog overlay of the page's language, described below.

The fixed words of the tables come from the `HEADINGS` table at the top of `scripts/docs_blocks.py`:

- column headings;
- short sentences such as `{when} needs {require}.`;
- the punctuation and joins of lists (`separator`, `join_or`, `join_and`), so that a language such as Japanese can drop the spaces around them.

A translated language needs an entry with every key of `en` and the same `{placeholders}`; a language without an entry gets the English words.

The `cli` blocks and the check titles in the `doctor-checks` table stay in English, because they are the command line's own text.

## Catalog overlays {#catalog-overlays}

These texts come from the catalog:

- level descriptions;
- feature labels and summaries;
- rule messages;
- concept titles;
- the Next steps texts.

The English text is in `src/fastapi_fastkit/catalog/catalog.toml`. Each language has an overlay at `src/fastapi_fastkit/catalog/i18n/<lang>.toml` with the same keys:

```toml title="src/fastapi_fastkit/catalog/i18n/ko.toml"
[levels."hello"]
label = "Hello"
description = "main.py 하나에 엔드포인트 3개와 메모리 데이터가 들어 있고, 테스트도 함께 제공됩니다."
```

The overlays feed the generated blocks and the web generator page.

To see every key to translate, print the English skeleton:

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

The page's own strings are in `docs/js/web-generator-strings/<lang>.json`: a flat `{"key": "text"}` file in UTF-8 with LF line endings and two-space indentation. Each language file follows these rules:

- It has exactly the keys of `en.json`, in the same order.
- Each text keeps the `{placeholder}` names of the English text (`{name}`, `{package}`, `{max}`, `{count}`, `{filename}`, `{version}`, `{commit}`).
- The texts contain no HTML.

Do not translate:

- `fastkit`, `fastkit init`, `--author`, `--author-email` and `git config`;
- `Pyodide`, `MPL-2.0`, `PyPI` and `PowerShell`;
- `Ctrl+C` / `⌘C`;
- the example `orjson, httpx>=0.28`;
- `(_)` / `(-)`.

`tests/test_docs/test_web_generator_page.py` checks the keys and placeholders.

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

A label that is not listed stays in English, so a translated language lists every section and page label of the `nav`; `tests/test_docs/test_locale_parity.py` checks it.

When the English `nav` gets a new label, add it to every translated language. Keep the line endings of `mkdocs.yml` as they are.

## Machine translation

`scripts/translate.py` sends English pages to the OpenAI API and writes the result to `docs/<lang>/` at the same path. Another OpenAI-compatible API works too: pass its address with `--api-base-url`.

It needs the `translation` dependency group (`pdm install -G translation`) and an API key in `--api-key` or `TRANSLATION_API_KEY`.

```console
$ python scripts/translate.py --help
usage: translate.py [-h] [--target-lang TARGET_LANG] [--api-provider {openai}]
                    [--api-key API_KEY] [--api-base-url API_BASE_URL]
                    [--model MODEL] [--no-pr] [--files FILES [FILES ...]]
                    [--docs-dir DOCS_DIR] [--max-retries MAX_RETRIES]
                    [--retry-delay RETRY_DELAY]
                    [--request-delay REQUEST_DELAY]
...
```

Use it with care:

- Without `--files` it translates every `.md` file under `docs/en/` and overwrites the existing translations. Pass the pages you mean with `--files` (paths relative to `docs/en/`).
- It never translates `start/web-generator.md`, whose rules are above, or `changelog.md`.
- Code blocks, generated blocks and front matter are not sent to the API and come back unchanged, with the file's line endings. Run `python scripts/docs_blocks.py --lang <lang>` afterwards to render the generated blocks in your language.
- When a page cannot be translated, for example because the answer lost one of the placeholder lines that stand for the code, the script writes the other pages and then exits with status 1.
- Without `--no-pr` it creates a branch, commits, pushes and opens a pull request with `gh`, then switches to `main`. Pass `--no-pr` to review the files locally first.
- A fluent speaker reviews every machine translation before it is merged.

`make translate LANG=ko MODEL=gpt-4o-mini` runs the same script. The "Translate Documentation" workflow on GitHub runs it, renders the generated blocks and opens the pull request.

## Translate a language

A language is either pending, with its old 1.x pages still in place, or translated. The pending languages are listed in `PENDING_LOCALES` in `tests/test_docs/docs_support.py`.

The pull request that translates a language:

1. Translates every page of `docs/en/` into `docs/<lang>/` at the same path, including the alt text of every image.
2. Deletes the pages of `docs/<lang>/` that have no English page. Their old addresses redirect to the new pages.
3. Adds the language's entry to `HEADINGS` in `scripts/docs_blocks.py`, with every key of `en`.
4. Renders the generated blocks with `python scripts/docs_blocks.py --lang <lang>`.
5. Removes the language from `PENDING_LOCALES`, so that the checks below run for it.

## Check your translation

```console
$ python scripts/docs_blocks.py --check
$ python -m pytest tests/test_docs tests/test_catalog -q
$ mkdocs build --strict -d site
```

For every language that is not pending, `tests/test_docs/test_locale_parity.py` compares each page with the English page and names the page and the problem:

- the same pages as `docs/en/`, no more and no fewer, and `changelog.md` identical to the English file;
- the same generated blocks in the same order, rendered for the language, and the same front matter;
- the same code blocks, with identical content;
- the same heading levels in the same order, the same heading ids, and the same admonitions and tabs (`!!!`, `???`, `===`) with their types;
- the same number of paragraphs and list items on the page, and tables with the same rows and the same number of cells in each row;
- the same images in the same order, each with an alt text, and the same link targets;
- every link to a `#fragment` reaches a heading of that language's page;
- translated prose: a page that is the English text fails, and so does a sentence of four words or more left in English (outside tables).

The strict build fails on a link to a page that exists neither in your language nor in English.

Open the built pages of your language and check:

- the menu labels;
- the generated tables;
- the web generator page.
