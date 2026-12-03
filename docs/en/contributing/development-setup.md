# Development Setup

A comprehensive guide for setting up a development environment to contribute to FastAPI-fastkit.

## Prerequisites

Before you begin, ensure you have:

- **Python 3.12 or higher** installed
- **Git** installed and configured
- **Basic knowledge** of Python and FastAPI
- **Text editor or IDE** (VS Code, PyCharm, etc.)

## Quick Setup with Makefile

FastAPI-fastkit provides a Makefile for easy development setup:

<div class="termy">

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ make install-dev
Setting up development environment...
Creating virtual environment...
Installing dependencies...
Installing pre-commit hooks...
✅ Development environment ready!
```

</div>

This single command:

- Installs the package in editable mode with dev dependencies
- Sets up pre-commit hooks
- Configures development tools

!!! note

    You should create and activate a virtual environment before running this command.

## Manual Setup

If you prefer manual setup or the Makefile doesn't work on your system:

### 1. Clone the Repository

<div class="termy">

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
```

</div>

### 2. Create Virtual Environment

<div class="termy">

```console
$ python -m venv .venv
$ source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

</div>

### 3. Install Dependencies

<div class="termy">

```console
# Install package in editable mode with development dependencies
$ pip install -e ".[dev]"

# Or install from requirements files
$ pip install -r requirements.txt
$ pip install -r requirements-dev.txt
```

</div>

The dev tools are pinned to the same versions in `pyproject.toml`, the
pre-commit hooks and both lock files: black 26.10.1, isort 9.0.1, mypy 2.3.1
and ruff 0.17.6. After pulling, bring your environment in line with
`pdm sync -G dev --clean` (or `uv sync --extra dev`).

The tests that start generated applications need FastAPI and a few more packages, which the `test-runtime` dependency group provides; without them those tests are skipped. CI installs it with `pdm install -G dev -G test-runtime`, and locally you can use `pdm sync -G dev -G test-runtime --clean`, `uv sync --extra dev --group test-runtime` or `pip install --group test-runtime` (pip 25.1 or later).

### 4. Set Up Pre-commit Hooks

<div class="termy">

```console
$ pre-commit install
pre-commit installed at .git/hooks/pre-commit
```

</div>

### 5. Verify Installation

<div class="termy">

```console
$ fastkit --version
fastapi-fastkit, version 1.2.1

$ python -m pytest tests/
======================== test session starts ========================
collected 45 items
tests/test_cli.py::test_init_command PASSED
tests/test_templates.py::test_template_listing PASSED
...
======================== 45 passed in 2.34s ========================
```

</div>

## Development Tools

The development environment includes several tools to maintain code quality:

### One-liner Commands

using Makefile:

```console
$ make format lint
Running isort...
Running black...
Running mypy...
✅ All checks passed!
```

using provided scripts:

```console
$ ./scripts/format.sh
$ ./scripts/lint.sh
```

### Code Formatting

**Black** - Code formatter:

<div class="termy">

```console
$ black src/ tests/
reformatted src/main.py
reformatted tests/test_cli.py
All done! ✨ 🍰 ✨
```

</div>

**isort** - Import sorter:

<div class="termy">

```console
$ isort src/ tests/
Fixing import order in src/main.py
```

</div>

### Code Linting

**mypy** - Type checking:

<div class="termy">

```console
$ mypy src/
Success: no issues found in 12 source files
```

</div>

## Available Make Commands

The project Makefile provides convenient commands for common development tasks:

### Setup Commands

| Command | Description |
|---------|-------------|
| `make install` | Install package in production mode |
| `make install-dev` | Install package with development dependencies |
| `make install-test` | Install package for testing (uninstall + reinstall) |
| `make uninstall` | Uninstall the package |
| `make clean` | Clean build artifacts and cache files |

### Code Quality Commands

| Command | Description |
|---------|-------------|
| `make format` | Format code with black and isort |
| `make format-check` | Check code formatting without making changes |
| `make lint` | Run all linting checks (isort, black, mypy) |

### Testing Commands

| Command | Description |
|---------|-------------|
| `make test` | Run all tests |
| `make test-verbose` | Run tests with verbose output |
| `make test-coverage` | Run tests with coverage report |
| `make coverage-report` | Generate detailed coverage report (FORMAT=html/xml/json/all) |

### Template Inspection Commands

| Command | Description |
|---------|-------------|
| `make inspect-templates` | Run template inspection on all templates |
| `make inspect-templates-verbose` | Run template inspection with verbose output |
| `make inspect-template` | Inspect specific template(s) (TEMPLATES parameter) |

The underlying script takes three flags worth knowing while iterating:
`--offline` (skip the PyPI freshness lookups), `--no-smoke` (skip booting
the generated project with uvicorn — the slowest step), and `--mypy`
(type-check the generated project; opt-in because it is slow). See
[Template Quality Assurance](../reference/template-quality-assurance.md)
for what each check actually does.

```console
$ python scripts/inspect-templates.py --templates fastapi-sqlmodel --offline --no-smoke
```

### Generated code lives in Jinja2 fragments

Everything `fastkit init` writes into a project (database and auth modules,
Docker files, pytest configuration, the SQL-backed example `/items` in
`fragments/items_sql/` and `fragments/items_sql_classic/`) is rendered from templates under
`src/fastapi_fastkit/fragments/`, not assembled from strings in Python. No
`main.py` is generated: every level keeps its template's `main.py`, and
fastkit wires each selected feature into it at the `# fastkit:imports` /
`# fastkit:routes` anchors, so features compose freely.

