# Référence de la CLI

Cette page présente toutes les commandes `fastkit` avec leurs options. Les textes d'aide des blocs ci-dessous sont la sortie de `fastkit <command> --help` : ils correspondent donc toujours à la version installée.

Pour découvrir les commandes pas à pas, commencez par le parcours [Apprendre](../learn/generate.md).

## Options globales

Les options globales se placent avant le nom de la commande, par exemple `fastkit --debug init`.

- `--version` affiche la version installée (`fastapi-fastkit, version 2.0.0`), puis s'arrête.
- `--debug` montre étape par étape ce que fait fastkit. Avec cette option, fastkit affiche :

    - un avertissement ;
    - la ligne de commande avec laquelle il a été appelé ;
    - des lignes `DEBUG` et `INFO`, par exemple une pour chaque fichier du template qu'il copie (`DEBUG    Copied ... to ...`) et une pour chaque modification qu'il apporte aux fichiers copiés (`INFO     Injected metadata into pyproject.toml`) ;
    - les messages de progression qu'une exécution normale n'affiche pas.

    Il écrit aussi tout ce qu'il affiche dans `logs/fastkit.log`, à l'intérieur du paquet `fastapi_fastkit` installé (par exemple `.venv/lib/python3.12/site-packages/fastapi_fastkit/logs/fastkit.log`). Lorsque ce dossier n'est pas accessible en écriture, fastkit utilise `~/.fastapi-fastkit/logs/`, puis le répertoire temporaire du système.

    `--no-debug` est la valeur par défaut.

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

Crée un projet à partir d'un niveau, d'un template intégré (`--template`) ou d'une configuration enregistrée (`--config`).

La commande refuse un nom de projet qui est aussi le nom de l'une des dépendances du projet, comme `sqlmodel` avec `--template fastapi-sqlmodel`, car le gestionnaire de paquets n'installerait alors pas ce paquet.

[Choisir un niveau](../how-to/choose-a-level.md) et [Personnaliser les fonctionnalités](../how-to/customise-features.md) montrent ces options en pratique.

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

`--dry-run` affiche le récapitulatif, les fichiers et les paquets, sans rien écrire :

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

Ajoute une ressource (routes, schémas, couche de données et tests) à un projet et enregistre son routeur. Dans un projet `single-file`, la commande crée aussi les paquets `src/api`, `src/crud`, `src/schemas` et `src/core` dont les routes ont besoin.

Elle refuse un projet `hello` et vous invite à ajouter l'endpoint vous-même dans `main.py`.

[Étendre l'application](../learn/extend.md) présente cette commande pas à pas.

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

`--diff` liste les fichiers, puis affiche la modification apportée à chaque fichier modifié et le contenu de chaque nouveau fichier. Dans un projet `layered` :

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

Lance uvicorn pour le projet du répertoire courant, avec le `.venv` du projet. L'application à servir est indiquée par `app_module` dans le bloc `[tool.fastapi-fastkit]` de `pyproject.toml` (voir [Projets générés](generated-projects.md#the-fastapi-fastkit-block)).

Lorsque le serveur s'arrête sur une erreur, par exemple parce que l'application ne peut pas être importée, les messages d'uvicorn s'affichent d'abord, puis une ligne de fastkit :

```console
$ fastkit runserver
...
ModuleNotFoundError: No module named 'not_a_module'
╭───────────────────────────────── Error ──────────────────────────────────╮
│ ❌ The FastAPI server stopped with exit status 1; its messages above say │
│ why.                                                                     │
╰──────────────────────────────────────────────────────────────────────────╯
```

`runserver` se termine avec le code de sortie du serveur.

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

Recherche les problèmes connus dans un projet généré et corrige ceux qui peuvent l'être sans risque. [Vérifier et corriger un projet](../how-to/doctor.md) montre une exécution complète.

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

Voici les vérifications qu'effectue doctor :

<!-- fastkit:generated doctor-checks -->

| Vérification | Titre | Gravité |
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

Affiche les templates intégrés avec leur description. Chacun d'eux fonctionne avec `fastkit init --template` ; les cinq derniers sont les projets d'exemple, les autres sont les templates des niveaux.

<!-- fastkit:generated cli list-templates -->

```text
Usage: fastkit list-templates [OPTIONS]

  Display the list of available templates.

Options:
  --help  Show this message and exit.
```

<!-- /fastkit:generated -->

## fastkit list-features

Affiche chaque groupe de fonctionnalités avec ses options et les paquets que chaque option ajoute. Les mêmes données figurent dans [Niveaux et fonctionnalités](levels-and-features.md#features).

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

Supprime un dossier de projet du répertoire courant après avoir demandé une confirmation. La commande refuse un dossier qui n'est pas un projet fastkit.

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

Cette commande est conservée pour les scripts écrits pour fastkit 1.x. Elle affiche une ligne qui donne la commande `fastkit init --template` correspondante, puis crée le projet :

```console
$ fastkit startdemo fastapi-hello --project-name demo --dry-run -y
Note: 'fastkit startdemo' is now 'fastkit init --template fastapi-hello'. startdemo keeps working.
Deploying FastAPI project using 'fastapi-hello' template
...
```

Dans un terminal, elle demande le nom du projet lorsque `--project-name` est absent ; sans `-y`, elle demande aussi le nom de l'auteur, son adresse e-mail et la description.

[Mettre à niveau depuis fastkit 1.x](../how-to/upgrade-from-1x.md) liste les commandes qui la remplacent.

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

Affiche la version, le nom du mainteneur et l'adresse du dépôt.

<!-- fastkit:generated cli echo -->

```text
Usage: fastkit echo [OPTIONS]

  About FastAPI-fastkit

Options:
  --help  Show this message and exit.
```

<!-- /fastkit:generated -->

## Variables d'environnement

fastkit lit une seule variable d'environnement.

| Variable | Effet |
| --- | --- |
| `FASTKIT_SUBPROCESS_TIMEOUT` | Durée maximale, en secondes, de chaque commande du gestionnaire de paquets que fastkit exécute. Sans cette variable, la vérification des outils dispose de 30 s, la création de l'environnement virtuel de 120 s, l'installation des dépendances de 900 s et les autres commandes de 300 s. Une valeur qui n'est pas un entier positif est ignorée. |

```console
$ FASTKIT_SUBPROCESS_TIMEOUT=1800 fastkit init  # Windows (PowerShell): $env:FASTKIT_SUBPROCESS_TIMEOUT=1800
```
