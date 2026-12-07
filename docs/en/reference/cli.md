# CLI reference

This page lists every `fastkit` command with its options. The help texts in the blocks below are the output of `fastkit <command> --help`, so they always match the installed version.

For a guided walk through the commands, start with the [Learn](../learn/generate.md) track.

## Global options

Global options go before the command name, for example `fastkit --debug init`.

- `--version` prints the installed version (`fastapi-fastkit, version 2.0.0`) and exits.
- `--debug` shows what fastkit does step by step. It prints:

    - a warning;
    - the command line it was called with;
    - `DEBUG` and `INFO` lines such as each template file it copies (`DEBUG    Copied ... to ...`) and each change it makes to the copied files (`INFO     Injected metadata into pyproject.toml`);
    - the progress messages a normal run leaves out.

    It also writes everything it prints to `logs/fastkit.log` inside the installed `fastapi_fastkit` package (for example `.venv/lib/python3.12/site-packages/fastapi_fastkit/logs/fastkit.log`). When that folder is not writable, fastkit uses `~/.fastapi-fastkit/logs/` and then the system temporary directory.

    `--no-debug` is the default.

<!-- fastkit:generated cli -->

```text
Usage: fastkit [OPTIONS] COMMAND [ARGS]...

  Create FastAPI projects from templates, then run, extend and check them.

Options:
  --debug / --no-debug  Show every internal step and diagnostic, and keep a copy
                        of the session in fastkit's log file. Put it before the
                        command: fastkit --debug init.
  --version             Show the version and exit.
  --help                Show this message and exit.

Commands:
  addroute        Add a new route to the FastAPI project.
  deleteproject   Delete a FastAPI project.
  doctor          Check a generated project for known problems and fix the...
  echo            About FastAPI-fastkit
  init            Create a FastAPI project.
  list-features   Display the list of available features and packages in...
  list-templates  Display the list of available templates.
  runserver       Run the FastAPI server for the current project.
  startdemo       Alias of 'fastkit init --template', kept for scripts...

  Start here:
    fastkit init                 create a project (guided)
    cd <project>
    fastkit runserver            run it at http://127.0.0.1:8000
    fastkit addroute users       add a route
    fastkit doctor               check it for known problems
```

<!-- /fastkit:generated -->

## fastkit init

Creates a project from a level, a bundled template (`--template`) or a saved configuration (`--config`).

It refuses a project name that is also the name of one of the project's dependencies, such as `sqlmodel` with `--template fastapi-sqlmodel`, because the package manager would then not install that package.

[Choose a level](../how-to/choose-a-level.md) and [Customise features](../how-to/customise-features.md) show the options in use.

<!-- fastkit:generated cli init -->

```text
Usage: fastkit init [OPTIONS]

  Create a FastAPI project.

  Asks for a project name and a level, then creates the project. Levels go from
  one main.py (hello) to a production layout (domain packages with PostgreSQL,
  Alembic, JWT, CI and Docker); production and the levels in between can be
  customised.

  --template copies a bundled template as it is (fastkit list-templates).
  --config replays a configuration saved with --save-config.

  Without a terminal nothing is asked: pass --project-name; everything else has
  a default. Exit status: 0 created, previewed or cancelled, 1 refused or
  failed, 2 invalid options.

  Examples:
    fastkit init
    fastkit init --level production --project-name shop
    fastkit init --template fastapi-sqlmodel --project-name notes
    fastkit init --project-name api --level domain --database SQLite \
        --feature authentication=JWT --no-venv -y

Options:
  --project-name, --name TEXT     Project name, also the folder name. Asked when
                                  missing and a terminal is available.
  --level [hello|single-file|layered|domain|production]
                                  Project level, from one main.py (hello) to a
                                  production layout (default: hello).
  --database [PostgreSQL|MySQL|MongoDB|Redis|SQLite|None]
                                  Database for the levels after hello (default:
                                  None; production: PostgreSQL).
  --feature AXIS=VALUE            Feature selection, repeatable:
                                  authentication=JWT, tooling=ruff,pre-commit.
                                  'fastkit list-features' shows the values.
                                  Levels after hello only.
  --extra-package TEXT            Additional package for the dependencies,
                                  repeatable. Levels after hello only.
  --template TEXT                 Copy a bundled template as it is instead of
                                  choosing a level (see 'fastkit list-
                                  templates').
  --config PATH                   Create the project from a saved configuration
                                  file (.json / .toml, .yaml with PyYAML),
                                  without prompts.
  --save-config PATH              Write this project's configuration to PATH for
                                  reuse with --config (skipped with --dry-run).
  --author TEXT                   Author name (default: git config user.name).
  --author-email TEXT             Author email (default: git config user.email).
  --description TEXT              Project description.
  --package-manager [pip|uv|pdm|poetry]
                                  Package manager (default: uv when installed,
                                  else pip).
  --in-place                      Write the project into the current directory
                                  instead of a new folder.
  --dry-run                       Show the files and packages that would be
                                  created, without writing anything.
  --no-venv                       Skip virtual environment creation (implies no
                                  dependency installation).
  --no-install                    Skip dependency installation.
  -y, --yes                       Use the defaults for every question that has
                                  one and create the project without asking;
                                  with --in-place, also allow overwriting files.
  --help                          Show this message and exit.
```