Adding a feature is roughly:

1. Add the option to `catalog/catalog.toml`.
2. For a standalone module, add `<area>/<feature>.py.j2` and return it from
   the generator, keyed by its project-relative path.
3. Add an `OverlayTarget` in `preset_layout.py` with the import and the
   module-level lines that mount the feature in `main.py`.
4. Extend the combination matrix in
   `tests/test_backends/test_project_builder_config_generator.py` — it
   asserts every rendered Python file parses with `ast.parse`.

Two constraints that are easy to trip over: every fragment must end with a
trailing newline (the environment is built with `keep_trailing_newline=True`),
and a template's `main.py` must keep its `# fastkit:imports` /
`# fastkit:routes` anchors, because `fastkit init` and `fastkit addroute`
insert at them.

The authoritative procedure lives next to the fragments themselves, in
[`src/fastapi_fastkit/fragments/README.md`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fragments/README.md).

### Options live in one catalog

The options `fastkit init` offers, their dependencies and the rules that
limit combinations come from `src/fastapi_fastkit/catalog/catalog.toml`. To
add an option:

1. Add it to its axis in `catalog.toml` (`[[axes.options]]`, with its
   packages and tags), and to the matching `*Choice` enum in
   `src/fastapi_fastkit/core/settings.py`. The enum and the catalog list the
   same options in the same order.
2. Teach `DynamicConfigGenerator` to generate it (see the fragments above).
3. Run `tests/test_catalog/test_agreement.py`; it fails when the enums,
   the catalog and the generator disagree.

Project generation is also available as a function without prompts or
subprocesses: `fastapi_fastkit.generation.generate(spec, target_dir)`.

### Documentation Commands

| Command | Description |
|---------|-------------|
| `make serve-docs` | Serve documentation locally |
| `make build-docs` | Build documentation |

### Translation Commands

| Command | Description |
|---------|-----------|
| `make translate` | Translate documentation (LANG, PROVIDER, MODEL parameters) |

### Examples

<div class="termy">

```console
# Format code and run all checks
$ make format lint
Running isort...
Running black...
Running mypy...
✅ All checks passed!

# Run tests with coverage
$ make test-coverage
======================== test session starts ========================
collected 45 items
tests/test_cli.py::test_init_command PASSED
...
======================== 45 passed in 2.34s ========================

---------- coverage: platform darwin, python 3.12.1-final-0 ----------
Name                     Stmts   Miss  Cover
--------------------------------------------
src/main.py                 45      2    96%
src/cli.py                  89      5    94%
src/templates.py            67      3    96%
--------------------------------------------
TOTAL                      201     10    95%

# Generate HTML coverage report
$ make coverage-report FORMAT=html
🌐 Opening HTML coverage report in browser...

# Translate documentation to Korean
$ make translate LANG=ko PROVIDER=github MODEL=gpt-4o-mini
Starting translation...
Running: python scripts/translate.py --target-lang ko --api-provider github --model gpt-4o-mini
```

