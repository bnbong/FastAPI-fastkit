# Development setup

This page shows how to:

- set up the FastAPI-fastkit repository;
- run its tests and checks;
- follow its code rules;
- build the documentation with the web generator;
- prepare a release.

Read `CONTRIBUTING.md` in the repository for the pull request process.

## Requirements

- Python 3.12 or later (`requires-python = ">=3.12"`).
- git.
- PDM, which the CI workflows use, or uv. pip works too.
- Node.js (CI uses version 22), only to compare the web generator with the command line.

## Install

Clone the repository and install fastkit in editable mode with the development tools:

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ pdm install -G dev -G test-runtime
$ pdm run pre-commit install
```

With uv, run `uv sync --extra dev --group test-runtime`.

With pip:

1. Create and activate a virtual environment.
2. Run `make dev-setup`, which:
    - upgrades pip;
    - installs fastkit with `pip install -e ".[dev]"`;
    - installs the docs dependencies from `requirements-docs.txt`;
    - runs `pre-commit install`.
3. Add `pip install --group test-runtime` (pip 25.1 or later) for the runtime tests.

The dev tools have the same versions in `pyproject.toml` and both lock files:

- black 26.10.1;
- isort 9.0.1;
- mypy 2.3.1;
- ruff 0.17.6.

The pre-commit hooks pin black, isort and mypy to the same versions.

After pulling, bring your environment in line with `pdm sync -G dev --clean` (or `uv sync --extra dev`).

The tests that start generated applications need FastAPI and a few more packages, which the `test-runtime` dependency group provides; without them those tests are skipped.

CI installs it with `pdm install -G dev -G test-runtime`. Locally you can use:

- `pdm sync -G dev -G test-runtime --clean`;
- `uv sync --extra dev --group test-runtime`;
- `pip install --group test-runtime` (pip 25.1 or later).

## Run the tests

`pytest` runs the whole suite from the repository root (`testpaths = ["tests"]`).

Tests marked `extended` are slower end-to-end tests; leave them out while you iterate:

```console
$ pdm run pytest -m "not extended"
$ pdm run pytest tests/test_docs -q
```

`make test` runs `pytest`, and `make test-coverage` runs it with coverage (`--cov-fail-under=80`) and writes `htmlcov/` and `coverage.xml`.

The Test and Coverage workflow runs the suite on Ubuntu with Python 3.12, 3.13 and 3.14 and on Windows with Python 3.12 and 3.14. A second job runs it with implicit text encodings turned into errors and once more under a non-UTF-8 C locale.

## Checks

```console
$ make lint
Running isort check...
isort --sp pyproject.toml --check .
Skipped 5 files
Running black check...
black --config pyproject.toml --check .
All done! ✨ 🍰 ✨
253 files would be left unchanged.
Running mypy check...
mypy --config-file pyproject.toml src
Success: no issues found in 98 source files
```

| Command | What it does |
| --- | --- |
| `make format` | Sorts imports with isort and formats with black. |
| `make format-check` | Shows what `make format` would change, without changing it. |
| `make lint` | isort and black in check mode, then `mypy src` (strict). |
| `make dev-check` | `make format-check`, `make lint` and `make test`. |
| `make dev-setup` | Installs fastkit with the dev tools, the docs dependencies and the pre-commit hooks with pip. |
| `make help` | Lists every target. |

The pre-commit hooks run the same isort, black and mypy commands, plus whitespace, end-of-file, YAML and TOML checks.

## Code rules

- Code under `src/fastapi_fastkit/` (outside the templates) reads and writes text files through `src/fastapi_fastkit/utils/textio.py`, which sets UTF-8 and keeps or sets line endings explicitly.
- Every `subprocess` call passes `encoding="utf-8", errors="replace"`.
- Platform differences (Windows paths of virtual environments, executables, console encoding, file removal) go through `src/fastapi_fastkit/utils/platform.py`.
- Tests must pass on Windows: no hard-coded `/tmp`, no expected paths joined with `/`, a POSIX-only skip for `chmod` tests. To test a Windows branch, patch the check in `src/fastapi_fastkit/utils/platform.py`; never patch `os.name`.
- Keep each file's line endings.
- New code comes with behaviour tests.

### Options and generated code

The options `fastkit init` offers, their packages and the rules between them come from `src/fastapi_fastkit/catalog/catalog.toml`.

A new option goes into its axis there and into the matching option list in `src/fastapi_fastkit/core/settings.py`; `tests/test_catalog/test_agreement.py` fails when the two disagree.

The files that features add to a project are Jinja2 templates under `src/fastapi_fastkit/fragments/`, never strings assembled in Python. `src/fastapi_fastkit/fragments/README.md` lists the layout and the steps to add a feature. Every fragment ends with a newline.

## Documentation

The site is built with MkDocs and Material. Install the docs dependencies with `pdm install -G docs` or `pip install -r requirements-docs.txt`, then build the site the way CI does:

```console
$ mkdocs build --strict -d site
```

`make serve-docs` serves it at `http://127.0.0.1:8000/` while you edit; `make build-docs` builds without `--strict`.

