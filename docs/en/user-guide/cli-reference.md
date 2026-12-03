# CLI Reference

Complete reference for all FastAPI-fastkit command-line interface commands.

## Global Options

All commands support these global options:

```console
$ fastkit [GLOBAL_OPTIONS] COMMAND [COMMAND_OPTIONS]
```

### Global Options

| Option | Description |
|--------|-------------|
| `--version` | Show FastAPI-fastkit version |
| `--help` | Show help message |

### Examples

<div class="termy">

```console
$ fastkit --version
fastapi-fastkit, version 2.0.0

$ fastkit --help
Usage: fastkit [OPTIONS] COMMAND [ARGS]...

  Create FastAPI projects from templates, then run, extend and check them.

Options:
  --debug / --no-debug
  --version             Show the version and exit.
  --help                Show this message and exit.

Commands:
  addroute        Add a new route to the FastAPI project.
  deleteproject   Delete a FastAPI project.
  doctor          Check a generated project for known problems and fix the safe ones.
  echo            About FastAPI-fastkit
  init            Create a FastAPI project.
  list-features   Display the list of available features and packages in the catalog.
  list-templates  Display the list of available templates.
  runserver       Run the FastAPI server for the current project.
  startdemo       Alias of 'fastkit init --template', kept for scripts written for fastkit 1.x.

  Start here:
    fastkit init                 create a project (guided)
    cd <project>
    fastkit runserver            run it at http://127.0.0.1:8000
    fastkit addroute users       add a route
    fastkit doctor               check it for known problems
```

</div>

## Commands

### `init`

Create a FastAPI project: from a level (a guided setup from one `main.py` to a production layout), from a bundled template (`--template`), or from a saved configuration (`--config`).

#### Syntax

```console
$ fastkit init [OPTIONS]
```

#### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--project-name`, `--name` | Project name, also the folder name. Asked when missing and a terminal is available | - |
| `--level` | Project level: `hello`, `single-file`, `layered`, `domain` or `production` | `hello` |
| `--database` | Database for the levels after `hello`: `PostgreSQL`, `MySQL`, `MongoDB`, `Redis`, `SQLite` or `None` (matched in any case) | `None`; `production`: `PostgreSQL` |
| `--feature AXIS=VALUE` | Feature selection, repeatable: `authentication=JWT`, `tooling=ruff,pre-commit`. `fastkit list-features` shows the values. Levels after `hello` only | - |
| `--extra-package` | Additional package for the dependencies, repeatable. Levels after `hello` only | - |
| `--template` | Copy a bundled template as it is instead of choosing a level (see `fastkit list-templates`) | - |
| `--config <path>` | Create the project from a saved configuration file, with no prompts | - |
| `--save-config <path>` | Write this project's configuration to this path for reuse with `--config` (skipped with `--dry-run`) | - |
| `--author` | Author name | `git config user.name`, or empty |
| `--author-email` | Author email | `git config user.email`, or empty |
| `--description` | Project description | empty |
| `--package-manager` | Package manager to use (pip, uv, pdm, poetry) | uv when installed, else pip |
| `--in-place` | Write the project into the current directory instead of a new folder | off |
| `--dry-run` | Show the files and packages that would be created, without writing anything | off |
| `--no-venv` | Skip virtual environment creation (implies `--no-install`) | off |
| `--no-install` | Skip dependency installation | off |
| `--yes` / `-y` | Use the defaults for every question that has one and create the project without asking; with `--in-place`, also allow overwriting files | off |
| `--help` | Show command help | - |

`--interactive` from fastkit 1.x is still accepted and does nothing: the guided setup is the default.

#### Exit status and errors

| Status | Meaning |
|--------|---------|
| 0 | The project was created, previewed with `--dry-run`, or you declined a confirmation |
| 1 | `init` refused to run or generation failed |
| 2 | Invalid options (unknown option, a value that is not one of the choices) |

`init` exits with status 1 when the project name is invalid, the project directory already exists (`Project '{name}' already exists.`), the options conflict, or generation fails (`Project creation failed: ...`). The conflicts it reports:

- `--template` together with `--level`: `Use --template or --level, not both.`
- `--template` together with `--database`, `--feature` or `--extra-package`: the template is copied as it is, so those options apply to levels only.
- `--config` together with `--level`, `--template`, `--database`, `--feature` or `--extra-package`: the config already describes the project.
- `--database` other than `None`, `--feature` or `--extra-package` with the `hello` level: it has no database or features; choose `single-file` or a later level. Without `--level`, a terminal asks for the level and refuses `hello`; without a terminal (or with `--yes`), `init` asks you to pass `--level`.

A malformed `--feature`, an unknown axis or value, and a combination the catalog rejects (such as FastAPI-Users without a SQL database) are reported before anything is written.

#### Without a terminal

When stdin is not a terminal (CI, a pipe, `</dev/null`), `init` asks nothing and answers piped into it are not read. Pass `--project-name` (or `--config`); every other value takes its default:

```console
$ fastkit init </dev/null
Missing --project-name: there is no terminal to ask for it. Pass --project-name NAME or --config FILE.
$ fastkit init --project-name api --level domain --database SQLite \
    --feature authentication=JWT --no-venv -y </dev/null
```

The first command exits with status 1, the second creates the project. The same options replace every prompt of the guided setup.

#### Creating from a template (`--template`)

`fastkit init --template NAME` copies a bundled template as it is. It asks for the project name and whether to customise the package manager and project details, prints a summary with the template's runtime dependencies, and asks `Create the project?`. It does not ask for author, email or description: pass `--author`, `--author-email` and `--description`, or let git config fill author and email.

The template name is checked before any question is asked. An unknown name prints the closest matches and points to `fastkit list-templates`, and `init` exits with status 1.

<div class="termy">

```console
$ fastkit init --template fastapi-sqlmodel

⚡ Create a FastAPI project

Project name: notes

Customise package manager and project details? [y/N]:

                                Project summary
┌─────────────────┬────────────────────────────────────────────────────────────┐
│ Project name    │ notes                                                      │
│ Template        │ fastapi-sqlmodel (FastAPI SQLModel)                        │
│ Dependencies    │ fastapi, uvicorn, pydantic, pydantic-settings,             │
│                 │ python-dotenv, sqlmodel, sqlalchemy, alembic, aiosqlite,   │
│                 │ greenlet                                                   │
│ Author          │ (not set)                                                  │
│ Package manager │ pip (uv is not installed)                                  │
│ Location        │ /home/jane/work/notes                                      │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Create the project? [Y/n]:
```

</div>