</div>

## Project Structure

Understanding the project structure is crucial for development:

```bash
FastAPI-fastkit/
├── src/
│   ├── fastapi_fastkit/
│   │   ├── __main__.py                      # Entry point of the application
│   │   ├── backend/
│   │   │   ├── inspector.py                 # FastAPI-fastkit template inspector
│   │   │   ├── interactive/
│   │   │   │   ├── guided.py                # The guided dialogue of init
│   │   │   │   ├── prompts.py               # Prompts for the guided setup
│   │   │   │   ├── selectors.py             # Selectors logic for the guided setup
│   │   │   │   ├── summary.py               # Project summary table
│   │   │   │   └── validators.py            # User input validators
│   │   │   ├── main.py                      # Backend's logic entry point
│   │   │   ├── package_managers/
│   │   │   │   ├── base.py                  # Base class for package managers
│   │   │   │   ├── factory.py               # Factory for package managers
│   │   │   │   ├── pdm_manager.py           # PDM package manager
│   │   │   │   ├── pip_manager.py           # pip package manager
│   │   │   │   ├── poetry_manager.py        # Poetry package manager
│   │   │   │   └── uv_manager.py            # uv package manager
│   │   │   ├── project_builder/
│   │   │   │   ├── config_generator.py      # Configuration generator for project builder
│   │   │   │   └── dependency_collector.py  # Dependency collector for project builder
│   │   │   └── transducer.py                # Transducer for project builder
│   │   ├── cli.py                           # FastAPI-fastkit main CLI entry point
│   │   ├── commands/
│   │   │   ├── common.py                    # Helpers shared by init and startdemo
│   │   │   ├── defaults.py                  # git identity and package manager defaults
│   │   │   ├── init.py                      # The init command
│   │   │   └── startdemo.py                 # startdemo, an alias of init --template
│   │   ├── core/
│   │   │   ├── exceptions.py                # Exception handling
│   │   │   └── settings.py                  # Settings configuration
│   │   ├── fastapi_project_template/
│   │   │   ├── PROJECT_README_TEMPLATE.md   # fastkit template project base README file
│   │   │   ├── README.md                    # fastkit template README
│   │   │   ├── fastapi-custom-response/
│   │   │   ├── fastapi-default/
│   │   │   ├── fastapi-hello/
│   │   │   ├── fastapi-mcp/
│   │   │   ├── fastapi-single-module/
│   │   │   └── modules/
│   │   │       ├── api/
│   │   │       │   └── routes/
│   │   │       ├── crud/
│   │   │       └── schemas/
│   │   ├── py.typed
│   │   └── utils/
│   │       ├── logging.py                   # Logging configuration
│   │       └── main.py                      # FastAPI-fastkit main entry point
│   └── logs
├── tests
│   ├── conftest.py                          # pytest configuration
│   ├── test_backends/
│   ├── test_cli_operations/
│   ├── test_core.py
│   ├── test_rich/
│   ├── test_templates/
│   └── test_utils.py
├── uv.lock
├── docs/                                    # Documentation
├── scripts/                                 # Development scripts
├── mkdocs.yml
├── overrides/                               # mkdocs overrides
├── pdm.lock
├── pyproject.toml
├── requirements-docs.txt                    # requirements for documentation
├── requirements.txt                         # requirements for development
├── CHANGELOG.md
├── CITATION.cff
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE
├── MANIFEST.in
├── Makefile
├── README.md
├── SECURITY.md
└── env.example                              # environment example(configures translation AI model env vars)
```

### Key Directories