English pages are in `docs/en/`; the [Translation guide](translation-guide.md) covers the other languages.

### Generated blocks

Reference tables and help texts sit between two comment lines in the page and are rendered from the catalog and the CLI:

```markdown
<!-- fastkit:generated cli init -->
...
<!-- /fastkit:generated -->
```

Never edit inside a block.

After you change the catalog, a command's help text or the doctor checks, or after you add a block (the two comment lines with nothing between them), run the script:

```console
$ python scripts/docs_blocks.py
$ python scripts/docs_blocks.py --check
```

The first command rewrites every stale block; `--check` lists the stale ones and exits with status 1. `--lang ko` limits either to one language.

`tests/test_docs` fails while a block is stale.

### Page rules

`tests/test_docs` also checks the English pages:

- Every page under `docs/en/` is in the `nav` of `mkdocs.yml`, and every `nav` entry exists.
- Links to the FastAPI documentation use the addresses of the catalog concepts (the generated `concepts` blocks), or an address listed in `tests/test_docs/test_site_structure.py`.
- No pull request or issue numbers.
- A prose paragraph has at most 50 words; split a longer one or turn it into a list.
- In every language, each admonition has a title in quotes (`!!! note "Title"`), and a page has at most four admonitions.

In ```` ```console ```` blocks, put `$ ` before each command and never start a line with `# `: the copy button copies such a line as a command. Put comments after the command instead.

### When you move or delete a page

Add the old path to `REDIRECTS` in `scripts/mkdocs_hooks/redirects.py`, with the new address as the value. After each build the hook writes a page at the old address, in every language, that sends the reader to the new one.

`tests/test_docs/test_redirects.py` checks that no old path still exists as a page and that every target does.

### Web generator page

The page `docs/en/start/web-generator.md` runs fastkit in the browser with Pyodide. It loads files that `scripts/web_generator/build_assets.py` builds from the fastkit wheel, so build them before you preview the page.

!!! note "Node.js and a virtual environment"
    You need Node.js (CI uses 22) for the comparison below, and a virtual environment you can reinstall fastkit into, because the wheel replaces an editable install.

```bash
python -m pip wheel --no-deps -w dist .
python -m pip install dist/fastapi_fastkit-*.whl
python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
    --out docs/en/assets/fastkit-generator
make serve-docs
```

Then open `/start/web-generator/` on the local server.

The first build downloads Pyodide into `.cache/web-generator` and checks every file against the pinned checksums (`--no-cache` skips the cache). `docs/en/assets/fastkit-generator/` and `.cache/web-generator/` are git-ignored and never committed.

Without the assets the page shows a message that the generator files are not built.

To check that the page makes the same projects as the command line, run every case of the fixture file through the page's generator in Node and through the `fastkit` command of the installed wheel:

```bash
python scripts/web_generator/compare_with_cli.py \
    --assets docs/en/assets/fastkit-generator \
    --cases tests/fixtures/web_generator/cases.json
```

Add `--only 01-hello,03-layered` to run some cases (use ids from the fixture) and `--keep DIR` to keep both outputs.

To compare one zip you downloaded from the page with the command shown next to it, use `compare_with_cli.py --zip demo.zip -- init --project-name demo ...`.

To check a built site, run `mkdocs build --strict -d site` and then `python scripts/web_generator/check_site.py site`.

The page strings of each language are in `docs/js/web-generator-strings/<lang>.json`, and the level and feature texts come from the catalog overlays in `src/fastapi_fastkit/catalog/i18n/`. `tests/test_docs` checks that every language has the same keys and placeholders.

In CI the Web generator workflow runs on pushes to `main` and on pull requests that change any of:

- `src/`, `docs/`, `README.md` or `CHANGELOG.md`;
- the docs and web generator scripts;
- `pyproject.toml` or `mkdocs.yml`.

The workflow:

- builds the wheel and the assets;
- compares every case with the command line;
- builds the docs site in strict mode;
- checks the page in all seven languages.

The docs deployment repeats the build and the comparison before it publishes with `mkdocs gh-deploy --strict`.

## Pull requests

Start the pull request title with a tag from `CONTRIBUTING.md`: `[FEAT]`, `[FIX]`, `[DOCS]`, `[STYLE]`, `[TEST]`, `[REFACTOR]` or `[CHORE]`, for example `[FIX] Fix virtual environment activation in Windows`.

Run `make dev-check` before you push.

A pull request that changes a template also runs the template inspection described in the [Template guide](template-creation-guide.md#checks).

## Releases

1. Set `__version__` in `src/fastapi_fastkit/__init__.py`; the package version is read from there.
2. Add the release to `CHANGELOG.md` under a `## vX.Y.Z` heading. Each entry is one or two sentences, with no pull request numbers and no internal function names.
3. Publish a GitHub release. The Distribute workflow then writes the release tag into `src/fastapi_fastkit/__init__.py`, builds the package with PDM and publishes it to PyPI.