The dependency table and the `--dry-run` list show the template's runtime dependencies (no comments, no test tools), and the `--dry-run` file list matches the files that are written. Shell scripts in the generated `scripts/` directory are executable.

#### Available Templates

| Template | Description | Features |
|----------|-------------|----------|
| `fastapi-hello` | Smallest FastAPI app | Three endpoints, one pydantic model, one test |
| `fastapi-single-module` | Single-file sandbox | One module, no package boundaries |
| `fastapi-default` | Simple FastAPI Project | Basic CRUD, Mock data |
| `fastapi-domain-starter` | Domain-oriented starter | One folder per business concept, `/health` |
| `fastapi-custom-response` | Custom Response System | Custom responses, Pagination |
| `fastapi-auth-jwt` | JWT authentication | Access/refresh rotation, argon2id, roles and scopes, Alembic |
| `fastapi-sqlmodel` | Async SQLModel persistence | SQLModel + async SQLAlchemy, Alembic, generic CRUD, pagination, SQLite / PostgreSQL / MySQL |
| `fastapi-mcp` | Model Context Protocol server | MCP integration |
| `fastapi-llm-agent` | Streaming Claude agent | SSE streaming, tool-call loop, conversation memory |

#### Configuration files (`--config` / `--save-config`)

The choices of any `init` run (a level, a template or a config) can be written to a file and replayed, which turns project creation into something you can commit, review and repeat.

```console
# record a project's choices
$ fastkit init --level production --project-name shop --save-config fastkit.config.json

# replay it later, with no prompts at all
$ fastkit init --config fastkit.config.json
```

`--save-config` writes the file after the confirmation (or after the summary with `--yes` or without a terminal) and before the project is generated; with `--dry-run` nothing is written, the config file included; the file records the level or template. If it cannot be written, `init` prints a warning and goes on creating the project.

`--config` never prompts, with or without a terminal. `--project-name`, `--author`, `--author-email`, `--description` and `--package-manager` override the file's values; a file without `package_manager` gets the default package manager. `--in-place` writes into the current directory (with `--yes` to allow overwriting files); otherwise the project goes into `./<project_name>/`. `--config` exits with status 1 when the file is unusable (unreadable, invalid, missing `project_name`, or rejected by the schema below), when the folder already exists, or when generation fails.

**Supported formats** are chosen from the file extension:

| Extension | Availability |
|---|---|
| `.json` | Always (standard library) |
| `.toml` | Always (standard library) |
| `.yaml` / `.yml` | Only when PyYAML is installed — fastkit does not add it as a runtime dependency |