- **`src/fastapi_fastkit/`** - Main package source code
    - **`cli.py`** - Main CLI entry point
    - **`commands/`** - The `init` and `startdemo` commands
    - **`backend/`** - Core backend logic
        - **`inspection/`** - Template inspection pipeline (context, checks, consistency, freshness, smoke, lint, report)
        - **`inspector.py`** - Facade over `inspection/`, kept for the historical import path
        - **`interactive/`** - Guided setup components (dialogue, prompts, selectors, summary, validators)
        - **`package_managers/`** - Package manager implementations (pip, uv, pdm, poetry)
        - **`project_builder/`** - Project building utilities, including the fragment-driven config generator
        - **`scaffolder.py`** - The generation pipeline shared by `init` and its `startdemo` alias
        - **`transducer.py`** - Template transducer
    - **`core/`** - Core configuration and exceptions
    - **`fragments/`** - Jinja2 fragments rendered into generated projects (see above)
    - **`fastapi_project_template/`** - Project templates (fastapi-default, fastapi-domain-starter, etc.)
    - **`utils/`** - Shared utility functions
- **`tests/`** - Test suite
    - **`test_backends/`** - Backend-specific tests
    - **`test_cli_operations/`** - CLI operation tests
    - **`test_templates/`** - Template system tests
- **`docs/`** - Documentation (MkDocs)
    - User guides, tutorials, and API reference

## Development Workflow

### 1. Create a Feature Branch

<div class="termy">

```console
$ git checkout -b feature/add-new-template
Switched to a new branch 'feature/add-new-template'
```

</div>

### 2. Make Changes

Edit code, add features, fix bugs...

### 3. Run Tests and Checks

<div class="termy">

```console
$ make dev-check
Running all quality checks...
Running all tests...
✅ All tests passed!
```

</div>

### 4. Commit Changes

Pre-commit hooks will automatically run:

<div class="termy">

```console
$ git add .
$ git commit -m "Add new FastAPI template with authentication"
format...................................................................Passed
isort-check..............................................................Passed
black-fix................................................................Passed
mypy.....................................................................Passed
[feature/add-new-template abc1234] Add new FastAPI template with authentication
```

</div>

### 5. Push and Create Pull Request

<div class="termy">

```console
$ git push origin feature/add-new-template
$ gh pr create --title "Add new FastAPI template with authentication"
```

</div>

## Testing

### Running Tests

**All tests:**

<div class="termy">

```console
$ make test
# or
$ python -m pytest
```

</div>

**Specific test file:**

<div class="termy">

```console
$ python -m pytest tests/test_cli.py -v
```

</div>

**With coverage:**

<div class="termy">

```console
$ make test-coverage
# or
$ python -m pytest --cov=src --cov-report=html
```

</div>

### Writing Tests

When adding new features, always include tests:

```python
# tests/test_commands/test_new_feature.py
import pytest
from fastapi_fastkit.commands.new_feature import NewFeatureCommand

class TestNewFeatureCommand:
    def test_command_success(self):
        """Test successful command execution"""
        command = NewFeatureCommand()
        result = command.execute(valid_args)
        assert result.success is True
        assert result.message == "Feature executed successfully"

    def test_command_validation_error(self):
        """Test command with invalid arguments"""
        command = NewFeatureCommand()
        with pytest.raises(ValueError, match="Invalid argument"):
            command.execute(invalid_args)

    def test_command_edge_case(self):
        """Test edge case handling"""
        command = NewFeatureCommand()
        result = command.execute(edge_case_args)
        assert result.success is True
        assert "warning" in result.message.lower()
```

### Test Categories

**Unit Tests** - Test individual functions and classes:

```python
def test_validate_project_name():
    assert validate_project_name("valid-name") is True
    assert validate_project_name("invalid name!") is False
```

**Integration Tests** - Test command interactions:

```python
def test_init_command_creates_project(tmp_path):
    result = runner.invoke(cli, ['init'], input='test-project\n...')
    assert result.exit_code == 0
    assert (tmp_path / "test-project").exists()
```

**End-to-End Tests** - Test complete workflows:

```python
def test_full_project_creation_workflow(tmp_path):
    # Create project
    result = runner.invoke(cli, ['init'], input='...')
    assert result.exit_code == 0

    # Add route
    result = runner.invoke(cli, ['addroute', 'test-project', 'users'])
    assert result.exit_code == 0

    # Verify files exist
    assert (tmp_path / "test-project" / "src" / "api" / "routes" / "users.py").exists()
```