<!-- /fastkit:generated -->

`--dry-run` shows the summary, the files and the packages, and writes nothing:

```console
$ fastkit init --level layered --name shop --dry-run -y
                                Project summary
┏━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting         ┃ Value                                                      ┃
┡━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Project name    │ shop                                                       │
│ Level           │ layered: Separate layers: routes, CRUD, schemas, core      │
│                 │ config.                                                    │
│ Template        │ fastapi-default                                            │
│ Database        │ None                                                       │
│ Features        │ None added: the template's own code and tests              │
│ Author          │ (not set)                                                  │
│ Package manager │ uv                                                         │
│ Environment     │ .venv with dependencies installed                          │
└─────────────────┴────────────────────────────────────────────────────────────┘

Files that would be created:
├── .env
├── .env.example
├── .gitattributes
├── .gitignore
├── README.md
├── pyproject.toml
├── requirements-dev.txt
├── requirements.txt
├── scripts/
...
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── test_config.py
    ├── test_item_store.py
    ├── test_items.py
    └── test_main.py

Packages that would be installed (via uv):
Packages
├── black>=26.10.1
├── fastapi>=0.141.1
├── httpx>=0.28.1
├── isort>=9.0.1
├── mypy>=2.3.1
├── opentelemetry-api>=1.44.0,<1.46
├── pydantic-settings>=2.15.0
├── pydantic>=2.13.5
├── pytest-cov>=7.1.0
├── pytest>=9.1.1
├── python-dotenv>=1.2.3
├── ruff>=0.17.6
└── uvicorn[standard]>=0.52.4
╭───────────────────── Info ──────────────────────╮
│ ℹ Dry run complete — no files were written.     │
╰─────────────────────────────────────────────────╯
```

## fastkit addroute

Adds a resource (routes, schemas, data layer and tests) to a project and registers its router. In a `single-file` project it also creates the `src/api`, `src/crud`, `src/schemas` and `src/core` packages the routes need.

It refuses a `hello` project and tells you to add the endpoint to `main.py` by hand.

[Extend the app](../learn/extend.md) walks through it.

<!-- fastkit:generated cli addroute -->

