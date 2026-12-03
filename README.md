<p align="center">
    <img align="top" width="70%" src=".github/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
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
<a href="https://codecov.io/gh/bnbong/FastAPI-fastkit" >
    <img src="https://codecov.io/gh/bnbong/FastAPI-fastkit/graph/badge.svg?token=WS0B6WWD8K"/>
</a>
<a href="https://pepy.tech/project/fastapi-fastkit">
    <img src="https://static.pepy.tech/personalized-badge/fastapi-fastkit?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads" alt="PyPI Downloads">
</a>
</p>

---

This project was created to speed up the configuration of the development environment needed to develop Python-based web apps for new users of Python and [FastAPI](https://github.com/fastapi/fastapi).

This project was inspired by the `SpringBoot initializer` & Python Django's `django-admin` CLI operation.

## Key Features

- **⚡ Immediate FastAPI project creation** : Super-fast FastAPI workspace & project creation via CLI, inspired by `django-admin` feature of [Python Django](https://github.com/django/django)
- **✨ Guided project builder**: Pick a level from one `main.py` to a production layout, then customise databases, authentication, caching, monitoring, and more with auto-generated code
- **🎨 Prettier CLI output** : Beautiful CLI experience powered by [rich library](https://github.com/Textualize/rich)
- **📋 Standards-based FastAPI project templates** : Templates follow Python standards and common FastAPI patterns.
- **🔍 Automated template quality assurance** : Weekly automated testing ensures all templates remain functional and up-to-date
- **🚀 Multiple project templates** : Choose from various pre-configured templates for different use cases (async CRUD, Docker, PostgreSQL, etc.)
- **📦 Multiple package manager support** : Choose your preferred Python package manager (pip, uv, pdm, poetry) for dependency management
- **🧾 Reproducible project configs** : Save a project's choices to a `.json` / `.toml` / `.yaml` file and replay it with `fastkit init --config`
- **🏷️ Self-describing projects** : Every generated project records its template, preset, package manager, entrypoint and selected features in a `[tool.fastapi-fastkit]` block that `runserver` and `addroute` read back

## Installation

Install `FastAPI-fastkit` in your Python environment.

To try fastkit without installing anything, use the [web generator](https://bnbong.github.io/FastAPI-fastkit/start/web-generator/) in your browser.

```console
$ pip install FastAPI-fastkit
```


## Usage

- Global options
  - `--help`: Show help
  - `--version`: Show version
  - `--debug/--no-debug`: Toggle debug mode

### Create a new FastAPI project
```console
fastkit init [OPTIONS]
```
> [!TIP]
> Asks for a project name and a level, then creates the project, sets up a virtual environment and installs the dependencies

- Levels, each one adds structure to the one above:
  - `hello` (default): one `main.py` with three endpoints, in-memory data and tests
  - `single-file`: the whole app in one module, with settings and tests
  - `layered`: separate layers for routes, CRUD, schemas and core configuration
  - `domain`: one package per domain with router, service and repository
  - `production`: `domain` plus PostgreSQL, Alembic, JWT, CI and Docker
- Asks only what the options leave open: the project name, the level, the database (levels after `hello`) and whether to customise. The customise step covers authentication, background tasks, caching, monitoring, logging, testing, migrations, utilities, tooling, deployment, package manager and custom packages
- Key options:
  - `--project-name` (`--name`), `--level`, `--database` [PostgreSQL|MySQL|MongoDB|Redis|SQLite|None]
  - `--feature AXIS=VALUE` (repeatable, e.g. `--feature authentication=JWT`; `fastkit list-features` shows the values) and `--extra-package`, for levels after `hello`
  - `--template <name>`: copy a bundled template as it is instead of choosing a level (see below)
  - `--author`, `--author-email` (default to `git config user.name` / `user.email`), `--description`
  - `--package-manager` [pip|uv|pdm|poetry]: defaults to uv when installed, otherwise pip
  - `--config <path>`: create the project from a saved config file (`.json` / `.toml`, and `.yaml` when PyYAML is installed) with no prompts
  - `--save-config <path>`: write the project's configuration to a file for reuse with `--config`
  - `--in-place`: write into the current directory instead of a new folder
  - `--dry-run`: print the files and packages that would be created, write nothing
  - `--no-venv`: skip virtual environment creation (implies `--no-install`)
  - `--no-install`: skip dependency installation
  - `--yes` / `-y`: use the defaults for every question that has one and create the project without asking; with `--in-place`, also allow overwriting files
- Without a terminal nothing is asked: pass `--project-name` (or `--config`) and everything else takes its default. Exit status: 0 created, previewed or cancelled, 1 refused or failed, 2 invalid options

```console
fastkit init --project-name api --level domain --database SQLite --feature authentication=JWT --no-venv -y
```

Every generated project serves `GET /health` at the root and mounts its API under `/api/v1`; with a database or cache it also serves `GET /ready`. Selected features come with real working code and tests, not just installed packages. See [the matrix](https://bnbong.github.io/FastAPI-fastkit/reference/preset-feature-matrix/) for where each feature lands per level.

### Create a project from a template
```console
fastkit init --template <TEMPLATE> [OPTIONS]
```
> [!TIP]
> Copies a bundled template (e.g., `fastapi-default`) as it is and installs dependencies

- Asks for the project name and whether to customise the package manager and project details. Author and email come from git config unless you pass `--author` and `--author-email`
- Takes the same `--project-name`, `--package-manager`, `--dry-run`, `--no-venv`, `--no-install`, `--yes`/`-y`, `--in-place` and `--save-config` options as `init`; `--level`, `--database`, `--feature` and `--extra-package` are refused
- Refuses to run if the target project directory already exists (`--dry-run` excepted), and then exits with status 1
- Tip: List available templates with `fastkit list-templates` (simplest first). A misspelled name suggests the closest match
- New to FastAPI? Run `fastkit init` and press Enter at the level question, or start with `fastkit init --template fastapi-hello`: one `main.py` with three endpoints and their tests
- `fastkit startdemo [TEMPLATE]` is an alias of `init --template`, kept for scripts written for 1.x. It prints a one-line note and still asks for author, email and description

### Add a new route
```console
fastkit addroute <route_name> [project_dir] [OPTIONS]
```
- What it does: Adds a CRUD resource with tests (paginated list, create, read, replace, update, delete) under `/api/v1/<route_name>`
- Key options:
  - `--layout` [classic-layer|domain]: defaults to `domain` for `domain-starter` projects and projects with a `domains/` package
  - `--entity`: class name for the resource (e.g. `Order`)
  - `--dry-run` / `--diff`: preview the files and changes without writing anything

### Check an existing project
```console
fastkit doctor [PATH] [OPTIONS]
```
- What it does: Checks a generated project for problems that newer fastkit versions fixed (committed `.env`, example secrets, CORS `*` with credentials, CRLF scripts, and more); upgrading fastkit never changes an existing project
- Key options:
  - `--fix`: apply the safe fixes after showing the diff and asking once (`--yes` skips the question)
  - `--dry-run` / `--diff`: show what `--fix` would change
  - `--format json`: machine-readable report for CI
  - Exit status: 0 no problem, 1 problems remain, 2 doctor could not run

### Run the development server
```console
fastkit runserver [OPTIONS]
```
- What it does: Starts the uvicorn development server
- Key options:
  - `--host`, `--port`, `--reload/--no-reload`, `--workers`

### List templates
```console
fastkit list-templates
```

Available templates:

| Template | Description | Notes |
|---|---|---|
| [`fastapi-hello`](src/fastapi_fastkit/fastapi_project_template/fastapi-hello/README.md-tpl) | Smallest FastAPI app: three endpoints, one pydantic model, one test file | Level `hello`; start here |
| [`fastapi-default`](src/fastapi_fastkit/fastapi_project_template/fastapi-default/README.md-tpl) | Simple FastAPI project with a classic layered layout | Level `layered`; good first choice |
| [`fastapi-single-module`](src/fastapi_fastkit/fastapi_project_template/fastapi-single-module/README.md-tpl) | Single-file FastAPI app | Level `single-file` |
| [`fastapi-domain-starter`](src/fastapi_fastkit/fastapi_project_template/fastapi-domain-starter/README.md-tpl) | Domain-oriented, pyproject-first starter for medium-sized APIs | Levels `domain` and `production` |
| [`fastapi-auth-jwt`](src/fastapi_fastkit/fastapi_project_template/fastapi-auth-jwt/README.md-tpl) | JWT authentication with refresh-token rotation, argon2 hashing and scopes | New in v1.4.0 |
| [`fastapi-sqlmodel`](src/fastapi_fastkit/fastapi_project_template/fastapi-sqlmodel/README.md-tpl) | Async SQLModel + Alembic migrations + generic CRUD with pagination; SQLite, PostgreSQL or MySQL through one `DATABASE_URL` | New in v1.4.0 |
| [`fastapi-llm-agent`](src/fastapi_fastkit/fastapi_project_template/fastapi-llm-agent/README.md-tpl) | Streaming Claude chat agent (SSE) with a tool-call loop | New in v1.4.0 |
| [`fastapi-mcp`](src/fastapi_fastkit/fastapi_project_template/fastapi-mcp/README.md-tpl) | FastAPI app exposed as an MCP server | |
| [`fastapi-custom-response`](src/fastapi_fastkit/fastapi_project_template/fastapi-custom-response/README.md-tpl) | Item management API with a custom response envelope, error handling and pagination | |

See [Which starter should I choose?](https://bnbong.github.io/FastAPI-fastkit/user-guide/choosing-a-starter/) for a decision guide.

### Delete a project
```console
fastkit deleteproject <project_name>
```
Exits with status 1 when the project does not exist, is not a fastkit project or cannot be deleted; declining the confirmation exits with status 0.

## Documentation

For comprehensive guides and detailed usage instructions, visit our documentation:

- 🧭 **[Which starter should I choose?](https://bnbong.github.io/FastAPI-fastkit/user-guide/choosing-a-starter/)** - Beginner decision guide for levels and templates
- 📚 **[User Guide](https://bnbong.github.io/FastAPI-fastkit/user-guide/quick-start/)** - Detailed installation and usage guides
- 🎯 **[Tutorial](https://bnbong.github.io/FastAPI-fastkit/tutorial/getting-started/)** - Step-by-step tutorials for beginners
- 📖 **[CLI Reference](https://bnbong.github.io/FastAPI-fastkit/user-guide/cli-reference/)** - Complete command reference
- 🧱 **[Architecture Preset Matrix](https://bnbong.github.io/FastAPI-fastkit/reference/preset-feature-matrix/)** - Per-preset / per-feature contract for guided generation
- 🔍 **[Template Quality Assurance](https://bnbong.github.io/FastAPI-fastkit/reference/template-quality-assurance/)** - Automated testing and quality standards

## Contributing

We welcome contributions from the community! FastAPI-fastkit is designed to help newcomers to Python and FastAPI, and your contributions can make a significant impact.

<details>
<summary><b>Contributing Guide</b></summary>

### Quick Start for Contributors

1. **Fork and clone the repository:**
   ```bash
   git clone https://github.com/bnbong/FastAPI-fastkit.git
   cd FastAPI-fastkit
   ```

2. **Set up development environment:**
   ```bash
   make dev-setup  # Sets up everything you need
   ```

3. **Run development checks:**
   ```bash
   make dev-check  # Format, lint, and test
   ```

### What You Can Contribute

- 🚀 **New FastAPI templates** - Add templates for different use cases
- 🐛 **Bug fixes** - Help us improve stability and reliability
- 📚 **Documentation** - Improve guides, examples, and translations
- 🧪 **Tests** - Increase test coverage and add integration tests
- 💡 **Features** - Suggest and implement new CLI features

### Contribution Guidelines

For detailed contribution guidelines, development setup, and project standards, please refer to:

- **[CONTRIBUTING.md](CONTRIBUTING.md)** - Comprehensive contribution guide
- **[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)** - Project principles and community standards
- **[SECURITY.md](SECURITY.md)** - Security guidelines and reporting

</details>

## Significance of FastAPI-fastkit

FastAPI-fastkit aims to provide a fast and easy-to-use starter kit for new users of Python and FastAPI.

This idea was initiated with the aim of helping FastAPI newcomers learn from the beginning, which aligns with the production significance of the FastAPI CLI package added with the [FastAPI 0.111.0 version update](https://github.com/fastapi/fastapi/releases/tag/0.111.0).

As someone who has been using and loving FastAPI for a long time, I wanted to develop a project that could help fulfill [the wonderful motivation](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417) that FastAPI developer [tiangolo](https://github.com/tiangolo) has expressed.

FastAPI-fastkit bridges the gap between getting started and building production-ready applications by providing:

- **Immediate productivity** for newcomers who might be overwhelmed by setup complexity
- **Best practices** built into every template, helping users learn proper FastAPI patterns
- **Scalable foundations** that grow with users as they advance from beginners to experts
- **Community-driven templates** that reflect real-world FastAPI usage patterns

## License

This project is licensed under the MIT License - see the [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE) file for details.
