# Creating Projects

A detailed guide on how to create various types of FastAPI projects with FastAPI-fastkit.

## Basic Project Creation

### 1. Guided Project Creation

`fastkit init` asks for a project name and a level, then creates the project. It asks only what you did not pass as an option, and every question has a default:

<div class="termy">

```console
$ fastkit init

⚡ Create a FastAPI project

Project name: my-awesome-api
                                     Levels
┏━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ # ┃ Level       ┃ What you get                                                ┃
┡━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1 │ hello       │ One main.py: 3 endpoints, in-memory data, tests. (default)  │
│ 2 │ single-file │ The whole app in one module, with settings and tests.       │
│ 3 │ layered     │ Separate layers: routes, CRUD, schemas, core config.        │
│ 4 │ domain      │ One package per domain: router, service, repository.        │
│ 5 │ production  │ domain plus PostgreSQL, Alembic, JWT, CI and Docker.        │
└───┴─────────────┴─────────────────────────────────────────────────────────────┘
Each level adds structure to the one above it. New to FastAPI? Start with hello.

Select a level [1]: 3
```

</div>

Levels after `hello` then ask for a database ("None" is the default, except for `production`) and whether to customise features. Author name and email default to `git config user.name` / `user.email`; they are left out of `pyproject.toml` when empty. The package manager defaults to uv when it is installed, otherwise pip.

After the run, `init` prints a "Next steps" panel with the commands that apply to it, and the same list is in the project's `README.md`, between `<!-- fastkit:next-steps:start -->` and `<!-- fastkit:next-steps:end -->` (generating again into the same folder replaces only that block); a project created from a feature selection also gets a README section for each selected feature. The generated code carries short comments that link the FastAPI documentation page of each concept where it first appears.

Before anything is written, `init` prints a project summary and asks `Create the project?`. `--dry-run` prints the summary and the file list and writes nothing.

### 2. Levels

Each level adds structure to the one above it:

#### `hello` (default)

One `main.py` with three async endpoints, an in-memory store and tests (template `fastapi-hello`).

**Best for:**

- Learning FastAPI
- Your very first app

#### `single-file`

The whole application in one module, with settings and tests next to it (template `fastapi-single-module`).

**Best for:**

- Prototypes and scripts
- Small services

#### `layered`

Separate layers: routes, CRUD, schemas and core configuration (template `fastapi-default`).

**Best for:**

- Learning the classic FastAPI project layout
- APIs that grow beyond one module

#### `domain`

One package per domain concept with router, service and repository (template `fastapi-domain-starter`).

**Best for:**

- Medium-sized APIs
- Team projects

#### `production`

The `domain` layout with PostgreSQL, Alembic, JWT login, coverage, structured logs, ruff, GitHub Actions and Docker preselected.

**Best for:**

- Applications that will be deployed
- A starting point you trim down rather than build up