## Documentation

### Serving Documentation Locally

<div class="termy">

```console
$ make serve-docs
INFO     -  Building documentation...
INFO     -  Cleaning site directory
INFO     -  Documentation built in 0.43 seconds
INFO     -  [14:30:00] Serving on http://127.0.0.1:8000/
```

</div>

### Building Documentation

<div class="termy">

```console
$ make build-docs
INFO     -  Building documentation...
INFO     -  Documentation built in 0.43 seconds
```

</div>

### Web generator page

The page `docs/en/start/web-generator.md` runs fastkit in the browser with Pyodide. It loads files that `scripts/web_generator/build_assets.py` builds from the fastkit wheel, so build them before you preview the page. You need Node.js (CI uses 22) for the comparison below, and a virtual environment you can reinstall fastkit into, because the wheel replaces an editable install.

```bash
python -m pip wheel --no-deps -w dist .
python -m pip install dist/fastapi_fastkit-*.whl
python scripts/web_generator/build_assets.py --wheel dist/fastapi_fastkit-*.whl \
    --out docs/en/assets/fastkit-generator
make serve-docs
```

Then open `/start/web-generator/` on the local server. The first build downloads Pyodide into `.cache/web-generator` and checks every file against the pinned checksums (`--no-cache` skips the cache). `docs/en/assets/fastkit-generator/` and `.cache/web-generator/` are git-ignored and never committed. Without the assets the page shows a message that the generator files are not built.

To check that the page makes the same projects as the command line, run every case of the fixture file through the page's generator in Node and through the `fastkit` command of the installed wheel:

```bash
python scripts/web_generator/compare_with_cli.py \
    --assets docs/en/assets/fastkit-generator \
    --cases tests/fixtures/web_generator/cases.json
```

Add `--only 01-hello,03-layered` to run some cases (use ids from the fixture) and `--keep DIR` to keep both outputs. To compare one zip you downloaded from the page with the command shown next to it, use `compare_with_cli.py --zip demo.zip -- init --project-name demo ...`. To check a built site, run `mkdocs build --strict -d site` and then `python scripts/web_generator/check_site.py site`.

The page strings of each language are in `docs/js/web-generator-strings/<lang>.json`, and the level and feature texts come from the catalog overlays in `src/fastapi_fastkit/catalog/i18n/`. `tests/test_docs` checks that every language has the same keys and placeholders.

In CI the `Web generator` workflow runs on pull requests that touch the page, its scripts, the catalog or `src/`, and on pushes to `main`. It builds the wheel and the assets, compares every case with the command line, builds the docs site in strict mode and checks the page in all seven languages. The docs deployment repeats the build and the comparison before it publishes.

### Writing Documentation

Documentation is written in Markdown and built with MkDocs. Here's an example structure:

**Feature Guide Template:**

````markdown
# New Feature Guide

This guide explains how to use the new feature.

## Prerequisites

- FastAPI-fastkit installed
- Basic Python knowledge

## Usage

<div class="termy">

```console
$ fastkit new-feature --option value
✅ Feature executed successfully!
```

</div>

!!! tip "Pro Tip"
    Use `--help` to see all available options.
````