```text
Usage: fastkit addroute [OPTIONS] ROUTE_NAME [PROJECT_DIR]

  Add a new route to the FastAPI project.

  ROUTE_NAME is lower-case ASCII (letters, digits, underscores, starting with a
  letter); it names the modules and the URL segment. A route whose files already
  exist, or one named like an existing module of the project, is refused.

  Examples:
      fastkit addroute orders .            # Add 'orders' to the current directory
      fastkit addroute orders my_project   # Add 'orders' to 'my_project' in workspace
      fastkit addroute orders . --diff     # Preview the change without writing

  Exits with status 1 when it refuses to run (missing project directory, not a
  fastkit project, invalid route name or --entity, existing route) or planning
  or writing the route fails; a failed write is rolled back. Declining the
  confirmation prompt and a preview (--dry-run / --diff) exit with status 0.

Options:
  --layout [classic-layer|domain]
                                  Route layout. Defaults to domain for domain-
                                  starter projects and projects with a domains/
                                  package, otherwise classic-layer.
  --entity TEXT                   Singular PascalCase class name for the
                                  resource (e.g. Order). Derived from ROUTE_NAME
                                  when omitted.
  --dry-run                       List the files that would be created or
                                  modified; write nothing.
  --diff                          Like --dry-run, and also print a unified diff
                                  of each modified file and the content of each
                                  new file.
  --help                          Show this message and exit.
```

<!-- /fastkit:generated -->

`--diff` lists the files, then prints the change to each modified file and the content of each new file. In a `layered` project:

```console
$ fastkit addroute users . --diff
...
Files to create (4):
  + src/api/routes/users.py
  + src/crud/users.py
  + src/schemas/users.py
  + tests/test_users.py
Files to modify (2):
  ~ src/api/deps.py
  ~ src/api/api.py

--- a/src/api/deps.py
+++ b/src/api/deps.py
@@ -6,6 +6,7 @@
 from fastapi import Depends

 from src.crud.items import ItemStore, item_store
+from src.crud.users import UserRepository, get_user_repository


 def get_item_store() -> ItemStore:
@@ -16,3 +17,6 @@
 # An endpoint that declares `store: ItemStoreDep` gets what get_item_store() returns.
 # https://fastapi.tiangolo.com/tutorial/dependencies/
 ItemStoreDep = Annotated[ItemStore, Depends(get_item_store)]
+
+
+UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]

--- a/src/api/api.py
+++ b/src/api/api.py
@@ -6,9 +6,11 @@
 from src.api.routes import items

 # fastkit:imports
+from src.api.routes.users import router as users_router

 # One APIRouter collects the routers of every module; main.py mounts it once.
 # https://fastapi.tiangolo.com/tutorial/bigger-applications/
 api_router = APIRouter()
 api_router.include_router(items.router)
 # fastkit:routes
+api_router.include_router(users_router)

--- /dev/null
+++ b/src/api/routes/users.py
@@ -0,0 +1,111 @@
...
```

## fastkit runserver

Starts uvicorn for the project in the current directory, with the project's `.venv`. The application comes from `app_module` in the `[tool.fastapi-fastkit]` block of `pyproject.toml` (see [Generated projects](generated-projects.md#the-fastapi-fastkit-block)).

When the server stops with an error, for example because the application cannot be imported, uvicorn's own messages come first, then one line from fastkit:

```console
$ fastkit runserver
...
ModuleNotFoundError: No module named 'not_a_module'
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ The FastAPI server stopped with exit status 1; its messages above say │
│ why.                                                                     │
╰──────────────────────────────────────────────────────────────────────────╯
```

`runserver` exits with the server's exit status.

<!-- fastkit:generated cli runserver -->

```text
Usage: fastkit runserver [OPTIONS]

  Run the FastAPI server for the current project.

  In a FastAPI-fastkit project without a virtual environment (.venv), it prints
  the commands that create one and exits with status 1 unless you choose to
  continue with the current Python (the one running fastkit, which then needs
  uvicorn installed; without it runserver exits with status 1).

Options:
  --host TEXT             Host to bind the server  [default: 127.0.0.1]
  --port INTEGER          Port to bind the server  [default: 8000]
  --reload / --no-reload  Enable/disable auto-reload on code changes  [default:
                          reload]
  --workers INTEGER       Number of worker processes  [default: 1]
  --help                  Show this message and exit.
```

<!-- /fastkit:generated -->

## fastkit doctor {#fastkit-doctor}

Checks a generated project for known problems and fixes the safe ones. [Check and fix a project](../how-to/doctor.md) shows a full run.

<!-- fastkit:generated cli doctor -->