Every level after `hello` can be customised with authentication, background tasks (Celery, Dramatiq), caching (Redis), monitoring, migrations and more. See the [CLI reference](cli-reference.md#feature-catalog) for the full catalog.

## Advanced Project Options

### Custom Project Configuration

You can customize your project during creation:

<div class="termy">

```console
$ fastkit init --level domain --project-name advanced-api --database PostgreSQL \
    --feature authentication=JWT --feature migrations=Alembic \
    --description "Advanced FastAPI application with custom features" --dry-run
```

</div>

Without a terminal (CI, a pipe) nothing is asked and every missing value takes its default, so the same command with `-y` and without `--dry-run` creates the project. Use `--feature AXIS=VALUE` once per feature and `fastkit list-features` to see the values.

### Project Structure Explanation

When you create a project, FastAPI-fastkit generates this structure:

```
my-awesome-api/
├── .venv/                      # Virtual environment
├── src/                        # Source code
│   ├── __init__.py
│   ├── main.py                # Application entry point
│   ├── core/                  # Core configuration
│   │   ├── __init__.py
│   │   ├── config.py         # Settings (reads .env)
│   │   ├── pagination.py     # Page envelope and limit/offset parameters
│   │   └── responses.py      # Shared error response documentation
│   ├── api/                   # API layer
│   │   ├── __init__.py
│   │   ├── api.py            # Main API router (mounted under /api/v1)
│   │   ├── deps.py           # Shared dependencies
│   │   └── routes/           # Individual route modules
│   │       ├── __init__.py
│   │       └── items.py      # Example items endpoints
│   ├── crud/                  # Database operations
│   │   ├── __init__.py
│   │   └── items.py          # CRUD operations for items
│   ├── schemas/               # Pydantic models
│   │   ├── __init__.py
│   │   └── items.py          # Data validation schemas
│   └── mocks/                 # Test data
│       ├── __init__.py
│       └── mock_items.json   # Sample data for development
├── tests/                     # Test suite
│   ├── __init__.py
│   ├── conftest.py           # Test configuration
│   └── test_items.py         # Example tests
├── scripts/                   # Utility scripts
│   ├── test.sh               # Run tests
│   ├── coverage.sh           # Test coverage
│   └── lint.sh               # Code linting
├── requirements.txt           # Runtime dependencies (what the Dockerfile installs)
├── requirements-dev.txt       # Adds test and lint tools to requirements.txt
├── pyproject.toml            # Package and tool configuration
├── .env.example              # Settings to share; .env is generated and git-ignored
└── README.md                 # Project documentation
```

### 3. Package Manager Selection

FastAPI-fastkit supports multiple Python package managers. Choose the one that best fits your development workflow:

#### Available Package Managers

<div class="termy">

```console
Available Package Managers:
                   Package Managers
┌────────┬────────────────────────────────────────────┐
│ PIP    │ Standard Python package manager            │
│ UV     │ Fast Python package manager                │
│ PDM    │ Modern Python dependency management        │
│ POETRY │ Python dependency management and packaging │
└────────┴────────────────────────────────────────────┘

Select package manager (pip, uv, pdm, poetry) [uv]: uv
```

</div>

Each package manager has its advantages:

#### UV (Default - Recommended)

**Fast Rust-based package manager**

- ⚡ **Ultra-fast**: 10-100x faster than pip
- 🔧 **Drop-in replacement**: Compatible with pip workflows
- 📦 **Modern**: Full PEP 621 support
- 🛠️ **Reliable**: Deterministic resolution

**Generated files:**

- `pyproject.toml` (PEP 621 format)
- `uv.lock` (lockfile)

**Usage after creation:**
```console
cd my-project
uv sync              # Install dependencies
uv add requests      # Add new dependency
uv run pytest       # Run tests
```

#### PDM

**Modern Python dependency management**

- 🚀 **Modern**: PEP 582 and PEP 621 support
- 🧠 **Smart**: Advanced dependency resolution
- 💼 **Professional**: Workspace and multi-project support
- 📊 **Analytics**: Dependency analysis tools

**Generated files:**

- `pyproject.toml` (PEP 621 format)
- `pdm.lock` (lockfile)

**Usage after creation:**
```console
cd my-project
pdm install          # Install dependencies
pdm add requests     # Add new dependency
pdm run pytest      # Run tests
```

#### Poetry

**Mature dependency management and packaging**

- ✅ **Established**: Mature and widely adopted
- 📦 **Integrated**: Build and publish support
- 🔒 **Reproducible**: poetry.lock for exact versions
- 🏗️ **Complete**: Full project lifecycle management
- ⚠️ **Requirement**: Poetry 2 or later is required for generated projects

**Generated files:**

- `pyproject.toml` (Poetry format)
- `poetry.lock` (lockfile)

**Usage after creation:**
```console
cd my-project
poetry install       # Install dependencies
poetry add requests  # Add new dependency
poetry run pytest   # Run tests
```

#### PIP

**Standard Python package manager**

- 🏠 **Built-in**: Included with Python
- 🌍 **Universal**: Works everywhere
- 📚 **Familiar**: Most developers know it
- 🔧 **Simple**: Straightforward workflow

**Generated files:**

- `requirements.txt` (runtime dependencies)
- `requirements-dev.txt` (includes `requirements.txt` and adds the test and lint tools)

**Usage after creation:**
```console
cd my-project
source .venv/bin/activate    # Linux/macOS
.venv\Scripts\activate       # Windows
pip install -r requirements-dev.txt
pip install requests
pytest
```

#### Specifying Package Manager

You can specify your preferred package manager:

**Guided selection:**
```console
$ fastkit init
# ... answer yes to "Customise ..." to get the package manager question
```

**Command line option:**
```console
$ fastkit init --package-manager poetry
$ fastkit init --package-manager pdm
$ fastkit init --package-manager uv
$ fastkit init --package-manager pip
```

### Understanding Each Directory

#### `src/` Directory

Contains all your application source code following the **src layout** pattern, which is a Python packaging best practice.

#### `core/` Module

- **config.py**: Application settings, environment variables, and configuration
- Centralizes all configuration management
- Supports `.env` file for environment-specific settings (generated from
  `.env.example`, git-ignored)

#### `api/` Module

- **api.py**: Main API router that includes all sub-routers
- **routes/**: Individual route modules for different resources
- Clean separation of concerns for different API endpoints

#### `crud/` Module

- Database operations and business logic
- **C**reate, **R**ead, **U**pdate, **D**elete operations
- Abstraction layer between API routes and data storage

#### `schemas/` Module

- Pydantic models for data validation
- Request/response schemas
- Type definitions and data models

#### `tests/` Directory

- Complete test suite for your application
- Includes unit tests and integration tests
- Pre-configured with pytest

## Level Comparison

| Level | Base template | Layout | Database question | Preselected features |
|-------|---------------|--------|-------------------|----------------------|
| `hello` | `fastapi-hello` | One `main.py` | No | None |
| `single-file` | `fastapi-single-module` | One module with settings | Yes (default None) | None |
| `layered` | `fastapi-default` | `api/`, `crud/`, `schemas/`, `core/` | Yes (default None) | None |
| `domain` | `fastapi-domain-starter` | `domains/<concept>/` packages | Yes (default None) | None |
| `production` | `fastapi-domain-starter` | `domains/<concept>/` packages | Yes (default PostgreSQL) | JWT, Alembic, coverage, structured logs, ruff, GitHub Actions, Docker and docker-compose |

## Project Creation Examples

### Example 1: Learning Project

<div class="termy">

```console
$ fastkit init
Project name: fastapi-learning
Select a level [1]:
Customise package manager and project details? [y/N]:
...
Create the project? [Y/n]:
```

</div>

### Example 2: E-commerce API

<div class="termy">

```console
$ fastkit init --level domain --project-name ecommerce-api --database PostgreSQL \
    --feature authentication=JWT --feature migrations=Alembic
```

</div>

### Example 3: Production Application

<div class="termy">

```console
$ fastkit init --level production --project-name enterprise-api
```

</div>

## After Project Creation

### 1. Activate Virtual Environment

<div class="termy">

```console
$ cd my-awesome-api
$ source .venv/bin/activate  # Linux/macOS
$ .venv\Scripts\activate     # Windows
```

</div>

### 2. Verify Installation

<div class="termy">

```console
$ pip list
Package         Version
fastapi         0.104.1
uvicorn         0.24.0
pydantic        2.5.0
...
```

</div>

### 3. Start Development

<div class="termy">

```console
$ fastkit runserver
INFO:     Uvicorn running on http://127.0.0.1:8000
```

</div>

## Configuration Management

### Environment Variables

Your project supports environment-based configuration through `.env` files.

fastkit generates `.env` from the template's `.env.example` with a unique
`SECRET_KEY`. `.env` is git-ignored: commit `.env.example` with placeholders
only (see [Generated `.env` file](cli-reference.md#generated-env-file)). A `.env` looks like this:

```env
# .env
PROJECT_NAME=my-awesome-api
ENVIRONMENT=development
SECRET_KEY=<generated by fastkit>
BACKEND_CORS_ORIGINS=http://localhost:3000
```

### Configuration in Code

The generated `src/core/config.py` is the project's only settings module; it
loads these variables, and generated feature code reads its configuration from
it:

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    PROJECT_NAME: str = "my-awesome-api"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    API_V1_PREFIX: str = "/api/v1"  # every business router is mounted here
    BACKEND_CORS_ORIGINS: CorsOrigins = []

settings = Settings()
```

With any `ENVIRONMENT` other than `development` (`staging`, `production`) the
application refuses to start when `SECRET_KEY` is missing, is a public example
value, or is shorter than 32 bytes. In `development` an example value only
prints a warning.

## Customization Options

### Adding Custom Dependencies

After project creation, you can add more dependencies:

<div class="termy">

```console
$ pip install requests httpx pyjwt
$ pip freeze > requirements.txt
```

</div>

### Modifying Project Structure

While the generated structure follows best practices, you can modify it:

- Add new modules in `src/`
- Create additional route files in `api/routes/`
- Extend CRUD operations in `crud/` (or add a resource with `fastkit addroute`)
- Add more schemas in `schemas/`

## Best Practices

### 1. Virtual Environment

Always use virtual environments to isolate project dependencies:

```bash
# Create project with virtual environment
$ fastkit init  # Automatically creates .venv/

# Activate when working
$ source .venv/bin/activate
```

### 2. Version Control

Initialize git repository after project creation:

<div class="termy">

```console
$ cd my-awesome-api
$ git init
$ git add .
$ git commit -m "Initial commit - FastAPI project setup"
```

</div>

### 3. Environment Configuration

- Use `.env` files for local development
- Use environment variables for production
- Never commit sensitive data to version control: commit `.env.example`,
  not `.env`

### 4. Testing

Leverage the included test framework:

<div class="termy">

```console
$ python -m pytest
$ bash scripts/test.sh
```

</div>

## Upgrading from 1.x

- Scripts that piped answers into `fastkit init` or `fastkit init --interactive` no longer work: without a terminal `init` asks nothing. Use options (`fastkit init --project-name api --level layered --database SQLite -y`) or `--config`. `--interactive` is accepted and does nothing.
- `startdemo` scripts keep working. To switch, use `fastkit init --template <name> --project-name <name>`; `init` does not ask for author, email or description (pass `--author`, `--author-email`, `--description`, or let git config fill author and email).
- The old `minimal`, `standard` and `full` stacks added packages without code. The closest replacements: `minimal` is `--level single-file`; `standard` and `full` are a level with `--database` and `--feature migrations=Alembic` or `--feature async_tasks=Celery`, which generate the code for those packages.
- Saved configs keep working. A config with the `minimal` preset or no preset now creates a `fastapi-single-module` project.
- The `fastapi-empty` template is removed. Projects generated by 1.x, including `fastapi-empty` projects, keep working with `addroute`, `doctor` and `runserver`.

## Next Steps

After creating your project:

1. **[Adding Routes](adding-routes.md)**: Learn to add new API endpoints
2. **[CLI Reference](cli-reference.md)**: Master all available commands
3. **[Your First Project Tutorial](../tutorial/first-project.md)**: Build a complete application

!!! tip "Project Creation Tips"
    - Choose the level that matches your project requirements
    - Start with `hello` or `single-file` for learning, use `domain` for most larger projects
    - The project structure is designed for scalability and maintainability
    - All generated code follows FastAPI best practices
