# CONTRIBUTING of FastAPI-fastkit

It is highly desirable to improve the project to provide better access for users who are new to Python and FastAPI.

Highly appreciate it for your interesting in this project and for your contribution by investing your precious time.

Before contributing to this open source, I strongly recommend that you read the
[SECURITY.md](SECURITY.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) files to understand
the direction of this project and the precautions for cooperation.

### Milestone of FastAPI-fastkit

Before get started, you'd better take a look at [MILESTONE](https://github.com/bnbong/FastAPI-fastkit/discussions/2) of this project.

To provide good productivity and quality service, I opened the source code for this project, but the direction of the project must be properly and firmly to provide a good user experience, leaving a milestone for the project officially.

This document will also be a good indicator for you to gain insight into the direction of this project's contribution.

## Setting up development environment

FastAPI-fastkit uses following stacks:

- Python 3.12+
- click 8.2.0+
- rich 13.9.2+
- Jinja2 3.1+
- pre-commit
- pytest for testing
- black for code formatting
- isort for import sorting
- mypy for static type checking

### Current Source Structure (Version 2.X.X+)

```
src/fastapi_fastkit/
├── cli.py                     # `fastkit` command group and the smaller commands
├── commands/                  # init and startdemo
├── backend/                   # interactive prompts, package managers, addroute, doctor, inspection
├── catalog/                   # catalog.toml (levels, features, templates) and i18n overlays
├── generation/                # prompt-free generate() used by the CLI and the web generator
├── core/                      # settings and exceptions
├── utils/                     # file I/O, platform and output helpers
├── fragments/                 # Jinja2 fragments for init features
└── fastapi_project_template/  # bundled templates; modules/ holds the files addroute writes
```

### Quick Setup with Makefile

The easiest way to set up your development environment is using our Makefile:

1. Clone repository:

```bash
git clone https://github.com/bnbong/FastAPI-fastkit.git
cd FastAPI-fastkit
```

2. Set up complete development environment:

```bash
make dev-setup
```

This single command will:
- Upgrade pip to the latest version
- Install the package in development mode with all dev dependencies
- Install documentation dependencies
- Set up pre-commit hooks

The tests that start generated applications also need the `test-runtime` dependency group; without it they are skipped. Install it with `pip install --group test-runtime` (pip 25.1 or later). [Development setup](docs/en/contributing/development-setup.md) shows the same setup with pdm or uv.

### Manual Setup (Alternative)

If you prefer manual setup or need more control:

1. Create and activate virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate # for Windows, use: .venv\Scripts\activate
```

2. Install development dependencies:

```bash
make install-dev
```

### Available Development Commands

Use `make help` to see all available development commands:

```bash
make help
```

Key commands for contributors:

#### Development Workflow
- `make dev-setup` - Complete development environment setup
- `make dev-check` - Run all development checks (format, lint, test)
- `make dev-fix` - Fix formatting and run tests
- `make quick-test` - Quick test after code changes

#### Code Quality
- `make format` - Format code using black and isort
- `make format-check` - Check code formatting without making changes
- `make lint` - Run all linting checks (isort, black, mypy)

#### Testing
- `make test` - Run all tests
- `make test-verbose` - Run tests with verbose output
- `make test-coverage` - Run tests with coverage report
- `make coverage-report` - Generate detailed coverage report (supports FORMAT=html/xml/json/all)

#### Installation and Building
- `make install-test` - Install package for testing (uninstall + reinstall)
- `make clean` - Clean build artifacts and cache files
- `make build` - Build the package

#### Documentation
- `make build-docs` - Build documentation
- `make serve-docs` - Serve documentation locally

#### Translation
- `make translate` - Translate documentation (supports LANG and MODEL parameters)

### Development Workflow

1. **Before making changes:**
   ```bash
   make dev-setup  # First time only
   make dev-check  # Ensure everything is working
   ```

2. **During development:**
   ```bash
   make quick-test  # After making changes
   ```

3. **Before committing:**
   ```bash
   make dev-check  # Final verification
   ```

### Linting & Formatting

Code quality is maintained using these tools:

1. **Black**: Code formatting
   ```bash
   make format
   ```

2. **isort**: Import sorting (integrated with black profile)
   ```bash
   # Included in make format
   ```

3. **mypy**: Static type checking
   ```bash
   make lint
   ```

4. **All checks together**:
   ```bash
   make dev-check
   ```

### Testing

Run tests using these commands:

1. **Basic test run:**
   ```bash
   make test
   ```

2. **Verbose output:**
   ```bash
   make test-verbose
   ```

3. **Coverage report:**
   ```bash
   make test-coverage
   ```

4. **Detailed coverage report with options:**
   ```bash
   make coverage-report              # Terminal output
   make coverage-report FORMAT=html  # HTML report (opens in browser)
   make coverage-report FORMAT=all   # All formats (term, html, xml, json)
   ```

### Making PRs

Use these tags in PR title:

- [FEAT]: New feature
- [FIX]: Bug fix
- [DOCS]: Documentation changes
- [STYLE]: Code formatting
- [TEST]: Test code
- [REFACTOR]: Code refactoring
- [CHORE]: Build, config changes

Example:

```bash
# PR title example 1
'[FEAT] Add new FastAPI template for microservices'