Config files must be UTF-8; a UTF-8 byte order mark is accepted. UTF-16
and UTF-32 files (PowerShell 5's `>` default) are rejected; re-save them as
UTF-8.

A loaded file must contain a mapping at its top level with at least
`project_name`; every other key is optional. It is then validated with the
same rules the guided prompts use (project name shape, email format,
`all_dependencies` must be a list), and every problem is reported before
anything is written. A file that lists only feature selections is expanded
through the same code as the guided setup, so a hand-written config and a
guided session resolve the same package set.

The smallest config:

```json
{
  "project_name": "orders-api",
  "level": "domain"
}
```

A config without `level`, `template` or a preset creates a `fastapi-single-module` project.

#### Configuration file schema

Every config file — hand-written or produced by `--save-config` — is passed
through the same normalizer before it reaches the generator. An unknown key,
an unknown choice for a known axis, or a value of the wrong type is rejected
with the offending name and the list of values that are actually allowed,
instead of being silently ignored.

| Key | Shape | Notes |
|---|---|---|
| `project_name` | string | Required |
| `author`, `author_email` | string | Optional; default to `git config user.name` / `user.email`, and an empty value is left out of `pyproject.toml` |
| `description` | string | Optional |
| `version` | string | Optional PEP 440 version (for example `1.2.0`), written to `[project].version` of the generated `pyproject.toml` (and Poetry's `[tool.poetry].version`); default `0.1.0`. Quote it in YAML (`version: "1.10"`). An invalid value is a config error and nothing is written |
| `level` | `"hello"` \| `"single-file"` \| `"layered"` \| `"domain"` \| `"production"` | The level the project is created from; the keys below refine it. `hello` takes no feature keys |
| `template` | a bundled template id | Copies the template as it is; takes no feature keys and cannot be combined with `level` |
| `architecture_preset` (alias `preset`) | `"single-module"` \| `"classic-layered"` \| `"domain-starter"` | For configs written by fastkit 1.x; `"minimal"` is accepted and means `single-module`. The two spellings must agree if both are present, and a preset must agree with `level` |
| `package_manager` | `"pip"` \| `"uv"` \| `"pdm"` \| `"poetry"` | |
| `database` | string, or `{"type": <choice>}` | `PostgreSQL`, `MySQL`, `MongoDB`, `Redis`, `SQLite`, `None` |
| `authentication`, `async_tasks`, `testing`, `caching`, `monitoring`, `migrations`, `logging` | string, or `{"type": <choice>}` | Single-select axes — see the [feature catalog](#feature-catalog) below for each axis's choices |
| `utilities`, `tooling` | list of strings | Multi-select axes — same catalog for choices |
| `deployment` | list of strings | Subset of `Docker`, `docker-compose`; picking `docker-compose` pulls in `Docker` automatically |
| `custom_packages` | list of strings | Extra packages to install verbatim |

Every axis accepts either its bare choice (`"authentication": "JWT"`) or the
`{"type": ...}` mapping shape that `database` and a project's own
`[tool.fastapi-fastkit]` metadata use (`"authentication": {"type": "JWT"}`) —
both normalize to the same canonical form, and `--save-config` always writes
the canonical, bare-string form back out.

A config exercising most of the axes:

```json
{
  "project_name": "orders-api",
  "author": "Developer Kim",
  "author_email": "developer@example.com",
  "description": "Domain-oriented orders service",
  "level": "domain",
  "package_manager": "uv",
  "database": "PostgreSQL",
  "authentication": "JWT",
  "async_tasks": "Celery",
  "caching": "Redis",
  "migrations": "Alembic",
  "tooling": ["ruff", "makefile"],
  "deployment": ["Docker"]
}
```

The same configuration as TOML:

```toml
project_name = "orders-api"
author = "Developer Kim"
author_email = "developer@example.com"
description = "Domain-oriented orders service"
level = "domain"
package_manager = "uv"
database = "PostgreSQL"
authentication = "JWT"
async_tasks = "Celery"
caching = "Redis"
migrations = "Alembic"
tooling = ["ruff", "makefile"]
deployment = ["Docker"]
```

#### Previewing and skipping steps

`--dry-run` prints the tree that would be created and the packages that
would be installed — with the package manager that would install them —
and then exits without touching the disk:

```console
$ fastkit init --config fastkit.config.json --dry-run
```

`--no-install` stops after the virtual environment is created;
`--no-venv` skips the environment as well (and therefore the install).
Both are useful in containers, in CI, and anywhere the environment is
managed outside fastkit.

#### In-place deployment and overwrite confirmation (`--yes` / `-y`)

When a project is deployed in place — into the current workspace rather
than a new project folder — fastkit asks "Overwrite these files?" before
replacing any file that already exists. `--yes` (or its short form `-y`)
skips that confirmation and proceeds with the overwrite; it also creates the
project without the "Create the project?" question. In a non-interactive environment (stdin is not a TTY, as in
CI or a piped run), fastkit refuses to overwrite anything unless `--yes`
is given: `init` exits with status 1 before writing any file. An existing `.env` is never overwritten (see
[Generated `.env` file](#generated-env-file)). An in-place `single-file` run
stops with an error when `src/core/config.py` already exists and does not
define `settings`.

fastkit never writes through a symbolic link in the target directory. If a
file it would write is a symlink, or one of its parent directories is a
symlink that leads outside the target, it lists those paths and exits with
status 1 before writing any file. If generation or the environment setup
fails after the overwrite (or you press Ctrl+C), the overwritten files get
their original content back and the files and directories the run created
are removed. If a file cannot be restored, its original copy stays in a
backup directory whose path fastkit prints. An existing `.venv` is not
restored.

#### Generated `.env` file

Templates ship a shareable `.env.example`. fastkit creates the project's
`.env` from it with a fresh random `SECRET_KEY`, so no two projects share a
signing key; the key is not printed, and an existing `.env` is kept.
Feature selections add the variables they read to `.env.example` (for
example `ENVIRONMENT` for JWT, OAuth2 or Session-based auth).

The generated `.gitignore` ignores `.env` and every `.env.*` file except
`.env.example`: commit `.env.example`, and keep real values in `.env` or in
the deployment environment.

#### Guided setup

In a terminal, `init` asks only what the options left open:

1. **Project name**: directory name and package name (skipped with `--project-name`)
2. **Level**: a table of the five levels; Enter keeps `hello`. Accepts the number or the level name (skipped with `--level` or `--template`)
3. **Database**: for levels after `hello` (skipped with `--database`); the default is `None`, `PostgreSQL` for `production`
4. **Customise**: "Customise features?" for levels after `hello`, or "Customise package manager and project details?" for `hello` and `--template`. The default is No, which keeps the level's defaults. It is skipped when you pass `--feature` or `--extra-package`
5. **Summary and confirmation**: a table of what will be created, then "Create the project?"

The levels:

| Level | What you get | Template |
|---|---|---|
| `hello` | One main.py: 3 endpoints, in-memory data, tests. | `fastapi-hello` |
| `single-file` | The whole app in one module, with settings and tests. | `fastapi-single-module` |
| `layered` | Separate layers: routes, CRUD, schemas, core config. | `fastapi-default` |
| `domain` | One package per domain: router, service, repository. | `fastapi-domain-starter` |
| `production` | domain plus PostgreSQL, Alembic, JWT, CI and Docker. | `fastapi-domain-starter` |

`production` preselects PostgreSQL, Alembic, JWT, coverage, structured logs, ruff, GitHub Actions and Docker with docker-compose. Alembic is preselected only for a SQL database (PostgreSQL, MySQL, SQLite); with MongoDB, Redis or `None` it is left out.

The customise step asks, in this order: authentication, background tasks, caching, monitoring, logging, testing, migrations, utilities, developer tooling, deployment, custom packages, package manager, author name, author email, project description and "Create the project in a new folder?". Every question shows its default and Enter keeps it; a multi-select question shows the numbers it keeps (`Enter keeps 1,3; 0 for none`). A combination the catalog rejects is reported and the question is asked again.

A prompt gives up and `init` exits with status 1 after 10 invalid answers or when the input ends.

#### Feature catalog

The customise step and `--feature AXIS=VALUE` use an axis-based catalog (source of truth:
`catalog/catalog.toml`, and `DynamicConfigGenerator.build_artifacts()` for
what each choice generates).
In the prompts every axis is pre-selected as `None` (skip) except `testing`,
which is pre-selected as `Coverage`, and the choices a level bundles
(`production`); `utilities` and `tooling` are multi-select.

Every selection generates real code, not just installed packages — see
the [architecture preset / feature matrix](../reference/preset-feature-matrix.md)
for where each level puts the generated files and when wiring warnings
appear.

| Axis | Choices | Installed packages | Generated files |
|---|---|---|---|
| `database` | PostgreSQL, MySQL, MongoDB, Redis, SQLite, None | PostgreSQL: `asyncpg`, `sqlalchemy[asyncio]` · MySQL: `aiomysql[rsa]` (for MySQL 8's default authentication), `sqlalchemy[asyncio]` · MongoDB: `pymongo>=4.13` (its async client) · Redis: `redis[hiredis]` · SQLite: `sqlalchemy[asyncio]`, `aiosqlite` | A database module at the preset's path (e.g. `src/core/database.py`) that opens and closes the client with the app; with a database or Redis cache, `GET /ready` |
| `authentication` | JWT, OAuth2, FastAPI-Users, Session-based, None | JWT: `pyjwt[crypto]`, `pwdlib[argon2]`, `email-validator`, `python-multipart` · OAuth2: `authlib`, `itsdangerous`, `httpx2` · FastAPI-Users: `fastapi-users[sqlalchemy]` · Session-based: `itsdangerous`, `pwdlib[argon2]`, `email-validator` | An auth package (`src/auth/`, or `src/app/domains/auth/` with `domain-starter`) with routes under `/api/v1` and tests. JWT: OAuth2 password flow (`POST /auth/register`, `POST /auth/token`, `GET /users/me`), users stored in the selected SQL database or MongoDB, in memory otherwise. FastAPI-Users: SQL databases only. Session-based: login, logout (204), demo account only with `ENABLE_DEMO_USERS=true`. OAuth2: needs `OAUTH_REDIRECT_BASE_URL` outside development |
| `async_tasks` | Celery, Dramatiq, None | Celery: `celery[redis]`, `redis[hiredis]` · Dramatiq: `dramatiq[redis]`, `redis[hiredis]` | `<pkg>/worker.py` (background worker) + `<pkg>/features/tasks.py` (task routes) |
| `testing` | Basic, Coverage, Advanced, None | Basic: `pytest`, `pytest-asyncio`, `httpx`, `httpx2` · Coverage: + `pytest-cov` · Advanced: + `faker`, `factory-boy` | `pytest.ini`, a root `conftest.py` that runs tests against in-memory SQLite without telemetry export, and tests for the selected features; Advanced also adds `tests/factories.py` and `tests/test_factories.py` |
| `caching` | Redis, None | Redis: `redis[hiredis]`, `fastapi-cache2`, `jinja2` | `<pkg>/features/cache.py` (cached endpoints) |
| `monitoring` | Loguru, OpenTelemetry, Prometheus, None | Loguru: `loguru` · OpenTelemetry: `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-instrumentation-fastapi`, `opentelemetry-exporter-otlp-proto-http` · Prometheus: `prometheus-client`, `prometheus-fastapi-instrumentator` | Loguru: `<pkg>/loguru_config.py` · OpenTelemetry: `<pkg>/telemetry.py` · Prometheus: set up in `main.py` (`GET /metrics`) |
| `utilities` (multi-select) | Rate-Limiting, WebSocket, None | Rate-Limiting: `limits>=3.4` · WebSocket: `websockets` | Rate-Limiting adds `<pkg>/rate_limiting.py`, which applies `RATE_LIMIT_DEFAULT` to every route and `RATE_LIMIT_AUTH` to the auth endpoints (429 with `Retry-After`); WebSocket adds `<pkg>/features/websocket.py` (`/ws`, and `GET /api/v1/connections`) |
| `migrations` | Alembic, None | Alembic: `alembic` | `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`, a baseline `alembic/versions/<id>_initial.py`, `scripts/migrate.sh` — only when the database axis is a SQL database |
| `tooling` (multi-select) | ruff, pre-commit, github-actions, devcontainer, makefile, None | ruff: `ruff` · pre-commit: `pre-commit` · github-actions / devcontainer / makefile: none | ruff merges a `[tool.ruff]` block into `pyproject.toml` (or writes `ruff.toml` for `pip` projects) that allows FastAPI's `Depends`, `Query`, ... defaults (B008); pre-commit writes `.pre-commit-config.yaml` without pinning a Python interpreter (without ruff, it also adds a missing `[tool.black]` table); github-actions writes `.github/workflows/test.yml`; devcontainer writes `.devcontainer/devcontainer.json`; makefile writes `Makefile` |
| `logging` | structured, None | None (stdlib `logging` + `json` only) | `<pkg>/logging_config.py` (structured JSON logging + request-id middleware), wired into `main.py` |
| `deployment` (multi-select) | Docker, docker-compose | none | `Dockerfile` (non-root user, healthcheck on `/health`, `ENVIRONMENT=production`, no `.env` in the image), `.dockerignore`; docker-compose adds `docker-compose.yml` with the database / cache services, healthchecks and fixed service URLs (they take precedence over the URLs in `.env`, which is read at run time), one image shared by the app, `migrate` and worker services; with Alembic it also runs the migrations in a one-shot `migrate` service before the app starts, and with SQLite it keeps the database file in the `sqlite_data` volume |

Test and lint tools (`pytest` and its plugins, `faker`, `factory-boy`, `ruff`, `pre-commit`) are development dependencies: they go to the dev dependency group and to `requirements-dev.txt` (which includes `requirements.txt`), not to the runtime dependencies. The generated `Dockerfile` installs `requirements.txt` only; the generated `Makefile`, GitHub Actions workflow and devcontainer install `requirements-dev.txt`.

CORS (off until `BACKEND_CORS_ORIGINS` is set) and pagination (`core/pagination.py`) are part of every project, so the menu does not offer them; saved configs that still list `CORS` or `Pagination` load and generate the same project.

Regardless of selection, every generated project serves `GET /health`
(`{"status": "ok"}`) at the root and mounts feature routers under
`API_V1_PREFIX` (default `/api/v1`). With a database or a Redis cache it also
serves `GET /ready`, which returns 503 when the backend does not answer
within a short timeout. All generated code reads its settings from the
project's settings module (`core/config.py`), which loads `.env`.
`--dry-run` prints the exact file set before anything is written.

#### Examples

<div class="termy">

```console
$ fastkit init
Project name: my-api
Select a level [1]: 3
Select database [6]:
Customise features? [y/N]:
Create the project? [Y/n]:
```

</div>

The same project without a single question:

```console
$ fastkit init --project-name my-api --level layered -y
```

#### Generated Structure

The `layered` level creates a project with this structure; the other levels differ in `src/`:

```
my-api/
├── .venv/                    # Virtual environment
├── src/
│   ├── __init__.py
│   ├── main.py              # FastAPI application
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py        # Configuration
│   │   ├── pagination.py    # Page envelope
│   │   └── responses.py     # Documented error responses
│   ├── api/
│   │   ├── __init__.py
│   │   ├── api.py          # API router collection
│   │   ├── deps.py         # Shared dependencies
│   │   └── routes/
│   │       ├── __init__.py
│   │       └── items.py     # Example route
│   ├── crud/
│   │   ├── __init__.py
│   │   └── items.py         # CRUD operations
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── items.py         # Pydantic schemas
│   └── mocks/
│       ├── __init__.py
│       └── mock_items.json  # Sample data
├── tests/
├── scripts/
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

### `addroute`

Add a new API route to an existing FastAPI project.

#### Syntax

```console
$ fastkit addroute ROUTE_NAME [PROJECT_DIR] [OPTIONS]
```

#### Arguments

| Argument | Description | Required |
|----------|-------------|----------|
| `ROUTE_NAME` | Name of the new route (plural recommended): lower-case ASCII letters, digits and underscores, starting with a letter. It names the modules and the URL segment | Yes |
| `PROJECT_DIR` | Project directory under your workspace (defaults to `.`, the current directory) | No |

#### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--layout [classic-layer\|domain]` | Structure of the generated route module; overrides preset metadata | Automatic from preset |
| `--entity TEXT` | Singular PascalCase class name for the resource (e.g. `Order`) | Derived from `ROUTE_NAME` |
| `--dry-run` | List the files that would be created or modified; write nothing | off |
| `--diff` | Like `--dry-run`, and also print a unified diff of each modified file and the content of each new file | off |
| `--help` | Show command help | - |

`addroute` exits with status 1 when it refuses to run (missing project
directory, not a fastkit project, invalid route name or `--entity`, a route
whose files already exist or that is named like an existing module) or when
planning or writing fails; a failed write is rolled back. Declining the
confirmation and a preview (`--dry-run` / `--diff`) exit with status 0.

#### Examples

<div class="termy">

```console
$ cd my-api
$ fastkit addroute users
                       Adding New Route
┌──────────────────┬──────────────────────────────────────────┐
│ Project          │ my-api                                   │
│ Route Name       │ users                                    │
│ Target Directory │ ~/my-api                                 │
└──────────────────┴──────────────────────────────────────────┘

Do you want to add route 'users' to project 'my-api'? [Y/n]: y

✨ Successfully added new route 'users' to project 'my-api'
```

</div>

You can also target a project under your workspace by name without `cd`-ing into it:

<div class="termy">

```console
$ fastkit addroute users my-api
```

</div>

#### Generated Files

With `--layout=classic-layer`, creates these files under the app package:

- `src/api/routes/users.py` - Route handlers
- `src/crud/users.py` - In-memory repository
- `src/schemas/users.py` - Pydantic schemas (`UserCreate`, `UserUpdate`, `UserRead`)
- `tests/test_users.py` - Tests for the endpoints

With `--layout=domain`, creates `domains/users/` containing `__init__.py`,
`models.py`, `schemas.py`, `repository.py`, `service.py`, and `router.py`,
plus `tests/test_users.py`. The entity has `id: int`, `name: str` and an
optional `description`, with a working in-memory repository. A project
without `core/pagination.py` (generated by an older fastkit) gets one.

Both layouts update the existing API router and connect it to the application
if necessary. Paths follow the actual app package, including `src/app/`.

Without the option, `[tool.fastapi-fastkit].preset = "domain-starter"` selects
`domain`. When `preset` is missing, the preset is inferred from `template`;
`fastapi-domain-starter` also selects `domain`, and so does any project with a
`domains/` package. Other projects select `classic-layer`. An unknown preset
falls back to `classic-layer` with a warning. Explicit selection does not
change the project's preset.

```console
$ fastkit addroute users . --layout=domain
$ fastkit addroute products . --layout=classic-layer
$ fastkit addroute orders . --entity Order --diff
```

The command displays its selected layout, path, entity and schema names
before confirmation. Running it again for a route that is already in place
does nothing; a route whose files exist but are not registered is refused.
The generator does not check HTTP method/path conflicts. Migration is
manual.

#### Generated Endpoints

Both layouts create these endpoints (shown with `/api/v1` as the app's
`API_V1_PREFIX`):

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/users?limit=20&offset=0` | List entities, 200 with `{"items", "total", "limit", "offset"}` (`limit` 1-100) |
| `POST` | `/api/v1/users` | Create entity, 201 with a `Location` header |
| `GET` | `/api/v1/users/{user_id}` | Read entity, 200 or 404 |
| `PUT` | `/api/v1/users/{user_id}` | Replace entity, 200 or 404 |
| `PATCH` | `/api/v1/users/{user_id}` | Update the fields sent, 200 or 404 |
| `DELETE` | `/api/v1/users/{user_id}` | Delete entity, empty 204 or 404 |

`name` takes 1–120 characters. IDs are assigned by the repository, and PUT
preserves them. A 404 body is `{"detail": "User not found"}`. Storage is
process-local, lost on restart, and independent between routes; replace the
repository for durable persistence. In a `fastapi-custom-response` project
the routes return that template's response envelope.

#### Where the code is inserted

`addroute` needs two things from the project: where to put the new imports,
and where to register the router. Templates and generated entrypoints mark
both with anchor comments:

```python
# src/app/api/router.py
from src.app.api import health

# fastkit:imports

api_router = APIRouter()
api_router.include_router(health.router)

# fastkit:routes
```

Keep those comments in place when you edit the file. `addroute` registers
the router below `# fastkit:routes` and adds the import in sorted position
below `# fastkit:imports` (or in its isort section higher up), in the order isort
(black profile) would sort it, so ruff stays clean; an import that would be too
long is wrapped. An import is skipped only when the same names are already imported.
A project that
lost them (or was generated before the anchors existed) still works: fastkit
falls back to an AST-based insertion that finds the import block and the
router registrations itself. The anchors simply make the result predictable.

`addroute` also reads the project's `[tool.fastapi-fastkit]` block to locate
the entrypoint, so it works on layouts the on-disk scan alone would rank
wrongly.

### `doctor`

Check a generated project for problems that newer fastkit versions fixed in
their templates, and fix the safe ones. Upgrading fastkit never changes an
existing project; `doctor` shows what still applies to it.

#### Syntax

```console
$ fastkit doctor [PATH] [OPTIONS]
```

`PATH` is the project directory (default: the current directory).

#### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--fix` | Apply the safe fixes: show every change as a diff first, then ask once. Advisory problems are never changed | off |
| `--dry-run`, `--diff` | Show the changes `--fix` would make without writing anything (implies `--fix`) | off |
| `--yes` / `-y` | Apply `--fix` changes without asking; required without a terminal | off |
| `--format [text\|json]` | `json` prints one JSON document on stdout, for CI | `text` |
| `--force` | Check a project without `[tool.fastapi-fastkit]` metadata (generated before fastkit 1.4.0, or not by fastkit); checks that need the metadata are skipped | off |
| `--help` | Show command help | - |

Exit status: 0 when no problem is found (or all were fixed), 1 when problems
remain, 2 when `doctor` could not run (not a fastkit project, unreadable
project, a failed check, or `--fix` without `--yes` and without a terminal).
With `--format json`, `--fix` needs `--yes` or `--dry-run`. `doctor` never
prints secret values.

#### Checks

| Check | Problem | `--fix` |
|-------|---------|---------|
| `env-tracked` | `.env` is committed to git | - |
| `gitignore-env` | `.gitignore` does not keep `.env` out of git | Adds the rules |
| `env-example-missing` | `.env` exists but `.env.example` does not | Writes it from `.env` without secret values |
| `example-secret` | An example secret shipped by fastkit is still in use | - |
| `session-secret` | The session signing key has a default value or is hard-coded | - |
| `mcp-auth` | The `fastapi-mcp` server is created without authentication | - |
| `mcp-demo-users` | Hard-coded `fastapi-mcp` demo users are always enabled | - |
| `cors-credentials` | CORS allows every origin (`*`) with credentials | - |
| `app-module-missing` | The recorded `app_module` does not exist | - |
| `prometheus-lifespan` | Prometheus is set up inside the lifespan | - |
| `commit-after-yield` | A session dependency commits after `yield` | - |
| `slowapi-middleware` | The default rate limit relies on `SlowAPIMiddleware` | - |
| `pagination-demo` | The `fastapi-pagination` demo router shadows the items list | - |
| `motor-deprecated` | MongoDB is accessed through Motor | - |
| `settings-sprawl` | Generated modules read configuration outside the settings module | - |
| `sqlalchemy-asyncio` | Async SQLAlchemy is installed without `greenlet` | Depends on `sqlalchemy[asyncio]` |
| `crlf-scripts` | Shell scripts or Dockerfiles have CRLF line endings | Converts them to LF |
| `gitattributes-missing` | No `.gitattributes` pins LF line endings | Writes one |
| `requires-python` | `requires-python` allows Python versions the template does not support | - |
| `pre-commit-python` | `.pre-commit-config.yaml` pins a `python3.x` interpreter | Removes the pin |

A check that passes shows as `ok` with no severity; a problem shows its severity, and a check that does not apply to the project (for example secret checks in a project without settings, such as `fastapi-hello`) shows as `skipped`. Each problem in the report says how to fix it by hand.

#### Examples

```console
$ fastkit doctor                       # check the current directory
$ fastkit doctor my-api --diff         # preview the safe fixes
$ fastkit doctor my-api --fix          # apply them after one confirmation
$ fastkit doctor . --format json       # machine-readable report for CI
```

### `startdemo`

Alias of `fastkit init --template`, kept for scripts written for fastkit 1.x. It behaves as it did in 1.x and prints one line on stderr before its prompts:

```console
$ fastkit startdemo fastapi-default
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-default'. startdemo keeps working.
```

#### Syntax

```console
$ fastkit startdemo [OPTIONS] [TEMPLATE]
```

#### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--project-name` | Project name (prompted when omitted) | - |
| `--author` | Author name (prompted when omitted) | - |
| `--author-email` | Author email (prompted when omitted) | - |
| `--description` | Project description (prompted when omitted) | - |
| `--package-manager` | Package manager to use (pip, uv, pdm, poetry) | uv |
| `--dry-run` | Show the files and packages that would be created, without writing anything | off |
| `--no-venv` | Skip virtual environment creation (implies `--no-install`) | off |
| `--no-install` | Skip dependency installation | off |
| `--yes` / `-y` | Create the project without asking and, when deploying in place, overwrite existing files | off |
| `--help` | Show command help | - |

Unlike `init --template`, `startdemo` asks for author, email and description, and its confirmation defaults to No. The rest is shared with `init`: the template name is checked first, an existing project directory is refused (`Project '{name}' already exists.`, `--dry-run` excepted), and `startdemo` exits with status 1 when it refuses to run (unknown template, invalid project name, existing project directory, in-place overwrite without a terminal or `--yes`) or generation fails; declining a confirmation exits with status 0. See
[In-place deployment and overwrite confirmation](#in-place-deployment-and-overwrite-confirmation-yes-y)
above for what `--yes` does when deploying into the current workspace.

To switch a script to `init`, use `fastkit init --template <name> --project-name <name>` and pass `--author`, `--author-email` and `--description` where they matter. The templates are listed under [Available Templates](#available-templates).

#### Examples

<div class="termy">

```console
$ fastkit startdemo fastapi-sqlmodel
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-sqlmodel'. startdemo keeps working.
Enter the project name: my-blog
Enter the author name: Jane Smith
Enter the author email: jane@example.com
Enter the project description: Blog API with PostgreSQL

Select package manager (pip, uv, pdm, poetry) [uv]: uv
Do you want to proceed with project creation? [y/N]: y

╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ Created .env from .env.example with a unique SECRET_KEY (git-ignored; │
│ share .env.example instead)                                              │
╰──────────────────────────────────────────────────────────────────────────╯
╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ FastAPI project 'my-blog' from 'fastapi-sqlmodel' has been created    │
│ and saved to /home/jane/work!                                            │
╰──────────────────────────────────────────────────────────────────────────╯
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd my-blog                                                              │
│ 2. Review .env: fastkit wrote it from .env.example with a unique SECRET_KEY. │
│ 3. Create the database tables.                                               │
│      uv run alembic upgrade head                                             │
│ 4. Start the development server and open http://127.0.0.1:8000/docs.         │
│      fastkit runserver                                                       │
│ 5. Run the tests.                                                            │
│      uv run pytest                                                           │
│ 6. Read `src/app/main.py`, then `src/app/domains/items/` and                 │
│    `src/app/db/session.py`; the README explains how to switch to PostgreSQL  │
│    or MySQL.                                                                 │
│ README.md lists the steps for a fresh checkout of the project.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

</div>

### `runserver`

Start the FastAPI development server.

#### Syntax

```console
$ fastkit runserver [OPTIONS]
```

#### Options

| Option | Short | Description | Default |
|--------|-------|-------------|---------|
| `--host` | `-h` | Host to bind to | `127.0.0.1` |
| `--port` | `-p` | Port to bind to | `8000` |
| `--reload` | `-r` | Enable auto-reload | `True` |
| `--workers` | `-w` | Number of workers | `1` |
| `--help` | | Show command help | - |

#### Examples

<div class="termy">

```console
# Basic usage (default settings)
$ fastkit runserver
INFO:     Uvicorn running on http://127.0.0.1:8000

# Custom host and port
$ fastkit runserver --host 0.0.0.0 --port 8080
INFO:     Uvicorn running on http://0.0.0.0:8080

# Disable auto-reload
$ fastkit runserver --no-reload
INFO:     Uvicorn running on http://127.0.0.1:8000

# Multiple workers (production)
$ fastkit runserver --workers 4
INFO:     Uvicorn running on http://127.0.0.1:8000
```

</div>

#### Requirements

- Must be run from a FastAPI project directory
- The project must expose a FastAPI app — resolved from
  `[tool.fastapi-fastkit].app_module` when present, otherwise discovered by
  scanning for `main.py`
- The project's `.venv` should exist. Without it, `runserver` prints the commands that create it for the project's package manager (for example `uv sync`) and exits with status 1, unless you answer yes to continue with the current Python

If neither the recorded entrypoint nor the scan finds a module, `runserver`
reports that it could not find `main.py` and stops. An `app_module` that is
not a valid `module:attr` value, or that points outside the project, is
rejected with an error.

### `deleteproject`

Delete a project created by fastkit.

#### Syntax

```console
$ fastkit deleteproject PROJECT_NAME
```

The command asks for confirmation first. It exits with status 1 when the project does not exist, is not a fastkit project or cannot be deleted; declining the confirmation exits with status 0.

### `list-templates`

List all available FastAPI project templates, from the simplest to the most involved. The order is the same on every operating system.

#### Syntax

```console
$ fastkit list-templates [OPTIONS]
```

#### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--help` | Show command help | - |

#### Examples

<div class="termy">

```console
$ fastkit list-templates
                              Available Templates
┌───────────────────────────┬──────────────────────────────────────────────────┐
│fastapi-hello              │ Smallest FastAPI app: three endpoints, one model,│
│                           │ their tests                                      │
│fastapi-single-module      │ FastAPI Single Module Template                   │
│fastapi-default            │ Simple FastAPI Project                           │
│fastapi-domain-starter     │ FastAPI Domain Starter                           │
│fastapi-custom-response    │ Async Item Management API with Custom Response   │
│                           │ System                                           │
│fastapi-auth-jwt           │ FastAPI JWT Authentication                       │
│fastapi-sqlmodel           │ FastAPI SQLModel                                 │
│fastapi-mcp                │ FastAPI MCP Project                              │
│fastapi-llm-agent          │ FastAPI LLM Agent                                │
└───────────────────────────┴──────────────────────────────────────────────────┘
```

</div>

## Project metadata (`[tool.fastapi-fastkit]`)

Every project fastkit generates records how it was produced, in its own
`pyproject.toml`:

```toml
[tool.fastapi-fastkit]
managed = true
version = "1.4.0"
template = "fastapi-domain-starter"
preset = "domain-starter"
package_manager = "uv"
app_module = "src.app.main:app"
features = ["database:PostgreSQL", "authentication:JWT"]
```

| Key | Meaning |
|---|---|
| `managed` | Always `true`; marks the project as fastkit-managed |
| `version` | The fastkit version that generated the project |
| `template` | The template the project was copied from, or the level's base template |
| `preset` | The architecture preset of a level after `hello` (omitted otherwise) |
| `package_manager` | The manager used to build the environment |
| `app_module` | The uvicorn `module:attr` entrypoint |
| `features` | Flat `"<category>:<choice>"` list of the selected features |

This block is the single source of truth for the project's entrypoint:
`fastkit runserver` reads `app_module` from it before falling back to
scanning the tree, `fastkit addroute` uses it to locate the application, and
generated Dockerfiles use the same value in their `CMD`.

The block is written at the very end of generation — package managers rewrite
`pyproject.toml` while resolving dependencies, so it has to be stamped after
that — and a later regeneration replaces it rather than appending a second
copy. Editing `app_module` by hand is the supported way to tell fastkit about
a layout you reorganized yourself.

## Environment Variables

FastAPI-fastkit respects these environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `FASTKIT_CONFIG_DIR` | Configuration directory | `~/.fastkit` |
| `FASTKIT_TEMPLATES_DIR` | Custom templates directory | Built-in templates |
| `FASTKIT_LOG_LEVEL` | Logging level | `INFO` |
| `FASTKIT_SUBPROCESS_TIMEOUT` | Overrides every package-manager subprocess timeout, in seconds | per-operation (30 / 120 / 900) |

Package manager calls are individually bounded so a hung child process can
never block the CLI: 30 seconds for an availability check, 120 for creating
a virtual environment, 900 for installing dependencies.
`FASTKIT_SUBPROCESS_TIMEOUT` replaces all three with one value — useful on a
slow network, or to fail fast in CI. A value that isn't a positive integer is
ignored.

```console
$ export FASTKIT_SUBPROCESS_TIMEOUT=1800
$ fastkit init --template fastapi-sqlmodel
```

### Examples

<div class="termy">

```console
# Custom configuration directory
$ export FASTKIT_CONFIG_DIR=~/my-fastkit-config
$ fastkit init

# Custom templates directory
$ export FASTKIT_TEMPLATES_DIR=~/my-templates
$ fastkit list-templates

# Debug logging
$ export FASTKIT_LOG_LEVEL=DEBUG
$ fastkit init
```

</div>

## Configuration Files

FastAPI-fastkit can use configuration files for default settings.

### Configuration File Location

1. `$FASTKIT_CONFIG_DIR/config.yaml` (if `FASTKIT_CONFIG_DIR` is set)
2. `~/.fastkit/config.yaml` (default)
3. `./fastkit.yaml` (project-specific)

### Configuration Format

```yaml
# ~/.fastkit/config.yaml
default:
  author:
    name: "Your Name"
    email: "your.email@example.com"

  project:
    create_venv: true
    install_deps: true

  server:
    host: "127.0.0.1"
    port: 8000
    reload: true

templates:
  custom_dir: "~/my-templates"

logging:
  level: "INFO"
  file: "~/.fastkit/logs/fastkit.log"
```

## Common Workflows

### 1. Create New Project

<div class="termy">

```console
# Create a new project
$ fastkit init
# Answer the questions...

# Navigate to project
$ cd my-awesome-api

# Activate virtual environment
$ source .venv/bin/activate

# Start development server
$ fastkit runserver
```

</div>

### 2. Add Features to Existing Project

<div class="termy">

```console
# Add multiple routes (project name as second positional arg = workspace project)
$ fastkit addroute users my-api
$ fastkit addroute products my-api
$ fastkit addroute orders my-api

# Test the API
$ fastkit runserver
# Visit http://127.0.0.1:8000/docs
```

</div>

### 3. Use Templates for Complex Projects

<div class="termy">

```console
# List available templates
$ fastkit list-templates

# Create from template
$ fastkit init --template fastapi-sqlmodel
# Or: fastkit init --level layered --database SQLite

# Set up the database (SQLite by default)
$ cd my-project
$ source .venv/bin/activate
$ alembic upgrade head
$ fastkit runserver
```

</div>

## Troubleshooting

### Command Not Found

If `fastkit` command is not found:

1. **Check installation:**
   <div class="termy">
   ```console
   $ pip show fastapi-fastkit
   ```
   </div>

2. **Reinstall if needed:**
   <div class="termy">
   ```console
   $ pip uninstall fastapi-fastkit
   $ pip install fastapi-fastkit
   ```
   </div>

3. **Check PATH:**
   <div class="termy">
   ```console
   $ which fastkit
   ```
   </div>

### Virtual Environment Issues

If virtual environment creation fails:

1. **Check Python version:**
   <div class="termy">
   ```console
   $ python --version  # Should be 3.12+
   ```
   </div>

2. **Check venv module:**
   <div class="termy">
   ```console
   $ python -m venv --help
   ```
   </div>

3. **Manual virtual environment:**
   <div class="termy">
   ```console
   $ python -m venv .venv
   $ source .venv/bin/activate
   $ pip install -r requirements-dev.txt
   ```
   </div>

### Server Won't Start

If `fastkit runserver` fails:

1. **Check you're in project directory**
2. **Verify `src/main.py` exists**
3. **Activate virtual environment:**
   <div class="termy">
   ```console
   $ source .venv/bin/activate
   ```
   </div>

4. **Check for syntax errors:**
   <div class="termy">
   ```console
   $ python -c "from src.main import app"
   ```
   </div>

### Port Already in Use

If port 8000 is busy:

<div class="termy">

```console
# Use different port
$ fastkit runserver --port 8080

# Or kill existing process
$ lsof -ti:8000 | xargs kill -9
```

</div>

## Advanced Usage

### Custom Templates

You can create custom templates by:

1. **Creating template directory:**
   ```
   my-template/
   ├── src/
   │   └── main.py-tpl
   ├── requirements.txt-tpl
   └── setup.py-tpl
   ```

2. **Setting environment variable:**
   <div class="termy">
   ```console
   $ export FASTKIT_TEMPLATES_DIR=~/my-templates
   ```
   </div>

3. **Using custom template:**
   <div class="termy">
   ```console
   $ fastkit list-templates
   # Your custom templates will appear in the list
   ```
   </div>

### Scripting with FastAPI-fastkit

You can use FastAPI-fastkit in scripts:

```bash
#!/bin/bash
# create-microservices.sh

for service in users products orders; do
    echo "Creating $service service..."
    fastkit init --project-name "$service-service" --level layered \
        --author "Company Team" --author-email team@company.com \
        --description "$service microservice" -y </dev/null

    cd "$service-service"
    fastkit addroute "$service"
    cd ..
done
```

Without a terminal `init` asks nothing, so a script passes everything as options; answers piped into `init` are not read.

### Integration with CI/CD

Example GitHub Actions workflow:

```yaml
name: Test FastAPI-fastkit Project

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v2

    - name: Set up Python
      uses: actions/setup-python@v2
      with:
        python-version: '3.12'

    - name: Install FastAPI-fastkit
      run: pip install fastapi-fastkit

    - name: Create test project
      run: |
        fastkit init --project-name test-project --level layered \
          --author CI --author-email ci@example.com \
          --description "Test project" -y

    - name: Test project
      run: |
        cd test-project
        source .venv/bin/activate
        python -m pytest
```

## Package Manager Support

FastAPI-fastkit supports multiple Python package managers, allowing you to choose the one that best fits your workflow.

### Supported Package Managers

| Manager | Description | Dependency File | Best For |
|---------|-------------|----------------|----------|
| **UV** (default) | Fast Python package manager | `pyproject.toml` | Speed and performance |
| **PDM** | Modern Python dependency management | `pyproject.toml` | Advanced dependency resolution |
| **Poetry** | Python dependency management and packaging | `pyproject.toml` | Poetry-based workflows |
| **PIP** | Standard Python package manager | `requirements.txt` | Traditional Python development |

Every template ships a complete `pyproject.toml`. With uv, PDM or Poetry,
`init` edits only the dependency and build sections the package manager
owns and keeps everything else, including the template's `requires-python`,
dependency groups, other `[tool.*]` tables and comments. If fastkit cannot
edit the file safely, it stops with an error; a `pyproject.toml` that is not
valid TOML is kept as `pyproject.toml.bak` and replaced. These projects
also get a `requirements.txt` with the same runtime dependencies and a `requirements-dev.txt` that includes it and adds the test and lint tools.

If the package manager you request is not installed and fastkit is creating an environment, `init` prints a warning and sets the project up for an available one; the `package_manager` in the project's `[tool.fastapi-fastkit]` block is the one actually used. With `--no-venv` the result does not depend on which package managers are installed.

Generated Poetry projects require Poetry 2 or later.

`--package-manager pip` also works when fastkit itself runs from
`uv tool install` or pipx.

### Specifying Package Manager

#### Global Configuration

You can set your preferred package manager for all projects:

```console
# Using command line options
$ fastkit init --package-manager poetry
$ fastkit init --template fastapi-default --package-manager pdm
```

#### Project-specific Selection

Each project can use a different package manager. The choice is made during project creation and affects:

- **Dependency file format**: Each manager creates its appropriate files
- **Virtual environment management**: Different activation methods
- **Dependency installation**: Manager-specific commands

### Package Manager Features

#### UV (Default)
- **Fast**: Rust-based, extremely fast dependency resolution
- **Compatible**: Drop-in replacement for pip and pip-tools
- **Modern**: Support for PEP 621 project metadata

<div class="termy">

```console
$ fastkit init --package-manager uv
# Creates pyproject.toml with UV configuration
```

</div>

#### PDM
- **Modern**: PEP 582 and PEP 621 support
- **Advanced**: Sophisticated dependency resolution
- **Flexible**: Multiple project layouts

<div class="termy">

```console
$ fastkit init --package-manager pdm
# Creates pyproject.toml with PDM configuration
```

</div>

#### Poetry
- **Established**: Mature and widely adopted
- **Integrated**: Build and publish support
- **Lockfile**: poetry.lock for reproducible builds

<div class="termy">

```console
$ fastkit init --package-manager poetry
# Creates pyproject.toml with Poetry configuration
```

</div>

#### PIP
- **Standard**: Built into Python
- **Compatible**: Works everywhere
- **Simple**: Straightforward dependency management

<div class="termy">

```console
$ fastkit init --package-manager pip
# Creates requirements.txt and requirements-dev.txt
```

</div>

### Working with Projects

After creating a project with a specific package manager:

#### UV Projects
```console
cd my-project
uv sync          # Install dependencies
uv add requests  # Add new dependency
uv run pytest   # Run commands in environment
```

#### PDM Projects
```console
cd my-project
pdm install      # Install dependencies
pdm add requests # Add new dependency
pdm run pytest  # Run commands in environment
```

#### Poetry Projects
```console
cd my-project
poetry install      # Install dependencies
poetry add requests # Add new dependency
poetry run pytest  # Run commands in environment
```

#### PIP Projects
```console
cd my-project
source .venv/bin/activate  # Linux/macOS
.venv\Scripts\activate     # Windows
pip install -r requirements-dev.txt
pip install requests
pytest
```

## Next Steps

Now that you understand the CLI:

1. **[Quick Start](quick-start.md)**: Try the commands hands-on
2. **[Your First Project](../tutorial/first-project.md)**: Build a complete application
3. **[Contributing](../contributing/development-setup.md)**: Contribute to FastAPI-fastkit

!!! tip "CLI Tips"
    - Use `--help` with any command for detailed help
    - Configure default settings to speed up project creation
    - Use templates for complex project setups
    - Combine commands to create powerful workflows
