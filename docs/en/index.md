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

FastAPI-fastkit creates [FastAPI](https://github.com/fastapi/fastapi) projects with working code and tests. Five levels lead from a single `main.py` of three endpoints to a production layout with a database, authentication, CI and Docker, each building on the one before.

The code of every level explains itself: comments link the FastAPI documentation page behind each concept, and every project ends with a list of next steps.

## Where to start {#where-to-start}

- **Try it in your browser**: the [web generator](start/web-generator.md) creates a project without installing anything and gives you a zip file.
- **Install fastkit and create a project**: follow [Installation](start/installation.md), then run `fastkit init`.
- **Learn FastAPI step by step**: the Learn track starts with [Generate your first FastAPI app](learn/generate.md) and follows one project up to production.
- **Look something up**: the [How-to](how-to/choose-a-level.md) pages solve one task each, and the [Reference](reference/cli.md) describes every command, option, level and feature.
- **Upgrade from fastkit 1.x**: [Upgrade from fastkit 1.x](how-to/upgrade-from-1x.md) lists what to change in your commands and scripts. Projects you already have keep working.

## In your browser {#in-your-browser}

The [web generator](start/web-generator.md) works like Spring Initializr:

1. Choose a level, a database and features.
2. Watch the file list change.
3. Download the project as a zip file.

It runs the fastkit generator itself in your browser through [Pyodide](https://pyodide.org/), so nothing you enter is sent anywhere.

The zip holds the same files as the `fastkit init ... --no-venv` command that the page shows next to the form.

![The web generator page with the layered level and SQLite selected: the form, the file list, the matching fastkit init command and the Generate and download button](img/2.0/index-web-generator.png)

After the download, the page lists the next steps for this project and what each selected feature added: its files, its settings and a link to the documentation.

![The web generator after the download: shop.zip downloaded with 52 files, the numbered Next steps from cd shop to fastkit init --level production, and the Selected features section for the SQLite database](img/2.0/web-generator-result.png)

## In your terminal {#in-your-terminal}

`fastkit init` goes through these steps:

1. It asks for a project name and a level.
2. It shows a summary.
3. It creates the project.
4. It installs the project's dependencies.

Type a project name and press Enter at every other question to get the `hello` level.

The run ends with a Next steps panel, and the project's `README.md` lists the steps for a fresh checkout.

![Terminal running fastkit init: the project name shop, the Levels table, the Project summary and the Next steps panel](img/2.0/generate-init-dialogue.svg)

In scripts and CI, pass every choice as an option and nothing is asked:

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT -y
```

In the project:

- `fastkit runserver` starts the app.
- `fastkit addroute` adds a resource with its routes, schemas, data layer and tests (at any level except `hello`).
- `fastkit doctor` checks the project for known problems.

fastkit needs Python 3.12 or later and works with uv, pip, pdm and Poetry.

## Levels {#levels}

Each level adds structure to the one above it. fastkit does not convert a project to another level. The Learn track shows how to move your code to the next one.

At every level after `hello` you can choose a database and features such as:

- authentication
- background tasks
- caching
- migrations
- developer tooling
- Docker

See [Customise features](how-to/customise-features.md).

<!-- fastkit:generated levels -->

| Level | Description | Template | Database question | Read first |
| --- | --- | --- | --- | --- |
| `hello` | One main.py: 3 endpoints, in-memory data, tests. | `fastapi-hello` | No | Read `main.py` from top to bottom: each comment links the FastAPI tutorial page that explains it. |
| `single-file` | The whole app in one module, with settings and tests. | `fastapi-single-module` (preset `single-module`) | Yes (default: None) | Read `src/main.py`: the settings, the app and its routes in one module. |
| `layered` | Separate layers: routes, CRUD, schemas, core config. | `fastapi-default` (preset `classic-layered`) | Yes (default: None) | Read `src/main.py`, then `src/api/routes/items.py`, `src/crud/items.py` and `src/schemas/items.py`. |
| `domain` | One package per domain: router, service, repository. | `fastapi-domain-starter` (preset `domain-starter`) | Yes (default: None) | Read `src/app/main.py`, then `src/app/domains/items/`: `router.py`, `service.py` and `repository.py`. |
| `production` | domain plus PostgreSQL, Alembic, JWT, CI and Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Yes (default: PostgreSQL) | Read `src/app/main.py`, then `src/app/domains/items/`; README.md describes each selected feature. |

<!-- /fastkit:generated -->

## Learn FastAPI with one project {#learn-fastapi}

At every level, each FastAPI concept is explained where it first appears in the generated code, in a short comment that ends with the link to the official tutorial page.

The Learn track follows one project, `shop`, from the `hello` level to `production`:

1. [Generate your first FastAPI app](learn/generate.md)
2. [Understand the code](learn/understand.md)
3. [Extend the app](learn/extend.md)
4. [Test the app](learn/test.md)
5. [Move to a domain layout and a database](learn/migrate.md)
6. [Deploy to production](learn/deploy.md)

## Example projects {#example-projects}

`fastkit init --template <name>` copies a complete example project instead of a level. [Start from an example project](how-to/example-projects.md) describes each one.

<!-- fastkit:generated examples -->

| Template | Description | Read first |
| --- | --- | --- |
| `fastapi-custom-response` | Async Item Management API with Custom Response System | Read `src/main.py`, then `src/helper/responses.py` and `src/api/routes/items.py` to see the response envelope. |
| `fastapi-auth-jwt` | FastAPI JWT Authentication | Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI SQLModel | Read `src/app/main.py`, then `src/app/domains/items/` and `src/app/db/session.py`; the README explains how to switch to PostgreSQL or MySQL. |
| `fastapi-mcp` | FastAPI MCP Project | Read `src/main.py`, then `src/mcp_server/router.py` and `src/auth/`. |
| `fastapi-llm-agent` | FastAPI LLM Agent | Read `src/app/main.py`, then `src/app/api/chat.py` and `src/app/llm/agent.py`. |
| `fastapi-report-worker` | FastAPI report worker with SQLite | Read `src/main.py`, then `src/worker.py`. |

<!-- /fastkit:generated -->

## Documentation map {#documentation-map}

- [How-to](how-to/choose-a-level.md): task pages, such as choosing a level, customising features, scripting `fastkit init`, checking a project and upgrading from fastkit 1.x.
- [Reference](reference/cli.md): every command and option, the levels and features, and what a generated project contains.
- [Contributing](contributing/development-setup.md): set up the repository, write a template and translate the docs.
- The documentation is available in English, 한국어, 日本語, 中文, Español, Français and Deutsch: use the language menu at the top of the page.

## Significance of FastAPI-fastkit

FastAPI-fastkit aims to provide a fast and easy-to-use starter kit for new users of Python and FastAPI.

This idea was initiated with the aim of helping FastAPI newcomers learn from the beginning, which aligns with the production significance of the FastAPI-cli package added with the [FastAPI 0.111.0 version update](https://github.com/fastapi/fastapi/releases/tag/0.111.0).

As someone who has been using and loving FastAPI for a long time, I wanted to develop a project that could help fulfill [the wonderful motivation](https://github.com/fastapi/fastapi/pull/11522#issuecomment-2264639417) that FastAPI developer [tiangolo](https://github.com/tiangolo) has expressed.

FastAPI-fastkit bridges the gap between getting started and building production-ready applications by providing:

- **Immediate productivity** for newcomers who might be overwhelmed by setup complexity
- **Best practices** built into every template, helping users learn proper FastAPI patterns
- **Scalable foundations** that grow with users as they advance from beginners to experts
- **Community-driven templates** that reflect real-world FastAPI usage patterns

## License

This project is licensed under the MIT License - see the [LICENSE](https://github.com/bnbong/FastAPI-fastkit/blob/main/LICENSE) file for details.
