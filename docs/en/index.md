<p align="center">
    <img align="top" width="70%" src="img/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
</p>
<p align="center">
<em><b>FastAPI-fastkit</b>: Fast, easy-to-use starter kit for new users of Python and FastAPI</em>
</p>
<p align="center">
<a href="https://pypi.org/project/fastapi-fastkit" target="_blank">
    <img src="https://img.shields.io/pypi/v/fastapi-fastkit" alt="PyPI - Version">
</a>
<a href="https://github.com/bnbong/FastAPI-fastkit/releases" target="_blank">
    <img src="https://img.shields.io/github/v/release/bnbong/FastAPI-fastkit" alt="GitHub Release">
</a>
<a href="https://pepy.tech/project/fastapi-fastkit">
    <img src="https://static.pepy.tech/personalized-badge/fastapi-fastkit?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads" alt="PyPI Downloads">
</a>
</p>

---

This project was created to speed up the configuration of the development environment needed to develop Python-based web apps for new users of Python and [FastAPI](https://github.com/fastapi/fastapi).

This project was inspired by the `SpringBoot initializer` & Python Django's `django-admin` CLI operation.

!!! info "Translation status"
    English is the source of truth for these docs. Other languages in
    the language switcher may be partial or fall back to English page by
    page. See [Translation Status](reference/translation-status.md) for
    each locale's actual completeness.

## Key Features

- **⚡ Immediate FastAPI project creation** : Super-fast FastAPI workspace & project creation via CLI, inspired by `django-admin` feature of [Python Django](https://github.com/django/django)
- **✨ Guided project builder**: Pick a level from one `main.py` to a production layout, then customise databases, authentication, caching, monitoring, and more with auto-generated code
- **🎨 Prettier CLI outputs** : Beautiful CLI experience powered by [rich library](https://github.com/Textualize/rich)
- **📋 Standards-based FastAPI project templates** : All FastAPI-fastkit templates are based on Python standards and FastAPI's common use patterns
- **🔍 Automated template quality assurance** : Weekly automated testing ensures all templates remain functional and up-to-date
- **🚀 Multiple project templates** : Choose from various pre-configured templates for different use cases (async CRUD, Docker, PostgreSQL, etc.)
- **📦 Multiple package manager support** : Choose your preferred Python package manager (pip, uv, pdm, poetry) for dependency management
- **🧾 Reproducible project configs** : Save a project's choices with `--save-config` and replay them later with `fastkit init --config` — no prompts, same project
- **🏷️ Self-describing projects** : Every generated project records its template, preset, package manager, entrypoint and selected features in a `[tool.fastapi-fastkit]` block that `runserver` and `addroute` read back

## Installation

Install `FastAPI-fastkit` at your Python environment.

To try fastkit without installing anything, use the [web generator](start/web-generator.md) in your browser.

<div class="termy">

```console
$ pip install FastAPI-fastkit
---> 100%
```

</div>


## Usage

### Create a new FastAPI project workspace environment immediately

You can now start new FastAPI project really fast with FastAPI-fastkit!

Create a new FastAPI project immediately with:

<div class="termy">

```console
$ fastkit init

⚡ Create a FastAPI project

Project name: hello_api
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

Select a level [1]:

Customise package manager and project details? [y/N]:

                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ hello_api                                                  │
│ Level           │ hello: One main.py: 3 endpoints, in-memory data, tests.    │
│ Template        │ fastapi-hello                                              │
│ Features        │ None added: the template's own code and tests              │
│ Author          │ Jane Doe <jane@example.com> (from git config)              │
│ Package manager │ uv                                                         │
│ Location        │ /home/jane/work/hello_api                                  │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Create the project? [Y/n]:
Creating virtual environment with UV...
Installing dependencies with UV...

---> 100%

╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ FastAPI project 'hello_api' from 'fastapi-hello' has been created and │
│ saved to /home/jane/work!                                                │
╰──────────────────────────────────────────────────────────────────────────╯
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd hello_api                                                            │
│ 2. Start the development server and open http://127.0.0.1:8000/docs.         │
│      fastkit runserver                                                       │
│ 3. Run the tests.                                                            │
│      uv run pytest                                                           │
│ 4. Add a resource by imitation: copy the `Item` models, `create_item`,       │
│    `read_item` and their tests, and rename them for `/users`.                │
│ 5. Read `main.py` from top to bottom: each comment links the FastAPI         │
│    tutorial page that explains it.                                           │
│ 6. When you want more structure, create a project at the next level.         │
│      fastkit init --level single-file                                        │
│ README.md lists the steps for a fresh checkout of the project.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

</div>

This command creates the project in a new folder with a Python virtual environment. It asks only what you did not pass as an option, and every question has a default, so pressing Enter all the way creates a `hello` project.

The levels, from the smallest to the largest:

| Level | What you get | Template |
|---|---|---|
| `hello` (default) | One `main.py`: 3 endpoints, in-memory data, tests | `fastapi-hello` |
| `single-file` | The whole app in one module, with settings and tests | `fastapi-single-module` |
| `layered` | Separate layers: routes, CRUD, schemas, core config | `fastapi-default` |
| `domain` | One package per domain: router, service, repository | `fastapi-domain-starter` |
| `production` | `domain` plus PostgreSQL, Alembic, JWT, CI and Docker | `fastapi-domain-starter` |

- Key options:
  - `--project-name` (`--name`), `--level`, `--database` [PostgreSQL|MySQL|MongoDB|Redis|SQLite|None]
  - `--feature AXIS=VALUE` (repeatable) and `--extra-package`, for levels after `hello`
  - `--template <name>`: copy a bundled template as it is instead of choosing a level
  - `--author`, `--author-email` (default to `git config user.name` / `user.email`), `--description`
  - `--package-manager` [pip|uv|pdm|poetry]: defaults to uv when installed, otherwise pip
  - `--config <path>`: create the project from a saved config file (`.json` / `.toml`, and `.yaml` when PyYAML is installed) with no prompts
  - `--save-config <path>`: write the project's configuration to a file for reuse with `--config`
  - `--in-place`: write into the current directory instead of a new folder
  - `--dry-run`: print the files and packages that would be created, write nothing
  - `--no-venv`: skip virtual environment creation (implies `--no-install`)
  - `--no-install`: skip dependency installation
  - `--yes` / `-y`: use the defaults for every question that has one and create the project without asking; with `--in-place`, also allow overwriting files

Without a terminal (CI, a pipe, `</dev/null`) nothing is asked: pass `--project-name` (or `--config`) and everything else takes its default.

```console
$ fastkit init --project-name api --level domain --database SQLite \
    --feature authentication=JWT --no-venv -y
```

### Customise a level

Levels after `hello` ask for a database and then "Customise features?". Answer yes to choose authentication, background tasks, caching, monitoring, logging, testing, migrations, utilities, developer tooling, deployment, package manager and custom packages. `production` starts with PostgreSQL, Alembic, JWT, coverage, structured logs, ruff, GitHub Actions and Docker preselected, and every question shows what pressing Enter keeps:

<div class="termy">

```console
$ fastkit init --level production --project-name shop

🗄️  Database Selection
...
Select database [1]:

Customise features? [y/N]: y

🔐 Authentication Selection
...
Select authentication method [1]:
...
🧬 Database Migrations
...
Select migration tool [1]:

🛠️  Additional Utilities
Every project already includes CORS support (set BACKEND_CORS_ORIGINS in .env to
allow browser origins) and paginated list endpoints.
Select additional utilities (comma-separated numbers, e.g., 1,2)

  1. Rate-Limiting Per-client API rate limits (limits)
  2. WebSocket Example WebSocket endpoint (websockets)

Your choice (or press Enter to skip): 1

🧰 Developer Tooling
...
Your choice (Enter keeps 1,3; 0 for none): 1,2,3
...
📦 Package Manager Selection
...
Select package manager [2]:
Author name [Jane Doe]:
Author email [jane@example.com]:
Project description: Online shop API
Create the project in a new folder 'shop'? [Y/n]:

                                Project summary
┌─────────────────┬────────────────────────────────────────────────────────────┐
│ Project name    │ shop                                                       │
│ Level           │ production: domain plus PostgreSQL, Alembic, JWT, CI and   │
│                 │ Docker.                                                    │
│ Template        │ fastapi-domain-starter                                     │
│ Database        │ PostgreSQL                                                 │
│ Features        │ Authentication: JWT; Testing: Coverage; Utilities:         │
│                 │ Rate-Limiting; Migrations: Alembic; Developer tooling:     │
│                 │ ruff, pre-commit, github-actions; Logging: structured;     │
│                 │ Deployment: Docker, docker-compose                         │
│ Author          │ Jane Doe <jane@example.com> (from git config)              │
│ Package manager │ uv                                                         │
│ Location        │ /home/jane/work/shop                                       │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Create the project? [Y/n]:
Creating virtual environment with UV...
Installing dependencies with UV...

---> 100%

╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ Created .env from .env.example with a unique SECRET_KEY (git-ignored; │
│ share .env.example instead)                                              │
╰──────────────────────────────────────────────────────────────────────────╯
╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ FastAPI project 'shop' from 'fastapi-domain-starter' has been created │
│ and saved to /home/jane/work!                                            │
╰──────────────────────────────────────────────────────────────────────────╯
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd shop                                                                 │
│ 2. Review .env: fastkit wrote it from .env.example with a unique SECRET_KEY. │
│ 3. Start PostgreSQL and point the URL settings in .env at it.                │
│ 4. Create the database tables.                                               │
│      uv run alembic upgrade head                                             │
│ 5. Start the development server and open http://127.0.0.1:8000/docs. Or run  │
│    it in containers with Docker Compose: `docker compose up --build`.        │
│      fastkit runserver                                                       │
│ 6. Run the tests.                                                            │
│      uv run pytest                                                           │
│ 7. Add a domain with its router, schemas, service, repository and tests.     │
│      fastkit addroute orders                                                 │
│ 8. Read `src/app/main.py`, then `src/app/domains/items/`; README.md          │
│    describes each selected feature.                                          │
│ README.md lists the steps for a fresh checkout of the project.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

</div>

The same choices work as options (`--feature authentication=JWT --feature tooling=ruff,pre-commit`); `fastkit list-features` shows every axis and value.

The guided setup provides:

- **Levels** that pick the base template and project layout (`single-file`, `layered`, `domain` and `production` map to `single-module`, `classic-layered` and `domain-starter` presets)
- **Auto-generated code** for selected features — every level keeps the template-shipped `main.py` and wires each feature into it
- **Level-aware Docker generation** — the generated `Dockerfile` `CMD` targets the actual entrypoint (`src.main:app` or `src.app.main:app`)
- **Smart dependency management** with automatic pip compatibility
- **Feature validation**: combinations that cannot be generated (FastAPI-Users without a SQL database) are rejected before anything is written
- **Identity markers** in the generated `pyproject.toml` (description marker + `[tool.fastapi-fastkit]` table) so `is_fastkit_project()` can recognize generated projects later
- **Project metadata** recorded in `[tool.fastapi-fastkit]` — template, preset, package manager, `app_module` and the selected `features` — which `fastkit runserver` and `fastkit addroute` read back
- **Reproducible runs**: `--save-config <path>` records the project, `--config <path>` replays it without a single prompt, and `--dry-run` previews the result without writing anything

Every catalog selection generates real, working code with tests rather than
just installing a package — background tasks (Celery/Dramatiq), Redis
caching, WebSocket, rate limiting, OpenTelemetry tracing, and JWT,
FastAPI-Users, OAuth2 and session-based auth all ship with a matching module
and `main.py` wiring. Pagination is built into every list endpoint. Three
more axes round out the catalog:

- **Logging**: `structured` adds stdlib `logging` + `json` structured output with a request-id middleware — no new dependency
- **Migrations**: `Alembic` generates a full async migration environment (`alembic.ini`, `alembic/env.py`, a baseline revision, `scripts/migrate.sh`) for any SQL database selection
- **Tooling** (multi-select): `ruff`, `pre-commit`, `github-actions`, `devcontainer`, `makefile` — each generates its own config file; `ruff` also merges a `[tool.ruff]` block into `pyproject.toml`

Every generated project serves `GET /health` at the root and mounts its API
under `/api/v1`; with a database or cache it also serves `GET /ready`.
`--dry-run` lists the exact same file set a real run would write. See the
[preset / feature matrix](reference/preset-feature-matrix.md) for where each
feature lands per level.

### Add a new route to the FastAPI project

`FastAPI-fastkit` makes it easy to expand your FastAPI project.

Add a new route endpoint to your FastAPI project with:

<div class="termy">

```console
$ fastkit addroute users my-awesome-project
                       Adding New Route
┌──────────────────┬──────────────────────────────────────────┐
│ Project          │ my-awesome-project                       │
│ Route Name       │ users                                    │
│ Layout           │ classic-layer                            │
│ Path             │ /users                                   │
│ Entity           │ User                                     │
│ Schemas          │ UserCreate, UserUpdate, UserRead         │
│ Target Directory │ ~your-project-path~                      │
└──────────────────┴──────────────────────────────────────────┘
Files to create (4):
  + src/api/routes/users.py
  + src/crud/users.py
  + src/schemas/users.py
  + tests/test_users.py
Files to modify (1):
  ~ src/api/api.py

Do you want to add route 'users' to project 'my-awesome-project'? [Y/n]: y

╭─────────────────────── Success ───────────────────────╮
│ ✨ Successfully added new route 'users' to project    │
│ `my-awesome-project`                                  │
╰───────────────────────────────────────────────────────╯
```

</div>

The route is a complete CRUD resource with tests: a paginated list, 201 with
`Location` on create, PUT, PATCH, 204 on delete and 404 for unknown ids,
under `/api/v1/users`. `--dry-run` and `--diff` preview the change, and
`--entity` sets the class name.

### Check an existing project

Upgrading fastkit never changes a project you already generated. `fastkit
doctor` checks a project for problems that newer templates fixed (a committed
`.env`, example secrets, CORS `*` with credentials, CRLF scripts, and more)
and applies the safe fixes after showing the diff:

<div class="termy">

```console
$ fastkit doctor my-awesome-project
$ fastkit doctor my-awesome-project --fix
```

</div>

See the [CLI reference](user-guide/cli-reference.md#doctor) for every check
and option.

### Create a project from a template

You can also start from a bundled template: a working app with simple item CRUD endpoints.

Create a project from a template with:

<div class="termy">

```console
$ fastkit init --template fastapi-default

⚡ Create a FastAPI project

Project name: my-awesome-demo

Customise package manager and project details? [y/N]:

                                Project summary
┌─────────────────┬────────────────────────────────────────────────────────────┐
│ Project name    │ my-awesome-demo                                            │
│ Template        │ fastapi-default (Simple FastAPI Project)                   │
│ Dependencies    │ fastapi, uvicorn, pydantic, pydantic-settings,             │
│                 │ python-dotenv                                              │
│ Author          │ Jane Doe <jane@example.com> (from git config)              │
│ Package manager │ uv                                                         │
│ Location        │ /home/jane/work/my-awesome-demo                            │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Create the project? [Y/n]:
Creating virtual environment with UV...
Installing dependencies with UV...

---> 100%

╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ Created .env from .env.example with a unique SECRET_KEY (git-ignored; │
│ share .env.example instead)                                              │
╰──────────────────────────────────────────────────────────────────────────╯
╭──────────────────────────────── Success ─────────────────────────────────╮
│ ✨ FastAPI project 'my-awesome-demo' from 'fastapi-default' has been     │
│ created and saved to /home/jane/work!                                    │
╰──────────────────────────────────────────────────────────────────────────╯
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd my-awesome-demo                                                      │
│ 2. Review .env: fastkit wrote it from .env.example with a unique SECRET_KEY. │
│ 3. Start the development server and open http://127.0.0.1:8000/docs.         │
│      fastkit runserver                                                       │
│ 4. Run the tests.                                                            │
│      uv run pytest                                                           │
│ 5. Add a resource with its route, schemas, data layer and tests.             │
│      fastkit addroute orders                                                 │
│ 6. Read `src/main.py`, then `src/api/routes/items.py`, `src/crud/items.py`   │
│    and `src/schemas/items.py`.                                               │
│ README.md lists the steps for a fresh checkout of the project.               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

</div>

- Key options:
  - `--project-name`, `--author`, `--author-email`, `--description`
  - `--package-manager` [pip|uv|pdm|poetry]
  - `--dry-run`, `--no-venv`, `--no-install`, `--yes`/`-y`, `--in-place`, `--save-config` — same meaning as on a level
  - `--level`, `--database`, `--feature`, `--extra-package` and `--config` are refused together with `--template`
  - Refuses to run if the target project directory already exists (`--dry-run` excepted), and then exits with status 1
- `fastkit startdemo [TEMPLATE]` is an alias of `init --template`, kept for scripts written for 1.x. It prints a one-line note and still asks for author, email and description.

To view the list of available templates, check with:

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

Available templates:

| Template | Description | Notes |
|---|---|---|
| [`fastapi-hello`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-hello/README.md-tpl) | Smallest FastAPI app: three endpoints, one pydantic model, one test file | Level `hello`; start here |
| [`fastapi-default`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-default/README.md-tpl) | Simple FastAPI project with a classic layered layout | Level `layered`; good first choice |
| [`fastapi-single-module`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-single-module/README.md-tpl) | Single-file FastAPI app | Level `single-file` |
| [`fastapi-domain-starter`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-domain-starter/README.md-tpl) | Domain-oriented, pyproject-first starter for medium-sized APIs | Levels `domain` and `production` |
| [`fastapi-auth-jwt`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-auth-jwt/README.md-tpl) | JWT authentication with refresh-token rotation, argon2 hashing and scopes | New in v1.4.0 |
| [`fastapi-sqlmodel`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-sqlmodel/README.md-tpl) | Async SQLModel + Alembic migrations + generic CRUD with pagination; SQLite, PostgreSQL or MySQL through one `DATABASE_URL` | New in v1.4.0 |
| [`fastapi-llm-agent`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-llm-agent/README.md-tpl) | Streaming Claude chat agent (SSE) with a tool-call loop | New in v1.4.0 |
| [`fastapi-mcp`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-mcp/README.md-tpl) | FastAPI app exposed as an MCP server | |
| [`fastapi-custom-response`](https://github.com/bnbong/FastAPI-fastkit/blob/main/src/fastapi_fastkit/fastapi_project_template/fastapi-custom-response/README.md-tpl) | Item management API with a custom response envelope, error handling and pagination | |

See [Which starter should I choose?](user-guide/choosing-a-starter.md) for a decision guide.

## Documentation

For comprehensive guides and detailed usage instructions, explore our documentation:

- 🧭 **[Which starter should I choose?](user-guide/choosing-a-starter.md)** - Beginner decision guide for levels and templates
- 📚 **[User Guide](user-guide/quick-start.md)** - Detailed installation and usage guides
- 🎯 **[Tutorial](tutorial/getting-started.md)** - Step-by-step tutorials for beginners
- 📖 **[CLI Reference](user-guide/cli-reference.md)** - Complete command reference
- 🧱 **[Architecture Preset Matrix](reference/preset-feature-matrix.md)** - Per-preset / per-feature contract for guided generation
- 🔍 **[Template Quality Assurance](reference/template-quality-assurance.md)** - Automated testing and quality standards

## 🚀 Template-based Tutorials

Learn FastAPI development through practical use cases with our pre-built templates:

### 📖 Core Tutorials

- **[Building a Basic API Server](tutorial/basic-api-server.md)** - Create your first FastAPI server using the `fastapi-default` template
- **[Domain-oriented Project (Domain Starter)](tutorial/domain-starter.md)** - Build a medium-sized API with the `fastapi-domain-starter` template, the recommended modern default
- **[JWT Authentication](tutorial/auth-jwt.md)** - Add real accounts with the `fastapi-auth-jwt` template: rotating refresh tokens, argon2id hashing, role and scope guards

### 🗄️ Database & Infrastructure

- **[Async Persistence with SQLModel](tutorial/sqlmodel.md)** - Async SQLModel, Alembic migrations, a generic CRUD base and paginated lists with the `fastapi-sqlmodel` template

### ⚡ Advanced Features

- **[Custom Response Handling & Advanced API Design](tutorial/custom-response-handling.md)** - Build enterprise-grade APIs with the `fastapi-custom-response` template
- **[Integrating with MCP](tutorial/mcp-integration.md)** - Create an API server integrated with AI models using the `fastapi-mcp` template
- **[Streaming LLM Agent](tutorial/llm-agent.md)** - Build a streaming Claude chat backend with a real tool-call loop using the `fastapi-llm-agent` template

Each tutorial provides:

- ✅ **Practical Examples** - Code you can use directly in real projects
- ✅ **Step-by-Step Guides** - Detailed explanations for beginners to follow easily
- ✅ **Best Practices** - Industry-standard patterns and security considerations
- ✅ **Extension Methods** - Guidance for taking your project to the next level

## Contributing

We welcome contributions from the community! FastAPI-fastkit is designed to help newcomers to Python and FastAPI, and your contributions can make a significant impact.

### What You Can Contribute

- 🚀 **New FastAPI templates** - Add templates for different use cases
- 🐛 **Bug fixes** - Help us improve stability and reliability
- 📚 **Documentation** - Improve guides, examples, and translations
- 🧪 **Tests** - Increase test coverage and add integration tests
- 💡 **Features** - Suggest and implement new CLI features

### Getting Started with Contributing

To get started with contributing to FastAPI-fastkit, please refer to our comprehensive guides:

- **[Development Setup](contributing/development-setup.md)** - Complete guide for setting up your development environment
- **[Code Guidelines](contributing/code-guidelines.md)** - Coding standards and best practices
- **[CONTRIBUTING.md](https://github.com/bnbong/FastAPI-fastkit/blob/main/CONTRIBUTING.md)** - Comprehensive contribution guide
- **[CODE_OF_CONDUCT.md](https://github.com/bnbong/FastAPI-fastkit/blob/main/CODE_OF_CONDUCT.md)** - Project principles and community standards
- **[SECURITY.md](https://github.com/bnbong/FastAPI-fastkit/blob/main/SECURITY.md)** - Security guidelines and reporting

## Significance of FastAPI-fastkit

FastAPI-fastkit aims to provide a fast and easy-to-use starter kit for new users of Python and FastAPI.

This idea was initiated with the aim of helping FastAPI newcomers learn from the beginning, which aligns with the production significance of the FastAPI-cli package added with the [FastAPI 0.111.0 version update](https://github.com/fastapi/fastapi/releases/tag/0.111.0).

As someone who has been using and loving FastAPI for a long time, I wanted to develop a project that could help fulfill [the wonderful motivation](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417) that FastAPI developer [tiangolo](https://github.com/tiangolo) has expressed.

FastAPI-fastkit bridges the gap between getting started and building production-ready applications by providing:

- **Immediate productivity** for newcomers who might be overwhelmed by setup complexity
- **Best practices** built into every template, helping users learn proper FastAPI patterns
- **Scalable foundations** that grow with users as they advance from beginners to experts
- **Community-driven templates** that reflect real-world FastAPI usage patterns

## Next Steps

Ready to get started with FastAPI-fastkit? Follow these next steps:

### 🚀 Quick Start

1. **[Installation](user-guide/installation.md)**: Install FastAPI-fastkit
2. **[Quick Start](user-guide/quick-start.md)**: Create your first project in 5 minutes
3. **[Getting Started Tutorial](tutorial/getting-started.md)**: Step-by-step detailed tutorial

### 📚 Advanced Learning

- **[Creating Projects](user-guide/creating-projects.md)**: Create projects with different stacks
- **[Adding Routes](user-guide/adding-routes.md)**: Add API endpoints to your project
- **[Using Templates](user-guide/using-templates.md)**: Use pre-built project templates

### 🛠️ Contributing

Want to contribute to FastAPI-fastkit?

- **[Development Setup](contributing/development-setup.md)**: Set up your development environment
- **[Code Guidelines](contributing/code-guidelines.md)**: Follow our coding standards and best practices
- **[Contributing Guidelines](https://github.com/bnbong/FastAPI-fastkit/blob/main/CONTRIBUTING.md)**: Comprehensive contribution guide

### 🔍 Reference

- **[CLI Reference](user-guide/cli-reference.md)**: Complete CLI command reference
- **[Template Quality Assurance](reference/template-quality-assurance.md)**: Automated testing and quality standards
- **[FAQ](reference/faq.md)**: Frequently asked questions
- **[GitHub Repository](https://github.com/bnbong/FastAPI-fastkit)**: Source code and issue tracking

## License

This project is licensed under the MIT License - see the [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE) file for details.
