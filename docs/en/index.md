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

FastAPI-fastkit creates [FastAPI](https://github.com/fastapi/fastapi) projects, from a single `main.py` to a production layout with a database, authentication, tests and Docker. The same `fastkit` command then runs the project, adds routes to it and checks it for known problems.

## Start here

- **Install fastkit**: follow [Installation](start/installation.md), then run `fastkit init`.
- **Try it without installing**: the [web generator](start/web-generator.md) creates a project in your browser and gives you a zip file.
- **New to FastAPI**: the Learn track starts with [Generate your first FastAPI app](learn/generate.md) and follows one project from a single file to production.

![The web generator page with the layered level and SQLite selected: the form, the file list, the matching fastkit init command and the Generate and download button](img/2.0/index-web-generator.png)

## Levels

`fastkit init` asks for a level. Each level adds structure to the one above it, and `hello` is the default.

<!-- fastkit:generated levels -->

| Level | Description | Template | Database question | Read first |
| --- | --- | --- | --- | --- |
| `hello` | One main.py: 3 endpoints, in-memory data, tests. | `fastapi-hello` | No | Read `main.py` from top to bottom: each comment links the FastAPI tutorial page that explains it. |
| `single-file` | The whole app in one module, with settings and tests. | `fastapi-single-module` (preset `single-module`) | Yes (default: None) | Read `src/main.py`: the settings, the app and its routes in one module. |
| `layered` | Separate layers: routes, CRUD, schemas, core config. | `fastapi-default` (preset `classic-layered`) | Yes (default: None) | Read `src/main.py`, then `src/api/routes/items.py`, `src/crud/items.py` and `src/schemas/items.py`. |
| `domain` | One package per domain: router, service, repository. | `fastapi-domain-starter` (preset `domain-starter`) | Yes (default: None) | Read `src/app/main.py`, then `src/app/domains/items/`: `router.py`, `service.py` and `repository.py`. |
| `production` | domain plus PostgreSQL, Alembic, JWT, CI and Docker. | `fastapi-domain-starter` (preset `domain-starter`) | Yes (default: PostgreSQL) | Read `src/app/main.py`, then `src/app/domains/items/`; README.md describes each selected feature. |

<!-- /fastkit:generated -->

## Example projects

`fastkit init --template <name>` copies a complete example project instead of a level. [Start from an example project](how-to/example-projects.md) describes each one.

<!-- fastkit:generated examples -->

| Template | Description | Read first |
| --- | --- | --- |
| `fastapi-custom-response` | Async Item Management API with Custom Response System | Read `src/main.py`, then `src/helper/responses.py` and `src/api/routes/items.py` to see the response envelope. |
| `fastapi-auth-jwt` | FastAPI JWT Authentication | Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`. |
| `fastapi-sqlmodel` | FastAPI SQLModel | Read `src/app/main.py`, then `src/app/domains/items/` and `src/app/db/session.py`; the README explains how to switch to PostgreSQL or MySQL. |
| `fastapi-mcp` | FastAPI MCP Project | Read `src/main.py`, then `src/mcp_server/router.py` and `src/auth/`. |
| `fastapi-llm-agent` | FastAPI LLM Agent | Read `src/app/main.py`, then `src/app/api/chat.py` and `src/app/llm/agent.py`. |

<!-- /fastkit:generated -->

## Documentation map

- [How-to](how-to/choose-a-level.md): task pages, such as choosing a level, customising features, scripting `fastkit init`, checking a project and upgrading from fastkit 1.x.
- [Reference](reference/cli.md): every command and option, the levels and features, and what a generated project contains.
- [Contributing](contributing/development-setup.md): set up the repository, write a template and translate the docs.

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
