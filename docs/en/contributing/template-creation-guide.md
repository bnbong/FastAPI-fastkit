# Template guide

This page shows:

- how a bundled template is laid out;
- how it is registered in the catalog;
- the conventions every template follows;
- the checks that run on it.

Set up the repository first with [Development setup](development-setup.md).

## Template layout

Each template is a folder under `src/fastapi_fastkit/fastapi_project_template/`, named after the template id (`fastapi-<purpose>`, for example `fastapi-auth-jwt`).

`modules/` in the same folder is not a template: it holds the files that `fastkit addroute` writes.

Files that end in `-tpl` lose the suffix when fastkit copies the template: `src/main.py-tpl` becomes `src/main.py`, `.env.example-tpl` becomes `.env.example`.

Every Python file must end in `.py-tpl`; inspection fails on a plain `.py` file.

Generation replaces four placeholders in the copied files:

- `<project_name>`;
- `<author>`;
- `<author_email>`;
- `<description>`.

A template needs at least:

- `README.md-tpl` and a `main.py-tpl` that creates the `FastAPI` application, at the template root, in `src/` or in `src/app/`.
- `pyproject.toml-tpl` with `fastapi` in `[project].dependencies`.
- A `tests/` folder with at least one `test_*.py-tpl` module.

Most templates also ship these files; copy them from `fastapi-default` and adapt them:

```text
fastapi-default/
├── .env.example-tpl
├── .gitattributes-tpl
├── .gitignore-tpl
├── README.md-tpl
├── pyproject.toml-tpl
├── requirements-dev.txt-tpl
├── requirements.txt-tpl
├── scripts/
├── src/
│   ├── api/
│   ├── core/
│   ├── crud/
│   ├── main.py-tpl
│   ├── mocks/
│   └── schemas/
└── tests/
```

`template-config.yml-tpl` is optional and only read by inspection. For example, `requires_docker: true` runs the template's tests in its Docker Compose stack, and `app_module` names the application for the smoke test. It is never copied into a generated project.

## Register the template in the catalog

Add a `[[templates]]` entry to `src/fastapi_fastkit/catalog/catalog.toml`. The order of the entries is the order of `fastkit list-templates`.

```toml title="src/fastapi_fastkit/catalog/catalog.toml"
[[templates]]
id = "fastapi-auth-jwt"
kind = "example"
description = "FastAPI JWT Authentication"
read_first = "Read `src/app/main.py`, then `src/app/domains/auth/` and `src/app/core/security.py`."
addroute = false
```

| Key | Meaning |
| --- | --- |
| `id` | The folder name. The entries and the folders must be the same set. |
| `kind` | `level` (reached through a level), `example` (reached with `fastkit init --template`) or `internal` (bundled but not offered). A new example project uses `example`. |
| `description` | The first heading of `README.md-tpl` without the `# `. |
| `read_first` | The "read first" step of the Next steps list; required for `level` and `example`. Every path in backticks must exist in the template. |
| `extend` | Optional text for the "extend" step. |
| `concepts` | Ids of the `[[concepts]]` entries whose comments the template carries; leave it out when there are none. |
| `addroute` | `false` when the Next steps list must not suggest `fastkit addroute`; the default is `true`. |

The catalog loader rejects unknown keys and unknown concept ids. `tests/test_catalog/test_agreement.py` fails when an entry and its folder or README heading disagree.