```text
Usage: fastkit doctor [OPTIONS] [PATH]

  Check a generated project for known problems and fix the safe ones.

  Looks for the problems newer fastkit versions fixed in their templates: a
  committed or unignored .env, example SECRET_KEYs, an unauthenticated MCP
  server, CORS "*" with credentials, CRLF shell scripts, plain sqlalchemy
  without greenlet, and more. Never prints secret values.

  PATH is the project directory (default: the current directory).

  Exit status: 0 no problem found (or all fixed), 1 problems remain, 2 doctor
  could not run (not a fastkit project, unreadable project, a check failed, or
  --fix without --yes and without a terminal).

  --format json prints one JSON document (schema_version 1):
    schema_version, fastkit_version,
    project   {path, template, preset, generated_with, app_module,
               has_metadata},
    summary   {problems, fixable, by_severity {high, medium, low},
               checks {ok, problem, skipped, error}},
    checks    [{id, title, severity, status, fixable, note}],
    findings  [{check, severity, title, message, files, fixable,
                remediation}],
    fix       null, or {dry_run, planned [{path, check, summary,
               new_file, diff}], applied [path], failed [{path, reason}]},
    unreadable [{path, reason}]  (files that could not be read or
               parsed; the checks that needed them have status error),
    exit_code
  When doctor cannot run: {schema_version, fastkit_version, error,
  exit_code}. With json, --fix needs --yes or --dry-run.

Options:
  --fix                 Apply the safe fixes: show every change as a diff first,
                        then ask once. Advisory problems are never changed
                        automatically.
  --dry-run, --diff     Show the changes --fix would make, without writing
                        anything. Implies --fix.
  -y, --yes             Apply --fix changes without asking (required without a
                        terminal).
  --format [text|json]  Output format. json prints only the JSON document on
                        stdout.  [default: text]
  --force               Check a project without [tool.fastapi-fastkit] metadata
                        (generated before fastkit 1.4.0, or not by fastkit).
                        Checks that need the metadata are skipped.
  --help                Show this message and exit.
```

<!-- /fastkit:generated -->

The checks doctor runs:

<!-- fastkit:generated doctor-checks -->

| Check | Title | Severity |
| --- | --- | --- |
| `env-tracked` | .env is committed to git | high |
| `gitignore-env` | .gitignore does not keep .env out of git | medium |
| `env-example-missing` | .env exists but .env.example does not | medium |
| `example-secret` | An example secret shipped by fastkit is still in use | high |
| `session-secret` | Session signing key has a default value or is hard-coded | high |
| `mcp-auth` | The MCP server is created without authentication | high |
| `mcp-demo-users` | Hard-coded demo users are always enabled | high |
| `cors-credentials` | CORS allows every origin ("*") with credentials | high |
| `app-module-missing` | The recorded app entry point does not exist | medium |
| `prometheus-lifespan` | Prometheus instrumentation runs inside the lifespan | medium |
| `commit-after-yield` | A session dependency commits after yield | medium |
| `slowapi-middleware` | Default rate limit relies on SlowAPIMiddleware | medium |
| `pagination-demo` | fastapi-pagination demo router shadows the items list | medium |
| `motor-deprecated` | MongoDB is accessed through the deprecated Motor driver | low |
| `settings-sprawl` | Generated modules read configuration outside the settings module | low |
| `sqlalchemy-asyncio` | Async SQLAlchemy is used without greenlet | medium |
| `crlf-scripts` | Shell scripts or Dockerfiles have CRLF line endings | medium |
| `gitattributes-missing` | No .gitattributes pins LF line endings | low |
| `requires-python` | requires-python allows Python versions the template does not support | low |
| `pre-commit-python` | .pre-commit-config.yaml pins a python3.x interpreter | low |

<!-- /fastkit:generated -->

## fastkit list-templates

Prints the bundled templates with their descriptions. Each of them works with `fastkit init --template`; the last five are the example projects, the others are the level templates.

<!-- fastkit:generated cli list-templates -->

```text
Usage: fastkit list-templates [OPTIONS]

  Display the list of available templates.

Options:
  --help  Show this message and exit.
```

<!-- /fastkit:generated -->

## fastkit list-features

