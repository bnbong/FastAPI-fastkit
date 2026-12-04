<p align="center">
    <img align="top" width="70%" src="https://raw.githubusercontent.com/bnbong/FastAPI-fastkit/main/.github/fastkit_general_logo.png" alt="FastAPI-fastkit"/>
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
    <img src="https://codecov.io/gh/bnbong/FastAPI-fastkit/graph/badge.svg?token=WS0B6WWD8K" alt="Code coverage"/>
</a>
<a href="https://pepy.tech/project/fastapi-fastkit">
    <img src="https://static.pepy.tech/personalized-badge/fastapi-fastkit?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads" alt="PyPI Downloads">
</a>
</p>

---

FastAPI-fastkit creates [FastAPI](https://github.com/fastapi/fastapi) projects with working code and tests. Five levels lead from a single `main.py` of three endpoints to a production layout with a database, authentication, CI and Docker, each building on the one before. The code of every level explains itself: comments link the FastAPI documentation page behind each concept, and every project ends with a list of next steps.

**Documentation:** <https://bnbong.github.io/FastAPI-fastkit/> (English, 한국어, 日本語, 中文, Español, Français, Deutsch)

## Try it in your browser

The [web generator](https://bnbong.github.io/FastAPI-fastkit/start/web-generator/) works like Spring Initializr: choose a level, a database and features, watch the file list change, and download the project as a zip file. It runs the fastkit generator itself in your browser through [Pyodide](https://pyodide.org/), so nothing you enter is sent anywhere. The zip holds the same files as the `fastkit init ... --no-venv` command that the page shows next to the form.

![The web generator with the domain level, SQLite and JWT authentication chosen: the customise form on the left; on the right the file list of 52 files with the auth package open, the matching fastkit init command and the Generate and download button](https://raw.githubusercontent.com/bnbong/FastAPI-fastkit/main/docs/img/2.0/web-generator-customise.png)

After the download, the page lists the next steps for this project and what each selected feature added: its files, its settings and a link to the documentation.

![The web generator after the download: shop.zip downloaded with 52 files, the numbered Next steps from cd shop to fastkit init --level production, and the Selected features section for the SQLite database](https://raw.githubusercontent.com/bnbong/FastAPI-fastkit/main/docs/img/2.0/web-generator-result.png)

You still need Python on your machine to run the project. [Web generator](https://bnbong.github.io/FastAPI-fastkit/start/web-generator/) in the documentation describes every choice on the page.

## Install

fastkit needs Python 3.12 or later. Install it with pip into a virtual environment, or with uv as a tool of its own:

```console
$ pip install fastapi-fastkit
$ uv tool install fastapi-fastkit
```

When uv is installed, fastkit uses it for the projects it creates; otherwise it uses pip. pdm and Poetry are also supported. [Installation](https://bnbong.github.io/FastAPI-fastkit/start/installation/) covers each option.

## Create a project

`fastkit init` asks for a project name and a level, shows a summary, creates the project and installs its dependencies. Type a project name and press Enter at every other question to get the `hello` level: one `main.py` with three endpoints and a test for each. The run ends with a Next steps panel, and the project's `README.md` lists the steps for a fresh checkout.

![Terminal running fastkit init: the project name shop, the Levels table, the Project summary and the Next steps panel](https://raw.githubusercontent.com/bnbong/FastAPI-fastkit/main/docs/img/2.0/generate-init-dialogue.svg)

In scripts and CI, pass every choice as an option and nothing is asked:

```console
$ fastkit init --project-name shop --level domain --database SQLite --feature authentication=JWT -y
```

In the project folder, `fastkit runserver` starts the app, and FastAPI's interactive documentation opens at <http://127.0.0.1:8000/docs>. For the `hello` project from the guided run above:

![Swagger UI at /docs of the shop app listing GET /, POST /items and GET /items/{item_id}, with the Schemas section below](https://raw.githubusercontent.com/bnbong/FastAPI-fastkit/main/docs/img/2.0/generate-swagger-ui.png)

## Learn FastAPI from the generated code

At every level, each FastAPI concept is explained where it first appears in the project, in a comment of at most two lines that ends with the link to the official tutorial page. The start of `main.py` at the `hello` level:

```python
# `app` is the application object that uvicorn serves.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(title="shop")


# An argument typed with a pydantic model (`item: Item`) is the validated JSON body.
# https://fastapi.tiangolo.com/tutorial/body/
class Item(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    price: float = Field(gt=0)
    description: str | None = None
```

The [Learn track](https://bnbong.github.io/FastAPI-fastkit/learn/generate/) follows one project, `shop`, through six pages: generate it, understand the code, extend it with routers and dependencies, test it, move it to a domain layout with a SQL database, and deploy it at the production level with Docker.

## Levels

Each level adds structure to the one above it. fastkit does not convert a project to another level; the Learn track shows how to move your code to the next one:

| Level | What you get |
|---|---|
| `hello` | One `main.py`: three endpoints, data in memory, tests. |
| `single-file` | The whole app in one module, with settings and tests. |
| `layered` | Separate layers: routes, CRUD, schemas, core config. |
| `domain` | One package per domain: router, service, repository. |
| `production` | `domain` plus PostgreSQL, Alembic migrations, JWT authentication, coverage, structured logging, ruff, GitHub Actions, Docker and Docker Compose. |

At every level after `hello` you can choose a database (PostgreSQL, MySQL or SQLite through async SQLAlchemy, MongoDB or Redis) and features: authentication, background tasks, caching, monitoring, rate limiting, WebSocket, migrations, logging, developer tooling and container deployment. fastkit writes the code and configuration for each choice, with tests where they apply, and the generated README gets one section per selected feature. [Choose a level or an example](https://bnbong.github.io/FastAPI-fastkit/how-to/choose-a-level/) compares the levels, and [Levels and features](https://bnbong.github.io/FastAPI-fastkit/reference/levels-and-features/) lists every option with its packages.

## Example projects

`fastkit init --template <name>` copies a complete example project as it is:

| Template | Shows |
|---|---|
| `fastapi-custom-response` | One response envelope for every answer, errors included |
| `fastapi-auth-jwt` | Accounts with access and refresh tokens |
| `fastapi-sqlmodel` | SQLModel and Alembic, with SQLite, PostgreSQL or MySQL |
| `fastapi-mcp` | Your API exposed to AI clients as MCP tools |
| `fastapi-llm-agent` | A streamed Claude chat reply with a tool-call loop |

[Start from an example project](https://bnbong.github.io/FastAPI-fastkit/how-to/example-projects/) describes what each one needs.

## Keep working on the project

- `fastkit addroute orders` adds a resource to a generated project at any level except `hello`: its routes, schemas, data layer and tests, in the project's own layout, with the router registered. `--diff` previews the change.
- `fastkit runserver` starts the development server.
- `fastkit doctor` checks a project for problems that newer templates fix, such as a committed `.env`, an example secret still in use or shell scripts with CRLF line endings, and `fastkit doctor --fix` repairs the safe ones. [Check and fix a project](https://bnbong.github.io/FastAPI-fastkit/how-to/doctor/) explains the checks.

[CLI reference](https://bnbong.github.io/FastAPI-fastkit/reference/cli/) describes every command and option.

## Upgrading from fastkit 1.x

Projects you already have keep working. `fastkit startdemo` is now `fastkit init --template` (the old command still works), the stack question is gone, and the templates `fastapi-async-crud`, `fastapi-dockerized`, `fastapi-psql-orm` and `fastapi-empty` were removed. [Upgrade from fastkit 1.x](https://bnbong.github.io/FastAPI-fastkit/how-to/upgrade-from-1x/) lists what to change in your commands and scripts.

## Contributing

Contributions are welcome: templates, bug fixes, documentation, translations and tests.

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ make dev-setup
$ make dev-check
```

Read [CONTRIBUTING.md](https://github.com/bnbong/FastAPI-fastkit/blob/main/CONTRIBUTING.md), the [Code of Conduct](https://github.com/bnbong/FastAPI-fastkit/blob/main/CODE_OF_CONDUCT.md) and the [security policy](https://github.com/bnbong/FastAPI-fastkit/blob/main/SECURITY.md) before you open a pull request. [Development setup](https://bnbong.github.io/FastAPI-fastkit/contributing/development-setup/) explains the tests and checks.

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