Add the translated `description`, `read_first` and `extend` to each `src/fastapi_fastkit/catalog/i18n/<lang>.toml` overlay as well; the overlay tests fail until every language has them (see the [Translation guide](translation-guide.md#catalog-overlays)).

## Conventions

### HTTP API

Templates with business routes follow the API described in [Generated projects](../reference/generated-projects.md#http-api):

- routes under `settings.API_V1_PREFIX`;
- `GET /health` at the root returning `{"status": "ok"}`;
- lists with `limit` and `offset` returning `Page[XRead]`;
- 201 with `Location`;
- 204 on delete;
- `PUT` replacing and `PATCH` updating;
- 404 `{"detail": "<Resource> not found"}`;
- the schema names `XCreate`, `XUpdate`, `XRead`.

A router carries only its resource prefix (`APIRouter(prefix="/items", tags=["items"])`).

`core/pagination.py-tpl` and `core/responses.py-tpl`, where a template ships them, must be identical to the files in `fastapi_project_template/modules/core/`; a repository test compares every copy.

### Settings and secrets

- One settings module built on pydantic-settings reads the environment and `.env`. Copy the `SECRET_KEY` checks and the list of public example keys from `fastapi-default/src/core/config.py-tpl`: with `ENVIRONMENT=staging` or `production` the application refuses a missing, public or short (under 32 bytes) `SECRET_KEY`.
- Ship `.env.example-tpl` with placeholder values, never a `.env-tpl`. fastkit creates `.env` from it with a unique `SECRET_KEY`.
- `.gitignore-tpl` ignores `.env` and `.env.*` and re-includes `!.env.example`.
- `.gitattributes-tpl` pins LF for shell scripts, Docker files, `Makefile` and env files.
- CORS origins come only from `BACKEND_CORS_ORIGINS`, and `*` turns credentials off.

### Dependencies and tools

- Target Python 3.12 everywhere: `requires-python = ">=3.12"`, black `target-version = ["py312"]`, mypy `python_version = "3.12"`, and `python:3.12-slim` for a Docker base image. Inspection checks the first three.
- Runtime packages go in `[project].dependencies` and `requirements.txt-tpl`; test and lint tools go in the `dev` dependency group and in `requirements-dev.txt-tpl`, which starts with `-r requirements.txt`. A `Dockerfile-tpl` installs `requirements.txt` only. Inspection fails when a package of `[project].dependencies` is missing from `requirements.txt-tpl`.
- Never list `FastAPI-fastkit` as a dependency of the generated project.
- Keep the `[tool.fastapi-fastkit]` table with `managed = true` and the `[FastAPI-fastkit templated]` prefix in `description`; fastkit fills in the rest of the block at generation.
- Put every tool setting in `pyproject.toml-tpl` (`[tool.pytest.ini_options]`, `[tool.coverage.*]`, `[tool.black]`, `[tool.isort]`, `[tool.mypy]`, `[tool.ruff]`); no template ships a `setup.cfg-tpl` or `pytest.ini-tpl`.
- Every template except `fastapi-hello` ships the same `[tool.ruff]` block that `fastkit init --feature tooling=ruff` writes, and generated projects must pass black, isort, `ruff check` and `ruff format --check`.
- The level templates after `fastapi-hello` also list pytest-cov, black, isort, mypy and ruff in their `dev` group and carry the coverage settings, so `pytest --cov` works in every project made from them.

### Comment lines and README marker

- `main.py-tpl`, and the module that collects the resource routers, keep the `# fastkit:imports` and `# fastkit:routes` comment lines: `fastkit init` and `fastkit addroute` insert code there.
- `README.md-tpl` has exactly one `<!-- fastkit:next-steps -->` line, after the introduction and before the next `##` heading, with a blank line on each side. Generation replaces it with the Next steps list.

### Concept comments

A concept comment explains a FastAPI construct where it first appears in the template, in two lines directly above the code:

```python title="fastapi-default/src/main.py-tpl"
# `app` is the FastAPI application that uvicorn serves: `uvicorn src.main:app`.
# https://fastapi.tiangolo.com/tutorial/first-steps/
app = FastAPI(
```

- The first line is one sentence and does not name fastkit; the second line is the URL alone, and it must be the URL of a `[[concepts]]` entry in the catalog. Both lines fit in 88 columns.
- A template links each concept at most once. The ids of a `level` template's comments must equal its catalog `concepts` list; an `example` template's comments must be in its list.
- The block sits right above code: not inside an import block and not between a decorator and its function.
- The files under `modules/` carry no concept comments.

`tests/test_templates/test_concept_comments.py` checks every rule in this section.

## Checks {#checks}

### Inspect a template locally

`scripts/inspect-templates.py` creates a real project from the template (without a virtual environment), runs a series of checks against it and stops at the first failure:

| Step | What it checks |
| --- | --- |
| File structure | `tests/`, `README.md-tpl` and `pyproject.toml-tpl` exist. |
| File extensions | No `.py` file without `-tpl`. |
| Test suite presence | At least one `test_*.py-tpl` under `tests/`. |
| Junk files | No `.DS_Store`, `__pycache__`, `.venv`, `.pyc` and the like. |
| Dependencies | `fastapi` is declared. |
| Configuration consistency | The Python 3.12 pins, no package of `[project].dependencies` missing from `requirements.txt-tpl`, no `FastAPI-fastkit` dependency. |
| FastAPI implementation | The generated project has a `main.py` at the root, in `src/` or in `src/app/`, and it creates a `FastAPI(...)` application. |
| Placeholder substitution | No `<placeholder>` is left in the generated project. |
| Compile check | Every Python file compiles. |
| Template tests | Creates a virtual environment, installs the dependencies and runs `scripts/test.sh`, or `pytest tests/ -v` when there is no such script. |
| Type check | `mypy .` in the generated project, tests included, with the template's mypy settings (only with `--mypy`). |
| Smoke test | Starts the application with uvicorn; `/docs` must answer 200 and `/health`, when it exists, 200. |
| Dependency freshness | Warns about pinned versions behind the latest PyPI release (skipped with `--offline`). |

```console
$ python scripts/inspect-templates.py --help
usage: inspect-templates.py [-h] [--templates TEMPLATES] [--output OUTPUT]
                            [--verbose] [--offline] [--no-smoke] [--mypy]

Inspect FastAPI templates locally

options:
  -h, --help            show this help message and exit
  --templates TEMPLATES
                        Specific templates to inspect (comma-separated, leave
                        empty for all)
  --output OUTPUT       Output JSON file for results
  --verbose             Enable verbose output
  --offline             Skip every network lookup (dependency freshness
                        reporting)
  --no-smoke            Skip booting the generated project with uvicorn
  --mypy                Type check the generated project with mypy (slow)
```

The template tests need uv on `PATH`. Without `--output`, the results go to `template_inspection_results.json`.

A run on one template:

```console
$ python scripts/inspect-templates.py --templates fastapi-hello --offline --output results.json
📋 Found 1 templates to inspect: fastapi-hello
============================================================
🔍 Inspecting template: fastapi-hello
...
✅ fastapi-hello: PASSED
----------------------------------------
============================================================
📊 INSPECTION SUMMARY
   Total templates: 1
   ✅ Passed: 1
   ❌ Failed: 0
🎉 All templates passed inspection!
📄 Results saved to: results.json
```

With `make`:

- `make inspect-templates` inspects every template.
- `make inspect-templates-verbose` adds `--verbose`.
- `make inspect-template TEMPLATES="fastapi-default,fastapi-hello"` inspects the ones you name.

While you iterate, `--offline --no-smoke` skips the network and the slowest step.

!!! note "--mypy is stricter than the projects' own checks"
    `--mypy` is stricter than what the generated projects themselves run: their `scripts/lint.sh` checks `mypy src` only, while `--mypy` also type-checks the tests. `fastapi-domain-starter` passes every other step but fails `--mypy`, because its tests have no type annotations.

### Repository tests

`pytest` covers the templates as well. The tests in `tests/test_templates/`:

- create a project from every template;
- run the linters on generated projects;
- compare the requirements files with `pyproject.toml-tpl`;
- check the concept comments and the README marker.

A new template folder is picked up by most of these tests on its own; `tests/test_templates/test_template_requirements_split.py` lists every template by name, so add yours there.

### In CI

- The Template PR Inspection workflow runs `scripts/inspect-changed-templates.py --offline` on every pull request that changes a file under `src/fastapi_fastkit/fastapi_project_template/`, and comments the result on the pull request.
- The Weekly Template Inspection workflow inspects every template on Wednesdays at 00:00 UTC, with the dependency freshness check, and opens an issue when a template fails. It can also be started by hand for chosen templates.
