# FastAPI Template Creation Guide

A comprehensive guide for adding new FastAPI project templates to FastAPI-fastkit.

## 🎯 Overview

Adding a new template follows a 5-step process:

1. **📋 Planning & Design** - Define template purpose and structure
2. **🏗️ Template Implementation** - Create required structure and files
3. **🔍 Local Validation** - Validate template using inspector
4. **📚 Documentation** - Write README and usage guide
5. **🚀 Submission & Review** - Create PR and community review

## 📋 Step 1: Planning & Design

### Define Template Purpose

Before creating a new template, answer these questions:

- **What is the unique value of this template?**
- **How does it differentiate from existing templates?**
- **Which user group is the target audience?**
- **What technology stack will it include?**

### Template Naming Convention

```
fastapi-{purpose}-{stack}
```

Examples:

- `fastapi-microservice` (Microservice template)
- `fastapi-graphql` (GraphQL integration template)
- `fastapi-auth-jwt` (JWT authentication template)

### Technology Stack Planning

Pre-define the main technologies to include:

```yaml
# Example: fastapi-microservice template
core_dependencies:
  - fastapi
  - uvicorn
  - pydantic
  - pydantic-settings

additional_features:
  - sqlalchemy (ORM)
  - alembic (migrations)
  - redis (caching)
  - celery (background tasks)
  - pytest (testing)

development_tools:
  - black (code formatting)
  - isort (import sorting)
  - mypy (type checking)
  - pre-commit (Git hooks)
```

## 🏗️ Step 2: Template Implementation

### Required Directory Structure

```
fastapi-{template-name}/
├── src/                          # Application source code
│   ├── main.py-tpl              # ✅ FastAPI app entry point (required)
│   ├── __init__.py-tpl
│   ├── api/                     # API routers
│   │   ├── __init__.py-tpl
│   │   ├── api.py-tpl           # Main API router (mounted under API_V1_PREFIX)
│   │   └── routes/              # Individual routes
│   │       ├── __init__.py-tpl
│   │       └── items.py-tpl     # Example route
│   ├── core/                    # Core configuration
│   │   ├── __init__.py-tpl
│   │   ├── config.py-tpl        # The only settings module (reads .env)
│   │   ├── pagination.py-tpl    # Page envelope (copy of modules/core/pagination.py-tpl)
│   │   └── responses.py-tpl     # error_responses() (copy of modules/core/responses.py-tpl)
│   ├── crud/                    # CRUD logic
│   │   ├── __init__.py-tpl
│   │   └── items.py-tpl
│   ├── schemas/                 # Pydantic models
│   │   ├── __init__.py-tpl
│   │   └── items.py-tpl
│   └── utils/                   # Utility functions
│       ├── __init__.py-tpl
│       └── helpers.py-tpl
├── tests/                       # ✅ Tests (required)
│   ├── __init__.py-tpl
│   ├── conftest.py-tpl         # pytest configuration
│   └── test_items.py-tpl       # Example tests
├── scripts/                     # Scripts
│   ├── format.sh-tpl           # Code formatting
│   ├── lint.sh-tpl             # Linting
│   ├── run-server.sh-tpl       # Server execution
│   └── test.sh-tpl             # Test execution
├── pyproject.toml-tpl           # ✅ Primary metadata (PEP 621, required)
├── requirements.txt-tpl         # 🟡 Optional when pyproject declares deps
├── README.md-tpl               # ✅ Project documentation (required)
├── .env.example-tpl            # Shareable environment variables (fastkit creates .env from it)
├── .gitattributes-tpl          # Line-ending policy (LF for scripts, Docker, env files)
├── .gitignore-tpl              # Git ignore file (must ignore .env)
├── Dockerfile-tpl              # Optional: non-root user, no .env in the image
└── .dockerignore-tpl           # Required with a Dockerfile (excludes .env, .git, .venv)
```

**Minimum required files.** A template must provide:

- `tests/` directory
- `README.md-tpl`
- `pyproject.toml-tpl` (PEP 621)
- A declaration of `fastapi` as a dependency in `pyproject.toml-tpl`
  `[project].dependencies` or `requirements.txt-tpl`

`requirements.txt-tpl` is not required when `pyproject.toml-tpl` declares
`[project].dependencies` — but when a template ships both, they must agree:
inspection fails on dependency drift between them.

