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
- **✨ Interactive project builder**: Guided step-by-step feature selection for databases, authentication, caching, monitoring, and more with auto-generated code
- **🎨 Prettier CLI output** : Beautiful CLI experience powered by [rich library](https://github.com/Textualize/rich)
- **📋 Standards-based FastAPI project templates** : Templates follow Python standards and common FastAPI patterns.
- **🔍 Automated template quality assurance** : Weekly automated testing ensures all templates remain functional and up-to-date
- **🚀 Multiple project templates** : Choose from various pre-configured templates for different use cases (async CRUD, Docker, PostgreSQL, etc.)
- **📦 Multiple package manager support** : Choose your preferred Python package manager (pip, uv, pdm, poetry) for dependency management
- **🧾 Reproducible project configs** : Save an interactive session to a `.json` / `.toml` / `.yaml` file and replay it with `fastkit init --config`
- **🏷️ Self-describing projects** : Every generated project records its template, preset, package manager, entrypoint and selected features in a `[tool.fastapi-fastkit]` block that `runserver` and `addroute` read back

## Installation

Install `FastAPI-fastkit` in your Python environment.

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
> Scaffolds an empty FastAPI project, creates a virtual environment, installs dependencies

- Key options:
  - `--project-name`, `--author`, `--author-email`, `--description`
  - `--package-manager` [pip|uv|pdm|poetry]
  - `--config <path>`: create the project from a saved config file (`.json` / `.toml`, and `.yaml` when PyYAML is installed) with no prompts
  - `--save-config <path>`: with `--interactive`, record the answers for later reuse
  - `--dry-run`: print the files and packages that would be created, write nothing
  - `--no-venv`: skip virtual environment creation (implies `--no-install`)
  - `--no-install`: skip dependency installation
  - `--yes` / `-y`: skip the "Overwrite these files?" confirmation when deploying in place
  - Stack selection: `minimal` | `standard` | `full` (interactive)

### Create a project with interactive mode
```console
fastkit init --interactive
```
> [!TIP]
> Guided step-by-step project setup with intelligent feature selection

- Features:
  - **Architecture preset**: `minimal` | `single-module` | `classic-layered` | `domain-starter` (default)
  - **Database selection**: PostgreSQL, MySQL, MongoDB, Redis, SQLite
  - **Authentication**: JWT, OAuth2, FastAPI-Users, Session-based
  - **Background tasks**: Celery, Dramatiq
  - **Caching**: Redis, fastapi-cache2
  - **Monitoring**: Loguru, OpenTelemetry, Prometheus
  - **Testing**: Basic (pytest), Coverage, Advanced (with faker, factory-boy)
  - **Utilities**: CORS, Rate-Limiting, WebSocket (Pagination is built into every list endpoint)
  - **Logging**: structured JSON logging with a request-id middleware
  - **Migrations**: Alembic (async env, baseline revision)
  - **Tooling**: ruff, pre-commit, GitHub Actions, devcontainer, Makefile (multi-select)
  - **Deployment**: Docker, docker-compose with auto-generated configs
  - **Package manager**: pip, uv, pdm, poetry
  - **Custom packages**: Add your own dependencies
- Auto-generates (varies by preset - see [the matrix](https://bnbong.github.io/FastAPI-fastkit/reference/preset-feature-matrix/) for details):
  - `main.py` regenerated from selected features for `minimal` / `single-module`; for `classic-layered` / `domain-starter` the shipped `main.py` is kept and every feature is wired into it
  - Database module and authentication package at preset-specific paths, with routes under `/api/v1`
  - Docker deployment files (`Dockerfile`, `docker-compose.yml`) with the preset's correct uvicorn entrypoint
  - Test configuration (pytest with coverage)
  - `GET /health` on every generated project, and `GET /ready` when it has a database or cache
  - Real working code with tests — not just installed packages — for background tasks, caching, WebSocket, rate limiting, OpenTelemetry, and JWT, FastAPI-Users, OAuth2 and session-based auth
  - `--dry-run` previews the exact file tree a run would create, including logging/migrations/tooling artifacts

### Create a project from a template
```console
fastkit startdemo [TEMPLATE] [OPTIONS]
```
> [!TIP]
> Creates a project from a template (e.g., `fastapi-default`) and installs dependencies

- Key options:
  - `--project-name`, `--author`, `--author-email`, `--description`
  - `--package-manager` [pip|uv|pdm|poetry]
  - `--dry-run`, `--no-venv`, `--no-install`, `--yes`/`-y` — same meaning as on `init`
  - Refuses to run if the target project directory already exists (`--dry-run` excepted), and then exits with status 1
- Tip: List available templates with `fastkit list-templates`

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
| [`fastapi-default`](src/fastapi_fastkit/fastapi_project_template/fastapi-default/README.md-tpl) | Simple FastAPI project with a classic layered layout | Good first choice |
| [`fastapi-empty`](src/fastapi_fastkit/fastapi_project_template/fastapi-empty/README.md-tpl) | Minimal FastAPI template | Base for `minimal` preset |
| [`fastapi-single-module`](src/fastapi_fastkit/fastapi_project_template/fastapi-single-module/README.md-tpl) | Single-file FastAPI app | Base for `single-module` preset |
| [`fastapi-domain-starter`](src/fastapi_fastkit/fastapi_project_template/fastapi-domain-starter/README.md-tpl) | Domain-oriented, pyproject-first starter for medium-sized APIs | Base for `domain-starter` preset |
| [`fastapi-auth-jwt`](src/fastapi_fastkit/fastapi_project_template/fastapi-auth-jwt/README.md-tpl) | JWT authentication with refresh-token rotation, argon2 hashing and scopes | New in v1.4.0 |
| [`fastapi-sqlmodel`](src/fastapi_fastkit/fastapi_project_template/fastapi-sqlmodel/README.md-tpl) | Async SQLModel + Alembic migrations + generic CRUD with pagination | New in v1.4.0 |
| [`fastapi-llm-agent`](src/fastapi_fastkit/fastapi_project_template/fastapi-llm-agent/README.md-tpl) | Streaming Claude chat agent (SSE) with a tool-call loop | New in v1.4.0 |
| [`fastapi-mcp`](src/fastapi_fastkit/fastapi_project_template/fastapi-mcp/README.md-tpl) | FastAPI app exposed as an MCP server | |
| [`fastapi-psql-orm`](src/fastapi_fastkit/fastapi_project_template/fastapi-psql-orm/README.md-tpl) | Item management API with PostgreSQL, SQLModel, Alembic and docker-compose | Requires Docker |
| [`fastapi-custom-response`](src/fastapi_fastkit/fastapi_project_template/fastapi-custom-response/README.md-tpl) | Item management API with a custom response envelope, error handling and pagination | |
| [`fastapi-async-crud`](src/fastapi_fastkit/fastapi_project_template/fastapi-async-crud/README.md-tpl) | Async item management API | **Deprecated** — use `fastapi-sqlmodel` |
| [`fastapi-dockerized`](src/fastapi_fastkit/fastapi_project_template/fastapi-dockerized/README.md-tpl) | Dockerized item management API | **Deprecated** — use `fastapi-default` with the Docker option in `init --interactive` |

Deprecated templates still work but are no longer recommended starting points. See [Which starter should I choose?](https://bnbong.github.io/FastAPI-fastkit/user-guide/choosing-a-starter/) for a decision guide.

### Delete a project
```console
fastkit deleteproject <project_name>
```

## Documentation

For comprehensive guides and detailed usage instructions, visit our documentation:

- 🧭 **[Which starter should I choose?](https://bnbong.github.io/FastAPI-fastkit/user-guide/choosing-a-starter/)** - Beginner decision guide for `startdemo` templates and interactive presets
- 📚 **[User Guide](https://bnbong.github.io/FastAPI-fastkit/user-guide/quick-start/)** - Detailed installation and usage guides
- 🎯 **[Tutorial](https://bnbong.github.io/FastAPI-fastkit/tutorial/getting-started/)** - Step-by-step tutorials for beginners
- 📖 **[CLI Reference](https://bnbong.github.io/FastAPI-fastkit/user-guide/cli-reference/)** - Complete command reference
- 🧱 **[Architecture Preset Matrix](https://bnbong.github.io/FastAPI-fastkit/reference/preset-feature-matrix/)** - Per-preset / per-feature contract for interactive generation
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