# PR title example 2
'[FIX] Fix virtual environment activation in Windows'
```

#### Pre-commit

Pre-commit hooks are automatically installed with `make dev-setup`. The hooks will run automatically when you commit and include:

- Code formatting (black, isort)
- Linting checks
- Type checking (mypy)

If pre-commit finds issues, fix them and commit again:

```bash
make dev-fix  # Fix common issues
git add .
git commit -m "Your commit message"
```

## Documentation

Follow these documentation guidelines:

1. Docstring for all functions/classes (not necessary, but recommended)
2. Except for translations and typographical corrections, modifications to the core [README.md](README.md), [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) files of the FastAPI-fastkit project itself are prohibited.

## Adding new FastAPI-based template project

When adding a new FastAPI template project, follow these guidelines:

### Template Structure Requirements

1. Directory Structure:

A template needs at least `README.md-tpl`, `pyproject.toml-tpl` (with `fastapi` in `[project].dependencies`), a `main.py-tpl` that creates the `FastAPI` application (at the template root, in `src/` or in `src/app/`) and a `tests/` folder with a `test_*.py-tpl` module. Most templates also ship the files below (`fastapi-hello` deliberately ships only `main.py-tpl`, its tests, the requirements files, `README.md-tpl` and `.gitignore-tpl`):

```
template-name/
├── src/
│ ├── main.py-tpl
│ ├── api/
│ ├── core/            # config.py-tpl, pagination.py-tpl, responses.py-tpl
│ ├── crud/
│ └── schemas/
├── tests/
├── scripts/
├── pyproject.toml-tpl
├── requirements.txt-tpl
├── README.md-tpl
├── .env.example-tpl
├── .gitattributes-tpl
├── .gitignore-tpl
├── Dockerfile-tpl       # optional
└── .dockerignore-tpl    # required with a Dockerfile
```

2. File Extensions:
   - All Python source files must use `.py-tpl` extension
   - A template that reads settings ships `.env.example-tpl` (and `.gitattributes-tpl`), never `.env-tpl` (fastkit generates `.env`)
   - `.gitignore-tpl` must ignore `.env` and `.env.*` and keep `!.env.example`

3. Dependencies:
   - Declare dependencies and tool settings in `pyproject.toml-tpl` (`requires-python = ">=3.12"`); no `setup.py-tpl` or `setup.cfg-tpl`, no `FastAPI-fastkit` dependency
   - Specify version numbers in requirements.txt
   - Use latest stable versions of dependencies

4. API conventions:
   - Business routes under `API_V1_PREFIX` (`/api/v1`), `GET /health` returning `{"status": "ok"}` at the root, paginated lists (`limit` / `offset`, `{"items", "total", "limit", "offset"}`), 201 with `Location`, 204 on delete, `XCreate` / `XUpdate` / `XRead` schemas
   - `core/pagination.py-tpl` and `core/responses.py-tpl` identical to `fastapi_project_template/modules/core/`
   - Every `ENVIRONMENT` except `development` (`staging`, `production`) refuses a missing, example, or shorter than 32-byte `SECRET_KEY`

5. Catalog registration:
   - Add a `[[templates]]` entry to `src/fastapi_fastkit/catalog/catalog.toml` and its translations to every `catalog/i18n/<lang>.toml` overlay (see the Template Creation Guide)

See [Template Creation Guide](docs/en/contributing/template-creation-guide.md) for the full rules and the conventions checklist.

### Security Requirements

1. Implementation Requirements (for templates with settings, that is every template except `fastapi-hello`):
   - Environment variables management (`.env.example` committed, `.env` git-ignored)
   - Authentication where the template's purpose needs it
   - CORS origins only from `BACKEND_CORS_ORIGINS`, with credentials off for `*`
   - Exception handling and logging

2. Security Checks:
   - The template must pass the template inspection: `make inspect-template TEMPLATES="your-template-name"`
   - Include security middleware configurations
   - Follow security guidelines in SECURITY.md

### Documentation

1. README.md Requirements:
   - Use PROJECT_README_TEMPLATE.md format
   - Include comprehensive setup instructions
   - Document all environment variables
   - List all major dependencies
   - Provide API documentation

2. Code Documentation:
   - Include docstrings for all functions/classes
   - Document API endpoints
   - Include example usage (not necessary, but recommended)
   - Provide configuration explanations

### Testing

FastAPI-fastkit includes **automated template testing** that provides comprehensive validation:

#### ✅ CI/CD Template Inspection

When you submit a PR that modifies template files, the **Template PR Inspection** workflow automatically runs:

- 🔍 **Automatic Trigger**: Runs when files in `src/fastapi_fastkit/fastapi_project_template/` are modified
- ✅ **Validation**: Inspects changed templates using `inspect-changed-templates.py`
- 💬 **PR Feedback**: Posts success/failure comments directly on your PR

Additionally, a **Weekly Template Inspection** runs every Wednesday to validate all templates.

#### ✅ Automatic Template Testing

**Zero Configuration Required:**
- 🚀 New templates are **automatically discovered** and tested
- ⚡ No manual test file creation needed
- 🛡️ Consistent quality standards applied

**What the tests check:**
- ✅ **Project Creation**: Every template is generated with `--no-venv`; metadata is injected and no placeholder is left
- ✅ **Project Structure**: `README.md-tpl` and `pyproject.toml-tpl` exist, no `setup.py-tpl`, and the expected files and folders are generated
- ✅ **Project Identification**: The generated project is recognised as a fastkit project

These tests do not create a virtual environment or install anything. The template inspection (`make inspect-template`) installs the dependencies and runs the template's own tests.

**Test Execution:**
```bash
# Test all templates automatically
$ pytest tests/test_templates/test_all_templates.py -v