**New templates are pyproject-first and must not ship `setup.py-tpl`.** No
bundled template has one as of v1.4.0. Inspection still accepts the file so
out-of-tree templates keep working, but it is a legacy path.

**Target Python 3.12 consistently**: `requires-python = ">=3.12"`, black
`target-version = ["py312"]`, mypy `python_version = "3.12"`, and
`python:3.12-slim` for any Docker base image. Inspection checks that the
three pins agree. fastkit keeps the template's `requires-python` in the
generated project.

**Environment and Git files:**

- Ship `.env.example-tpl` with placeholder values, never `.env-tpl`; fastkit
  creates the project's `.env` from it with a unique `SECRET_KEY`.
- `.gitignore-tpl` must ignore `.env` and `.env.*`, re-include
  `!.env.example`, and not ignore files the template ships (a bare
  `[Ss]cripts` rule hides `scripts/`).
- Ship a `.gitattributes-tpl` that pins LF for shell scripts, Docker files,
  `Makefile` and env files; copy one from an existing template.
- Every template's settings define `SECRET_KEY` and refuse to start with any
  `ENVIRONMENT` other than `development` (`staging`, `production`) when it is
  missing, an example value, or shorter than 32 bytes; in `development` an
  example value only warns. Copy the
  validator and `KNOWN_EXAMPLE_SECRET_KEYS` from `fastapi-default`'s
  `src/core/config.py-tpl`.
- Development tool settings (black, isort, mypy, pytest) live in
  `pyproject.toml-tpl`; templates do not ship `setup.cfg-tpl`.
- A Dockerfile runs the app as a non-root user, copies only what the app
  needs (never `.env`), and comes with a `.dockerignore-tpl`.

**API conventions.** Every template, `fastkit init` feature module and
`addroute` output follows the same HTTP contract, and the template's tests
check the parts it implements:

- [ ] Business routers are mounted under `settings.API_V1_PREFIX`
      (`/api/v1`); routers carry only their resource prefix
      (`APIRouter(prefix="/items", tags=["items"])`) and no trailing slash
      (collection route `""`, item route `"/{item_id}"`).
- [ ] `GET /health` at the root returns `{"status": "ok"}` without auth or
      I/O; with a database or cache, `GET /ready` returns 200
      `{"status": "ok"}` or 503 `{"status": "unavailable"}`.
- [ ] List endpoints take `limit` (1-100, default 20) and `offset` and
      return `Page[XRead]` (`{"items", "total", "limit", "offset"}`) from
      `core/pagination.py`.
- [ ] POST returns 201 with a `Location` header; DELETE returns 204 with no
      body; PUT replaces (takes `XCreate`), PATCH applies `XUpdate` with
      `exclude_unset=True`.
- [ ] 404 body is `{"detail": "<Resource> not found"}`, 409 for conflicts,
      every 401 has `WWW-Authenticate`, and 5xx bodies never contain
      exception text. Error responses are documented with
      `error_responses(...)` from `core/responses.py`.
- [ ] Schemas are named `XCreate`, `XUpdate`, `XRead` (pydantic v2,
      `model_config`), and dependencies use `Annotated` aliases.
- [ ] Request-scoped session dependencies never commit after `yield`;
      services or repositories commit.
- [ ] CORS origins come only from `BACKEND_CORS_ORIGINS`, and `*` turns
      credentials off.
- [ ] Shipped tests never modify shipped data files or the developer's
      database.

A template with list endpoints ships `core/pagination.py-tpl`, and one that
documents errors with `error_responses(...)` ships `core/responses.py-tpl`.
Both must be identical to the canonical files in
`fastapi_project_template/modules/core/`; a repository test compares every
copy.

**Never declare `FastAPI-fastkit` as a runtime dependency** of a generated
project. The CLI is a development tool; a template's dependency list should
contain only what the generated application itself imports.

### Register the Template in the Catalog

A template directory is not enough. Add a `[[templates]]` entry to
`src/fastapi_fastkit/catalog/catalog.toml`, in the position where the
template should appear in `fastkit list-templates` (the file's order is the
display order):

```toml
[[templates]]
id = "fastapi-your-template"
kind = "example"
description = "Your Template Title"
concepts = ["dependencies", "settings"]
```

- `id` is the template directory name. The entries and the directories under
  `fastapi_project_template/` must be the same set.
- `description` must equal the first heading of `README.md-tpl` without the
  `# `: with `# Your Template Title` on its first line, the description is
  `Your Template Title`.