Prints every feature axis with its options and the packages each option adds. The same data is in [Levels and features](levels-and-features.md#features).

<!-- fastkit:generated cli list-features -->

```text
Usage: fastkit list-features [OPTIONS]

  Display the list of available features and packages in the catalog.

  Shows all available features that can be selected during interactive project
  creation, along with their associated packages.

Options:
  --help  Show this message and exit.
```

<!-- /fastkit:generated -->

## fastkit deleteproject

Deletes a project folder in the current directory after asking for confirmation. It refuses a folder that is not a fastkit project.

<!-- fastkit:generated cli deleteproject -->

```text
Usage: fastkit deleteproject [OPTIONS] PROJECT_NAME

  Delete a FastAPI project.

  Exits with status 1 when the project does not exist, is not a FastAPI-fastkit
  project or cannot be deleted. Declining the confirmation exits with status 0.

Options:
  --help  Show this message and exit.
```

<!-- /fastkit:generated -->

## fastkit startdemo

Kept for scripts written for fastkit 1.x. It prints one line that names the `fastkit init --template` command, then creates the project:

```console
$ fastkit startdemo fastapi-hello --project-name demo --dry-run -y
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-hello'. startdemo keeps working.
Deploying FastAPI project using 'fastapi-hello' template
...
```

In a terminal it asks for the project name when `--project-name` is missing; without `-y` it also asks for the author name, author email and description.

[Upgrade from fastkit 1.x](../how-to/upgrade-from-1x.md) lists the replacements.

<!-- fastkit:generated cli startdemo -->

```text
Usage: fastkit startdemo [OPTIONS] [TEMPLATE]

  Alias of 'fastkit init --template', kept for scripts written for fastkit 1.x.

  Create a new FastAPI project from templates and inject metadata.

  Exits with status 1 when it refuses to run (unknown template, invalid project
  name, existing project directory, in-place overwrite without a terminal or
  --yes) or generation fails. Declining a confirmation prompt exits with status
  0.

  Non-interactive use:
      fastkit startdemo fastapi-default --project-name demo --author me \
          --author-email me@example.com --description demo \
          --package-manager uv -y </dev/null

Options:
  --project-name TEXT             The name of the new FastAPI project.
  --author TEXT                   The name of the project author (with -y: git
                                  config user.name).
  --author-email TEXT             The email of the project author (with -y: git
                                  config user.email).
  --description TEXT              The description of the new FastAPI project
                                  (with -y: empty).
  --package-manager [pip|uv|pdm|poetry]
                                  Package manager to use for the project.
  --dry-run                       Show the files and packages that would be
                                  created, without writing anything.
  --no-venv                       Skip virtual environment creation (implies no
                                  dependency installation).
  --no-install                    Skip dependency installation.
  -y, --yes                       Use the defaults instead of asking, as 'init
                                  -y' does: author and email from git config, an
                                  empty description, uv when installed (else
                                  pip), a new project folder; create the project
                                  without asking and, when deploying in place,
                                  overwrite existing files. Without a terminal,
                                  answers piped in are still read in the 1.x
                                  order; a question left without an answer takes
                                  its default.
  --help                          Show this message and exit.
```

<!-- /fastkit:generated -->

## fastkit echo

Prints the version, the maintainer and the repository address.

<!-- fastkit:generated cli echo -->

```text
Usage: fastkit echo [OPTIONS]

  About FastAPI-fastkit

Options:
  --help  Show this message and exit.
```

<!-- /fastkit:generated -->

## Environment variables

fastkit reads one environment variable.

| Variable | Effect |
| --- | --- |
| `FASTKIT_SUBPROCESS_TIMEOUT` | Time limit in seconds for every package manager command fastkit runs. Without it, tool checks get 30 s, virtual environment creation 120 s, dependency installation 900 s and other commands 300 s. A value that is not a positive integer is ignored. |

```console
$ FASTKIT_SUBPROCESS_TIMEOUT=1800 fastkit init  # Windows (PowerShell): $env:FASTKIT_SUBPROCESS_TIMEOUT=1800
```
