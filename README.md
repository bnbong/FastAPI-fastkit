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

## Installation

Install `FastAPI-fastkit` in a Python 3.12+ environment:

```console
$ pip install fastapi-fastkit
```

To try fastkit without installing anything, use the [web generator](https://bnbong.github.io/FastAPI-fastkit/start/web-generator/) in your browser. [Installation](https://bnbong.github.io/FastAPI-fastkit/start/installation/) covers uv and the other options.

## Quick start

`fastkit init` asks for a project name and a level, creates the project and installs its dependencies. Press Enter at every question to get the `hello` level: one `main.py` with three endpoints and their tests. The run ends with the next steps:

```console
$ fastkit init

⚡ Create a FastAPI project

Project name: shop
...
╭───────────────────────────────── Next steps ─────────────────────────────────╮
│ 1. Go to the project folder.                                                 │
│      cd shop                                                                 │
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

The [Learn track](https://bnbong.github.io/FastAPI-fastkit/learn/generate/) starts from this project and follows it up to the production level.

## Levels

Each level adds structure to the one above it. At every level after `hello` you can choose a database and features (authentication, background tasks, caching, monitoring, migrations, tooling, Docker and more), and fastkit writes their code and tests.

| Level | Description | Template |
|---|---|---|
| `hello` | One main.py: 3 endpoints, in-memory data, tests. | [`fastapi-hello`](src/fastapi_fastkit/fastapi_project_template/fastapi-hello/README.md-tpl) |
| `single-file` | The whole app in one module, with settings and tests. | [`fastapi-single-module`](src/fastapi_fastkit/fastapi_project_template/fastapi-single-module/README.md-tpl) |
| `layered` | Separate layers: routes, CRUD, schemas, core config. | [`fastapi-default`](src/fastapi_fastkit/fastapi_project_template/fastapi-default/README.md-tpl) |
| `domain` | One package per domain: router, service, repository. | [`fastapi-domain-starter`](src/fastapi_fastkit/fastapi_project_template/fastapi-domain-starter/README.md-tpl) |
| `production` | domain plus PostgreSQL, Alembic, JWT, CI and Docker. | [`fastapi-domain-starter`](src/fastapi_fastkit/fastapi_project_template/fastapi-domain-starter/README.md-tpl) |

```console
$ fastkit init --project-name api --level domain --database SQLite --feature authentication=JWT
```

See [Choose a level or an example](https://bnbong.github.io/FastAPI-fastkit/how-to/choose-a-level/) and [Customise features](https://bnbong.github.io/FastAPI-fastkit/how-to/customise-features/).

## Example projects

`fastkit init --template <name>` copies an example project as it is:

| Template | Description |
|---|---|
| [`fastapi-custom-response`](src/fastapi_fastkit/fastapi_project_template/fastapi-custom-response/README.md-tpl) | Async Item Management API with Custom Response System |
| [`fastapi-auth-jwt`](src/fastapi_fastkit/fastapi_project_template/fastapi-auth-jwt/README.md-tpl) | FastAPI JWT Authentication |
| [`fastapi-sqlmodel`](src/fastapi_fastkit/fastapi_project_template/fastapi-sqlmodel/README.md-tpl) | FastAPI SQLModel |
| [`fastapi-mcp`](src/fastapi_fastkit/fastapi_project_template/fastapi-mcp/README.md-tpl) | FastAPI MCP Project |
| [`fastapi-llm-agent`](src/fastapi_fastkit/fastapi_project_template/fastapi-llm-agent/README.md-tpl) | FastAPI LLM Agent |

[Start from an example project](https://bnbong.github.io/FastAPI-fastkit/how-to/example-projects/) describes what each one shows and what it needs.

## Documentation

- [Start](https://bnbong.github.io/FastAPI-fastkit/start/installation/): installation and the web generator
- [Learn](https://bnbong.github.io/FastAPI-fastkit/learn/generate/): learn FastAPI with one project, from `hello` to `production`
- [How-to](https://bnbong.github.io/FastAPI-fastkit/how-to/choose-a-level/): levels, features, config files, example projects, `fastkit doctor`, upgrading from 1.x, troubleshooting
- [Reference](https://bnbong.github.io/FastAPI-fastkit/reference/cli/): every command and option, levels and features, generated projects
- [Contributing](https://bnbong.github.io/FastAPI-fastkit/contributing/development-setup/): development setup, templates, translations
- [Changelog](https://bnbong.github.io/FastAPI-fastkit/changelog/)

## Contributing

Contributions are welcome: templates, bug fixes, documentation, translations and tests.

```console
$ git clone https://github.com/bnbong/FastAPI-fastkit.git
$ cd FastAPI-fastkit
$ make dev-setup
$ make dev-check
```

Read [CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md) and the [security policy](SECURITY.md) before you open a pull request. [Development setup](https://bnbong.github.io/FastAPI-fastkit/contributing/development-setup/) explains the tests and checks.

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