- `kind` is `level`, `example` or `internal`; new example projects use
  `example`.
- `concepts` lists ids of the `[[concepts]]` entries in the same file; use
  `[]` if none apply.

`tests/test_catalog/test_agreement.py` fails when an entry and its directory
or README heading disagree, and the catalog loader rejects unknown keys or
concepts.

### File Writing Guide

#### 1. Writing main.py-tpl

```python
"""
FastAPI application entry point

This file is the main application for the <project_name> project created with FastAPI-fastkit.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.api import api_router
from src.core.config import settings

# fastkit:imports

# Create FastAPI app (required for inspector validation)
app = FastAPI(title=settings.PROJECT_NAME)

# CORS only for the configured origins; "*" never with credentials
if settings.all_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.all_cors_origins,
        allow_credentials="*" not in settings.all_cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# fastkit:routes
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Liveness probe: no authentication and no I/O."""
    return {"status": "ok"}
```

#### 2. Writing pyproject.toml-tpl (preferred)

Modern templates should declare metadata and dependencies with a PEP 621
`pyproject.toml-tpl`. At minimum the file must expose a `[project]` section with
`name`, `version`, a `description`, and a `dependencies` list that includes
`fastapi`. Templates must also carry two FastAPI-fastkit identity markers so
`is_fastkit_project()` can tell generated projects apart from unrelated FastAPI
projects in the user's workspace:

- `[FastAPI-fastkit templated]` prefix in `description`
- A dedicated `[tool.fastapi-fastkit]` table with `managed = true`

Detection accepts either marker (matching is case-insensitive). Metadata
injection will add both at project generation time if a template omits them,
but authors should include them explicitly.

```toml
[project]
name = "<project_name>"
version = "0.1.0"
description = "[FastAPI-fastkit templated] <description>"
authors = [
    {name = "<author>", email = "<author_email>"},
]
readme = "README.md"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.34.0",
    "pydantic>=2.10.0",
    "pydantic-settings>=2.7.0",
    "python-dotenv>=1.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "httpx>=0.28.0",
]

[tool.fastapi-fastkit]
managed = true

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

#### 3. Writing requirements.txt-tpl (optional)

Optional when `pyproject.toml-tpl` declares `[project].dependencies`. Still
useful for templates that prefer `pip`-only workflows. It lists runtime
dependencies only, because the Dockerfile installs it. Test and lint tools go
in `requirements-dev.txt-tpl`, which starts with `-r requirements.txt`, and
in the dev dependency group of `pyproject.toml-tpl`.

Packages that do not install on every platform need an environment marker.
`uvloop` does not support Windows, so templates pin it as
`uvloop==0.22.1; sys_platform != "win32"`.

```txt
# FastAPI core dependencies (required)
fastapi==0.104.1
uvicorn[standard]==0.24.0

# Data validation
pydantic==2.5.0
pydantic-settings==2.1.0

# Environment variable management
python-dotenv==1.0.0

# Database (if needed)
sqlalchemy==2.0.23
alembic==1.13.0

```

```txt
# requirements-dev.txt-tpl
-r requirements.txt

# Development tools
pytest==7.4.3
pytest-asyncio==0.21.1
httpx==0.25.2

# Code quality
black==23.11.0
isort==5.12.0
mypy==1.7.1
```

#### 4. Route anchors

Templates that ship a `main.py-tpl` or an API aggregator module should mark
where `fastkit addroute` inserts code:

```python
from src.app.api import health

# fastkit:imports

api_router = APIRouter()
api_router.include_router(health.router)

# fastkit:routes
```

Without the anchors, `addroute` falls back to an AST-based insertion that
locates the import block and the router registrations itself — so a template
missing them still works, but the result is less predictable. Keep the
comments in place when editing these files.

#### 5. Writing Test Files

```python
# tests/test_items.py-tpl
"""
Items API test module
"""
import pytest
from fastapi.testclient import TestClient
from src.main import app

client = TestClient(app)

def test_read_root():
    """Test root endpoint"""
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()