# Test your specific template
$ pytest tests/test_templates/test_all_templates.py::TestAllTemplates::test_template_creation[your-template-name] -v

# Test with PDM environment
$ pdm run pytest tests/test_templates/test_all_templates.py -v
```

#### ✅ Template-Specific Testing

While basic functionality is automatically tested, you should include template-specific tests:

1. **Required Template Tests:**
   - Basic CRUD operations (if applicable)
   - Authentication/Authorization (if implemented)
   - Error handling
   - API endpoints
   - Configuration validation

2. **Test Coverage Goals:**
   - Minimum 80% code coverage for template-specific logic
   - Include integration tests for external services
   - API testing examples in template documentation

#### ✅ Package Manager Testing

Test your template with all supported package managers:

```bash
# Test with different package managers
$ fastkit startdemo your-template-name --package-manager uv
$ fastkit startdemo your-template-name --package-manager pdm
$ fastkit startdemo your-template-name --package-manager poetry
$ fastkit startdemo your-template-name --package-manager pip
```

### Submission Process

1. **Initial Setup:**
   ```bash
   git clone https://github.com/bnbong/FastAPI-fastkit.git
   cd FastAPI-fastkit
   make dev-setup
   ```

2. **Development:**
   ```bash
   # Create new branch
   git checkout -b feature/new-template-name

   # Implement your template
   # ...

   # Run development checks
   make dev-check
   ```

3. **Pre-submission Checklist:**
   ```bash
   make dev-check  # Must pass all checks
   ```
   - [ ] All Python files use the `.py-tpl` extension
   - [ ] No FastAPI-fastkit dependency
   - [ ] Template registered in `catalog.toml` and the `i18n/<lang>.toml` overlays
   - [ ] Security requirements met
   - [ ] Documentation complete
   - [ ] `make inspect-template TEMPLATES="your-template-name"` passes
   - [ ] All make dev-check tests pass
   - [ ] **Automatic template tests pass** (new templates tested automatically)
   - [ ] **Package manager compatibility verified** (tested with UV, PDM, Poetry, PIP)
   - [ ] **Template-specific functionality tested** (if applicable)

4. **Pull Request:**
   - Provide detailed description
   - Include test results from `make test-coverage`
   - Document any special requirements
   - Reference related issues

<br>

For more detailed information about security requirements and project guidelines, please refer to:
- [SECURITY.md](SECURITY.md) for security guidelines
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for project principles

## Contributing Translations

The documentation is published in seven languages: English (`en`), Korean (`ko`), Japanese (`ja`), Chinese (`zh`), Spanish (`es`), French (`fr`) and German (`de`). English in `docs/en/` is the source, and every page exists at the same path under `docs/<lang>/` in each language.

The [Translation Guide](docs/en/contributing/translation-guide.md) describes the whole process: what stays in English, the generated tables, the catalog overlays, the web generator page, the menu labels in `mkdocs.yml`, machine translation with `scripts/translate.py` (`make translate`), and the checks a translation must pass. Follow it rather than this file.

Before opening a translation PR (with the `[DOCS]` tag), run the checks from the guide:

```bash
python scripts/docs_blocks.py --check
python -m pytest tests/test_docs tests/test_catalog -q
mkdocs build --strict -d site
```

## Additional note

If you look at source codes, you will see a commentary at the top of the module that describes about the module.

In that section, I have my information as the manager of this project as author, but that doesn't mean I'm the only one who can modify the module.

I emphasize that the reason I left my information in the comment section is to specify the information about the project's final director and not to increase the barriers to entry into the open source contribution of other contributors.

**However**, I would like to inform you that I have only the right to modify the document file content itself of FastAPI-fastkit project's core documents (README.md, SECURITY.md, CODE_OF_CONDUCT.md, CONTRIBUTING.md) file.

If the contribution to the project includes the document contribution except translation and typographical corrections, there is a possibility that PR will be rejected.

---
@author bnbong bbbong9@gmail.com