For detailed reference about using `mkdocs-material`, see [mkdocs-material documentation](https://squidfunk.github.io/mkdocs-material/reference/admonitions/).

## Code Style Guidelines

### Python Code Style

Follow [PEP 8](https://www.python.org/dev/peps/pep-0008/) with these specific rules:

- **Line length**: 88 characters (Black default)
- **Imports**: Organized with isort
- **Type hints**: Required for all public functions
- **Docstrings**: Google style for all public APIs

### Example

```python
from typing import List, Optional
from pathlib import Path

def create_project_structure(
    project_name: str,
    template_path: Path,
    output_dir: Optional[Path] = None,
) -> List[Path]:
    """Create project structure from template.

    Args:
        project_name: Name of the project to create
        template_path: Path to the template directory
        output_dir: Output directory, defaults to current directory

    Returns:
        List of created file paths

    Raises:
        ValueError: If project_name is invalid
        FileNotFoundError: If template_path doesn't exist
    """
    if not project_name.isidentifier():
        raise ValueError(f"Invalid project name: {project_name}")

    if not template_path.exists():
        raise FileNotFoundError(f"Template not found: {template_path}")

    # Implementation here...
    return created_files
```

## Environment Variables

For development, you can set these environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `FASTKIT_DEBUG` | Enable debug logging | `False` |
| `FASTKIT_DEV_MODE` | Enable development features | `False` |
| `FASTKIT_TEMPLATE_DIR` | Custom template directory | Built-in templates |
| `FASTKIT_CONFIG_DIR` | Configuration directory | `~/.fastkit` |
| `TRANSLATION_API_KEY` | Translation API key (put Github PAT when using [Github AI model provider](https://github.com/marketplace/models/azure-openai)) | `None` |

<div class="termy">

```console
$ export FASTKIT_DEBUG=true
$ export FASTKIT_DEV_MODE=true
$ fastkit init
DEBUG: Loading configuration from /home/user/.fastkit/
DEBUG: Available templates: ['fastapi-default', ...]
```

</div>

For other environment variable settings, refer to the [@settings.py](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/core/settings.py) module.

## Troubleshooting

### Common Issues

**1. Pre-commit hooks fail:**

<div class="termy">

```console
$ git commit -m "Fix bug"
black....................................................................Failed
hookid: black

Files were modified by this hook. Additional output:

would reformat src/cli.py
```

</div>

**Solution:** Run formatters and commit again:

<div class="termy">

```console
$ make format
$ git add .
$ git commit -m "Fix bug"
```

</div>

**2. Tests fail on different Python versions:**

**Solution:** Use tox to test multiple Python versions:

<div class="termy">

```console
$ pip install tox
$ tox
py38: commands succeeded
py39: commands succeeded
py310: commands succeeded
py311: commands succeeded
py312: commands succeeded
```

</div>

**3. Import errors in development:**

**Solution:** Install package in editable mode:
<div class="termy">

```console
$ pip install -e .
```

</div>

### Getting Help

- **[GitHub Issues](https://github.com/bnbong/FastAPI-fastkit/issues)**: Report bugs and request features
- **[GitHub Discussions](https://github.com/bnbong/FastAPI-fastkit/discussions)**: Ask questions and share ideas
- **Documentation**: Check the [User Guide](../user-guide/installation.md)

## Contributing Guidelines

### Before Submitting a PR

1. **Run all checks:** `make dev-check`
2. **Update documentation** if needed
3. **Add tests** for new features
4. **Follow commit message conventions**

### Commit Message Format

```
type(scope): brief description

Longer description if needed

Fixes #123
```

**Types:**

- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes
- `refactor`: Code refactoring
- `test`: Test additions/changes
- `chore`: Maintenance tasks

**Examples:**

```
feat(cli): add new template command

Add support for creating projects from custom templates.
The command accepts a template path and creates a new
project with the specified configuration.

Fixes #45

fix(templates): handle missing template files gracefully

When a template file is missing, show a clear error message
instead of crashing with a stack trace.

Fixes #67
```

## Release Process

For maintainers, the release process is:

1. **Update version** in `setup.py` and `__init__.py`
2. **Update CHANGELOG.md**
3. **Create release PR**
4. **Tag release** after merge
5. **GitHub Actions** automatically builds and publishes

<div class="termy">

```console
$ git tag v1.2.0
$ git push origin v1.2.0
```

</div>

## Next Steps

Now that your development environment is set up:

1. **[Explore the codebase](https://github.com/bnbong/FastAPI-fastkit/tree/main/src/fastapi_fastkit)** to understand the architecture
2. **Run the test suite** to ensure everything works
3. **Pick an [issue](https://github.com/bnbong/FastAPI-fastkit/issues)** from GitHub to work on
4. **Join [discussions](https://github.com/bnbong/FastAPI-fastkit/discussions)** to connect with other contributors

Happy coding! 🚀

!!! tip "Development Tips"
    - Use `make dev-check` before committing
    - Write tests first (TDD approach)
    - Keep commits small and focused
    - Update documentation with new features