def test_health_check():
    """Test health check"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_create_item():
    """Test item creation"""
    item_data = {
        "name": "Test Item",
        "description": "Test Description"
    }
    response = client.post("/api/v1/items", json=item_data)
    assert response.status_code == 201
    assert response.headers["location"].endswith(f"/api/v1/items/{response.json()['id']}")
    assert response.json()["name"] == item_data["name"]

def test_read_items():
    """Test reading items list"""
    response = client.get("/api/v1/items", params={"limit": 20, "offset": 0})
    assert response.status_code == 200
    assert set(response.json()) == {"items", "total", "limit", "offset"}
```

## 🔍 Step 3: Local Validation

### Running Automated Validation Scripts

Once your new template is ready, validate it with these commands:

```bash
# Validate all templates
make inspect-templates

# Validate specific template only
make inspect-template TEMPLATES="fastapi-your-template"

# Validate with verbose output
python scripts/inspect-templates.py --templates "fastapi-your-template" --verbose

# Fast local loop: no network, no server boot
python scripts/inspect-templates.py --templates "fastapi-your-template" \
    --offline --no-smoke

# Full check before opening a PR (adds mypy over the generated project)
python scripts/inspect-templates.py --templates "fastapi-your-template" --mypy
```

`--offline` skips the PyPI dependency-freshness lookups, `--no-smoke` skips
booting the generated project (the slowest step), and `--mypy` type-checks
the generated project. See
[Template Quality Assurance](../reference/template-quality-assurance.md) for
what every check does.

!!! note

    When you submit a PR, the **Template PR Inspection** workflow will automatically run and validate your template changes. You'll receive feedback directly on your PR.

### Validation Checklist

The inspector automatically validates the following items:

#### ✅ File Structure Validation

- [ ] `tests/` directory exists
- [ ] `README.md-tpl` file exists
- [ ] `pyproject.toml-tpl` exists (no `setup.py-tpl` in new templates)

#### ✅ File Extension Validation

- [ ] All Python files use `.py-tpl` extension
- [ ] No `.py` extension files exist

#### ✅ Dependencies Validation

- [ ] `fastapi` is declared in at least one of:
    - [ ] `pyproject.toml-tpl` under `[project].dependencies` (preferred)
    - [ ] `requirements.txt-tpl`
- [ ] `requirements.txt-tpl` and `[project].dependencies` do not disagree
- [ ] `FastAPI-fastkit` is **not** a runtime dependency

#### ✅ FastAPI Implementation Validation

- [ ] `FastAPI` import exists in `main.py-tpl`
- [ ] App creation like `app = FastAPI()` exists in `main.py-tpl`

#### ✅ Test Execution Validation

- [ ] Virtual environment creation successful
- [ ] Dependencies installation successful
- [ ] All pytest tests pass

#### ✅ Smoke Test

- [ ] The generated project boots under uvicorn
- [ ] `/docs` responds
- [ ] `/health` responds

The uvicorn target is resolved from `[tool.fastapi-fastkit].app_module` in
the generated `pyproject.toml`, then from `app_module` in
`template-config.yml`, then from the conventional `main.py` locations.

#### ✅ Configuration Consistency

- [ ] `requires-python`, black `target-version` and mypy `python_version`
      all say Python 3.12
- [ ] No dependency drift between `requirements.txt-tpl` and
      `[project].dependencies`
- [ ] No `FastAPI-fastkit` self-dependency

#### ✅ Placeholder Residue

- [ ] No `<placeholder>` survives project generation

#### ✅ Automated Template Testing

FastAPI-fastkit includes **automated template testing** that runs comprehensive tests for all templates:

**Test Coverage:**

- ✅ Template creation process
- ✅ Project metadata injection
- ✅ Virtual environment setup
- ✅ Dependency installation (all package managers)
- ✅ Basic project structure validation
- ✅ FastAPI project identification

**Test Execution:**
```console
# Test all templates automatically
$ pytest tests/test_templates/test_all_templates.py -v

# Test specific template
$ pytest tests/test_templates/test_all_templates.py::TestAllTemplates::test_template_creation[your-template-name] -v
```

**Template Test Discovery:**
New templates are **automatically discovered** and tested without manual configuration:

1. ✅ **Zero Configuration**: Add template → automatic testing
2. ✅ **Consistent Testing**: Same quality standards for all templates
3. ✅ **Multiple Package Managers**: Tests with UV, PDM, Poetry, and PIP
4. ✅ **Comprehensive Validation**: Structure, metadata, and functionality checks

**What This Means for You:**

- 🚀 **No Additional Test Files at `FastAPI-fastkit`'s main source testcases**: Your template is tested automatically
- ⚡ **Faster Development**: Focus on template content, not test setup
- 🛡️ **Quality Assurance**: Consistent testing across all templates
- 🔄 **CI/CD Integration**: Automatic testing in pull requests

**Manual Testing Still Required:**

- 🧪 **Template-specific functionality**: Business logic and custom features
- 🔧 **Integration testing**: External services and complex workflows
- 📱 **End-to-end scenarios**: Complete user workflows

**Testing Best Practices:**
```console
# 1. Test your template locally
$ fastkit init --template your-template-name --project-name demo

# 2. Run automated tests
$ pytest tests/test_templates/test_all_templates.py::TestAllTemplates::test_template_creation[your-template-name] -v

# 3. Test with different package managers
$ fastkit init --template your-template-name --project-name demo-poetry --package-manager poetry
$ fastkit init --template your-template-name --project-name demo-pdm --package-manager pdm
$ fastkit init --template your-template-name --project-name demo-uv --package-manager uv
```

### Manual Validation Checklist

In addition to automated validation, manually check the following items:

#### 🔧 Code Quality

- [ ] Code follows PEP 8 style guide
- [ ] Appropriate type hints usage
- [ ] Meaningful variable and function names
- [ ] Proper comments and docstrings

#### 🏗️ Architecture

- [ ] Separation of concerns (API, business logic, data access separation)
- [ ] Reusable component design
- [ ] Scalable structure
- [ ] Security best practices applied

#### 📚 Documentation

- [ ] README.md-tpl follows PROJECT_README_TEMPLATE.md format
- [ ] Installation and execution methods specified
- [ ] API documentation (OpenAPI/Swagger)
- [ ] Environment variables explanation

## 📚 Step 4: Documentation

### Writing README.md-tpl

Write based on [PROJECT_README_TEMPLATE.md](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/PROJECT_README_TEMPLATE.md) guide.

### Writing Template Description Documentation

Add a description of your new template to `src/fastapi_fastkit/fastapi_project_template/README.md`:

```markdown
## fastapi-your-template

Write a brief description and use cases for your new template here.

### Features:
- Feature 1
- Feature 2
- Feature 3

### Use Cases:
- Use case 1
- Use case 2
```

## 🚀 Step 5: Submission & Review

### Pre-PR Creation Checklist

- [ ] All automated validation passed (`make inspect-templates`)
- [ ] Code formatting completed (`make format`)
- [ ] Linting checks passed (`make lint`)
- [ ] All tests passed (`make test`)
- [ ] Documentation completed
- [ ] CONTRIBUTING.md guidelines followed

### PR Title and Description

```
[TEMPLATE] Add fastapi-{template-name} template

## Overview
Adds a new {purpose} template.

## Key Features
- Feature 1
- Feature 2
- Feature 3

## Validation Results
- [ ] Inspector validation passed
- [ ] All tests passed
- [ ] Documentation completed

## Usage Example
\```bash
fastkit init --template fastapi-{template-name}
\```

## Related Issues
Closes #issue-number
```

### Review Process

1. **Automated Validation**: GitHub Actions automatically validates the template
    - **Template PR Inspection**: Runs `inspect-changed-templates.py` on PRs modifying templates
    - **Weekly Inspection**: Full template validation every Wednesday
2. **Code Review**: Maintainers and community review the code
3. **Testing**: Template is tested in various environments
4. **Documentation Review**: Review documentation accuracy and completeness
5. **Approval & Merge**: Merge to main branch when all requirements are satisfied

!!! note

    You'll receive automatic PR comments with validation results. Check these before requesting a review!

## 🎯 Best Practices

### Security Considerations

- Manage sensitive information with environment variables
- Proper CORS configuration
- Input data validation
- SQL injection prevention

### Performance Optimization

- Utilize asynchronous processing
- Optimize database queries
- Appropriate caching strategies
- Response compression settings

### Maintainability

- Clear code structure
- Comprehensive test coverage
- Detailed documentation
- Logging and monitoring setup

## 🆘 Need Help?

- 📖 [Development Setup Guide](development-setup.md)
- 📋 [Code Guidelines](code-guidelines.md)
- 💬 [GitHub Discussions](https://github.com/bnbong/FastAPI-fastkit/discussions)
- 📧 [Contact Maintainer](mailto:bbbong9@gmail.com)

Adding a new template is a great contribution to the FastAPI-fastkit community.
Your ideas and efforts will be a great help to other developers! 🚀
